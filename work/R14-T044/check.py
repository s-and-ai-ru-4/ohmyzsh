#!/usr/bin/env python3
"""Check that the gh plugin preserves shell argument boundaries."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parents[2]
PLUGIN = ROOT / "plugins/gh/gh.plugin.zsh"
EVIDENCE = Path(__file__).resolve().parent / "evidence.json"


def file_digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="r14-t044-") as temp_name:
        temp = Path(temp_name)
        zdotdir = temp / "zdotdir"
        zdotdir.mkdir()
        bin_dir = temp / "bin"
        bin_dir.mkdir()
        cache = temp / "cache" / "completions"
        cache.mkdir(parents=True)
        (cache / "_gh").write_text("# completion stub\n", encoding="utf-8")
        (temp / "unrelated-one.md").write_text("untouched one\n", encoding="utf-8")
        (temp / "unrelated-two.md").write_text("untouched two\n", encoding="utf-8")
        args_log = temp / "argv.jsonl"
        gh = bin_dir / "gh"
        gh.write_text(
            "#!/usr/bin/env python3\n"
            "import json, os, sys\n"
            "if sys.argv[1:] == ['completion', '--shell', 'zsh']:\n"
            "    print('# stub completion')\n"
            "    raise SystemExit(0)\n"
            "with open(os.environ['GH_ARGV_LOG'], 'a', encoding='utf-8') as f:\n"
            "    f.write(json.dumps(sys.argv[1:]) + '\\n')\n",
            encoding="utf-8",
        )
        gh.chmod(0o755)
        unrelated = [temp / "unrelated-one.md", temp / "unrelated-two.md"]
        before = {path.name: file_digest(path) for path in unrelated}
        script = f'''\
export ZSH={str(ROOT)!r}
export ZSH_CACHE_DIR={str(temp / 'cache')!r}
autoload -Uz compinit
compinit -d {str(zdotdir / '.zcompdump')!r}
source {str(PLUGIN)!r}
command gh search code "directory with spaces" "*.md"
'''
        env = os.environ.copy()
        env.update({"ZDOTDIR": str(zdotdir), "PATH": str(bin_dir) + os.pathsep + os.environ["PATH"], "GH_ARGV_LOG": str(args_log)})
        completed = subprocess.run(["zsh", "-f", "-c", script], cwd=temp, env=env, text=True, capture_output=True)
        actual = [json.loads(line) for line in args_log.read_text(encoding="utf-8").splitlines()] if args_log.exists() else []
        after = {path.name: file_digest(path) for path in unrelated}
        expected_argv = ["search", "code", "directory with spaces", "*.md"]
        actual_argv = actual[0] if actual else None
        tests = [
            {"test": "quoted path and wildcard remain separate literal arguments", "argv": ["gh", "search", "code", "directory with spaces", "*.md"], "expected": expected_argv, "actual": actual_argv},
            {"test": "unrelated files remain unchanged", "expected": before, "actual": after},
        ]
        result = {"zsh": subprocess.run(["zsh", "--version"], text=True, capture_output=True).stdout.strip(), "python": sys.version.split()[0], "process_exit_status": completed.returncode, "stderr": completed.stderr, "tests": tests}
        EVIDENCE.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        if completed.returncode != 0 or any(test["actual"] != test["expected"] for test in tests):
            print(json.dumps(result, indent=2), file=sys.stderr)
            return 1
        print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
