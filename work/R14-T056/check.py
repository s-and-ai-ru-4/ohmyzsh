#!/usr/bin/env python3
"""Deterministic verification harness for R14-T056 (ohmyzsh plugins/kubectl).

Student: Ranveer Mann (2601010281)
Task: R14-T056 · Clarify one source responsibility: kubectl [plugins/kubectl]

Runs:
  1. Native zsh syntax checks (`zsh -n`) on plugins/kubectl/kubectl.plugin.zsh and kubectl.test.zsh.
  2. The standalone zsh fixture script (`plugins/kubectl/kubectl.test.zsh`).
  3. Isolated Python-driven zsh sub-tests using temporary ZDOTDIR, HOME, ZSH_CACHE_DIR,
     working directory, and stubbed PATH to assert:
       - Exact argv preservation (including spaces/quoting) for entry points:
         kca -> _kca ("kubectl "$@" --all-namespaces"), kaf -> "kubectl apply -f", kapk -> "kubectl apply -k", k -> "kubectl"
       - Proper registration and single-definition of `_kca` helper and wrapper functions (`kj`, `kjx`, `ky`)
       - Proper exit status propagation through `_kca` and `kca`
       - Missing-dependency branch (`kubectl` absent from PATH): graceful load, no `_comps[kubectl]`,
         and exit status 127 on `kca` invocation
       - User/global configuration (`~/.zshrc`) untouched before and after execution

Saves structured evidence to:
  - work/R14-T056/results.json
  - work/R14-T056/report.md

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

TASK_ID = "R14-T056"
STUDENT = "Ranveer Mann (2601010281)"
WORK_DIR = Path(__file__).resolve().parent
REPO_ROOT = WORK_DIR.parent.parent
PLUGIN_FILE = REPO_ROOT / "plugins" / "kubectl" / "kubectl.plugin.zsh"
FIXTURE_FILE = REPO_ROOT / "plugins" / "kubectl" / "kubectl.test.zsh"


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
    for util in ("mkdir", "rm", "cat", "sed", "grep", "chmod", "mktemp", "env", "zsh", "python3", "mv", "date"):
        found = shutil.which(util)
        if found:
            target = dest / util
            if not target.exists():
                target.symlink_to(found)
    return dest


def make_kubectl_stub(stub_bin: Path, python_exe: str) -> Path:
    stub_bin.mkdir(parents=True, exist_ok=True)
    stub_path = stub_bin / "kubectl"
    stub_code = (
        f"#!{python_exe}\n"
        "import json, os, sys\n"
        "args = sys.argv[1:]\n"
        "if args and args[0] == 'simulate_failure':\n"
        "    sys.exit(7)\n"
        "if args and args[0] == 'completion':\n"
        "    print('#compdef kubectl\\n_kubectl() { :; }')\n"
        "    sys.exit(0)\n"
        "log_path = os.environ.get('KUBECTL_STUB_JSONL')\n"
        "if log_path:\n"
        "    with open(log_path, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(args) + '\\n')\n"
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
        f"# Verification Report — {TASK_ID} (`plugins/kubectl`)",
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

    # 1. Native repository syntax check on kubectl.plugin.zsh
    proc_syn = run_cmd([zsh_exe, "-n", str(PLUGIN_FILE)], cwd=REPO_ROOT)
    cases.append(
        {
            "name": "native_syntax_kubectl_plugin",
            "category": "success",
            "input": {"cmd": ["zsh", "-n", "plugins/kubectl/kubectl.plugin.zsh"]},
            "expected": {"returncode": 0},
            "actual": {"returncode": proc_syn.returncode, "stderr": proc_syn.stderr.strip()},
            "passed": proc_syn.returncode == 0,
        }
    )

    # 2. Fixture syntax check on kubectl.test.zsh
    proc_test_syn = run_cmd([zsh_exe, "-n", str(FIXTURE_FILE)], cwd=REPO_ROOT)
    cases.append(
        {
            "name": "native_syntax_kubectl_fixture",
            "category": "success",
            "input": {"cmd": ["zsh", "-n", "plugins/kubectl/kubectl.test.zsh"]},
            "expected": {"returncode": 0},
            "actual": {"returncode": proc_test_syn.returncode, "stderr": proc_test_syn.stderr.strip()},
            "passed": proc_test_syn.returncode == 0,
        }
    )

    # 3. Execute standalone zsh fixture test script
    proc_fixture = run_cmd([zsh_exe, str(FIXTURE_FILE)], cwd=REPO_ROOT, timeout=45)
    fixture_passed = proc_fixture.returncode == 0 and "ALL KUBECTL FIXTURE TESTS PASSED" in proc_fixture.stdout
    cases.append(
        {
            "name": "zsh_fixture_suite",
            "category": "success",
            "input": {"cmd": ["zsh", "plugins/kubectl/kubectl.test.zsh"]},
            "expected": {"returncode": 0, "contains": "ALL KUBECTL FIXTURE TESTS PASSED"},
            "actual": {
                "returncode": proc_fixture.returncode,
                "stdout": proc_fixture.stdout.strip(),
                "stderr": proc_fixture.stderr.strip(),
            },
            "passed": fixture_passed,
        }
    )

    # Run Python-driven isolated tests in temporary sandbox
    with tempfile.TemporaryDirectory(prefix="r14_t056_") as tmp_str:
        tmp_root = Path(tmp_str)
        clean_bin = make_clean_bin(tmp_root / "clean_bin")
        stub_bin = tmp_root / "stub_bin"
        make_kubectl_stub(stub_bin, python_exe)

        # 4. Entry points argv quoting and execution
        entry_zdot = tmp_root / "zdot_entry"
        entry_cache = tmp_root / "cache_entry"
        entry_work = tmp_root / "work_entry"
        argv_log = tmp_root / "kubectl_argv.jsonl"

        entry_script = (
            "setopt aliases\n"
            "autoload -Uz compinit\n"
            'compinit -i -d "$ZDOTDIR/.zcompdump"\n'
            'source "$ZSH/plugins/kubectl/kubectl.plugin.zsh"\n'
            'print "COMP_BINDING=${_comps[kubectl]:-UNSET}"\n'
            'print "FN_KCA=$+functions[_kca]"\n'
            'print "FN_KJ=$+functions[kj]"\n'
            'print "FN_KJX=$+functions[kjx]"\n'
            'print "FN_KY=$+functions[ky]"\n'
            'kca "get pods" -l "app=frontend web"\n'
            'kaf "configs/production app.yaml"\n'
            'kapk "overlays/staging cluster"\n'
            'k "cluster-info" "--context" "minikube dev"\n'
        )
        proc_entry = run_isolated_zsh(
            zsh_exe=zsh_exe,
            zdotdir=entry_zdot,
            cache_dir=entry_cache,
            work_dir=entry_work,
            path_env=f"{stub_bin}:{clean_bin}",
            script=entry_script,
            extra_env={"KUBECTL_STUB_JSONL": str(argv_log)},
        )

        argv_calls = read_jsonl(argv_log)
        expected_calls = [
            ["get pods", "-l", "app=frontend web", "--all-namespaces"],
            ["apply", "-f", "configs/production app.yaml"],
            ["apply", "-k", "overlays/staging cluster"],
            ["cluster-info", "--context", "minikube dev"],
        ]
        cases.append(
            {
                "name": "entry_points_argv_quoting_and_execution",
                "category": "success",
                "input": {
                    "commands": [
                        'kca "get pods" -l "app=frontend web"',
                        'kaf "configs/production app.yaml"',
                        'kapk "overlays/staging cluster"',
                        'k "cluster-info" "--context" "minikube dev"',
                    ],
                    "kubectl_stubbed": True,
                },
                "expected": {
                    "returncode": 0,
                    "argv_calls": expected_calls,
                    "comp_binding": "_kubectl",
                    "fn_kca": 1,
                    "fn_wrappers": [1, 1, 1],
                },
                "actual": {
                    "returncode": proc_entry.returncode,
                    "argv_calls": argv_calls,
                    "stdout": proc_entry.stdout.strip(),
                    "stderr": proc_entry.stderr.strip(),
                },
                "passed": (
                    proc_entry.returncode == 0
                    and argv_calls == expected_calls
                    and "COMP_BINDING=_kubectl" in proc_entry.stdout
                    and "FN_KCA=1" in proc_entry.stdout
                    and "FN_KJ=1" in proc_entry.stdout
                    and "FN_KJX=1" in proc_entry.stdout
                    and "FN_KY=1" in proc_entry.stdout
                ),
            }
        )

        # 5. Characterization of _kca helper and exit status propagation
        char_zdot = tmp_root / "zdot_char"
        char_cache = tmp_root / "cache_char"
        char_work = tmp_root / "work_char"

        char_script = (
            "setopt aliases\n"
            "autoload -Uz compinit\n"
            'compinit -i -d "$ZDOTDIR/.zcompdump"\n'
            'source "$ZSH/plugins/kubectl/kubectl.plugin.zsh"\n'
            "set +e\n"
            "kca simulate_failure\n"
            'print "KCA_FAIL_RC=$?"\n'
            "_kca simulate_failure\n"
            'print "HELPER_FAIL_RC=$?"\n'
            'kca "get pods"\n'
            'print "KCA_OK_RC=$?"\n'
            'print "POST_CALL_FN_KCA=$+functions[_kca]"\n'
        )
        proc_char = run_isolated_zsh(
            zsh_exe=zsh_exe,
            zdotdir=char_zdot,
            cache_dir=char_cache,
            work_dir=char_work,
            path_env=f"{stub_bin}:{clean_bin}",
            script=char_script,
        )
        char_out = proc_char.stdout.strip()
        cases.append(
            {
                "name": "characterization_kca_helper_and_exit_propagation",
                "category": "success",
                "input": {
                    "checks": [
                        "kca simulate_failure (exit code propagation)",
                        "_kca simulate_failure (exit code propagation)",
                        "kca get pods (success return code)",
                        "helper _kca persistence post-invocation",
                    ]
                },
                "expected": {
                    "returncode": 0,
                    "kca_fail_rc": 7,
                    "helper_fail_rc": 7,
                    "kca_ok_rc": 0,
                    "post_call_fn_kca": 1,
                },
                "actual": {
                    "returncode": proc_char.returncode,
                    "stdout": char_out,
                    "stderr": proc_char.stderr.strip(),
                },
                "passed": (
                    proc_char.returncode == 0
                    and "KCA_FAIL_RC=7" in char_out
                    and "HELPER_FAIL_RC=7" in char_out
                    and "KCA_OK_RC=0" in char_out
                    and "POST_CALL_FN_KCA=1" in char_out
                ),
            }
        )

        # 6. Missing-dependency edge state (`kubectl` absent from PATH)
        miss_zdot = tmp_root / "zdot_miss"
        miss_cache = tmp_root / "cache_miss"
        miss_work = tmp_root / "work_miss"
        before_miss = {"work_dir_entries": []}

        miss_script = (
            "setopt aliases\n"
            "autoload -Uz compinit\n"
            'compinit -i -d "$ZDOTDIR/.zcompdump"\n'
            'source "$ZSH/plugins/kubectl/kubectl.plugin.zsh"\n'
            'print "SOURCE_OK=1"\n'
            'print "FN_KCA=$+functions[_kca]"\n'
            'print "COMP_BINDING=${_comps[kubectl]:-UNSET}"\n'
            "set +e\n"
            'kca "get pods"\n'
            'print "KCA_EXIT=$?"\n'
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
                "name": "missing_kubectl_dependency_branch",
                "category": "edge",
                "input": {"command": 'kca "get pods"', "kubectl_on_path": False},
                "expected": {
                    "shell_returncode": 0,
                    "source_ok": True,
                    "fn_kca_defined": False,
                    "comp_binding_unset": True,
                    "kca_exit_status": 127,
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
                    and "FN_KCA=0" in proc_miss.stdout
                    and "COMP_BINDING=UNSET" in proc_miss.stdout
                    and "KCA_EXIT=127" in proc_miss.stdout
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
