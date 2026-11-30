#!/usr/bin/env python3
"""Exercise eza's missing-command failure and corrected PATH invocation."""
import os
import pathlib
import shutil
import subprocess
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
PLUGIN = ROOT / "plugins/eza/eza.plugin.zsh"
README = ROOT / "plugins/eza/README.md"
ZSH = shutil.which("zsh")
if not ZSH:
    raise SystemExit("FAIL: zsh is required")

readme = README.read_text()
for required in (
    "eza not found in PATH",
    "command -v eza",
    "eza --version",
):
    if required not in readme:
        raise SystemExit(f"FAIL: troubleshooting documentation missing {required!r}")

with tempfile.TemporaryDirectory(prefix="omz-eza-") as td:
    base = pathlib.Path(td)
    sentinel = base / "unrelated-state.txt"
    sentinel.write_text("must remain unchanged\n")
    state_before = sentinel.read_text()

    empty_path = base / "empty-path"
    empty_path.mkdir()
    missing_env = os.environ.copy()
    missing_env["PATH"] = str(empty_path)
    missing = subprocess.run(
        [ZSH, "-f", "-c", f'zmodload zsh/zutil; source "{PLUGIN}"; print -r -- "source-status:$?"'],
        cwd=base, env=missing_env, text=True, capture_output=True
    )
    expected_message = "eza not found in PATH"
    print("case=missing-eza")
    print(f"actual_exit_status={missing.returncode}")
    print(f"actual_stdout={missing.stdout!r}")
    print(f"actual_stderr={missing.stderr!r}")
    if missing.returncode != 0 or "source-status:1" not in missing.stdout or expected_message not in missing.stderr:
        raise SystemExit("FAIL: missing-eza branch did not report source status 1 and diagnostic")

    bindir = base / "bin"
    bindir.mkdir()
    log = base / "eza.argv"
    stub = bindir / "eza"
    stub.write_text("#!/bin/sh\nprintf '%s\\n' \"$@\" >> \"$EZA_LOG\"\n")
    stub.chmod(0o755)
    success_env = os.environ.copy()
    success_env.update({
        "PATH": str(bindir) + os.pathsep + "/usr/bin:/bin",
        "EZA_LOG": str(log),
    })
    success_script = f'zmodload zsh/zutil; source "{PLUGIN}"; print -r -- "alias-value:${{aliases[la]}}"; setopt aliases; eval "la"'
    success = subprocess.run(
        [ZSH, "-f", "-c", success_script],
        cwd=base, env=success_env, text=True, capture_output=True
    )
    actual_args = log.read_text().splitlines() if log.exists() else []
    print("case=corrected-PATH-and-alias")
    print(f"actual_exit_status={success.returncode}")
    print(f"actual_stdout={success.stdout!r}")
    print(f"actual_eza_argv={actual_args!r}")
    print(f"actual_stderr={success.stderr!r}")
    if success.returncode or "alias-value:eza -la" not in success.stdout or actual_args != ["-la"]:
        raise SystemExit("FAIL: corrected invocation did not run eza -la")

    state_after = sentinel.read_text()
    print(f"state_before={state_before!r}")
    print(f"state_after={state_after!r}")
    if state_after != state_before:
        raise SystemExit("FAIL: unrelated state changed")
    print("PASS: actionable missing-eza failure, corrected PATH success and state isolation")
