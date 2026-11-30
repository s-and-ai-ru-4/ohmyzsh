#!/usr/bin/env python3
"""Deterministic verification harness for R14-T057 (ohmyzsh plugins/autopep8).

Student: Ranveer Mann (2601010281)
Task: R14-T057 · Publish a tested usage example: autopep8 [plugins/autopep8]

Runs:
  1. Native zsh syntax checks (`zsh -n`) on plugins/autopep8/README.md, _autopep8, and autopep8.test.zsh.
  2. The standalone zsh fixture script (`plugins/autopep8/autopep8.test.zsh`).
  3. Isolated Python-driven zsh sub-tests using temporary ZDOTDIR, HOME, working directory,
     and stubbed PATH to assert:
       - Exact README commands presence and execution against a reproducible fixture
       - Before/after file state verification for --diff and --in-place --aggressive
       - Quoted argument preservation for paths containing spaces
       - Proper propagation of non-zero exit codes on failure
       - Missing-dependency edge state when `autopep8` is absent from PATH (exit 127)
       - User/global configuration (`~/.zshrc`) untouched before and after execution

Saves structured evidence to:
  - work/R14-T057/results.json
  - work/R14-T057/report.md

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

TASK_ID = "R14-T057"
STUDENT = "Ranveer Mann (2601010281)"
WORK_DIR = Path(__file__).resolve().parent
REPO_ROOT = WORK_DIR.parent.parent
PLUGIN_DIR = REPO_ROOT / "plugins" / "autopep8"
README_FILE = PLUGIN_DIR / "README.md"
COMP_FILE = PLUGIN_DIR / "_autopep8"
FIXTURE_FILE = PLUGIN_DIR / "autopep8.test.zsh"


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
    for util in ("mkdir", "rm", "cat", "sed", "grep", "chmod", "mktemp", "env", "zsh", "python3", "mv", "cp", "diff"):
        found = shutil.which(util)
        if found:
            target = dest / util
            if not target.exists():
                target.symlink_to(found)
    return dest


def make_autopep8_stub(stub_bin: Path, python_exe: str) -> Path:
    stub_bin.mkdir(parents=True, exist_ok=True)
    stub_path = stub_bin / "autopep8"
    stub_code = (
        f"#!{python_exe}\n"
        "import json, os, sys\n"
        "args = sys.argv[1:]\n"
        "if args and args[0] == 'simulate_failure':\n"
        "    sys.exit(2)\n"
        "log_path = os.environ.get('AUTOPEP8_STUB_JSONL')\n"
        "if log_path:\n"
        "    with open(log_path, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(args) + '\\n')\n"
        "is_diff = '--diff' in args or '-d' in args\n"
        "is_inplace = '--in-place' in args or '-i' in args\n"
        "target = None\n"
        "for a in args:\n"
        "    if not a.startswith('-'):\n"
        "        target = a\n"
        "if not target or not os.path.exists(target):\n"
        "    sys.exit(1)\n"
        "unformatted = 'def calculate( x,  y ):\\n    result=x+y\\n    return  result\\n'\n"
        "formatted = 'def calculate(x, y):\\n    result = x + y\\n    return result\\n'\n"
        "if is_diff:\n"
        "    print(f'--- {target}\\n+++ {target}\\n@@ -1,3 +1,3 @@')\n"
        "    print('-def calculate( x,  y ):\\n-    result=x+y\\n-    return  result')\n"
        "    print('+def calculate(x, y):\\n+    result = x + y\\n+    return result')\n"
        "    sys.exit(0)\n"
        "if is_inplace:\n"
        "    with open(target, 'w', encoding='utf-8') as f:\n"
        "        f.write(formatted)\n"
        "    sys.exit(0)\n"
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
    work_dir: Path,
    path_env: str,
    script: str,
    extra_env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    zdotdir.mkdir(parents=True, exist_ok=True)
    work_dir.mkdir(parents=True, exist_ok=True)
    (zdotdir / ".zshrc").write_text(script, encoding="utf-8")
    env = {
        "HOME": str(zdotdir),
        "ZDOTDIR": str(zdotdir),
        "ZSH": str(REPO_ROOT),
        "PATH": path_env,
        "TERM": "dumb",
    }
    if extra_env:
        env.update(extra_env)
    return run_cmd([zsh_exe, "-f", "-c", 'source "$ZDOTDIR/.zshrc"'], cwd=work_dir, env=env)


def build_markdown_report(payload: dict[str, Any]) -> str:
    lines = [
        f"# Verification Report — {TASK_ID} (`plugins/autopep8`)",
        "",
        f"- **Student**: {STUDENT}",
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
        "student": STUDENT,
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

    # 1. Native repository syntax check on README.md
    proc_readme = run_cmd([zsh_exe, "-n", str(README_FILE)], cwd=REPO_ROOT)
    cases.append(
        {
            "name": "native_syntax_autopep8_readme",
            "category": "success",
            "input": {"cmd": ["zsh", "-n", "plugins/autopep8/README.md"]},
            "expected": {"returncode": 0},
            "actual": {"returncode": proc_readme.returncode, "stderr": proc_readme.stderr.strip()},
            "passed": proc_readme.returncode == 0,
        }
    )

    # 2. Native syntax check on completion file _autopep8
    proc_comp = run_cmd([zsh_exe, "-n", str(COMP_FILE)], cwd=REPO_ROOT)
    cases.append(
        {
            "name": "native_syntax_autopep8_completion",
            "category": "success",
            "input": {"cmd": ["zsh", "-n", "plugins/autopep8/_autopep8"]},
            "expected": {"returncode": 0},
            "actual": {"returncode": proc_comp.returncode, "stderr": proc_comp.stderr.strip()},
            "passed": proc_comp.returncode == 0,
        }
    )

    # 3. Fixture syntax check on autopep8.test.zsh
    proc_fixture_syn = run_cmd([zsh_exe, "-n", str(FIXTURE_FILE)], cwd=REPO_ROOT)
    cases.append(
        {
            "name": "native_syntax_autopep8_fixture",
            "category": "success",
            "input": {"cmd": ["zsh", "-n", "plugins/autopep8/autopep8.test.zsh"]},
            "expected": {"returncode": 0},
            "actual": {"returncode": proc_fixture_syn.returncode, "stderr": proc_fixture_syn.stderr.strip()},
            "passed": proc_fixture_syn.returncode == 0,
        }
    )

    # 4. Standalone zsh fixture execution
    proc_fixture = run_cmd([zsh_exe, str(FIXTURE_FILE)], cwd=REPO_ROOT, timeout=45)
    fixture_passed = proc_fixture.returncode == 0 and "ALL AUTOPEP8 FIXTURE TESTS PASSED" in proc_fixture.stdout
    cases.append(
        {
            "name": "zsh_fixture_suite",
            "category": "success",
            "input": {"cmd": ["zsh", "plugins/autopep8/autopep8.test.zsh"]},
            "expected": {"returncode": 0, "contains": "ALL AUTOPEP8 FIXTURE TESTS PASSED"},
            "actual": {
                "returncode": proc_fixture.returncode,
                "stdout": proc_fixture.stdout.strip(),
                "stderr": proc_fixture.stderr.strip(),
            },
            "passed": fixture_passed,
        }
    )

    # Run Python-driven isolated test suite
    with tempfile.TemporaryDirectory(prefix="r14_t057_") as tmp_str:
        tmp_root = Path(tmp_str)
        clean_bin = make_clean_bin(tmp_root / "clean_bin")
        stub_bin = tmp_root / "stub_bin"
        make_autopep8_stub(stub_bin, python_exe)

        # 5. README usage example execution and state transitions
        ex_zdot = tmp_root / "zdot_ex"
        ex_work = tmp_root / "work_ex"
        ex_work.mkdir(parents=True, exist_ok=True)
        nested_dir = ex_work / "nested dir"
        nested_dir.mkdir(parents=True, exist_ok=True)
        argv_log = tmp_root / "autopep8_argv.jsonl"

        unformatted_code = "def calculate( x,  y ):\n    result=x+y\n    return  result\n"
        formatted_code = "def calculate(x, y):\n    result = x + y\n    return result\n"

        target_file = ex_work / "example.py"
        target_file.write_text(unformatted_code, encoding="utf-8")
        quoted_file = nested_dir / "my script.py"
        quoted_file.write_text(unformatted_code, encoding="utf-8")

        before_state = {
            "example_py_content": unformatted_code.strip(),
            "example_py_pep8_compliant": False,
        }

        ex_script = (
            f'fpath=("{PLUGIN_DIR}" $fpath)\n'
            "autoload -Uz compinit\n"
            'compinit -i -d "$ZDOTDIR/.zcompdump"\n'
            'print "COMP_BINDING=${_comps[autopep8]:-UNSET}"\n'
            "DIFF_OUT=$(autopep8 --diff example.py)\n"
            'print "DIFF_RAN=1"\n'
            'autopep8 --in-place --aggressive example.py\n'
            'print "INPLACE_RAN=1"\n'
            'autopep8 --in-place "nested dir/my script.py"\n'
            'print "QUOTED_RAN=1"\n'
        )

        proc_ex = run_isolated_zsh(
            zsh_exe=zsh_exe,
            zdotdir=ex_zdot,
            work_dir=ex_work,
            path_env=f"{stub_bin}:{clean_bin}",
            script=ex_script,
            extra_env={"AUTOPEP8_STUB_JSONL": str(argv_log)},
        )

        after_content = target_file.read_text(encoding="utf-8")
        quoted_content = quoted_file.read_text(encoding="utf-8")
        argv_calls = read_jsonl(argv_log)

        after_state = {
            "example_py_content": after_content.strip(),
            "example_py_pep8_compliant": after_content == formatted_code,
            "quoted_file_compliant": quoted_content == formatted_code,
        }

        expected_calls = [
            ["--diff", "example.py"],
            ["--in-place", "--aggressive", "example.py"],
            ["--in-place", "nested dir/my script.py"],
        ]

        readme_text = README_FILE.read_text(encoding="utf-8")
        has_readme_commands = (
            "autopep8 --diff example.py" in readme_text
            and "autopep8 --in-place --aggressive example.py" in readme_text
        )

        cases.append(
            {
                "name": "readme_usage_example_and_state_verification",
                "category": "success",
                "input": {
                    "commands": [
                        "autopep8 --diff example.py",
                        "autopep8 --in-place --aggressive example.py",
                        'autopep8 --in-place "nested dir/my script.py"',
                    ],
                    "readme_commands_present": has_readme_commands,
                },
                "expected": {
                    "returncode": 0,
                    "argv_calls": expected_calls,
                    "comp_binding": "_autopep8",
                    "pep8_compliant": True,
                },
                "actual": {
                    "returncode": proc_ex.returncode,
                    "argv_calls": argv_calls,
                    "stdout": proc_ex.stdout.strip(),
                    "stderr": proc_ex.stderr.strip(),
                },
                "before_state": before_state,
                "after_state": after_state,
                "passed": (
                    proc_ex.returncode == 0
                    and argv_calls == expected_calls
                    and "COMP_BINDING=_autopep8" in proc_ex.stdout
                    and after_content == formatted_code
                    and quoted_content == formatted_code
                    and has_readme_commands
                ),
            }
        )

        # 6. Failure handling and missing-dependency edge states
        fail_zdot = tmp_root / "zdot_fail"
        fail_work = tmp_root / "work_fail"
        fail_work.mkdir(parents=True, exist_ok=True)
        before_fail_entries = sorted(p.name for p in fail_work.iterdir())

        fail_script = (
            "set +e\n"
            "autopep8 simulate_failure >/dev/null 2>&1\n"
            'print "SIM_FAIL_RC=$?"\n'
        )
        proc_fail = run_isolated_zsh(
            zsh_exe=zsh_exe,
            zdotdir=fail_zdot,
            work_dir=fail_work,
            path_env=f"{stub_bin}:{clean_bin}",
            script=fail_script,
        )

        # Missing binary invocation
        miss_zdot = tmp_root / "zdot_miss"
        miss_work = tmp_root / "work_miss"
        miss_work.mkdir(parents=True, exist_ok=True)
        miss_script = (
            f'fpath=("{PLUGIN_DIR}" $fpath)\n'
            "autoload -Uz compinit\n"
            'compinit -i -d "$ZDOTDIR/.zcompdump"\n'
            'print "MISS_COMP=${_comps[autopep8]:-UNSET}"\n'
            "set +e\n"
            "autopep8 example.py >/dev/null 2>&1\n"
            'print "MISS_RC=$?"\n'
        )
        proc_miss = run_isolated_zsh(
            zsh_exe=zsh_exe,
            zdotdir=miss_zdot,
            work_dir=miss_work,
            path_env=str(clean_bin),
            script=miss_script,
        )

        after_fail_entries = sorted(p.name for p in fail_work.iterdir())
        cases.append(
            {
                "name": "failure_and_missing_dependency_edge",
                "category": "edge",
                "input": {
                    "fail_command": "autopep8 simulate_failure",
                    "missing_command": "autopep8 example.py (autopep8 not on PATH)",
                },
                "expected": {
                    "sim_fail_rc": 2,
                    "miss_rc": 127,
                    "comp_registered": "_autopep8",
                },
                "actual": {
                    "fail_stdout": proc_fail.stdout.strip(),
                    "miss_stdout": proc_miss.stdout.strip(),
                },
                "before_state": {"work_dir_entries": before_fail_entries},
                "after_state": {"work_dir_entries": after_fail_entries},
                "passed": (
                    proc_fail.returncode == 0
                    and "SIM_FAIL_RC=2" in proc_fail.stdout
                    and proc_miss.returncode == 0
                    and "SIM_FAIL_RC=2" in proc_fail.stdout
                    and "MISS_COMP=_autopep8" in proc_miss.stdout
                    and "MISS_RC=127" in proc_miss.stdout
                    and before_fail_entries == after_fail_entries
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
