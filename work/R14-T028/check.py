#!/usr/bin/env python3
"""Isolated failure-diagnostic checks for the rsync plugin (R14-T028)."""
import json
import os
import pathlib
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
PLUGIN = ROOT / "plugins/rsync/rsync.plugin.zsh"
results = []


def make_rsync_stub(bin_dir: pathlib.Path) -> None:
    stub = bin_dir / "rsync"
    stub.write_text(
        f"#!{sys.executable}\n"
        "import json, os, pathlib, shutil, sys\n"
        "args = sys.argv[1:]\n"
        "with open(os.environ['ARG_LOG'], 'a') as f:\n"
        "    f.write(json.dumps(args) + '\\n')\n"
        "positional = [a for a in args if not a.startswith('-')]\n"
        "if len(positional) < 2:\n"
        "    print('rsync: syntax or usage error (missing source or destination)', file=sys.stderr)\n"
        "    sys.exit(1)\n"
        "src, dst = pathlib.Path(positional[0]), pathlib.Path(positional[1])\n"
        "if not src.exists():\n"
        "    print(f'rsync: link_stat \"{src}\" failed: No such file or directory (2)', file=sys.stderr)\n"
        "    sys.exit(23)\n"
        "dst.parent.mkdir(parents=True, exist_ok=True)\n"
        "shutil.copy2(src, dst)\n"
        "if '--remove-source-files' in args:\n"
        "    src.unlink()\n"
        "sys.exit(0)\n"
    )
    stub.chmod(0o755)


def run_case(name, command_fn, expected_exit=0, verify_fn=None):
    with tempfile.TemporaryDirectory(prefix="rsync-diag-") as td:
        base = pathlib.Path(td)
        home = base / "home"
        bin_dir = base / "bin"
        work = base / "work"
        home.mkdir()
        bin_dir.mkdir()
        work.mkdir()
        log = base / "argv.jsonl"
        make_rsync_stub(bin_dir)
        cmd, expected_argv = command_fn(work)
        env = dict(
            os.environ,
            HOME=str(home),
            ZDOTDIR=str(home),
            PATH=f"{bin_dir}:/usr/bin:/bin",
            ARG_LOG=str(log),
            ZSH=str(ROOT),
            XDG_CACHE_HOME=str(base / "cache"),
        )
        script = f"source {str(PLUGIN)!r}\neval {cmd!r}\n"
        proc = subprocess.run(["zsh", "-fic", script], env=env, text=True, capture_output=True)
        actual_argv = [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []
        extra_ok = True if verify_fn is None else verify_fn(work, proc)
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


def case_missing_source(work: pathlib.Path):
    src = work / "missing file.txt"
    dst = work / "dest.txt"
    return (
        f"rsync-copy {str(src)!r} {str(dst)!r}",
        [["-avz", "--progress", "-h", str(src), str(dst)]],
    )


run_case(
    "rsync_copy_missing_source_fails",
    case_missing_source,
    expected_exit=23,
    verify_fn=lambda work, p: "No such file or directory" in p.stderr and not (work / "dest.txt").exists(),
)


def case_corrected_copy(work: pathlib.Path):
    src = work / "hello world.txt"
    dst = work / "copied.txt"
    src.write_text("rsync-ok\n")
    return (
        f"rsync-copy {str(src)!r} {str(dst)!r}",
        [["-avz", "--progress", "-h", str(src), str(dst)]],
    )


run_case(
    "rsync_copy_corrected_succeeds",
    case_corrected_copy,
    expected_exit=0,
    verify_fn=lambda work, p: (work / "hello world.txt").exists() and (work / "copied.txt").read_text() == "rsync-ok\n",
)


def case_move_and_update(work: pathlib.Path):
    src1 = work / "move_me.txt"
    dst1 = work / "moved.txt"
    src2 = work / "update_me.txt"
    dst2 = work / "updated.txt"
    src1.write_text("move\n")
    src2.write_text("update\n")
    return (
        f"rsync-move {str(src1)!r} {str(dst1)!r} && rsync-update {str(src2)!r} {str(dst2)!r}",
        [
            ["-avz", "--progress", "-h", "--remove-source-files", str(src1), str(dst1)],
            ["-avzu", "--progress", "-h", str(src2), str(dst2)],
        ],
    )


run_case(
    "rsync_move_and_update_succeed",
    case_move_and_update,
    expected_exit=0,
    verify_fn=lambda work, p: not (work / "move_me.txt").exists() and (work / "moved.txt").exists() and (work / "updated.txt").exists(),
)

print(
    json.dumps(
        {
            "task": "R14-T028",
            "tests": results,
            "python": sys.version.split()[0],
            "zsh": subprocess.check_output(["zsh", "--version"], text=True).strip(),
        },
        indent=2,
    )
)
