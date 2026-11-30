#!/usr/bin/env python3
"""
R14-T059 Verification Script
Task: Integrate a focused check — plugins/history
Repo: s-and-ai-ru-4/ohmyzsh  Issue: #4
"""

import json
import os
import subprocess
import sys
import tempfile
import shutil
import stat
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
PLUGIN_FILE = REPO_ROOT / "plugins" / "history" / "history.plugin.zsh"
FIXTURE_FILE = REPO_ROOT / "plugins" / "history" / "history.test.zsh"
README_FILE = REPO_ROOT / "plugins" / "history" / "README.md"
WORK_DIR = Path(__file__).resolve().parent

results = []

def run(cmd, env=None, cwd=None):
    kwargs = dict(capture_output=True, text=True, cwd=str(cwd or REPO_ROOT))
    if env is not None:
        kwargs["env"] = env
    r = subprocess.run(cmd, **kwargs)
    return r.returncode, r.stdout, r.stderr

def record(name, category, passed, detail=""):
    results.append({"name": name, "category": category, "passed": passed, "detail": detail})
    status = "PASS" if passed else "FAIL"
    print(f"  [{status}] {name}: {detail}" if detail else f"  [{status}] {name}")

def make_stubs(stub_dir):
    """Create stub binaries: history (fake list), less (passthrough), grep (real)."""
    os.makedirs(stub_dir, exist_ok=True)

    history_stub = os.path.join(stub_dir, "history")
    with open(history_stub, "w") as f:
        f.write("#!/bin/sh\n")
        f.write("printf '  1  git commit -m first\\n'\n")
        f.write("printf '  2  git push origin main\\n'\n")
        f.write("printf '  3  docker build .\\n'\n")
        f.write("printf '  4  git status\\n'\n")
        f.write("printf '  5  npm install\\n'\n")
    os.chmod(history_stub, 0o755)

    less_stub = os.path.join(stub_dir, "less")
    with open(less_stub, "w") as f:
        f.write("#!/bin/sh\ncat\n")
    os.chmod(less_stub, 0o755)

    for grep_path in ["/usr/bin/grep", "/bin/grep"]:
        if os.path.isfile(grep_path):
            os.symlink(grep_path, os.path.join(stub_dir, "grep"))
            break

def run_isolated(tmpdir, stub_dir, snippet):
    """Run a zsh snippet with stub PATH and env-i, disabling history builtin."""
    env = {
        "HOME": tmpdir,
        "ZDOTDIR": tmpdir,
        "ZSH": str(REPO_ROOT),
        "PATH": f"{stub_dir}:/bin:/usr/bin",
    }
    script = f"""
disable history
source "$ZSH/plugins/history/history.plugin.zsh"
{snippet}
"""
    rc, out, err = run(["zsh", "-f", "-c", script], env=env)
    return rc, out, err

def finalize_and_exit():
    total = len(results)
    passed = sum(1 for r in results if r["passed"])
    categories_passed = {r["category"] for r in results if r["passed"]}

    print(f"\n{'='*55}")
    print(f"Results: {passed}/{total} passed")
    print(f"Categories with ≥1 pass: {sorted(categories_passed)}")
    print('='*55)

    summary = {
        "task": "R14-T059",
        "plugin": "history",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "total": total,
        "passed": passed,
        "categories_passed": sorted(categories_passed),
        "results": results,
    }

    out_json = WORK_DIR / "results.json"
    out_md = WORK_DIR / "report.md"

    with open(out_json, "w") as f:
        json.dump(summary, f, indent=2)

    lines = [
        "# R14-T059 Verification Report",
        "",
        f"**Task**: R14-T059 — Integrate a focused check: history",
        f"**Plugin**: `plugins/history`",
        f"**Timestamp**: {summary['timestamp']}",
        f"**Result**: {passed}/{total} passed",
        "",
        "## Test Cases",
        "",
        "| # | Name | Category | Status | Detail |",
        "|---|------|----------|--------|--------|",
    ]
    for i, r in enumerate(results, 1):
        icon = "✅" if r["passed"] else "❌"
        lines.append(f"| {i} | `{r['name']}` | {r['category']} | {icon} | {r['detail']} |")

    lines += [
        "",
        "## Summary",
        "",
        f"- Total: {total}",
        f"- Passed: {passed}",
        f"- Categories with ≥1 pass: {', '.join(sorted(categories_passed))}",
    ]

    with open(out_md, "w") as f:
        f.write("\n".join(lines) + "\n")

    print(f"\nEvidence written to:\n  {out_json}\n  {out_md}")

    ok = passed == total and "success" in categories_passed and "edge" in categories_passed
    sys.exit(0 if ok else 1)


# ─── Tool version ────────────────────────────────────────────────────────────
print("\n=== R14-T059 history Plugin Verification ===\n")
rc, out, _ = run(["zsh", "--version"])
print(f"zsh: {out.strip()}\n")


# ─── Case 1 (success): Syntax check of plugin file ───────────────────────────
print("Case 1: native_syntax_history_plugin")
rc, out, err = run(["zsh", "-n", str(PLUGIN_FILE)])
record("native_syntax_history_plugin", "success", rc == 0,
       f"zsh -n exit={rc}" + (f"; {err.strip()}" if err.strip() else ""))

# ─── Case 2 (success): Syntax check of fixture file ──────────────────────────
print("Case 2: native_syntax_history_fixture")
rc, out, err = run(["zsh", "-n", str(FIXTURE_FILE)])
record("native_syntax_history_fixture", "success", rc == 0,
       f"zsh -n exit={rc}" + (f"; {err.strip()}" if err.strip() else ""))

