#!/usr/bin/env python3
"""Characterization checks for nvm installation-directory resolution."""
import os
import pathlib
import shutil
import subprocess
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
PLUGIN = ROOT / "plugins/nvm/nvm.plugin.zsh"
ZSH = shutil.which("zsh")
if not ZSH:
    raise SystemExit("FAIL: zsh is required")


def make_install(path):
    path.mkdir(parents=True, exist_ok=True)
    (path / "nvm.sh").write_text("function nvm { :; }\nNVM_TEST_LOADED=1\n")
    return path


def run_case(label, home, extra_env, expected_dir, expected_homebrew,
             expected_loaded, path_dirs=None):
    env = os.environ.copy()
    for key in ("NVM_DIR", "NVM_HOMEBREW", "HOMEBREW_PREFIX",
                "XDG_CONFIG_HOME", "NVM_TEST_LOADED"):
        env.pop(key, None)
    env.update({
        "HOME": str(home),
        "PATH": os.pathsep.join(map(str, path_dirs or [])) + os.pathsep + "/usr/bin:/bin",
    })
    env.update(extra_env)
    script = f"""
zmodload zsh/zutil
source "{PLUGIN}"
print -r -- "NVM_DIR:${{NVM_DIR:-<unset>}}"
print -r -- "NVM_HOMEBREW:${{NVM_HOMEBREW:-<unset>}}"
print -r -- "NVM_TEST_LOADED:${{NVM_TEST_LOADED:-<unset>}}"
"""
    result = subprocess.run([ZSH, "-f", "-c", script], env=env,
                            text=True, capture_output=True)
    actual = result.stdout.splitlines()
    expected = [
        f"NVM_DIR:{expected_dir}",
        f"NVM_HOMEBREW:{expected_homebrew}",
        f"NVM_TEST_LOADED:{expected_loaded}",
    ]
    state_before = {
        "NVM_DIR": env.get("NVM_DIR", "<unset>"),
        "NVM_HOMEBREW": env.get("NVM_HOMEBREW", "<unset>"),
    }
    state_after = {
        "NVM_DIR": actual[0].partition(":")[2] if len(actual) > 0 else "<missing>",
        "NVM_HOMEBREW": actual[1].partition(":")[2] if len(actual) > 1 else "<missing>",
    }
    print(f"case={label}")
    print(f"actual_exit_status={result.returncode}")
    print(f"state_before={state_before!r}")
    print(f"state_after={state_after!r}")
    print(f"expected_stdout={expected!r}")
    print(f"actual_stdout={actual!r}")
    print(f"actual_stderr={result.stderr!r}")
    if result.returncode != 0 or actual != expected:
        raise SystemExit(f"FAIL: {label}")


with tempfile.TemporaryDirectory(prefix="omz-nvm-") as td:
    base = pathlib.Path(td)
    home = base / "home"
    home.mkdir()
    home_nvm = make_install(home / ".nvm")
    xdg = base / "xdg"
    xdg_nvm = make_install(xdg / "nvm")

    run_case("home-directory-precedes-xdg", home,
             {"XDG_CONFIG_HOME": str(xdg)},
             str(home_nvm), "<unset>", "1")

    explicit = make_install(base / "custom-nvm")
    run_case("explicit-NVM_DIR-wins", home,
             {"NVM_DIR": str(explicit), "XDG_CONFIG_HOME": str(xdg)},
             str(explicit), "<unset>", "1")

    empty_home = base / "xdg-home"
    empty_home.mkdir()
    run_case("xdg-fallback", empty_home,
             {"XDG_CONFIG_HOME": str(xdg)},
             str(xdg_nvm), "<unset>", "1")

    brew_home = base / "brew-home"
    brew_home.mkdir()
    brew_prefix = base / "brew-prefix"
    brew_nvm = make_install(brew_prefix / "opt" / "nvm")
    brew_bin = base / "brew-bin"
    brew_bin.mkdir()
    brew = brew_bin / "brew"
    brew.write_text("#!/bin/sh\nprintf '%s\\n' \"$BREW_PREFIX\"\n")
    brew.chmod(0o755)
    run_case("homebrew-path-remains-available", brew_home,
             {"BREW_PREFIX": str(brew_prefix)},
             str(brew_nvm), str(brew_nvm), "1", [brew_bin])

    missing_home = base / "missing-home"
    missing_home.mkdir()
    run_case("missing-installation-is-safe", missing_home,
             {"XDG_CONFIG_HOME": str(base / "missing-xdg")},
             "<unset>", "<unset>", "<unset>")

    print("PASS: explicit, home, XDG and Homebrew resolution plus missing-installation edge case")
