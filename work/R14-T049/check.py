#!/usr/bin/env python3
"""Deterministic verification harness for R14-T049 (ohmyzsh plugins/composer).

Runs:
  1. Native zsh syntax checks (`zsh -n`) on plugins/composer/composer.plugin.zsh and composer.test.zsh.
  2. Repeatable test entry point (`plugins/composer/composer.test.zsh`) inside a dedicated TMPDIR,
     verifying both pass status and complete cleanup of temporary directories afterwards.
  3. Failure propagation check: invoking `composer.test.zsh` with an invalid ZSH checkout path
     must exit non-zero and still leave zero leftover temp directories.
  4. Isolated Python-driven zsh sub-test asserting exact quoted argv for `c`, `ccp`, `cdo`
     and before/after PATH enrichment via stubbed `composer global config bin-dir --absolute`.
  5. Missing-dependency edge state (`composer` absent from PATH -> graceful source, exit 127).
  6. User configuration isolation check (`~/.zshrc` unchanged before and after).

Saves structured evidence to:
  - work/R14-T049/results.json
  - work/R14-T049/report.md

Exits non-zero if any assertion fails or if zero cases execute.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import platform
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

TASK_ID = "R14-T049"
WORK_DIR = Path(__file__).resolve().parent
REPO_ROOT = WORK_DIR.parent.parent
PLUGIN_FILE = REPO_ROOT / "plugins" / "composer" / "composer.plugin.zsh"
FIXTURE_FILE = REPO_ROOT / "plugins" / "composer" / "composer.test.zsh"


def run_cmd(
    cmd: list[str],
    *,
    cwd: Path | None = None,
    env: dict[str, str] | None = None,
    timeout: int = 30,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd,
        cwd=str(cwd) if cwd else None,
        env=env,
        capture_output=True,
        text=True,
        timeout=timeout,
    )


def get_tool_version(cmd: list[str]) -> str:
    try:
        proc = run_cmd(cmd, timeout=10)
        out = (proc.stdout or proc.stderr).strip().splitlines()
        return out[0] if out else f"exit={proc.returncode}"
    except FileNotFoundError:
        return "NOT FOUND"
    except Exception as exc:
        return f"ERROR: {exc}"


def snapshot_file(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {"path": str(path), "exists": False}
    st = path.stat()
    return {"path": str(path), "exists": True, "size": st.st_size, "mtime_ns": st.st_mtime_ns}


def make_clean_bin(dest: Path) -> Path:
    dest.mkdir(parents=True, exist_ok=True)
    for util in ("mkdir", "rm", "cat", "sed", "grep", "chmod", "mktemp", "env", "zsh", "python3"):
        found = shutil.which(util)
        if found:
            target = dest / util
            if not target.exists():
                target.symlink_to(found)
    return dest


def make_composer_stub(stub_bin: Path, python_exe: str) -> Path:
    stub_bin.mkdir(parents=True, exist_ok=True)
    stub_path = stub_bin / "composer"
    stub_code = (
        f"#!{python_exe}\n"
        "import json, os, sys\n"
        "args = sys.argv[1:]\n"
        "log_path = os.environ.get('COMPOSER_STUB_JSONL')\n"
        "if log_path:\n"
        "    with open(log_path, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(args) + '\\n')\n"
        "if args[:3] == ['global', 'config', 'bin-dir']:\n"
        "    sys.stdout.write(os.environ.get('COMPOSER_STUB_GLOBAL_BIN', '') + '\\n')\n"
        "sys.exit(0)\n"
    )
    stub_path.write_text(stub_code, encoding="utf-8")
    stub_path.chmod(stub_path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return stub_path


def read_jsonl(path: Path) -> list[list[str]]:
    if not path.exists():
        return []
    return [json.loads(ln) for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]


def run_isolated_zsh(
    *,
    zsh_exe: str,
    zdotdir: Path,
    cache_dir: Path,
    work_dir: Path,
    path_env: str,
    script: str,
    extra_env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    zdotdir.mkdir(parents=True, exist_ok=True)
    cache_dir.mkdir(parents=True, exist_ok=True)
    work_dir.mkdir(parents=True, exist_ok=True)
    (zdotdir / ".zshrc").write_text(script, encoding="utf-8")
    env = {
        "HOME": str(zdotdir),
        "ZDOTDIR": str(zdotdir),
        "ZSH": str(REPO_ROOT),
        "ZSH_CACHE_DIR": str(cache_dir),
        "PATH": path_env,
        "TERM": "dumb",
    }
    if extra_env:
        env.update(extra_env)
    return run_cmd([zsh_exe, "-f", "-c", 'source "$ZDOTDIR/.zshrc"'], cwd=work_dir, env=env)


def build_markdown_report(payload: dict[str, Any]) -> str:
    lines = [
        f"# Verification Report — {TASK_ID} (`plugins/composer`)",
        "",
        f"- **Timestamp (UTC)**: {payload['timestamp_utc']}",
        f"- **Overall Status**: {'PASS' if payload['passed'] else 'FAIL'}",
        f"- **Cases Executed**: {payload['summary']['total']} "
        f"(Success-path: {payload['summary']['success_category']}, "
        f"Failure/Edge-state: {payload['summary']['edge_category']}, "
        f"Passed: {payload['summary']['passed']}, Failed: {payload['summary']['failed']})",
        "",
        "## Tool Versions",
        "",
    ]
    for k, v in payload["tool_versions"].items():
        lines.append(f"- **{k}**: `{v}`")
    lines.extend(["", "## Test Cases", ""])
    for case in payload["cases"]:
        status = "PASS" if case["passed"] else "FAIL"
        lines.append(f"### {case['name']} [{status}] ({case['category']})")
        lines.append(f"- **Input**: `{json.dumps(case['input'])}`")
        lines.append(f"- **Expected**: `{json.dumps(case['expected'])}`")
        lines.append(f"- **Actual**: `{json.dumps(case['actual'])}`")
        if "before_state" in case or "after_state" in case:
            lines.append(f"- **Before state**: `{json.dumps(case.get('before_state'))}`")
            lines.append(f"- **After state**: `{json.dumps(case.get('after_state'))}`")
        if case.get("error"):
            lines.append(f"- **Error**: {case['error']}")
        lines.append("")
    return "\n".join(lines)


def finalize_and_exit(tool_versions: dict[str, str], cases: list[dict[str, Any]]) -> int:
    success_cat = sum(1 for c in cases if c["category"] == "success")
    edge_cat = sum(1 for c in cases if c["category"] == "edge")
    passed_count = sum(1 for c in cases if c["passed"])
    failed_count = len(cases) - passed_count
    coverage_ok = len(cases) > 0 and success_cat >= 1 and edge_cat >= 1
    overall_passed = coverage_ok and failed_count == 0

    payload = {
        "task_id": TASK_ID,
        "timestamp_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "tool_versions": tool_versions,
        "summary": {
            "total": len(cases),
            "success_category": success_cat,
            "edge_category": edge_cat,
            "passed": passed_count,
            "failed": failed_count,
            "coverage_ok": coverage_ok,
        },
        "passed": overall_passed,
        "cases": cases,
    }

    WORK_DIR.mkdir(parents=True, exist_ok=True)
    (WORK_DIR / "results.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    (WORK_DIR / "report.md").write_text(build_markdown_report(payload) + "\n", encoding="utf-8")

    for case in cases:
        print(f"[{'PASS' if case['passed'] else 'FAIL'}] {case['name']} ({case['category']})")
    print(f"Summary: {passed_count}/{len(cases)} passed -> results.json, report.md")
    return 0 if overall_passed else 1


def main() -> int:
    zsh_exe = shutil.which("zsh")
    python_exe = sys.executable

    tool_versions = {
        "python3": get_tool_version([python_exe, "--version"]),
        "zsh": get_tool_version([zsh_exe, "--version"]) if zsh_exe else "NOT FOUND",
        "git": get_tool_version(["git", "--version"]),
        "git_branch": get_tool_version(["git", "-C", str(REPO_ROOT), "branch", "--show-current"]),
        "git_head": get_tool_version(["git", "-C", str(REPO_ROOT), "rev-parse", "--short", "HEAD"]),
        "platform": platform.platform(),
    }

    cases: list[dict[str, Any]] = []
    real_zshrc = Path.home() / ".zshrc"
    zshrc_before = snapshot_file(real_zshrc)

    if not zsh_exe:
        cases.append(
            {
                "name": "prerequisite_zsh",
                "category": "edge",
                "input": {"command": "which zsh"},
                "expected": {"zsh_available": True},
                "actual": {"zsh_available": False},
                "passed": False,
                "error": "zsh binary is not installed or not on PATH.",
            }
        )
        return finalize_and_exit(tool_versions, cases)

    # 1. Native repository syntax check
    proc_syn = run_cmd([zsh_exe, "-n", str(PLUGIN_FILE)], cwd=REPO_ROOT)
    cases.append(
        {
            "name": "native_syntax_composer_plugin",
            "category": "success",
            "input": {"cmd": ["zsh", "-n", "plugins/composer/composer.plugin.zsh"]},
            "expected": {"returncode": 0},
            "actual": {"returncode": proc_syn.returncode, "stderr": proc_syn.stderr.strip()},
            "passed": proc_syn.returncode == 0,
        }
    )

    # 2. Fixture syntax check
    proc_test_syn = run_cmd([zsh_exe, "-n", str(FIXTURE_FILE)], cwd=REPO_ROOT)
    cases.append(
        {
            "name": "native_syntax_composer_fixture",
            "category": "success",
            "input": {"cmd": ["zsh", "-n", "plugins/composer/composer.test.zsh"]},
            "expected": {"returncode": 0},
            "actual": {"returncode": proc_test_syn.returncode, "stderr": proc_test_syn.stderr.strip()},
            "passed": proc_test_syn.returncode == 0,
        }
    )

    with tempfile.TemporaryDirectory(prefix="r14_t049_") as tmp_str:
        tmp_root = Path(tmp_str)

        # 3. Repeatable test entry point + temp cleanup verification
        isolated_tmpdir = tmp_root / "fixture_tmp"
        isolated_tmpdir.mkdir(parents=True, exist_ok=True)
        before_tmp = sorted(p.name for p in isolated_tmpdir.iterdir())
        fixture_env = {**os.environ, "TMPDIR": str(isolated_tmpdir)}
        proc_fixture = run_cmd([zsh_exe, str(FIXTURE_FILE)], cwd=REPO_ROOT, env=fixture_env)
        after_tmp = sorted(p.name for p in isolated_tmpdir.iterdir())
        cases.append(
            {
                "name": "repeatable_fixture_entry_point_and_cleanup",
                "category": "success",
                "input": {"cmd": ["zsh", "plugins/composer/composer.test.zsh"]},
                "expected": {
                    "returncode": 0,
                    "contains": "ALL COMPOSER FIXTURE TESTS PASSED",
                    "leftover_temp_entries": [],
                },
                "actual": {
                    "returncode": proc_fixture.returncode,
                    "stdout": proc_fixture.stdout.strip(),
                    "stderr": proc_fixture.stderr.strip(),
                },
                "before_state": {"tmpdir_entries": before_tmp},
                "after_state": {"tmpdir_entries": after_tmp},
                "passed": (
                    proc_fixture.returncode == 0
                    and "ALL COMPOSER FIXTURE TESTS PASSED" in proc_fixture.stdout
                    and after_tmp == []
                ),
            }
        )

        # 4. Failure propagation check (invalid ZSH checkout -> non-zero exit + clean TMPDIR)
        bad_env = {**os.environ, "TMPDIR": str(isolated_tmpdir), "ZSH": str(tmp_root / "nonexistent_repo")}
        proc_bad = run_cmd([zsh_exe, str(FIXTURE_FILE)], cwd=REPO_ROOT, env=bad_env)
        after_bad_tmp = sorted(p.name for p in isolated_tmpdir.iterdir())
        cases.append(
            {
                "name": "fixture_failure_propagation_and_cleanup",
                "category": "edge",
                "input": {"cmd": ["zsh", "plugins/composer/composer.test.zsh"], "ZSH": "nonexistent_repo"},
                "expected": {"nonzero_returncode": True, "leftover_temp_entries": []},
                "actual": {
                    "returncode": proc_bad.returncode,
                    "stderr": proc_bad.stderr.strip(),
                },
                "before_state": {"tmpdir_entries": []},
                "after_state": {"tmpdir_entries": after_bad_tmp},
                "passed": proc_bad.returncode != 0 and after_bad_tmp == [],
            }
        )

        clean_bin = make_clean_bin(tmp_root / "clean_bin")
        stub_bin = tmp_root / "stub_bin"
        make_composer_stub(stub_bin, python_exe)

        # 5. Entry points (`c`, `ccp`, `cdo`) quoted argv + PATH enrichment before/after
        ok_zdot = tmp_root / "zdot_ok"
        ok_cache = tmp_root / "cache_ok"
        ok_work = tmp_root / "work_ok"
        ok_log = tmp_root / "stub_ok.jsonl"
        fake_global_bin = tmp_root / "fake_global_bin"
        fake_global_bin.mkdir(parents=True, exist_ok=True)
        path_before = f"{stub_bin}:{clean_bin}"

        ok_script = (
            "setopt aliases\n"
            "autoload -Uz is-at-least compinit\n"
            'compinit -i -d "$ZDOTDIR/.zcompdump"\n'
            "zstyle ':completion:*' use-cache on\n"
            'zstyle \':completion:*\' cache-path "$ZSH_CACHE_DIR"\n'
            'source "$ZSH/plugins/composer/composer.plugin.zsh"\n'
            'print "PATH_AFTER=$PATH"\n'
            'c --working-dir="my project" status\n'
            'ccp "laravel/laravel" "my blog app"\n'
            "cdo --no-dev\n"
        )
        proc_ok = run_isolated_zsh(
            zsh_exe=zsh_exe,
            zdotdir=ok_zdot,
            cache_dir=ok_cache,
            work_dir=ok_work,
            path_env=path_before,
            script=ok_script,
            extra_env={
                "COMPOSER_STUB_JSONL": str(ok_log),
                "COMPOSER_STUB_GLOBAL_BIN": str(fake_global_bin),
            },
        )
        calls = read_jsonl(ok_log)
        expected_calls = [
            ["global", "config", "bin-dir", "--absolute"],
            ["--working-dir=my project", "status"],
            ["create-project", "laravel/laravel", "my blog app"],
            ["dump-autoload", "-o", "--no-dev"],
        ]
        path_has_global = str(fake_global_bin) in proc_ok.stdout
        cases.append(
            {
                "name": "entry_points_c_ccp_cdo_quoting_and_path",
                "category": "success",
                "input": {
                    "commands": [
                        'c --working-dir="my project" status',
                        'ccp "laravel/laravel" "my blog app"',
                        "cdo --no-dev",
                    ],
                    "composer_stubbed": True,
                },
                "expected": {
                    "returncode": 0,
                    "argv_calls": expected_calls,
                    "global_bin_added_to_path": True,
                },
                "actual": {
                    "returncode": proc_ok.returncode,
                    "argv_calls": calls,
                    "global_bin_added_to_path": path_has_global,
                    "stderr": proc_ok.stderr.strip(),
                },
                "before_state": {"global_bin_in_path": False},
                "after_state": {"global_bin_in_path": path_has_global},
                "passed": proc_ok.returncode == 0 and calls == expected_calls and path_has_global,
            }
        )

        # 6. Missing-dependency edge state (`composer` absent from PATH)
        miss_zdot = tmp_root / "zdot_miss"
        miss_cache = tmp_root / "cache_miss"
        miss_work = tmp_root / "work_miss"
        before_miss = {"work_dir_entries": []}
        miss_script = (
            "setopt aliases\n"
            "autoload -Uz is-at-least compinit\n"
            'compinit -i -d "$ZDOTDIR/.zcompdump"\n'
            'source "$ZSH/plugins/composer/composer.plugin.zsh"\n'
            'print "SOURCE_OK=1"\n'
            "set +e\n"
            "c --version\n"
            'print "C_EXIT=$?"\n'
        )
        proc_miss = run_isolated_zsh(
            zsh_exe=zsh_exe,
            zdotdir=miss_zdot,
            cache_dir=miss_cache,
            work_dir=miss_work,
            path_env=str(clean_bin),
            script=miss_script,
        )
        after_miss = {"work_dir_entries": sorted(p.name for p in miss_work.iterdir())}
        cases.append(
            {
                "name": "missing_composer_dependency_branch",
                "category": "edge",
                "input": {"command": "c --version", "composer_on_path": False},
                "expected": {"shell_returncode": 0, "source_ok": True, "c_exit_status": 127},
                "actual": {
                    "shell_returncode": proc_miss.returncode,
                    "stdout": proc_miss.stdout.strip(),
                    "stderr": proc_miss.stderr.strip(),
                },
                "before_state": before_miss,
                "after_state": after_miss,
                "passed": (
                    proc_miss.returncode == 0
                    and "SOURCE_OK=1" in proc_miss.stdout
                    and "C_EXIT=127" in proc_miss.stdout
                    and after_miss["work_dir_entries"] == []
                ),
            }
        )

    # 7. User configuration isolation
    zshrc_after = snapshot_file(real_zshrc)
    cases.append(
        {
            "name": "user_config_isolation",
            "category": "edge",
            "input": {"checked_path": str(real_zshrc)},
            "expected": {"unchanged": True},
            "actual": {"unchanged": zshrc_before == zshrc_after},
            "before_state": zshrc_before,
            "after_state": zshrc_after,
            "passed": zshrc_before == zshrc_after,
        }
    )

    return finalize_and_exit(tool_versions, cases)


if __name__ == "__main__":
    raise SystemExit(main())
