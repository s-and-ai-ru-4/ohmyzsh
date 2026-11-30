#!/usr/bin/env python3
"""
R14-T058 Verification Script
Task: Explain a failing invocation — plugins/gcloud
Repo: s-and-ai-ru-4/ohmyzsh  Issue: #3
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
PLUGIN_FILE = REPO_ROOT / "plugins" / "gcloud" / "gcloud.plugin.zsh"
FIXTURE_FILE = REPO_ROOT / "plugins" / "gcloud" / "gcloud.test.zsh"
README_FILE = REPO_ROOT / "plugins" / "gcloud" / "README.md"
WORK_DIR = Path(__file__).resolve().parent

results = []

def run(cmd, env=None, input=None, cwd=None, capture=True):
    """Run a shell command and return (returncode, stdout, stderr)."""
    kwargs = dict(capture_output=capture, text=True, cwd=str(cwd or REPO_ROOT))
    if env is not None:
        kwargs["env"] = env
    if input is not None:
        kwargs["input"] = input
    r = subprocess.run(cmd, **kwargs)
    return r.returncode, getattr(r, "stdout", ""), getattr(r, "stderr", "")

def record(name, category, passed, detail=""):
    results.append({
        "name": name,
        "category": category,
        "passed": passed,
        "detail": detail,
    })
    status = "PASS" if passed else "FAIL"
    print(f"  [{status}] {name}: {detail}" if detail else f"  [{status}] {name}")

def finalize_and_exit():
    total = len(results)
    passed = sum(1 for r in results if r["passed"])
    categories_passed = {r["category"] for r in results if r["passed"]}

    print(f"\n{'='*55}")
    print(f"Results: {passed}/{total} passed")
    print(f"Categories with ≥1 pass: {sorted(categories_passed)}")
    print('='*55)

    summary = {
        "task": "R14-T058",
        "plugin": "gcloud",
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
        "# R14-T058 Verification Report",
        "",
        f"**Task**: R14-T058 — Explain a failing invocation: gcloud",
        f"**Plugin**: `plugins/gcloud`",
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
print("\n=== R14-T058 gcloud Plugin Verification ===\n")
rc, out, _ = run(["zsh", "--version"])
zsh_ver = out.strip()
print(f"zsh: {zsh_ver}\n")


# ─── Case 1 (success): Syntax check of plugin file ───────────────────────────
print("Case 1: native_syntax_gcloud_plugin")
rc, out, err = run(["zsh", "-n", str(PLUGIN_FILE)])
record(
    "native_syntax_gcloud_plugin",
    "success",
    rc == 0,
    f"zsh -n exit={rc}" + (f"; {err.strip()}" if err.strip() else ""),
)

# ─── Case 2 (success): Syntax check of fixture file ──────────────────────────
print("Case 2: native_syntax_gcloud_fixture")
rc, out, err = run(["zsh", "-n", str(FIXTURE_FILE)])
record(
    "native_syntax_gcloud_fixture",
    "success",
    rc == 0,
    f"zsh -n exit={rc}" + (f"; {err.strip()}" if err.strip() else ""),
)

# ─── Case 3 (success): Full fixture suite passes ─────────────────────────────
print("Case 3: zsh_fixture_suite")
rc, out, err = run(["zsh", str(FIXTURE_FILE)], cwd=REPO_ROOT)
combined = (out + err).strip()
passed_fixture = rc == 0 and "ALL GCLOUD FIXTURE TESTS PASSED" in combined
record(
    "zsh_fixture_suite",
    "success",
    passed_fixture,
    "ALL GCLOUD FIXTURE TESTS PASSED" if passed_fixture else f"exit={rc}; last line: {combined[-120:]}",
)

# ─── Case 4 (success): Non-existent CLOUDSDK_HOME → diagnostic + exit 1 ──────
print("Case 4: nonexistent_cloudsdk_home_diagnostic")
tmpdir = tempfile.mkdtemp(prefix="omz-gcloud-chk-")
try:
    env = {
        "HOME": tmpdir,
        "ZDOTDIR": tmpdir,
        "ZSH": str(REPO_ROOT),
        "PATH": "/bin:/usr/bin",
        "CLOUDSDK_HOME": "/nonexistent/fake-sdk-path",
    }
    rc, out, err = run(
        ["zsh", "-f", "-c",
         """
         _load() { source "$ZSH/plugins/gcloud/gcloud.plugin.zsh"; }
         _load 2>/tmp/_check_py_stderr
         printf 'RC=%s\\n' "$?"
         cat /tmp/_check_py_stderr
         """],
        env=env,
    )
    output_combined = out + err
    has_diag = ("CLOUDSDK_HOME is set to '/nonexistent/fake-sdk-path', but the directory does not exist" in output_combined)
    rc_line = next((l for l in out.splitlines() if l.startswith("RC=")), "RC=?")
    has_exit1 = rc_line == "RC=1"
    record(
        "nonexistent_cloudsdk_home_diagnostic",
        "success",
        has_diag and has_exit1,
        f"diagnostic_present={has_diag}, {rc_line}",
    )
finally:
    shutil.rmtree(tmpdir, ignore_errors=True)

# ─── Case 5 (success): Unreadable file → diagnostic + exit 126 ───────────────
print("Case 5: unreadable_sdk_file_diagnostic")
tmpdir = tempfile.mkdtemp(prefix="omz-gcloud-chk-")
try:
    mock_sdk = os.path.join(tmpdir, "mock-sdk")
    os.makedirs(mock_sdk)
    path_inc = os.path.join(mock_sdk, "path.zsh.inc")
    comp_inc = os.path.join(mock_sdk, "completion.zsh.inc")
    with open(path_inc, "w") as f:
        f.write("export MOCK_PATH_LOADED=1\n")
    with open(comp_inc, "w") as f:
        f.write("export MOCK_COMP_LOADED=1\n")
    os.chmod(path_inc, 0o000)

    env = {
        "HOME": tmpdir,
        "ZDOTDIR": tmpdir,
        "ZSH": str(REPO_ROOT),
        "PATH": "/bin:/usr/bin",
        "CLOUDSDK_HOME": mock_sdk,
    }
    rc, out, err = run(
        ["zsh", "-f", "-c",
         """
         _load() { source "$ZSH/plugins/gcloud/gcloud.plugin.zsh"; }
         _load 2>/tmp/_check_py_stderr2
         printf 'RC=%s\\n' "$?"
         cat /tmp/_check_py_stderr2
         """],
        env=env,
    )
    output_combined = out + err
    has_diag = ("exists but is not readable. Run 'chmod +r" in output_combined)
    rc_line = next((l for l in out.splitlines() if l.startswith("RC=")), "RC=?")
    has_exit126 = rc_line == "RC=126"
    record(
        "unreadable_sdk_file_diagnostic",
        "success",
        has_diag and has_exit126,
        f"chmod_diagnostic_present={has_diag}, {rc_line}",
    )
finally:
    shutil.rmtree(tmpdir, ignore_errors=True)

# ─── Case 6 (edge): Recovery — fix permission → plugin loads cleanly ──────────
print("Case 6: recovery_corrected_invocation")
tmpdir = tempfile.mkdtemp(prefix="omz-gcloud-chk-")
try:
    mock_sdk = os.path.join(tmpdir, "mock-sdk")
    os.makedirs(mock_sdk)
    path_inc = os.path.join(mock_sdk, "path.zsh.inc")
    comp_inc = os.path.join(mock_sdk, "completion.zsh.inc")
    with open(path_inc, "w") as f:
        f.write("export RECOVERY_PATH_OK=yes\n")
    with open(comp_inc, "w") as f:
        f.write("export RECOVERY_COMP_OK=yes\n")
    os.chmod(path_inc, 0o644)
    os.chmod(comp_inc, 0o644)

    env = {
        "HOME": tmpdir,
        "ZDOTDIR": tmpdir,
        "ZSH": str(REPO_ROOT),
        "PATH": "/bin:/usr/bin",
        "CLOUDSDK_HOME": mock_sdk,
    }
    rc, out, err = run(
        ["zsh", "-f", "-c",
         """
         source "$ZSH/plugins/gcloud/gcloud.plugin.zsh"
         printf 'REC_RC=%s\\n' "$?"
         printf 'REC_HOME=[%s]\\n' "${CLOUDSDK_HOME:-UNSET}"
         printf 'REC_PATH=[%s]\\n' "${RECOVERY_PATH_OK:-no}"
         printf 'REC_COMP=[%s]\\n' "${RECOVERY_COMP_OK:-no}"
         """],
        env=env,
    )
    lines = {l.split("=", 1)[0]: l.split("=", 1)[1] for l in out.splitlines() if "=" in l}
    ok = (
        lines.get("REC_RC") == "0"
        and lines.get("REC_PATH") == "[yes]"
        and lines.get("REC_COMP") == "[yes]"
        and lines.get("REC_HOME") == f"[{mock_sdk}]"
    )
    record(
        "recovery_corrected_invocation",
        "edge",
        ok,
        f"RC={lines.get('REC_RC')}, PATH={lines.get('REC_PATH')}, COMP={lines.get('REC_COMP')}",
    )
finally:
    shutil.rmtree(tmpdir, ignore_errors=True)

# ─── Case 7 (edge): User config isolation — ~/.zshrc unchanged ────────────────
print("Case 7: user_config_isolation")
tmpdir = tempfile.mkdtemp(prefix="omz-gcloud-chk-")
try:
    zshrc = os.path.join(tmpdir, ".zshrc")
    with open(zshrc, "w") as f:
        f.write("# sentinel\n")
    mtime_before = os.path.getmtime(zshrc)

    mock_sdk = os.path.join(tmpdir, "mock-sdk")
    os.makedirs(mock_sdk)
    with open(os.path.join(mock_sdk, "path.zsh.inc"), "w") as f:
        f.write("export ISOL_PATH=1\n")
    with open(os.path.join(mock_sdk, "completion.zsh.inc"), "w") as f:
        f.write("export ISOL_COMP=1\n")

    env = {
        "HOME": tmpdir,
        "ZDOTDIR": tmpdir,
        "ZSH": str(REPO_ROOT),
        "PATH": "/bin:/usr/bin",
        "CLOUDSDK_HOME": mock_sdk,
    }
    run(["zsh", "-f", "-c", 'source "$ZSH/plugins/gcloud/gcloud.plugin.zsh"'], env=env)

    mtime_after = os.path.getmtime(zshrc)
    unchanged = abs(mtime_after - mtime_before) < 0.01

    with open(zshrc) as f:
        content = f.read()
    sentinel_ok = "# sentinel" in content

    record(
        "user_config_isolation",
        "edge",
        unchanged and sentinel_ok,
        f"zshrc_unchanged={unchanged}, sentinel_intact={sentinel_ok}",
    )
finally:
    shutil.rmtree(tmpdir, ignore_errors=True)

finalize_and_exit()
