#!/usr/bin/env python3
"""Prove a valid Dash completion input rejects a one-condition mutant."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parents[2]
PLUGIN = ROOT / "plugins/dash/dash.plugin.zsh"
EVIDENCE = Path(__file__).resolve().parent / "evidence.json"


def invoke(plugin: Path, temp: Path) -> subprocess.CompletedProcess[str]:
    zdotdir = temp / "zdotdir"
    zdotdir.mkdir(parents=True, exist_ok=True)
    script = f'''\
compdef() {{ return 0; }}
typeset -gi compadd_count=0
compadd() {{
  (( compadd_count += 1 ))
  print -r -- "compadd_called=yes"
  for arg in "$@"; do print -r -- "compadd_arg=$arg"; done
}}
export KEEP_STATE='unchanged'
source {str(plugin)!r}
CURRENT=2
words=(dash python)
_dash
print -r -- "keep_state=$KEEP_STATE"
print -r -- "compadd_count_after_valid=$compadd_count"
CURRENT=2
words=(dash python:tuple)
_dash
print -r -- "compadd_count_after_keyword_prefix=$compadd_count"
'''
    env = os.environ.copy()
    env["ZDOTDIR"] = str(zdotdir)
    # Only the stub emits preference data; the real Dash app is never invoked.
    stub_bin = temp / "bin"
    stub_bin.mkdir(exist_ok=True)
    defaults = stub_bin / "defaults"
    defaults.write_text(
        "#!/usr/bin/env python3\n"
        "print('{ docsetName = \\\"Python 3\\\"; keyword = \\\"python\\\"; isEnabled = 1; }')\n",
        encoding="utf-8",
    )
    defaults.chmod(0o755)
    env["PATH"] = str(stub_bin) + os.pathsep + os.environ["PATH"]
    return subprocess.run(["zsh", "-f", "-c", script], cwd=temp, env=env, text=True, capture_output=True)


def main() -> int:
    syntax = subprocess.run(["zsh", "-n", str(PLUGIN)], cwd=ROOT, text=True, capture_output=True)
    tests: list[dict[str, object]] = [{"test": "native zsh syntax check", "argv": ["zsh", "-n", "plugins/dash/dash.plugin.zsh"], "expected_exit_status": 0, "actual_exit_status": syntax.returncode, "stderr": syntax.stderr}]
    with tempfile.TemporaryDirectory(prefix="r14-t040-") as temp_name:
        temp = Path(temp_name)
        original = invoke(PLUGIN, temp / "original")
        values = dict(line.split("=", 1) for line in original.stdout.splitlines() if "=" in line)
        original_args = [line.split("=", 1)[1] for line in original.stdout.splitlines() if line.startswith("compadd_arg=")]
        tests.extend([
            {"test": "valid second-position keyword produces Python docset completion", "argv": ["_dash"], "before": {"CURRENT": 2, "words": ["dash", "python"]}, "expected_compadd_args": ["-qS:", "--", "python"], "actual_compadd_args": original_args, "actual_compadd_called": values.get("compadd_called")},
            {"test": "unrelated state remains unchanged", "expected": "unchanged", "actual": values.get("keep_state")},
            {"test": "explicit keyword prefix suppresses docset completion", "before": {"CURRENT": 2, "words": ["dash", "python:tuple"]}, "expected_call_count": "1", "actual_call_count": values.get("compadd_count_after_keyword_prefix")},
            {"test": "original completion fixture exits successfully", "expected_exit_status": 0, "actual_exit_status": original.returncode, "stderr": original.stderr},
        ])

        source = PLUGIN.read_text(encoding="utf-8")
        needle = "[[ $CURRENT -ne 2 ||"
        if source.count(needle) != 1:
            raise RuntimeError(f"expected one mutation target in {PLUGIN}, found {source.count(needle)}")
        mutant = temp / "mutant.plugin.zsh"
        mutant.write_text(source.replace(needle, "[[ $CURRENT -eq 2 ||", 1), encoding="utf-8")
        mutated = invoke(mutant, temp / "mutated")
        mutated_values = dict(line.split("=", 1) for line in mutated.stdout.splitlines() if "=" in line)
        mutant_detected = mutated.returncode == 0 and mutated_values.get("compadd_called") != "yes"
        tests.append({"test": "valid completion expectation detects the one-condition mutant", "mutant": "CURRENT -ne 2 changed to CURRENT -eq 2", "expected_mutant_detected": True, "actual_mutant_detected": mutant_detected, "actual_compadd_called": mutated_values.get("compadd_called"), "actual_exit_status": mutated.returncode, "stderr": mutated.stderr})
        result = {"zsh": subprocess.run(["zsh", "--version"], text=True, capture_output=True).stdout.strip(), "python": sys.version.split()[0], "tests": tests, "original_stdout": original.stdout, "mutant_stdout": mutated.stdout}
        EVIDENCE.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        failures = []
        for test in tests:
            if "expected_exit_status" in test and test.get("actual_exit_status") != test.get("expected_exit_status"):
                failures.append(test)
            if "expected_compadd_args" in test and (test.get("actual_compadd_args") != test.get("expected_compadd_args") or test.get("actual_compadd_called") != "yes"):
                failures.append(test)
            if "expected" in test and test.get("actual") != test.get("expected"):
                failures.append(test)
            if "expected_call_count" in test and test.get("actual_call_count") != test.get("expected_call_count"):
                failures.append(test)
            if "expected_mutant_detected" in test and test.get("actual_mutant_detected") != test.get("expected_mutant_detected"):
                failures.append(test)
        if failures:
            print(json.dumps({"result": result, "failures": failures}, indent=2), file=sys.stderr)
            return 1
        print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
