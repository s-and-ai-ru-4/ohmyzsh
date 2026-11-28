#!/usr/bin/env python3
"""Deterministic verification harness for R14-T048 (ohmyzsh plugins/rails).

Runs:
  1. Native zsh syntax checks (`zsh -n`) on plugins/rails/rails.plugin.zsh and rails.test.zsh.
  2. Standalone zsh fixture script (`plugins/rails/rails.test.zsh`).
  3. Failure-branch + recovery test: non-executable `bin/rails` exits 126 with diagnostic,
     then succeeds (exit 0) with exact quoted argv after `chmod +x bin/rails`.
  4. Entry-point quoting test for `rake` (via `bin/rake`) and `devlog` (via stubbed `tail`).
  5. Missing-dependency edge state (`rails` absent from bin/, script/, and PATH -> exit 127 + diagnostic).
  6. User configuration isolation check (`~/.zshrc` unchanged before and after).

Saves structured evidence to:
  - work/R14-T048/results.json
  - work/R14-T048/report.md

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

TASK_ID = "R14-T048"
WORK_DIR = Path(__file__).resolve().parent
REPO_ROOT = WORK_DIR.parent.parent
PLUGIN_FILE = REPO_ROOT / "plugins" / "rails" / "rails.plugin.zsh"
FIXTURE_FILE = REPO_ROOT / "plugins" / "rails" / "rails.test.zsh"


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


def write_json_stub(path: Path, cmd_name: str, python_exe: str, executable: bool = True) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    code = (
        f"#!{python_exe}\n"
        "import json, os, sys\n"
        "log_path = os.environ.get('RAILS_STUB_JSONL')\n"
        "if log_path:\n"
        "    with open(log_path, 'a', encoding='utf-8') as fh:\n"
        f"        fh.write(json.dumps({{'cmd': {cmd_name!r}, 'argv': sys.argv[1:]}}) + '\\n')\n"
        "sys.exit(0)\n"
    )
    path.write_text(code, encoding="utf-8")
    mode = 0o755 if executable else 0o644
    path.chmod(mode)
    return path


def read_jsonl(path: Path) -> list[dict[str, Any]]:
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
        f"# Verification Report — {TASK_ID} (`plugins/rails`)",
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
            "name": "native_syntax_rails_plugin",
            "category": "success",
            "input": {"cmd": ["zsh", "-n", "plugins/rails/rails.plugin.zsh"]},
            "expected": {"returncode": 0},
            "actual": {"returncode": proc_syn.returncode, "stderr": proc_syn.stderr.strip()},
            "passed": proc_syn.returncode == 0,
        }
    )

    # 2. Fixture syntax check
    proc_test_syn = run_cmd([zsh_exe, "-n", str(FIXTURE_FILE)], cwd=REPO_ROOT)
    cases.append(
        {
            "name": "native_syntax_rails_fixture",
            "category": "success",
            "input": {"cmd": ["zsh", "-n", "plugins/rails/rails.test.zsh"]},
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
            "input": {"cmd": ["zsh", "plugins/rails/rails.test.zsh"]},
            "expected": {"returncode": 0, "contains": "ALL RAILS FIXTURE TESTS PASSED"},
            "actual": {
                "returncode": proc_fixture.returncode,
                "stdout": proc_fixture.stdout.strip(),
                "stderr": proc_fixture.stderr.strip(),
            },
            "passed": proc_fixture.returncode == 0 and "ALL RAILS FIXTURE TESTS PASSED" in proc_fixture.stdout,
        }
    )

    with tempfile.TemporaryDirectory(prefix="r14_t048_") as tmp_str:
        tmp_root = Path(tmp_str)
        clean_bin = make_clean_bin(tmp_root / "clean_bin")
        stub_bin = tmp_root / "stub_bin"
        write_json_stub(stub_bin / "tail", "tail", python_exe, executable=True)

        # 4. Failure branch (non-executable bin/rails -> 126 + diagnostic) & corrected recovery (-> 0)
        app_zdot = tmp_root / "zdot_app"
        app_work = tmp_root / "work_app"
        app_log = tmp_root / "stub_app.jsonl"
        bin_rails = write_json_stub(app_work / "bin" / "rails", "bin/rails", python_exe, executable=False)
        write_json_stub(app_work / "bin" / "rake", "bin/rake", python_exe, executable=True)
        (app_work / "log").mkdir(parents=True, exist_ok=True)
        (app_work / "log" / "development.log").write_text("boot ok\n", encoding="utf-8")

        before_mode = oct(bin_rails.stat().st_mode & 0o777)
        fail_script = (
            "setopt aliases\n"
            "autoload -Uz compinit\n"
            'compinit -i -d "$ZDOTDIR/.zcompdump"\n'
            'source "$ZSH/plugins/rails/rails.plugin.zsh"\n'
            'rails server -p 3000 "my app"\n'
        )
        proc_fail = run_isolated_zsh(
            zsh_exe=zsh_exe,
            zdotdir=app_zdot,
            work_dir=app_work,
            path_env=f"{stub_bin}:{clean_bin}",
            script=fail_script,
            extra_env={"RAILS_STUB_JSONL": str(app_log)},
        )
        cases.append(
            {
                "name": "failure_branch_nonexec_bin_rails_diagnostic",
                "category": "edge",
                "input": {"command": 'rails server -p 3000 "my app"', "bin_rails_mode": before_mode},
                "expected": {"returncode": 126, "stderr_contains": "chmod +x bin/rails"},
                "actual": {
                    "returncode": proc_fail.returncode,
                    "stderr": proc_fail.stderr.strip(),
                    "stub_calls": read_jsonl(app_log),
                },
                "before_state": {"bin_rails_mode": before_mode, "executable": False},
                "after_state": {"bin_rails_mode": oct(bin_rails.stat().st_mode & 0o777), "executable": False},
                "passed": (
                    proc_fail.returncode == 126
                    and "chmod +x bin/rails" in proc_fail.stderr
                    and read_jsonl(app_log) == []
                ),
            }
        )

        # 5. Apply documented fix (`chmod +x bin/rails`) and verify rails, rake, devlog succeed with exact argv
        bin_rails.chmod(0o755)
        after_mode = oct(bin_rails.stat().st_mode & 0o777)
        ok_script = (
            "setopt aliases\n"
            "autoload -Uz compinit\n"
            'compinit -i -d "$ZDOTDIR/.zcompdump"\n'
            'source "$ZSH/plugins/rails/rails.plugin.zsh"\n'
            'rails server -p 3000 "my app"\n'
            'rake db:migrate "SCOPE=my users"\n'
            "devlog\n"
        )
        proc_ok = run_isolated_zsh(
            zsh_exe=zsh_exe,
            zdotdir=app_zdot,
            work_dir=app_work,
            path_env=f"{stub_bin}:{clean_bin}",
            script=ok_script,
            extra_env={"RAILS_STUB_JSONL": str(app_log)},
        )
        calls = read_jsonl(app_log)
        expected_calls = [
            {"cmd": "bin/rails", "argv": ["server", "-p", "3000", "my app"]},
            {"cmd": "bin/rake", "argv": ["db:migrate", "SCOPE=my users"]},
            {"cmd": "tail", "argv": ["-f", "log/development.log"]},
        ]
        cases.append(
            {
                "name": "recovered_rails_rake_devlog_entry_points",
                "category": "success",
                "input": {
                    "commands": [
                        'rails server -p 3000 "my app"',
                        'rake db:migrate "SCOPE=my users"',
                        "devlog",
                    ],
                    "bin_rails_mode": after_mode,
                },
                "expected": {"returncode": 0, "calls": expected_calls},
                "actual": {
                    "returncode": proc_ok.returncode,
                    "calls": calls,
                    "stderr": proc_ok.stderr.strip(),
                },
                "before_state": {"bin_rails_mode": before_mode},
                "after_state": {"bin_rails_mode": after_mode, "executable": True},
                "passed": proc_ok.returncode == 0 and calls == expected_calls,
            }
        )

        # 6. Missing-dependency edge state (`rails` absent from bin/, script/, and PATH)
        miss_zdot = tmp_root / "zdot_miss"
        miss_work = tmp_root / "work_miss"
        before_miss = {"work_dir_entries": []}
        miss_script = (
            "setopt aliases\n"
            "autoload -Uz compinit\n"
            'compinit -i -d "$ZDOTDIR/.zcompdump"\n'
            'source "$ZSH/plugins/rails/rails.plugin.zsh"\n'
            "rails --version\n"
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
                "name": "missing_rails_dependency_diagnostic",
                "category": "edge",
                "input": {"command": "rails --version", "rails_on_path": False},
                "expected": {"returncode": 127, "stderr_contains": "not found in bin/, script/, or PATH"},
                "actual": {
                    "returncode": proc_miss.returncode,
                    "stderr": proc_miss.stderr.strip(),
                },
                "before_state": before_miss,
                "after_state": after_miss,
                "passed": (
                    proc_miss.returncode == 127
                    and "not found in bin/, script/, or PATH" in proc_miss.stderr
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
