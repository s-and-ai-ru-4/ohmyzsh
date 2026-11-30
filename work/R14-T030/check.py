#!/usr/bin/env python3
"""Isolated regression and mutation checks for the conda plugin (R14-T030)."""
import json
import os
import pathlib
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
PLUGIN = ROOT / "plugins/conda/conda.plugin.zsh"
results = []


def make_conda_stub(bin_dir: pathlib.Path) -> None:
    stub = bin_dir / "conda"
    stub.write_text(
        f"#!{sys.executable}\n"
        "import json, os, sys\n"
        "args = sys.argv[1:]\n"
        "with open(os.environ['ARG_LOG'], 'a') as f:\n"
        "    f.write(json.dumps(args) + '\\n')\n"
        "if args == ['env', 'create', '-f']:\n"
        "    print('conda env create: error: argument -f/--file: expected one argument', file=sys.stderr)\n"
        "    sys.exit(2)\n"
        "sys.exit(0)\n"
    )
    stub.chmod(0o755)


def run_plugin(plugin_path: pathlib.Path, source_cmd: str):
    with tempfile.TemporaryDirectory(prefix="conda-reg-") as td:
        base = pathlib.Path(td)
        home = base / "home"
        bin_dir = base / "bin"
        home.mkdir()
        bin_dir.mkdir()
        log = base / "argv.jsonl"
        make_conda_stub(bin_dir)
        env = dict(
            os.environ,
            HOME=str(home),
            ZDOTDIR=str(home),
            PATH=f"{bin_dir}:/usr/bin:/bin",
            ARG_LOG=str(log),
            ZSH=str(ROOT),
            XDG_CACHE_HOME=str(base / "cache"),
        )
        script = f"source {str(plugin_path)!r}\neval {source_cmd!r}\n"
        proc = subprocess.run(["zsh", "-fic", script], env=env, text=True, capture_output=True)
        actual_argv = [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []
        return proc, actual_argv


def record(name, expected_argv, actual_argv, expected_exit, proc, extra_ok=True):
    ok = proc.returncode == expected_exit and actual_argv == expected_argv and extra_ok
    entry = {
        "name": name,
        "expected_argv": expected_argv,
        "actual_argv": actual_argv,
        "expected_exit": expected_exit,
        "actual_exit": proc.returncode,
        "stderr": proc.stderr.strip(),
        "pass": ok,
    }
    results.append(entry)
    if not ok:
        raise AssertionError(json.dumps(entry, indent=2))


proc, argv = run_plugin(PLUGIN, "cna 'ml env' && cnab && cncf 'env spec.yml'")
record(
    "conda_aliases_valid_invocations",
    [
        ["activate", "ml env"],
        ["activate", "base"],
        ["env", "create", "-f", "env spec.yml"],
    ],
    argv,
    0,
    proc,
)

proc, argv = run_plugin(PLUGIN, "cncf")
record(
    "conda_cncf_missing_file_rejected",
    [["env", "create", "-f"]],
    argv,
    2,
    proc,
    extra_ok="expected one argument" in proc.stderr,
)

with tempfile.TemporaryDirectory(prefix="conda-mutant-") as td:
    mutant_path = pathlib.Path(td) / "conda.plugin.zsh"
    original_text = PLUGIN.read_text()
    mutated_text = original_text.replace("alias cnab='conda activate base'", "alias cnab='conda activate'", 1)
    assert mutated_text != original_text, "Expected cnab alias in conda.plugin.zsh"
    mutant_path.write_text(mutated_text)
    m_proc, m_argv = run_plugin(mutant_path, "cnab")
    mutant_rejected = m_argv != [["activate", "base"]]
    entry = {
        "name": "conda_cnab_mutant_rejected",
        "expected_real_argv": [["activate", "base"]],
        "mutant_actual_argv": m_argv,
        "expected_exit": 0,
        "actual_exit": m_proc.returncode,
        "mutant_rejected": mutant_rejected,
        "pass": mutant_rejected,
    }
    results.append(entry)
    if not mutant_rejected:
        raise AssertionError(json.dumps(entry, indent=2))

print(
    json.dumps(
        {
            "task": "R14-T030",
            "tests": results,
            "python": sys.version.split()[0],
            "zsh": subprocess.check_output(["zsh", "--version"], text=True).strip(),
        },
        indent=2,
    )
)
