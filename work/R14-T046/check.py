#!/usr/bin/env python3
"""Deterministic verification harness for R14-T046 (ohmyzsh plugins/npm).

Runs:
  1. Native zsh syntax checks (`zsh -n`) on plugins/npm/npm.plugin.zsh and npm.test.zsh.
  2. The standalone zsh fixture script (`plugins/npm/npm.test.zsh`).
  3. Isolated Python-driven zsh sub-tests using temporary ZDOTDIR, HOME, ZSH_CACHE_DIR,
     working directory, and stubbed PATH to assert:
       - Exact argv preservation (including spaces/quoting) for `npmg`, `npmS`, `npmD`
       - Before/after stale cache removal and `_npm_completion` registration
       - Characterization of `npm_toggle_install_uninstall` across all 4 transitions + fallback
       - Missing-dependency branch (`npm` absent from PATH): graceful load, no `_comps[npm]`,
         and exit status 127 on `npmg` invocation
       - User/global configuration (`~/.zshrc`) untouched before and after execution

Saves structured evidence to:
  - work/R14-T046/results.json
  - work/R14-T046/report.md

Exits non-zero if any assertion fails or if zero cases execute.
"""

from __future__ import annotations

import datetime as dt
import json
import platform
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

TASK_ID = "R14-T046"
WORK_DIR = Path(__file__).resolve().parent
REPO_ROOT = WORK_DIR.parent.parent
PLUGIN_FILE = REPO_ROOT / "plugins" / "npm" / "npm.plugin.zsh"
FIXTURE_FILE = REPO_ROOT / "plugins" / "npm" / "npm.test.zsh"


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


