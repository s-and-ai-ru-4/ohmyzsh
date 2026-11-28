#!/usr/bin/env python3
"""Deterministic verification harness for R14-T045 (ohmyzsh plugins/deno).

Runs:
  1. Native zsh syntax checks (`zsh -n`) on plugins/deno/deno.plugin.zsh and deno.test.zsh.
  2. The standalone zsh fixture script (`plugins/deno/deno.test.zsh`).
  3. Isolated Python-driven zsh sub-tests using temporary ZDOTDIR, HOME, ZSH_CACHE_DIR,
     working directory, and stubbed PATH to assert:
       - Exact argv preservation (including spaces/quoting) for `dc`, `dca`, `dck`
       - Before/after completion cache state on success
       - Missing-dependency branch (`deno` absent from PATH): graceful plugin load,
         no completion file or `_comps[deno]` binding, and exit status 127 on invocation
       - User/global configuration (`~/.zshrc`) untouched before and after execution

Saves structured evidence to:
  - work/R14-T045/results.json
  - work/R14-T045/report.md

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


TASK_ID = "R14-T045"
WORK_DIR = Path(__file__).resolve().parent
REPO_ROOT = WORK_DIR.parent.parent
PLUGIN_FILE = REPO_ROOT / "plugins" / "deno" / "deno.plugin.zsh"
FIXTURE_FILE = REPO_ROOT / "plugins" / "deno" / "deno.test.zsh"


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
    except Exception as exc:  # pragma: no cover
        return f"ERROR: {exc}"


def snapshot_file(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {"path": str(path), "exists": False}
    st = path.stat()
    return {
        "path": str(path),
        "exists": True,
        "size": st.st_size,
        "mtime_ns": st.st_mtime_ns,
    }


def make_clean_bin(dest: Path) -> Path:
    dest.mkdir(parents=True, exist_ok=True)
    for util in ("mkdir", "rm", "cat", "sleep", "sed", "grep", "chmod", "mktemp", "env", "zsh", "python3"):
        found = shutil.which(util)
        if found:
            target = dest / util
            if not target.exists():
                target.symlink_to(found)
    return dest


def make_deno_stub(stub_bin: Path, python_exe: str) -> Path:
    stub_bin.mkdir(parents=True, exist_ok=True)
    stub_path = stub_bin / "deno"
    stub_code = f"""#!{python_exe}
import json
import os
import sys

log_path = os.environ.get("DENO_STUB_JSONL")
if log_path:
    with open(log_path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(sys.argv[1:]) + "\\n")

if sys.argv[1:3] == ["completions", "zsh"]:
    sys.stdout.write("#compdef deno\\n_deno() {{ :; }}\\n")

sys.exit(0)
"""
    stub_path.write_text(stub_code, encoding="utf-8")
    stub_path.chmod(stub_path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return stub_path


def read_jsonl(path: Path) -> list[list[str]]:
    if not path.exists():
        return []
    lines = [ln for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    return [json.loads(ln) for ln in lines]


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
    zshrc = zdotdir / ".zshrc"
    zshrc.write_text(script, encoding="utf-8")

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
        f"# Verification Report — {TASK_ID} (`plugins/deno`)",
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

    # 1. Native repository syntax check on plugins/deno/deno.plugin.zsh
    proc_syn = run_cmd([zsh_exe, "-n", str(PLUGIN_FILE)], cwd=REPO_ROOT)
    cases.append(
        {
            "name": "native_syntax_deno_plugin",
            "category": "success",
            "input": {"cmd": ["zsh", "-n", "plugins/deno/deno.plugin.zsh"]},
            "expected": {"returncode": 0},
            "actual": {"returncode": proc_syn.returncode, "stderr": proc_syn.stderr.strip()},
            "passed": proc_syn.returncode == 0,
        }
    )

    # 2. Native syntax check on plugins/deno/deno.test.zsh
    proc_test_syn = run_cmd([zsh_exe, "-n", str(FIXTURE_FILE)], cwd=REPO_ROOT)
    cases.append(
        {
            "name": "native_syntax_deno_fixture",
            "category": "success",
            "input": {"cmd": ["zsh", "-n", "plugins/deno/deno.test.zsh"]},
            "expected": {"returncode": 0},
            "actual": {"returncode": proc_test_syn.returncode, "stderr": proc_test_syn.stderr.strip()},
            "passed": proc_test_syn.returncode == 0,
        }
    )

    # 3. Run standalone zsh fixture test
    proc_fixture = run_cmd([zsh_exe, str(FIXTURE_FILE)], cwd=REPO_ROOT)
    cases.append(
        {
            "name": "zsh_fixture_suite",
            "category": "success",
            "input": {"cmd": ["zsh", "plugins/deno/deno.test.zsh"]},
            "expected": {"returncode": 0, "contains": "ALL DENO FIXTURE TESTS PASSED"},
            "actual": {
                "returncode": proc_fixture.returncode,
                "stdout": proc_fixture.stdout.strip(),
                "stderr": proc_fixture.stderr.strip(),
            },
            "passed": proc_fixture.returncode == 0 and "ALL DENO FIXTURE TESTS PASSED" in proc_fixture.stdout,
        }
    )

    with tempfile.TemporaryDirectory(prefix="r14_t045_") as tmp_str:
        tmp_root = Path(tmp_str)
        clean_bin = make_clean_bin(tmp_root / "clean_bin")
        stub_bin = tmp_root / "stub_bin"
        make_deno_stub(stub_bin, python_exe)

        # 4. Success path: alias expansions (dc, dca, dck) with quoted args + completion bootstrap
        ok_zdot = tmp_root / "zdot_ok"
        ok_cache = tmp_root / "cache_ok"
        ok_work = tmp_root / "work_ok"
        ok_log = tmp_root / "stub_ok.jsonl"
        comp_file_ok = ok_cache / "completions" / "_deno"

        before_ok = {"completion_file_exists": comp_file_ok.exists()}
        ok_script = """
