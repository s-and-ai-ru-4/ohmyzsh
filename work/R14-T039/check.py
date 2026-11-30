#!/usr/bin/env python3
"""Run the sudo plugin syntax check and isolated edit-buffer fixtures."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parents[2]
PLUGIN = ROOT / "plugins/sudo/sudo.plugin.zsh"
EVIDENCE = Path(__file__).resolve().parent / "evidence.json"


def run(argv: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
    return subprocess.run(argv, text=True, capture_output=True, **kwargs)


def main() -> int:
    syntax = run(["zsh", "-n", str(PLUGIN)], cwd=ROOT)
    tests: list[dict[str, object]] = [
        {"test": "native zsh syntax check", "argv": ["zsh", "-n", "plugins/sudo/sudo.plugin.zsh"], "expected_exit_status": 0, "actual_exit_status": syntax.returncode, "stdout": syntax.stdout, "stderr": syntax.stderr},
    ]
    temp_path: Path | None = None
    with tempfile.TemporaryDirectory(prefix="r14-t039-") as temp_name:
        temp_path = Path(temp_name)
        zdotdir = temp_path / "zdotdir"
        zdotdir.mkdir()
        script = f'''\
zle() {{ return 0; }}
bindkey() {{ return 0; }}
source {str(PLUGIN)!r}

# Successful state: add the prefix to the current edit buffer.
EDITOR=''
BUFFER='apt-get install package'
LBUFFER=$BUFFER
CURSOR=${{#BUFFER}}
sudo-command-line
print -r -- "prefix_buffer=$LBUFFER"
print -r -- "prefix_cursor=$CURSOR"

# Edge state: an existing sudo prefix toggles off.
BUFFER='sudo ls -l'
LBUFFER=$BUFFER
CURSOR=${{#BUFFER}}
sudo-command-line
print -r -- "toggle_buffer=$LBUFFER"
print -r -- "toggle_cursor=$CURSOR"

# Edge state: a leading blank remains when a new prefix is inserted.
BUFFER=' ls -l'
LBUFFER=$BUFFER
CURSOR=${{#BUFFER}}
sudo-command-line
print -r -- "leading_space_buffer=$LBUFFER"
'''
        env = os.environ.copy()
        env["ZDOTDIR"] = str(zdotdir)
        shell = run(["zsh", "-f", "-c", script], cwd=ROOT, env=env)
        values = dict(line.split("=", 1) for line in shell.stdout.splitlines() if "=" in line)
        tests.extend([
            {"test": "typed command gains sudo prefix", "argv": ["sudo-command-line"], "expected": "sudo apt-get install package", "actual": values.get("prefix_buffer")},
            {"test": "existing sudo prefix toggles off", "argv": ["sudo-command-line"], "expected": "ls -l", "actual": values.get("toggle_buffer")},
            {"test": "leading blank remains when prefix is inserted", "argv": ["sudo-command-line"], "expected": " sudo ls -l", "actual": values.get("leading_space_buffer")},
            {"test": "isolated shell fixture exits successfully", "argv": ["zsh", "-f", "-c", "<fixture>"], "expected_exit_status": 0, "actual_exit_status": shell.returncode, "stdout": shell.stdout, "stderr": shell.stderr},
        ])
        result = {"zsh": run(["zsh", "--version"]).stdout.strip(), "python": sys.version.split()[0], "tests": tests, "temporary_directory": str(temp_path), "temporary_directory_exists_before_cleanup": temp_path.exists()}
        EVIDENCE.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        failed = any(test.get("actual") != test.get("expected") for test in tests if "expected" in test) or any(test.get("actual_exit_status") != test.get("expected_exit_status") for test in tests if "expected_exit_status" in test)
        if failed:
            print(json.dumps(result, indent=2), file=sys.stderr)
            return 1
        print(json.dumps(result, indent=2))
    result["temporary_directory_exists_after_cleanup"] = temp_path.exists() if temp_path else False
    EVIDENCE.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    if result["temporary_directory_exists_after_cleanup"]:
        print(json.dumps(result, indent=2), file=sys.stderr)
        return 1
    print("temporary directory cleanup: confirmed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
