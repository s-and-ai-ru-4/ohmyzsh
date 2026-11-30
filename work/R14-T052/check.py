#!/usr/bin/env python3
"""Isolated argument-contract checks for the pip aliases."""
import json, os, pathlib, subprocess, sys, tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
PLUGIN = ROOT / "plugins/pip/pip.plugin.zsh"
results = []

def check(name, source, expected, code=0):
    with tempfile.TemporaryDirectory(prefix="pip-args-") as td:
        base = pathlib.Path(td); home = base / "home"; bin_dir = base / "bin"
        home.mkdir(); bin_dir.mkdir(); log = base / "argv.jsonl"
        stub = bin_dir / "pip"
        stub.write_text(f"#!{sys.executable}\nimport json,os,sys\nwith open(os.environ['ARG_LOG'],'a') as f: f.write(json.dumps(sys.argv[1:])+'\\n')\nif sys.argv[1:] == ['uninstall']: sys.exit(2)\n")
        stub.chmod(0o755)
        env = dict(os.environ, HOME=str(home), ZDOTDIR=str(home), PATH=f"{bin_dir}:/usr/bin:/bin", ARG_LOG=str(log), ZSH=str(ROOT), XDG_CACHE_HOME=str(base / "cache"))
        script = f"function compdef {{ :; }}\nsource {str(PLUGIN)!r}\neval {source!r}\n"
        proc = subprocess.run(["zsh", "-fic", script], env=env, text=True, capture_output=True)
        actual = log.read_text().splitlines() if log.exists() else []
        parsed = [json.loads(line) for line in actual]
        ok = proc.returncode == code and parsed == expected
        results.append({"name": name, "expected_argv": expected, "actual_argv": parsed, "expected_exit": code, "actual_exit": proc.returncode, "stdout": proc.stdout, "stderr": proc.stderr, "pass": ok})
        if not ok: raise AssertionError(json.dumps(results[-1], indent=2))

check("pipi_minimum", "pipi", [["install"]])
check("pipu_optional_argument", "pipu 'demo package' --pre", [["install", "--upgrade", "demo package", "--pre"]])
check("pipun_missing_package_rejected_by_stub", "pipun", [["uninstall"]], 2)
print(json.dumps({"tests": results, "python": sys.version.split()[0], "zsh": subprocess.check_output(["zsh", "--version"], text=True).strip()}, indent=2))
