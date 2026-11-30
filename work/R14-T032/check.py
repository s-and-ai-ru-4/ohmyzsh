#!/usr/bin/env python3
"""Isolated argument-boundary checks for the fzf plugin (R14-T032)."""
import json
import os
import pathlib
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
PLUGIN = ROOT / "plugins/fzf/fzf.plugin.zsh"
results = []


def make_fzf_stub(bin_dir: pathlib.Path, version: str) -> None:
    stub = bin_dir / "fzf"
    stub.write_text(
        f"#!{sys.executable}\n"
        "import json, os, sys\n"
        "with open(os.environ['ARG_LOG'], 'a') as f:\n"
        "    f.write(json.dumps(sys.argv[1:]) + '\\n')\n"
        "if sys.argv[1:] == ['--version']:\n"
        f"    print({version!r})\n"
        "elif sys.argv[1:] == ['--zsh']:\n"
        "    print('FZF_ZSH_INIT=1')\n"
    )
    stub.chmod(0o755)


def run_case(name, script, setup_fn, expected_argv, expected_exit=0, expected_state=None):
    with tempfile.TemporaryDirectory(prefix="fzf-bounds-") as td:
        base = pathlib.Path(td)
        home = base / "home"
        bin_dir = base / "bin"
        home.mkdir()
        bin_dir.mkdir()
        log = base / "argv.jsonl"
        extra_env = setup_fn(base, home, bin_dir) or {}
        env = dict(
            os.environ,
            HOME=str(home),
            ZDOTDIR=str(home),
            PATH=f"{bin_dir}:/usr/bin:/bin",
            ARG_LOG=str(log),
            ZSH=str(ROOT),
            XDG_CACHE_HOME=str(base / "cache"),
            FZF_DEFAULT_COMMAND="preset",
            **extra_env,
        )
        proc = subprocess.run(["zsh", "-fic", script], env=env, text=True, capture_output=True)
        actual_argv = [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []
        state = {}
        for line in proc.stdout.splitlines():
            if line.startswith("STATE:"):
                k, _, v = line[6:].partition("=")
                state[k] = v
        state_ok = True if expected_state is None else all(state.get(k) == v for k, v in expected_state.items())
        ok = proc.returncode == expected_exit and actual_argv == expected_argv and state_ok
        entry = {
            "name": name,
            "expected_argv": expected_argv,
            "actual_argv": actual_argv,
            "expected_exit": expected_exit,
            "actual_exit": proc.returncode,
            "expected_state": expected_state,
            "actual_state": state,
            "stderr": proc.stderr.strip(),
            "pass": ok,
        }
        results.append(entry)
        if not ok:
            raise AssertionError(json.dumps(entry, indent=2))


run_case(
    "fzf_setup_using_fzf_minimum",
    f"source {str(PLUGIN)!r}\nprint -r -- \"STATE:FZF_ZSH_INIT=$FZF_ZSH_INIT\"\n",
    lambda base, home, bin_dir: make_fzf_stub(bin_dir, "0.48.0 (stub)"),
    [["--version"], ["--zsh"]],
    expected_exit=0,
    expected_state={"FZF_ZSH_INIT": "1"},
)


def setup_base_dir(base, home, bin_dir):
    make_fzf_stub(bin_dir, "0.47.0 (old)")
    fzf_base = base / "fzf_base"
    shell_dir = fzf_base / "shell"
    shell_dir.mkdir(parents=True)
    (shell_dir / "completion.zsh").write_text("FZF_COMP_LOADED=1\n")
    (shell_dir / "key-bindings.zsh").write_text("FZF_KB_LOADED=1\n")
    return {"FZF_BASE": str(fzf_base), "DISABLE_FZF_AUTO_COMPLETION": "true"}


run_case(
    "fzf_setup_using_base_dir_optional_disable_completion",
    (
        f"source {str(PLUGIN)!r}\n"
        'print -r -- "STATE:FZF_COMP_LOADED=$FZF_COMP_LOADED"\n'
        'print -r -- "STATE:FZF_KB_LOADED=$FZF_KB_LOADED"\n'
    ),
    setup_base_dir,
    [["--version"]],
    expected_exit=0,
    expected_state={"FZF_COMP_LOADED": "", "FZF_KB_LOADED": "1"},
)


def setup_debian_invalid(base, home, bin_dir):
    apt_stub = bin_dir / "apt"
    apt_stub.write_text("#!/bin/sh\nexit 0\n")
    apt_stub.chmod(0o755)
    return {"PREFIX": str(base / "com.termux" / "usr")}


plugin_defs = PLUGIN.read_text().split("# Indicate to user")[0]
run_case(
    "fzf_setup_using_debian_missing_binary_fails",
    f"{plugin_defs}\nfzf_setup_using_debian\n",
    setup_debian_invalid,
    [],
    expected_exit=1,
)

print(
    json.dumps(
        {
            "task": "R14-T032",
            "tests": results,
            "python": sys.version.split()[0],
            "zsh": subprocess.check_output(["zsh", "--version"], text=True).strip(),
        },
        indent=2,
    )
)
