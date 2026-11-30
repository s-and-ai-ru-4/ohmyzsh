#!/usr/bin/env python3
"""Check kubectl aliases with a local argv-recording kubectl stub."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parents[2]
PLUGIN = ROOT / "plugins/kubectl/kubectl.plugin.zsh"
EVIDENCE = Path(__file__).resolve().parent / "evidence.json"


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="r14-t043-") as temp_name:
        temp = Path(temp_name)
        zdotdir = temp / "zdotdir"
        zdotdir.mkdir()
        bin_dir = temp / "bin"
        bin_dir.mkdir()
        cache = temp / "cache" / "completions"
        cache.mkdir(parents=True)
        (cache / "_kubectl").write_text("# completion stub\n", encoding="utf-8")
        args_log = temp / "argv.jsonl"
        kubectl = bin_dir / "kubectl"
        kubectl.write_text(
            "#!/usr/bin/env python3\n"
            "import json, os, sys\n"
            "if sys.argv[1:] == ['completion', 'zsh']:\n"
            "    print('# stub completion')\n"
            "    raise SystemExit(0)\n"
            "with open(os.environ['KUBECTL_ARGV_LOG'], 'a', encoding='utf-8') as f:\n"
            "    f.write(json.dumps(sys.argv[1:]) + '\\n')\n",
            encoding="utf-8",
        )
        kubectl.chmod(0o755)
        (temp / "matching.yaml").write_text("fixture\n", encoding="utf-8")
        script = f'''\
setopt aliases
export ZSH={str(ROOT)!r}
export ZSH_CACHE_DIR={str(temp / 'cache')!r}
export SHOW_AWS_PROMPT=false
autoload -Uz compinit
compinit -d {str(zdotdir / '.zcompdump')!r}
source {str(PLUGIN)!r}
export UNRELATED_STATE='keep-me'
eval 'kca "team space" "*.yaml"'
eval 'kaf "manifest file.yaml"'
eval 'kapk "overlay dir"'
print -r -- "unrelated_state=$UNRELATED_STATE"
'''
        env = os.environ.copy()
        env.update({"ZDOTDIR": str(zdotdir), "PATH": str(bin_dir) + os.pathsep + os.environ["PATH"], "KUBECTL_ARGV_LOG": str(args_log)})
        completed = subprocess.run(["zsh", "-f", "-c", script], cwd=temp, env=env, text=True, capture_output=True)
        actual_argv = [json.loads(line) for line in args_log.read_text(encoding="utf-8").splitlines()] if args_log.exists() else []
        expected_argv = [
            ["team space", "*.yaml", "--all-namespaces"],
            ["apply", "-f", "manifest file.yaml"],
            ["apply", "-k", "overlay dir"],
        ]
        tests = [
            {"test": "kca forwards quoted args and appends all namespaces", "argv": ["kca", "team space", "*.yaml"], "expected": expected_argv[0], "actual": actual_argv[0] if len(actual_argv) > 0 else None},
            {"test": "kaf preserves a path containing spaces", "argv": ["kaf", "manifest file.yaml"], "expected": expected_argv[1], "actual": actual_argv[1] if len(actual_argv) > 1 else None},
            {"test": "kapk preserves a path containing spaces", "argv": ["kapk", "overlay dir"], "expected": expected_argv[2], "actual": actual_argv[2] if len(actual_argv) > 2 else None},
            {"test": "unrelated shell state is unchanged", "expected": "keep-me", "actual": next((line.split("=", 1)[1] for line in completed.stdout.splitlines() if line.startswith("unrelated_state=")), None)},
        ]
        result = {"zsh": subprocess.run(["zsh", "--version"], text=True, capture_output=True).stdout.strip(), "python": sys.version.split()[0], "process_exit_status": completed.returncode, "stderr": completed.stderr, "tests": tests}
        EVIDENCE.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        failed = completed.returncode != 0 or any(test["actual"] != test["expected"] for test in tests)
        if failed:
            print(json.dumps(result, indent=2), file=sys.stderr)
            return 1
        print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
