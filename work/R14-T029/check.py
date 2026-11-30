#!/usr/bin/env python3
"""Isolated repeatable check entry point for the ssh-agent plugin (R14-T029)."""
import json
import os
import pathlib
import stat
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
PLUGIN = ROOT / "plugins/ssh-agent/ssh-agent.plugin.zsh"
results = []


def make_ssh_stubs(bin_dir: pathlib.Path, sock_path: pathlib.Path) -> None:
    (bin_dir / "ssh-agent").write_text(
        f"#!{sys.executable}\n"
        "import json, os, sys\n"
        "with open(os.environ['ARG_LOG'], 'a') as f:\n"
        "    f.write(json.dumps(['ssh-agent'] + sys.argv[1:]) + '\\n')\n"
        f"print('SSH_AUTH_SOCK={sock_path}; export SSH_AUTH_SOCK;')\n"
        "print('SSH_AGENT_PID=42424; export SSH_AGENT_PID;')\n"
        "print('echo Agent pid 42424;')\n"
    )
    (bin_dir / "ssh-agent").chmod(0o755)

    (bin_dir / "ssh-add").write_text(
        f"#!{sys.executable}\n"
        "import json, os, sys\n"
        "with open(os.environ['ARG_LOG'], 'a') as f:\n"
        "    f.write(json.dumps(['ssh-add'] + sys.argv[1:]) + '\\n')\n"
        "sys.exit(0)\n"
    )
    (bin_dir / "ssh-add").chmod(0o755)

    (bin_dir / "ssh-keygen").write_text(
        f"#!{sys.executable}\n"
        "import json, os, sys\n"
        "with open(os.environ['ARG_LOG'], 'a') as f:\n"
        "    f.write(json.dumps(['ssh-keygen'] + sys.argv[1:]) + '\\n')\n"
        "print('256 SHA256:stubfingerprint stub (ED25519)')\n"
    )
    (bin_dir / "ssh-keygen").chmod(0o755)


def run_case(name, setup_fn, script, expected_exit=0, verify_fn=None):
    with tempfile.TemporaryDirectory(prefix="ssh-agent-check-") as td:
        base = pathlib.Path(td)
        home = base / "home"
        bin_dir = base / "bin"
        home.mkdir()
        bin_dir.mkdir()
        log = base / "argv.jsonl"
        sock_path = base / "agent.sock"
        make_ssh_stubs(bin_dir, sock_path)
        setup_fn(base, home, bin_dir)
        env = dict(
            os.environ,
            HOME=str(home),
            ZDOTDIR=str(home),
            PATH=f"{bin_dir}:/usr/bin:/bin",
            ARG_LOG=str(log),
            ZSH=str(ROOT),
            SHORT_HOST="testhost",
            XDG_CACHE_HOME=str(base / "cache"),
        )
        env.pop("SSH_AUTH_SOCK", None)
        env.pop("SSH_AGENT_PID", None)
        proc = subprocess.run(["zsh", "-fic", script], env=env, text=True, capture_output=True)
        actual_argv = [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []
        ok = proc.returncode == expected_exit and (verify_fn is None or verify_fn(base, home, actual_argv, proc))
        entry = {
            "name": name,
            "actual_argv": actual_argv,
            "expected_exit": expected_exit,
            "actual_exit": proc.returncode,
            "stdout": proc.stdout.strip(),
            "stderr": proc.stderr.strip(),
            "pass": ok,
        }
        results.append(entry)
        if not ok:
            raise AssertionError(json.dumps(entry, indent=2))


def setup_with_key(base, home, bin_dir):
    ssh_dir = home / ".ssh"
    ssh_dir.mkdir(mode=0o700)
    key = ssh_dir / "id_ed25519"
    key.write_text("STUB-PRIVATE-KEY\n")
    key.chmod(0o600)


def verify_startup(base, home, argv, proc):
    cache = home / ".ssh" / "environment-testhost"
    key = str(home / ".ssh" / "id_ed25519")
    return (
        cache.exists()
        and stat.S_IMODE(cache.stat().st_mode) == 0o600
        and ["ssh-agent", "-s", "-t", "4h"] in argv
        and ["ssh-add", "-l"] in argv
        and ["ssh-add", "-q", key] in argv
        and "CLEANED=yes" in proc.stdout
    )


run_case(
    "ssh_agent_isolated_start_and_add_identities",
    setup_with_key,
    (
        "zstyle :omz:plugins:ssh-agent lifetime 4h\n"
        "zstyle :omz:plugins:ssh-agent quiet yes\n"
        f"source {str(PLUGIN)!r}\n"
        "if (( ! $+functions[_start_agent] && ! $+functions[_add_identities] && ! $+functions[_is_agent_running] )); then\n"
        "  print -r -- 'CLEANED=yes'\n"
        "fi\n"
    ),
    expected_exit=0,
    verify_fn=verify_startup,
)

run_case(
    "ssh_agent_missing_ssh_dir_reports_error",
    lambda base, home, bin_dir: None,
    f"source {str(PLUGIN)!r}\n",
    expected_exit=0,
    verify_fn=lambda base, home, argv, proc: (
        "[oh-my-zsh] ssh-agent plugin requires ~/.ssh directory" in proc.stdout
        and argv == []
    ),
)

helper_defs = PLUGIN.read_text().split("# Add a nifty symlink")[0]
run_case(
    "ssh_agent_is_agent_running_unset_socket_fails",
    lambda base, home, bin_dir: None,
    f"{helper_defs}\n_is_agent_running\n",
    expected_exit=1,
    verify_fn=lambda base, home, argv, proc: argv == [],
)

print(
    json.dumps(
        {
            "task": "R14-T029",
            "tests": results,
            "python": sys.version.split()[0],
            "zsh": subprocess.check_output(["zsh", "--version"], text=True).strip(),
        },
        indent=2,
    )
)