setopt aliases
autoload -Uz compinit
compinit -i -d "$ZDOTDIR/.zcompdump"
source "$ZSH/plugins/deno/deno.plugin.zsh"

print "COMP_BINDING=${_comps[deno]:-UNSET}"
dc --output "dist/my app" "src/hello world.ts"
dca --reload "deps/my module.ts"
dck --all "src/app main.ts"

integer tries=0
while [[ ! -s "$ZSH_CACHE_DIR/completions/_deno" && $tries -lt 40 ]]; do
  sleep 0.05
  (( tries += 1 ))
done
"""
        proc_ok = run_isolated_zsh(
            zsh_exe=zsh_exe,
            zdotdir=ok_zdot,
            cache_dir=ok_cache,
            work_dir=ok_work,
            path_env=f"{stub_bin}:{clean_bin}",
            script=ok_script,
            extra_env={"DENO_STUB_JSONL": str(ok_log)},
        )
        calls = read_jsonl(ok_log)
        after_ok = {
            "completion_file_exists": comp_file_ok.exists(),
            "completion_file_nonempty": comp_file_ok.exists() and comp_file_ok.stat().st_size > 0,
        }
        expected_alias_calls = [
            ["compile", "--output", "dist/my app", "src/hello world.ts"],
            ["cache", "--reload", "deps/my module.ts"],
            ["check", "--all", "src/app main.ts"],
        ]
        # Background `deno completions zsh` may interleave at any position in calls
        non_comp_calls = [c for c in calls if c != ["completions", "zsh"]]
        comp_called = ["completions", "zsh"] in calls

        cases.append(
            {
                "name": "entry_points_argv_quoting_and_completions",
                "category": "success",
                "input": {
                    "commands": [
                        'dc --output "dist/my app" "src/hello world.ts"',
                        'dca --reload "deps/my module.ts"',
                        'dck --all "src/app main.ts"',
                    ],
                    "deno_stubbed": True,
                },
                "expected": {
                    "returncode": 0,
                    "alias_argv_calls": expected_alias_calls,
                    "completions_called": True,
                    "comp_binding": "_deno",
                    "completion_file_nonempty": True,
                },
                "actual": {
                    "returncode": proc_ok.returncode,
                    "alias_argv_calls": non_comp_calls,
                    "completions_called": comp_called,
                    "stdout": proc_ok.stdout.strip(),
                    "stderr": proc_ok.stderr.strip(),
                },
                "before_state": before_ok,
                "after_state": after_ok,
                "passed": (
                    proc_ok.returncode == 0
                    and non_comp_calls == expected_alias_calls
                    and comp_called
                    and "COMP_BINDING=_deno" in proc_ok.stdout
                    and after_ok["completion_file_nonempty"]
                ),
            }
        )

        # 5. Missing-dependency branch (`deno` absent from PATH)
        miss_zdot = tmp_root / "zdot_miss"
        miss_cache = tmp_root / "cache_miss"
        miss_work = tmp_root / "work_miss"
        comp_file_miss = miss_cache / "completions" / "_deno"

        before_miss = {"completion_file_exists": comp_file_miss.exists(), "work_dir_entries": []}
        miss_script = """
setopt aliases
autoload -Uz compinit
compinit -i -d "$ZDOTDIR/.zcompdump"
source "$ZSH/plugins/deno/deno.plugin.zsh"
print "SOURCE_OK=1"
print "COMP_BINDING=${_comps[deno]:-UNSET}"
set +e
dc "src/main.ts"
print "DC_EXIT=$?"
"""
        proc_miss = run_isolated_zsh(
            zsh_exe=zsh_exe,
            zdotdir=miss_zdot,
            cache_dir=miss_cache,
            work_dir=miss_work,
            path_env=str(clean_bin),
            script=miss_script,
        )
        after_miss = {
            "completion_file_exists": comp_file_miss.exists(),
            "work_dir_entries": sorted(p.name for p in miss_work.iterdir()),
        }
        cases.append(
            {
                "name": "missing_deno_dependency_branch",
                "category": "edge",
                "input": {"command": 'dc "src/main.ts"', "deno_on_path": False},
                "expected": {
                    "shell_returncode": 0,
                    "source_ok": True,
                    "comp_binding": "UNSET",
                    "dc_exit_status": 127,
                    "completion_file_exists": False,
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
                    and "COMP_BINDING=UNSET" in proc_miss.stdout
                    and "DC_EXIT=127" in proc_miss.stdout
                    and not after_miss["completion_file_exists"]
                    and after_miss["work_dir_entries"] == []
                ),
            }
        )

    # 6. Isolation check: user ~/.zshrc untouched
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


def finalize_and_exit(tool_versions: dict[str, str], cases: list[dict[str, Any]]) -> int:
    success_cat = sum(1 for c in cases if c["category"] == "success")
    edge_cat = sum(1 for c in cases if c["category"] == "edge")
    passed_count = sum(1 for c in cases if c["passed"])
    failed_count = len(cases) - passed_count

    # Reject zero-case runs or missing success/edge coverage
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
    results_json = WORK_DIR / "results.json"
    report_md = WORK_DIR / "report.md"
    results_json.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    report_md.write_text(build_markdown_report(payload) + "\n", encoding="utf-8")

    for case in cases:
        mark = "PASS" if case["passed"] else "FAIL"
        print(f"[{mark}] {case['name']} ({case['category']})")
    print(f"Summary: {passed_count}/{len(cases)} passed -> {results_json.name}, {report_md.name}")

    return 0 if overall_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
