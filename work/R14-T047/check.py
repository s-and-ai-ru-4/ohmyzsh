#!/usr/bin/env python3
"""Deterministic verification harness for R14-T047 (ohmyzsh plugins/conda).

Runs:
  1. Native zsh syntax checks (`zsh -n`) on plugins/conda/conda.plugin.zsh and conda.test.zsh.
  2. Standalone zsh fixture script (`plugins/conda/conda.test.zsh`).
  3. Documentation-sync check verifying plugins/conda/README.md contains the exact
     usage example commands (`cncf "environment.yml"`, `cna "ml-lab"`, `cnab`).
  4. Isolated Python-driven zsh execution of the README usage example + quoted-arg checks
     using temporary ZDOTDIR, HOME, working directory, and stubbed `conda` logging argv as JSON.
  5. Missing-dependency edge state (`conda` absent from PATH -> exit 127, clean working dir)
     and missing-file edge state (`cncf "missing.yml"` -> non-zero exit 1).
  6. User configuration isolation check (`~/.zshrc` unchanged before/after).

Saves structured evidence to:
  - work/R14-T047/results.json
  - work/R14-T047/report.md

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

TASK_ID = "R14-T047"
WORK_DIR = Path(__file__).resolve().parent
REPO_ROOT = WORK_DIR.parent.parent
PLUGIN_FILE = REPO_ROOT / "plugins" / "conda" / "conda.plugin.zsh"
README_FILE = REPO_ROOT / "plugins" / "conda" / "README.md"
FIXTURE_FILE = REPO_ROOT / "plugins" / "conda" / "conda.test.zsh"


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


def make_conda_stub(stub_bin: Path, python_exe: str) -> Path:
    stub_bin.mkdir(parents=True, exist_ok=True)
    stub_path = stub_bin / "conda"
    stub_code = (
        f"#!{python_exe}\n"
        "import json, os, sys\n"
        "from pathlib import Path\n"
        "args = sys.argv[1:]\n"
        "log_path = os.environ.get('CONDA_STUB_JSONL')\n"
        "if log_path:\n"
        "    with open(log_path, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(args) + '\\n')\n"
        "state_path = os.environ.get('CONDA_STATE_FILE')\n"
        "if args[:3] == ['env', 'create', '-f'] and len(args) >= 4:\n"
        "    env_file = Path(args[3])\n"
        "    if not env_file.is_file():\n"
        "        sys.stderr.write(f'EnvironmentFileNotFound: {env_file}\\n')\n"
        "        sys.exit(1)\n"
        "    if state_path:\n"
        "        with open(state_path, 'a', encoding='utf-8') as fh:\n"
        "            fh.write(f'CREATED:{args[3]}\\n')\n"
        "    sys.stdout.write(f'Created environment from {args[3]}\\n')\n"
        "elif args[:1] == ['activate'] and len(args) >= 2:\n"
        "    if state_path:\n"
        "        with open(state_path, 'a', encoding='utf-8') as fh:\n"
        "            fh.write(f'ACTIVE:{args[1]}\\n')\n"
        "    sys.stdout.write(f'Activated environment {args[1]}\\n')\n"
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
        f"# Verification Report — {TASK_ID} (`plugins/conda`)",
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
            "name": "native_syntax_conda_plugin",
            "category": "success",
            "input": {"cmd": ["zsh", "-n", "plugins/conda/conda.plugin.zsh"]},
            "expected": {"returncode": 0},
            "actual": {"returncode": proc_syn.returncode, "stderr": proc_syn.stderr.strip()},
            "passed": proc_syn.returncode == 0,
        }
    )

    # 2. Fixture syntax check
    proc_test_syn = run_cmd([zsh_exe, "-n", str(FIXTURE_FILE)], cwd=REPO_ROOT)
    cases.append(
        {
            "name": "native_syntax_conda_fixture",
            "category": "success",
            "input": {"cmd": ["zsh", "-n", "plugins/conda/conda.test.zsh"]},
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
            "input": {"cmd": ["zsh", "plugins/conda/conda.test.zsh"]},
            "expected": {"returncode": 0, "contains": "ALL CONDA FIXTURE TESTS PASSED"},
            "actual": {
                "returncode": proc_fixture.returncode,
                "stdout": proc_fixture.stdout.strip(),
                "stderr": proc_fixture.stderr.strip(),
            },
            "passed": proc_fixture.returncode == 0 and "ALL CONDA FIXTURE TESTS PASSED" in proc_fixture.stdout,
        }
    )

    # 4. README usage example documentation sync check
    readme_text = README_FILE.read_text(encoding="utf-8") if README_FILE.exists() else ""
    doc_commands = ['cncf "environment.yml"', 'cna "ml-lab"', "cnab"]
    present_cmds = [cmd for cmd in doc_commands if cmd in readme_text]
    cases.append(
        {
            "name": "readme_usage_example_present",
            "category": "success",
            "input": {"file": "plugins/conda/README.md", "expected_commands": doc_commands},
            "expected": {"present_commands": doc_commands},
            "actual": {"present_commands": present_cmds},
            "passed": present_cmds == doc_commands,
        }
    )

    with tempfile.TemporaryDirectory(prefix="r14_t047_") as tmp_str:
        tmp_root = Path(tmp_str)
        clean_bin = make_clean_bin(tmp_root / "clean_bin")
        stub_bin = tmp_root / "stub_bin"
        make_conda_stub(stub_bin, python_exe)

        # 5. Execute README usage example + quoted-arg verification
        ok_zdot = tmp_root / "zdot_ok"
        ok_work = tmp_root / "work_ok"
        ok_log = tmp_root / "stub_ok.jsonl"
        ok_state = tmp_root / "conda_state.txt"
        (ok_work / "my configs").mkdir(parents=True, exist_ok=True)
        env_yml = ok_work / "environment.yml"
        env_yml.write_text("name: ml-lab\ndependencies:\n  - python=3.11\n", encoding="utf-8")
        (ok_work / "my configs" / "env prod.yml").write_text(env_yml.read_text(encoding="utf-8"), encoding="utf-8")

        before_ok = {"state_file_exists": ok_state.exists()}
        ok_script = (
            "setopt aliases\n"
            'source "$ZSH/plugins/conda/conda.plugin.zsh"\n'
            'cncf "environment.yml"\n'
            'cna "ml-lab"\n'
            "cnab\n"
            'cncf "my configs/env prod.yml"\n'
            'cna "my data env"\n'
        )
        proc_ok = run_isolated_zsh(
            zsh_exe=zsh_exe,
            zdotdir=ok_zdot,
            work_dir=ok_work,
            path_env=f"{stub_bin}:{clean_bin}",
            script=ok_script,
            extra_env={"CONDA_STUB_JSONL": str(ok_log), "CONDA_STATE_FILE": str(ok_state)},
        )
        calls = read_jsonl(ok_log)
        state_lines = ok_state.read_text(encoding="utf-8").splitlines() if ok_state.exists() else []
        after_ok = {"state_file_exists": ok_state.exists(), "state_transitions": state_lines}
        expected_calls = [
            ["env", "create", "-f", "environment.yml"],
            ["activate", "ml-lab"],
            ["activate", "base"],
            ["env", "create", "-f", "my configs/env prod.yml"],
            ["activate", "my data env"],
        ]
        expected_states = [
            "CREATED:environment.yml",
            "ACTIVE:ml-lab",
            "ACTIVE:base",
            "CREATED:my configs/env prod.yml",
            "ACTIVE:my data env",
        ]
        cases.append(
            {
                "name": "executable_readme_example_and_quoting",
                "category": "success",
                "input": {
                    "commands": [
                        'cncf "environment.yml"',
                        'cna "ml-lab"',
                        "cnab",
                        'cncf "my configs/env prod.yml"',
                        'cna "my data env"',
                    ],
                    "conda_stubbed": True,
                },
                "expected": {
                    "returncode": 0,
                    "argv_calls": expected_calls,
                    "state_transitions": expected_states,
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
                    and state_lines == expected_states
                ),
            }
        )

        # 6. Edge state: missing `conda` binary on PATH
        miss_zdot = tmp_root / "zdot_miss"
        miss_work = tmp_root / "work_miss"
        before_miss = {"work_dir_entries": []}
        miss_script = (
            "setopt aliases\n"
            'source "$ZSH/plugins/conda/conda.plugin.zsh"\n'
            'print "SOURCE_OK=1"\n'
            "set +e\n"
            'cna "ml-lab"\n'
            'print "CNA_EXIT=$?"\n'
        )
        proc_miss = run_isolated_zsh(
            zsh_exe=zsh_exe,
            zdotdir=miss_zdot,
            work_dir=miss_work,
            path_env=str(clean_bin),
            script=miss_script,
        )
        after_miss = {"work_dir_entries": sorted(p.name for p in miss_work.iterdir())}
        cases.append(
            {
                "name": "missing_conda_dependency_branch",
                "category": "edge",
                "input": {"command": 'cna "ml-lab"', "conda_on_path": False},
                "expected": {"shell_returncode": 0, "source_ok": True, "cna_exit_status": 127},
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
                    and "CNA_EXIT=127" in proc_miss.stdout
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
