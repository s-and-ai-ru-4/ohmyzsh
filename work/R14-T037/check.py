#!/usr/bin/env python3
"""Execute the README's Nmap example and verify aliases with temporary stubs."""
import os
import pathlib
import shutil
import subprocess
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
PLUGIN = ROOT / "plugins/nmap/nmap.plugin.zsh"
README = ROOT / "plugins/nmap/README.md"
ZSH = shutil.which("zsh")
if not ZSH:
    raise SystemExit("FAIL: zsh is required")

readme = README.read_text()
section = readme.split("## Reproducible usage example (no network scan)", 1)[1]
snippet = section.split("```zsh", 1)[1].split("```", 1)[0].strip()
documented = subprocess.run(["/bin/sh", "-c", snippet], cwd=ROOT,
                            env=os.environ.copy(), text=True, capture_output=True)
expected_example = (
    "nmap argv: <--open> <192.0.2.10>\n"
    "state: stub executable present\n"
)
print("case=README-example-executed-verbatim")
print(f"actual_exit_status={documented.returncode}")
print(f"expected_output={expected_example!r}")
print(f"actual_output={documented.stdout!r}")
print(f"actual_stderr={documented.stderr!r}")
if documented.returncode != 0 or documented.stdout != expected_example:
    raise SystemExit("FAIL: README Nmap example output/state differs from documented result")

with tempfile.TemporaryDirectory(prefix="omz-nmap-") as td:
    base = pathlib.Path(td)
    sentinel = base / "unrelated-state.txt"
    sentinel.write_text("must remain unchanged\n")
    state_before = sentinel.read_text()

    bindir = base / "bin"
    bindir.mkdir()
    nmap_log = base / "nmap.argv"
    sudo_log = base / "sudo.argv"
    nmap = bindir / "nmap"
    nmap.write_text("#!/bin/sh\nprintf '%s\\n' \"$@\" >> \"$NMAP_LOG\"\n")
    nmap.chmod(0o755)
    sudo = bindir / "sudo"
    sudo.write_text("#!/bin/sh\nprintf '%s\\n' \"$@\" >> \"$SUDO_LOG\"\n")
    sudo.chmod(0o755)

    alias_script = f"""
setopt aliases
source "{PLUGIN}"
eval 'nmap_list_interfaces'
eval 'nmap_slow 192.0.2.10'
"""
    env = os.environ.copy()
    env.update({
        "PATH": str(bindir) + os.pathsep + "/usr/bin:/bin",
        "NMAP_LOG": str(nmap_log),
        "SUDO_LOG": str(sudo_log),
    })
    aliases = subprocess.run([ZSH, "-f", "-c", alias_script],
                             cwd=base, env=env, text=True, capture_output=True)
    actual_nmap = nmap_log.read_text().splitlines() if nmap_log.exists() else []
    actual_sudo = sudo_log.read_text().splitlines() if sudo_log.exists() else []
    print("case=interface-and-slow-scan-aliases")
    print(f"actual_exit_status={aliases.returncode}")
    print(f"actual_nmap_argv={actual_nmap!r}")
    print(f"actual_sudo_argv={actual_sudo!r}")
    print(f"actual_stderr={aliases.stderr!r}")
    if aliases.returncode != 0 or actual_nmap != ["--iflist"]:
        raise SystemExit("FAIL: nmap_list_interfaces arguments")
    if actual_sudo != ["nmap", "-sS", "-v", "-T1", "192.0.2.10"]:
        raise SystemExit("FAIL: nmap_slow arguments")

    empty_bin = base / "empty-bin"
    empty_bin.mkdir()
    missing_env = os.environ.copy()
    missing_env["PATH"] = str(empty_bin)
    missing_script = f"""
setopt aliases
source "{PLUGIN}"
eval 'nmap_open_ports 192.0.2.10'
"""
    missing = subprocess.run([ZSH, "-f", "-c", missing_script],
                             cwd=base, env=missing_env, text=True, capture_output=True)
    print("case=missing-nmap")
    print(f"actual_exit_status={missing.returncode}")
    print(f"actual_stderr={missing.stderr!r}")
    if missing.returncode != 127 or "command not found" not in missing.stderr or "nmap" not in missing.stderr:
        raise SystemExit("FAIL: missing-nmap failure status/diagnostic")

    state_after = sentinel.read_text()
    print(f"state_before={state_before!r}")
    print(f"state_after={state_after!r}")
    if state_after != state_before:
        raise SystemExit("FAIL: unrelated state changed")
    print("PASS: README example, alias arguments, missing-Nmap failure and state isolation")
