#!/usr/bin/env python3
"""Isolated state-transition checks for the emacs plugin (R14-T033)."""
import json
import os
import pathlib
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
PLUGIN = ROOT / "plugins/emacs/emacs.plugin.zsh"
results = []


def make_emacsclient_stub(bin_dir: pathlib.Path, version_output: str) -> None:
    stub = bin_dir / "emacsclient"
    stub.write_text(
        f"#!{sys.executable}\n"
        "import json, os, sys\n"
        "with open(os.environ['ARG_LOG'], 'a') as f:\n"
        "    f.write(json.dumps(sys.argv[1:]) + '\\n')\n"
        "if sys.argv[1:] == ['--version']:\n"
        f"    print({version_output!r})\n"
    )
    stub.chmod(0o755)


def make_launcher_stub(bin_dir: pathlib.Path, output: str = "") -> pathlib.Path:
    stub = bin_dir / "launcher_stub"
    stub.write_text(
        f"#!{sys.executable}\n"
        "import json, os, sys\n"
        "with open(os.environ['ARG_LOG'], 'a') as f:\n"
        "    f.write(json.dumps(sys.argv[1:]) + '\\n')\n"
        f"out = {output!r}\n"
        "if out:\n"
        "    print(out)\n"
    )
    stub.chmod(0o755)
    return stub


def parse_state(stdout: str) -> dict:
    data = {}
    for line in stdout.splitlines():
        if line.startswith("STATE:"):
            k, _, v = line[6:].partition("=")
            data[k] = v
    return data


def run_case(name, version_output, script, extra_env=None, expected_argv=None, expected_exit=0, check_fn=None):
    with tempfile.TemporaryDirectory(prefix="emacs-state-") as td:
        base = pathlib.Path(td)
        home = base / "home"
        bin_dir = base / "bin"
        home.mkdir()
        bin_dir.mkdir()
        log = base / "argv.jsonl"
        make_emacsclient_stub(bin_dir, version_output)
        launcher_stub = make_launcher_stub(bin_dir)
        env = dict(
            os.environ,
            HOME=str(home),
            ZDOTDIR=str(home),
            PATH=f"{bin_dir}:/usr/bin:/bin",
            ARG_LOG=str(log),
            ZSH=str(ROOT),
            XDG_CACHE_HOME=str(base / "cache"),
            LAUNCHER_STUB=str(launcher_stub),
            UNRELATED_STATE="keep-me",
        )
        env.pop("EDITOR", None)
        env.pop("EMACS_PLUGIN_LAUNCHER", None)
        env.pop("INSIDE_EMACS", None)
        if extra_env:
            env.update(extra_env)
        proc = subprocess.run(["zsh", "-fic", script], env=env, text=True, capture_output=True)
        actual_argv = [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []
        state = parse_state(proc.stdout)
        ok = proc.returncode == expected_exit
        if expected_argv is not None:
            ok = ok and actual_argv == expected_argv
        if check_fn is not None:
            ok = ok and check_fn(state, proc)
        entry = {
            "name": name,
            "expected_argv": expected_argv,
            "actual_argv": actual_argv,
            "expected_exit": expected_exit,
            "actual_exit": proc.returncode,
            "state": state,
            "stderr": proc.stderr.strip(),
            "pass": ok,
        }
        results.append(entry)
        if not ok:
            raise AssertionError(json.dumps(entry, indent=2))


run_case(
    "emacs_state_transition_success",
    "emacsclient 29.1",
    (
        'print -r -- "STATE:before_editor=$EDITOR"\n'
        'print -r -- "STATE:before_launcher=$EMACS_PLUGIN_LAUNCHER"\n'
        'print -r -- "STATE:before_unrelated=$UNRELATED_STATE"\n'
        f"source {str(PLUGIN)!r}\n"
        'print -r -- "STATE:after_editor=$EDITOR"\n'
        'print -r -- "STATE:after_launcher=$EMACS_PLUGIN_LAUNCHER"\n'
        'print -r -- "STATE:after_unrelated=$UNRELATED_STATE"\n'
        'print -r -- "STATE:alias_emacs=${aliases[emacs]}"\n'
        'print -r -- "STATE:alias_te=${aliases[te]}"\n'
        'print -r -- "STATE:alias_eeval=${aliases[eeval]}"\n'
    ),
    expected_argv=[["--version"]],
    expected_exit=0,
    check_fn=lambda s, p: (
        s.get("before_editor") == ""
        and s.get("before_launcher") == ""
        and s.get("after_launcher", "").endswith("/plugins/emacs/emacsclient.sh")
        and s.get("after_editor") == s.get("after_launcher")
        and s.get("alias_emacs", "").endswith("emacsclient.sh --no-wait")
        and s.get("alias_te", "").endswith("emacsclient.sh -nw")
        and s.get("alias_eeval", "").endswith("emacsclient.sh --eval")
        and s.get("before_unrelated") == "keep-me"
        and s.get("after_unrelated") == "keep-me"
    ),
)

run_case(
    "emacs_preserves_existing_editor",
    "emacsclient 29.1",
    (
        f"source {str(PLUGIN)!r}\n"
        'print -r -- "STATE:after_editor=$EDITOR"\n'
        'print -r -- "STATE:after_unrelated=$UNRELATED_STATE"\n'
        'print -r -- "STATE:alias_te=${aliases[te]}"\n'
    ),
    extra_env={"EDITOR": "/usr/bin/vi"},
    expected_argv=[["--version"]],
    expected_exit=0,
    check_fn=lambda s, p: (
        s.get("after_editor") == "/usr/bin/vi"
        and s.get("after_unrelated") == "keep-me"
        and s.get("alias_te", "").endswith("emacsclient.sh -nw")
    ),
)

run_case(
    "emacs_below_v24_skips_state_change",
    "emacsclient 23.4",
    (
        f"source {str(PLUGIN)!r}\n"
        'print -r -- "STATE:after_editor=$EDITOR"\n'
        'print -r -- "STATE:after_launcher=$EMACS_PLUGIN_LAUNCHER"\n'
        'print -r -- "STATE:alias_emacs=${aliases[emacs]}"\n'
        'print -r -- "STATE:after_unrelated=$UNRELATED_STATE"\n'
    ),
    expected_argv=[["--version"]],
    expected_exit=0,
    check_fn=lambda s, p: (
        s.get("after_editor") == ""
        and s.get("after_launcher") == ""
        and s.get("alias_emacs") == ""
        and s.get("after_unrelated") == "keep-me"
    ),
)

run_case(
    "emacs_efile_empty_buffer_fails",
    "emacsclient 29.1",
    (
        f"source {str(PLUGIN)!r}\n"
        'EMACS_PLUGIN_LAUNCHER="$LAUNCHER_STUB"\n'
        "efile\n"
    ),
    expected_argv=[["--version"], ["--eval", "(buffer-file-name (window-buffer))"]],
    expected_exit=1,
    check_fn=lambda s, p: "Can't deduce current buffer filename." in p.stderr,
)

print(
    json.dumps(
        {
            "task": "R14-T033",
            "tests": results,
            "python": sys.version.split()[0],
            "zsh": subprocess.check_output(["zsh", "--version"], text=True).strip(),
        },
        indent=2,
    )
)
