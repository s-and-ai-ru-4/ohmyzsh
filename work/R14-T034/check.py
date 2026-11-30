#!/usr/bin/env python3
"""Isolated success and failure contract checks for node-docs."""
import os
import pathlib
import shutil
import subprocess
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
PLUGIN = ROOT / "plugins/node/node.plugin.zsh"
ZSH = shutil.which("zsh")
if not ZSH:
    raise SystemExit("FAIL: zsh is required")

with tempfile.TemporaryDirectory(prefix="omz-node-") as td:
    work = pathlib.Path(td)
    (work / "guides").mkdir()
    matching_file = work / "guides" / "my api matching"
    matching_file.write_text("unrelated fixture must remain unchanged\n")
    state_before = matching_file.read_text()

    success_script = f"""
function node {{ print -r -- 'v22.1.0'; }}
function open_command {{
  print -r -- "argc:$#"
  for arg in "$@"; do
    print -r -- "arg:$arg"
  done
}}
source "{PLUGIN}"
node-docs 'guides/my api *'
node-docs
"""
    env = os.environ.copy()
    success = subprocess.run([ZSH, "-f", "-c", success_script],
                             cwd=work, env=env, text=True, capture_output=True)
    expected = (
        "argc:1\n"
        "arg:https://nodejs.org/docs/v22.1.0/api/guides/my api *.html\n"
        "argc:1\n"
        "arg:https://nodejs.org/docs/v22.1.0/api/all.html\n"
    )
    print("case=quoted-space-wildcard-and-default")
    print(f"actual_exit_status={success.returncode}")
    print(f"expected_args={expected!r}")
    print(f"actual_args={success.stdout!r}")
    print(f"actual_stderr={success.stderr!r}")
    if success.returncode != 0 or success.stdout != expected:
        raise SystemExit("FAIL: node-docs did not preserve the complete URL argument")
    state_after_success = matching_file.read_text()
    print(f"state_before={state_before!r}")
    print(f"state_after_success={state_after_success!r}")
    if state_after_success != state_before:
        raise SystemExit("FAIL: wildcard handling changed an unrelated file")

    open_log = work / "open-command-called"
    failure_script = f"""
function node {{ return 37; }}
function open_command {{ print -r -- called > "{open_log}"; }}
source "{PLUGIN}"
node-docs fs
"""
    failure = subprocess.run([ZSH, "-f", "-c", failure_script],
                             cwd=work, env=env, text=True, capture_output=True)
    print("case=node-version-command-failure")
    print(f"actual_exit_status={failure.returncode}")
    print(f"actual_stdout={failure.stdout!r}")
    print(f"actual_stderr={failure.stderr!r}")
    print(f"open_command_invoked={open_log.exists()}")
    if failure.returncode != 37 or open_log.exists():
        raise SystemExit("FAIL: node-docs must propagate node --version failure without opening a URL")

    state_after_failure = matching_file.read_text()
    print(f"state_after_failure={state_after_failure!r}")
    if state_after_failure != state_before:
        raise SystemExit("FAIL: failure path changed unrelated state")

    print("PASS: quoted URL arguments, default section, node failure propagation and state isolation")
