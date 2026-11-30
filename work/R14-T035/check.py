#!/usr/bin/env python3
"""Isolated Bundler wrapper and alias contract checks."""
import os
import pathlib
import shutil
import subprocess
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
PLUGIN = ROOT / "plugins/bundler/bundler.plugin.zsh"
ZSH = shutil.which("zsh")
if not ZSH:
    raise SystemExit("FAIL: zsh is required")


def write_stub(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("#!/bin/sh\nprintf '%s\\n' \"$@\" >> \"$CALL_LOG\"\n")
    path.chmod(0o755)


def run_case(label, project, path_dirs, invocation, expected):
    log = project / "argv.log"
    if log.exists():
        log.unlink()
    sentinel = project / "unrelated-state.txt"
    before = sentinel.read_text()
    env = os.environ.copy()
    env["CALL_LOG"] = str(log)
    env["PATH"] = os.pathsep.join(map(str, path_dirs))
    script = f'setopt aliases\nsource "{PLUGIN}"\n{invocation}\n'
    result = subprocess.run([ZSH, "-f", "-c", script], cwd=project, env=env,
                             text=True, capture_output=True)
    actual = log.read_text().splitlines() if log.exists() else []
    after = sentinel.read_text()
    print(f"case={label}")
    print(f"actual_exit_status={result.returncode}")
    print(f"expected_argv={expected!r}")
    print(f"actual_argv={actual!r}")
    print(f"state_before={before!r}")
    print(f"state_after={after!r}")
    print(f"actual_stdout={result.stdout!r}")
    print(f"actual_stderr={result.stderr!r}")
    if result.returncode != 0 or actual != expected or after != before:
        raise SystemExit(f"FAIL: {label}")
    return actual


with tempfile.TemporaryDirectory(prefix="omz-bundler-") as td:
    base = pathlib.Path(td)
    project = base / "project"
    project.mkdir()
    (project / "Gemfile").write_text("# isolated fixture\n")
    sentinel = project / "unrelated-state.txt"
    sentinel.write_text("must remain unchanged\n")
    bindir = base / "bundle-bin"
    bindir.mkdir()
    write_stub(bindir / "bundle")

    run_case("bundle-exec-forwards-spaces-and-wildcards", project, [bindir],
             "bundled_rake 'argument with spaces' '*'",
             ["exec", "rake", "argument with spaces", "*"])

    (project / "argv.log").unlink(missing_ok=True)
    (project / "bin").mkdir()
    write_stub(project / "bin" / "rake")
    run_case("local-binstub-forwards-spaces-and-wildcards", project, [bindir],
             "bundled_rake 'argument with spaces' '*'",
             ["argument with spaces", "*"])

    for alias_name, invocation, expected in [
        ("ba", "eval 'ba sample-gem'", ["add", "sample-gem"]),
        ("bck", "eval 'bck'", ["check"]),
        ("bcn", "eval 'bcn --force'", ["clean", "--force"]),
    ]:
        run_case(f"{alias_name}-alias", project, [bindir], invocation, expected)

    # Keep a Gemfile present while deliberately omitting bundle from PATH.
    fallback_project = base / "missing-bundler-project"
    fallback_project.mkdir()
    (fallback_project / "Gemfile").write_text("# missing-bundle fixture\n")
    fallback_sentinel = fallback_project / "unrelated-state.txt"
    fallback_sentinel.write_text("must remain unchanged\n")
    fallback_bin = base / "fallback-bin"
    fallback_bin.mkdir()
    write_stub(fallback_bin / "rake")
    run_case("missing-bundler-inside-project-falls-back-to-command",
             fallback_project, [fallback_bin],
             "bundled_rake 'edge argument' '*'",
             ["edge argument", "*"])

    print("PASS: bundle exec, local binstub, ba/bck/bcn aliases, isolated missing-Bundler fallback")