def make_npm_stub(stub_bin: Path, python_exe: str) -> Path:
    stub_bin.mkdir(parents=True, exist_ok=True)
    stub_path = stub_bin / "npm"
    stub_code = (
        f"#!{python_exe}\n"
        "import json, os, sys\n"
        "log_path = os.environ.get('NPM_STUB_JSONL')\n"
        "if log_path:\n"
        "    with open(log_path, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(sys.argv[1:]) + '\\n')\n"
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
        f"# Verification Report — {TASK_ID} (`plugins/npm`)",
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
            "name": "native_syntax_npm_plugin",
            "category": "success",
            "input": {"cmd": ["zsh", "-n", "plugins/npm/npm.plugin.zsh"]},
            "expected": {"returncode": 0},
            "actual": {"returncode": proc_syn.returncode, "stderr": proc_syn.stderr.strip()},
            "passed": proc_syn.returncode == 0,
        }
    )

    # 2. Fixture syntax check
    proc_test_syn = run_cmd([zsh_exe, "-n", str(FIXTURE_FILE)], cwd=REPO_ROOT)
    cases.append(
        {
            "name": "native_syntax_npm_fixture",
            "category": "success",
            "input": {"cmd": ["zsh", "-n", "plugins/npm/npm.test.zsh"]},
            "expected": {"returncode": 0},
            "actual": {"returncode": proc_test_syn.returncode, "stderr": proc_test_syn.stderr.strip()},
            "passed": proc_test_syn.returncode == 0,
        }
    )

    # 3. Standalone zsh fixture suite
    proc_fixture = run_cmd([zsh_exe, str(FIXTURE_FILE)], cwd=REPO_ROOT)
    cases.append(
        {
            "name": "zsh_fixture_suite",
            "category": "success",
            "input": {"cmd": ["zsh", "plugins/npm/npm.test.zsh"]},
            "expected": {"returncode": 0, "contains": "ALL NPM FIXTURE TESTS PASSED"},
            "actual": {
                "returncode": proc_fixture.returncode,
                "stdout": proc_fixture.stdout.strip(),
                "stderr": proc_fixture.stderr.strip(),
            },
            "passed": proc_fixture.returncode == 0 and "ALL NPM FIXTURE TESTS PASSED" in proc_fixture.stdout,
        }
    )

    with tempfile.TemporaryDirectory(prefix="r14_t046_") as tmp_str:
        tmp_root = Path(tmp_str)
        clean_bin = make_clean_bin(tmp_root / "clean_bin")
        stub_bin = tmp_root / "stub_bin"
        make_npm_stub(stub_bin, python_exe)

        # 4. Entry points (npmg, npmS, npmD) argv quoting + stale cache cleanup + completion binding
        ok_zdot = tmp_root / "zdot_ok"
        ok_cache = tmp_root / "cache_ok"
        ok_work = tmp_root / "work_ok"
        ok_log = tmp_root / "stub_ok.jsonl"
        ok_cache.mkdir(parents=True, exist_ok=True)
        stale_cache = ok_cache / "npm_completion"
        stale_cache.write_text("stale\n", encoding="utf-8")

        before_ok = {"stale_npm_completion_exists": stale_cache.exists()}
        ok_script = (
            "setopt aliases\n"
            "autoload -Uz compinit\n"
            'compinit -i -d "$ZDOTDIR/.zcompdump"\n'
            'source "$ZSH/plugins/npm/npm.plugin.zsh"\n'
            'print "COMP_BINDING=${_comps[npm]:-UNSET}"\n'
            'npmg "my cli tool" --tag "next release"\n'
            'npmS "@scope/my pkg"\n'
            'npmD "eslint plugin" --save-exact\n'
        )
        proc_ok = run_isolated_zsh(
            zsh_exe=zsh_exe,
            zdotdir=ok_zdot,
            cache_dir=ok_cache,
            work_dir=ok_work,
            path_env=f"{stub_bin}:{clean_bin}",
            script=ok_script,
            extra_env={"NPM_STUB_JSONL": str(ok_log)},
        )
        calls = read_jsonl(ok_log)
        after_ok = {"stale_npm_completion_exists": stale_cache.exists()}
        expected_calls = [
            ["i", "-g", "my cli tool", "--tag", "next release"],
            ["i", "-S", "@scope/my pkg"],
            ["i", "-D", "eslint plugin", "--save-exact"],
        ]
        cases.append(
            {
                "name": "entry_points_argv_quoting_and_completion",
                "category": "success",
                "input": {
                    "commands": [
                        'npmg "my cli tool" --tag "next release"',
                        'npmS "@scope/my pkg"',
                        'npmD "eslint plugin" --save-exact',
                    ],
                    "npm_stubbed": True,
                },
                "expected": {
                    "returncode": 0,
                    "argv_calls": expected_calls,
                    "comp_binding": "_npm_completion",
                    "stale_npm_completion_exists": False,
                },
                "actual": {
                    "returncode": proc_ok.returncode,
                    "argv_calls": calls,
                    "stdout": proc_ok.stdout.strip(),
                    "stderr": proc_ok.stderr.strip(),
                },
                "before_state": before_ok,
                "after_state": after_ok,
                "passed": (
                    proc_ok.returncode == 0
                    and calls == expected_calls
                    and "COMP_BINDING=_npm_completion" in proc_ok.stdout
                    and not after_ok["stale_npm_completion_exists"]
                ),
            }
        )

        # 5. Characterization of simplified npm_toggle_install_uninstall widget
        tog_zdot = tmp_root / "zdot_toggle"
        tog_cache = tmp_root / "cache_toggle"
        tog_work = tmp_root / "work_toggle"
        tog_script = (
            'source "$ZSH/plugins/npm/npm.plugin.zsh"\n'
            'BUFFER="npm install lodash"; CURSOR=0; npm_toggle_install_uninstall; print "T1=${BUFFER}|${CURSOR}"\n'
            'BUFFER="npm uninstall lodash"; CURSOR=0; npm_toggle_install_uninstall; print "T2=${BUFFER}|${CURSOR}"\n'
            'BUFFER="npm i lodash"; CURSOR=0; npm_toggle_install_uninstall; print "T3=${BUFFER}|${CURSOR}"\n'
            'BUFFER="npm un lodash"; CURSOR=0; npm_toggle_install_uninstall; print "T4=${BUFFER}|${CURSOR}"\n'
            'BUFFER="echo hello"; CURSOR=3; npm_toggle_install_uninstall; print "T5=${BUFFER}|${CURSOR}"\n'
        )
        proc_tog = run_isolated_zsh(
            zsh_exe=zsh_exe,
            zdotdir=tog_zdot,
            cache_dir=tog_cache,
            work_dir=tog_work,
            path_env=f"{stub_bin}:{clean_bin}",
            script=tog_script,
        )
        tog_lines = proc_tog.stdout.strip().splitlines()
        expected_tog = [
            "T1=npm uninstall lodash|2",
            "T2=npm install lodash|2",
            "T3=npm uninstall lodash|8",
            "T4=npm install lodash|5",
            "T5=npm install|11",
        ]
        cases.append(
            {
                "name": "characterization_npm_toggle_install_uninstall",
                "category": "success",
                "input": {
                    "buffers": [
                        "npm install lodash",
                        "npm uninstall lodash",
                        "npm i lodash",
                        "npm un lodash",
                        "echo hello",
                    ]
                },
                "expected": {"returncode": 0, "transitions": expected_tog},
                "actual": {
                    "returncode": proc_tog.returncode,
                    "transitions": tog_lines,
                    "stderr": proc_tog.stderr.strip(),
                },
                "passed": proc_tog.returncode == 0 and tog_lines == expected_tog,
            }
        )

        # 6. Missing-dependency edge state (`npm` absent from PATH)
        miss_zdot = tmp_root / "zdot_miss"
        miss_cache = tmp_root / "cache_miss"
        miss_work = tmp_root / "work_miss"
        before_miss = {"work_dir_entries": []}
        miss_script = (
            "setopt aliases\n"
            "autoload -Uz compinit\n"
            'compinit -i -d "$ZDOTDIR/.zcompdump"\n'
            'source "$ZSH/plugins/npm/npm.plugin.zsh"\n'
            'print "SOURCE_OK=1"\n'
            'print "FN_NPM_COMP=$+functions[_npm_completion]"\n'
            'print "COMP_BINDING=${_comps[npm]:-UNSET}"\n'
            "set +e\n"
            'npmg "lodash"\n'
            'print "NPMG_EXIT=$?"\n'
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
                "name": "missing_npm_dependency_branch",
                "category": "edge",
                "input": {"command": 'npmg "lodash"', "npm_on_path": False},
                "expected": {
                    "shell_returncode": 0,
                    "source_ok": True,
                    "fn_npm_completion_defined": False, "comp_binding_not_plugin": True,
                    "npmg_exit_status": 127,
                },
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
                    and "FN_NPM_COMP=0" in proc_miss.stdout and "COMP_BINDING=_npm_completion" not in proc_miss.stdout
                    and "NPMG_EXIT=127" in proc_miss.stdout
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
