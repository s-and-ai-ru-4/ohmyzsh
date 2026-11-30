#!/usr/bin/env python3
"""Exercise the aws plugin's literal output and state-file contract."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parents[2]
PLUGIN = ROOT / "plugins/aws/aws.plugin.zsh"
EVIDENCE = Path(__file__).resolve().parent / "evidence.json"


def main() -> int:
    records: list[dict[str, object]] = []
    with tempfile.TemporaryDirectory(prefix="r14-t042-") as temp_name:
        temp = Path(temp_name)
        zdotdir = temp / "zdotdir"
        zdotdir.mkdir()
        state_file = temp / "state" / "current-profile"
        state_file.parent.mkdir()
        missing_parent_file = temp / "missing" / "current-profile"
        script = f'''\
setopt no_nomatch
export ZSH={str(ROOT)!r}
export SHOW_AWS_PROMPT=false
export AWS_PROFILE_STATE_ENABLED=false
source {str(PLUGIN)!r}

AWS_PROFILE='profile with spaces *'
AWS_REGION='eu-west-* zone'
profile_output=$(agp)
profile_status=$?
region_output=$(agr)
region_status=$?
print -r -- "profile=$profile_output"
print -r -- "profile_status=$profile_status"
print -r -- "region=$region_output"
print -r -- "region_status=$region_status"

AWS_PROFILE_STATE_ENABLED=true
AWS_STATE_FILE={str(state_file)!r}
_aws_update_state
success_status=$?
print -r -- "state_status=$success_status"
print -r -- "state_after=$(<"$AWS_STATE_FILE")"

AWS_STATE_FILE={str(missing_parent_file)!r}
_aws_update_state
missing_parent_status=$?
print -r -- "missing_parent_status=$missing_parent_status"
'''
        env = os.environ.copy()
        env.update({"ZDOTDIR": str(zdotdir), "ZSH": str(ROOT), "AWS_CONFIG_FILE": str(temp / "aws-config")})
        completed = subprocess.run(["zsh", "-f", "-c", script], cwd=ROOT, env=env, text=True, capture_output=True)
        actual = completed.stdout
        expected = {
            "profile": "profile with spaces *",
            "profile_status": "0",
            "region": "eu-west-* zone",
            "region_status": "0",
            "state_status": "0",
            "state_after": "profile with spaces * eu-west-* zone",
            "missing_parent_status": "1",
        }
        parsed = dict(line.split("=", 1) for line in actual.splitlines() if "=" in line)
        records.append({"test": "agp/agr preserve one literal value", "argv": ["agp"], "expected": expected["profile"], "actual": parsed.get("profile")})
        records.append({"test": "agp/agr preserve wildcard and spaces", "argv": ["agr"], "expected": expected["region"], "actual": parsed.get("region")})
        records.append({"test": "_aws_update_state writes to an optional configured temp path", "argv": ["_aws_update_state"], "expected": expected["state_after"], "actual": parsed.get("state_after")})
        records.append({"test": "_aws_update_state rejects a missing parent directory", "argv": ["_aws_update_state"], "expected_exit_status": expected["missing_parent_status"], "actual_exit_status": parsed.get("missing_parent_status")})
        result = {"zsh": subprocess.run(["zsh", "--version"], text=True, capture_output=True).stdout.strip(), "python": sys.version.split()[0], "process_exit_status": completed.returncode, "stderr": completed.stderr, "tests": records}
        EVIDENCE.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        if completed.returncode != 0 or any(str(item.get("actual")) != str(item.get("expected")) for item in records if "expected" in item) or any(str(item.get("actual_exit_status")) != str(item.get("expected_exit_status")) for item in records if "expected_exit_status" in item):
            print(json.dumps(result, indent=2), file=sys.stderr)
            return 1
        print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