# ─── Case 3 (success): Full fixture suite passes ─────────────────────────────
print("Case 3: zsh_fixture_suite")
rc, out, err = run(["zsh", str(FIXTURE_FILE)], cwd=REPO_ROOT)
combined = (out + err).strip()
passed_fixture = rc == 0 and "ALL HISTORY FIXTURE TESTS PASSED" in combined
record("zsh_fixture_suite", "success", passed_fixture,
       "ALL HISTORY FIXTURE TESTS PASSED" if passed_fixture
       else f"exit={rc}; last: {combined[-120:]}")

# ─── Case 4 (success): All 4 aliases defined with correct expansion ───────────
print("Case 4: alias_definitions_correct")
tmpdir = tempfile.mkdtemp(prefix="omz-hist-chk-")
stub_dir = os.path.join(tmpdir, "stub-bin")
try:
    make_stubs(stub_dir)
    rc, out, err = run_isolated(tmpdir, stub_dir, """
print "H=[${aliases[h]}]"
print "HL=[${aliases[hl]}]"
print "HS=[${aliases[hs]}]"
print "HSI=[${aliases[hsi]}]"
""")
    lines = {l.split("=", 1)[0]: l.split("=", 1)[1] for l in out.splitlines() if "=" in l}
    ok = (
        lines.get("H")   == "[history]"
        and lines.get("HL")  == "[history | less]"
        and lines.get("HS")  == "[history | grep]"
        and lines.get("HSI") == "[history | grep -i]"
    )
    record("alias_definitions_correct", "success", ok,
           f"h={lines.get('H')}, hl={lines.get('HL')}, hs={lines.get('HS')}, hsi={lines.get('HSI')}")
finally:
    shutil.rmtree(tmpdir, ignore_errors=True)

# ─── Case 5 (success): hs filters history output via grep ─────────────────────
print("Case 5: hs_grep_filter")
tmpdir = tempfile.mkdtemp(prefix="omz-hist-chk-")
stub_dir = os.path.join(tmpdir, "stub-bin")
try:
    make_stubs(stub_dir)
    rc, out, err = run_isolated(tmpdir, stub_dir, 'eval "${aliases[hs]} git"')
    has_git_commit = "git commit" in out
    has_git_push   = "git push" in out
    no_docker      = "docker" not in out
    no_npm         = "npm" not in out
    ok = has_git_commit and has_git_push and no_docker and no_npm
    record("hs_grep_filter", "success", ok,
           f"git_commit={has_git_commit}, git_push={has_git_push}, docker_filtered={no_docker}")
finally:
    shutil.rmtree(tmpdir, ignore_errors=True)

# ─── Case 6 (success): hsi case-insensitive grep ─────────────────────────────
print("Case 6: hsi_case_insensitive")
tmpdir = tempfile.mkdtemp(prefix="omz-hist-chk-")
stub_dir = os.path.join(tmpdir, "stub-bin")
try:
    make_stubs(stub_dir)
    rc, out, err = run_isolated(tmpdir, stub_dir, 'eval "${aliases[hsi]} GIT"')
    has_git = "git" in out.lower()
    no_docker = "docker" not in out
    record("hsi_case_insensitive", "success", has_git and no_docker,
           f"matched_lowercase_git={has_git}, docker_filtered={no_docker}")
finally:
    shutil.rmtree(tmpdir, ignore_errors=True)

# ─── Case 7 (edge): hs with no match exits non-zero ──────────────────────────
print("Case 7: hs_no_match_exits_nonzero")
tmpdir = tempfile.mkdtemp(prefix="omz-hist-chk-")
stub_dir = os.path.join(tmpdir, "stub-bin")
try:
    make_stubs(stub_dir)
    rc, out, err = run_isolated(tmpdir, stub_dir,
        'eval "${aliases[hs]} NOMATCH_XYZ_12345"; printf "RC=%s\\n" "$?"')
    rc_line = next((l for l in out.splitlines() if l.startswith("RC=")), "RC=?")
    record("hs_no_match_exits_nonzero", "edge", rc_line == "RC=1",
           f"{rc_line} (grep returns 1 when pattern not found)")
finally:
    shutil.rmtree(tmpdir, ignore_errors=True)

# ─── Case 8 (edge): Plugin source does not alter HISTFILE or HISTSIZE ─────────
print("Case 8: user_config_isolation")
tmpdir = tempfile.mkdtemp(prefix="omz-hist-chk-")
stub_dir = os.path.join(tmpdir, "stub-bin")
try:
    make_stubs(stub_dir)
    sentinel_histfile = "/tmp/sentinel_histfile_r14t059"
    env = {
        "HOME": tmpdir,
        "ZDOTDIR": tmpdir,
        "ZSH": str(REPO_ROOT),
        "PATH": f"{stub_dir}:/bin:/usr/bin",
        "HISTFILE": sentinel_histfile,
        "HISTSIZE": "9999",
    }
    rc, out, err = run(["zsh", "-f", "-c", """
disable history
source "$ZSH/plugins/history/history.plugin.zsh"
printf 'HISTFILE=[%s]\\n' "${HISTFILE:-UNSET}"
printf 'HISTSIZE=[%s]\\n' "${HISTSIZE:-UNSET}"
"""], env=env)
    lines = {l.split("=", 1)[0]: l.split("=", 1)[1].strip("[]").strip()
             for l in out.splitlines() if "=" in l}
    hf_ok = lines.get("HISTFILE") == sentinel_histfile
    hs_ok = lines.get("HISTSIZE") == "9999"
    record("user_config_isolation", "edge", hf_ok and hs_ok,
           f"HISTFILE_unchanged={hf_ok}, HISTSIZE_unchanged={hs_ok}")
finally:
    shutil.rmtree(tmpdir, ignore_errors=True)

finalize_and_exit()
