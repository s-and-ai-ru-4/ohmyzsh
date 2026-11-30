#!/usr/bin/env python3
"""
R14-T060 Verification Script
Task: Protect a condition with a regression: gcloud
Repo: s-and-ai-ru-4/ohmyzsh  Issue: #5
"""

import json
import os
import subprocess
import sys
import tempfile
import shutil
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
PLUGIN_FILE = REPO_ROOT / "plugins" / "gcloud" / "gcloud.plugin.zsh"
FIXTURE_FILE = REPO_ROOT / "plugins" / "gcloud" / "gcloud.test.zsh"
README_FILE = REPO_ROOT / "plugins" / "gcloud" / "README.md"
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

def finalize_and_exit():
    total = len(results)
    passed = sum(1 for r in results if r["passed"])
    categories_passed = {r["category"] for r in results if r["passed"]}

    print(f"\n{'='*55}")
    print(f"Results: {passed}/{total} passed")
    print(f"Categories with ≥1 pass: {sorted(categories_passed)}")
    print('='*55)

    summary = {
        "task": "R14-T060",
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
        "# R14-T060 Verification Report",
        "",
        "**Task**: R14-T060 — Protect a condition with a regression: gcloud",
        "**Plugin**: `plugins/gcloud`",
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
print("\n=== R14-T060 gcloud Plugin Verification ===\n")
rc, out, _ = run(["zsh", "--version"])
print(f"zsh: {out.strip()}\n")


# ─── Case 1 (success): Syntax check of plugin file ───────────────────────────
print("Case 1: native_syntax_gcloud_plugin")
rc, out, err = run(["zsh", "-n", str(PLUGIN_FILE)])
record("native_syntax_gcloud_plugin", "success", rc == 0,
       f"zsh -n exit={rc}" + (f"; {err.strip()}" if err.strip() else ""))

# ─── Case 2 (success): Syntax check of fixture file ──────────────────────────
print("Case 2: native_syntax_gcloud_fixture")
rc, out, err = run(["zsh", "-n", str(FIXTURE_FILE)])
record("native_syntax_gcloud_fixture", "success", rc == 0,
       f"zsh -n exit={rc}" + (f"; {err.strip()}" if err.strip() else ""))

# ─── Case 3 (success): Full fixture suite passes ─────────────────────────────
print("Case 3: zsh_fixture_suite")
rc, out, err = run(["zsh", str(FIXTURE_FILE)], cwd=REPO_ROOT)
combined = (out + err).strip()
passed_fixture = rc == 0 and "ALL GCLOUD FIXTURE TESTS PASSED" in combined
record("zsh_fixture_suite", "success", passed_fixture,
       "ALL GCLOUD FIXTURE TESTS PASSED" if passed_fixture
       else f"exit={rc}; last: {combined[-120:]}")

# ─── Case 4 (success): Condition -z unset guard protects auto-discovery ───────
print("Case 4: condition_z_unset_guard")
tmpdir = tempfile.mkdtemp(prefix="omz-gcloud-chk-")
try:
    sdk_dir = os.path.join(tmpdir, "google-cloud-sdk")
    os.makedirs(sdk_dir)
    with open(os.path.join(sdk_dir, "path.zsh.inc"), "w") as f:
        f.write("export SDK_LOADED=1\n")
    with open(os.path.join(sdk_dir, "completion.zsh.inc"), "w") as f:
        f.write("export COMP_LOADED=1\n")

    env = {
        "HOME": tmpdir,
        "ZDOTDIR": tmpdir,
        "ZSH": str(REPO_ROOT),
        "PATH": "/bin:/usr/bin",
    }
    rc, out, err = run(["zsh", "-f", "-c", """
source "$ZSH/plugins/gcloud/gcloud.plugin.zsh"
printf 'SDK=[%s]\\n' "${CLOUDSDK_HOME:-UNSET}"
printf 'LOADED=[%s]\\n' "${SDK_LOADED:-0}"
"""], env=env)
    lines = {l.split("=", 1)[0]: l.split("=", 1)[1].strip("[]").strip()
             for l in out.splitlines() if "=" in l}
    sdk_ok = lines.get("SDK") == sdk_dir
    loaded_ok = lines.get("LOADED") == "1"
    record("condition_z_unset_guard", "success", sdk_ok and loaded_ok,
           f"SDK={lines.get('SDK')}, LOADED={lines.get('LOADED')}")
finally:
    shutil.rmtree(tmpdir, ignore_errors=True)

# ─── Case 5 (edge): Condition -d rejects non-directory candidate ─────────────
print("Case 5: condition_d_directory_guard")
tmpdir = tempfile.mkdtemp(prefix="omz-gcloud-chk-")
try:
    # google-cloud-sdk is a regular file, NOT a directory
    file_path = os.path.join(tmpdir, "google-cloud-sdk")
    with open(file_path, "w") as f:
        f.write("not a directory")

    env = {
        "HOME": tmpdir,
        "ZDOTDIR": tmpdir,
        "ZSH": str(REPO_ROOT),
        "PATH": "/bin:/usr/bin",
    }
    rc, out, err = run(["zsh", "-f", "-c", """
source "$ZSH/plugins/gcloud/gcloud.plugin.zsh"
printf 'SDK=[%s]\\n' "${CLOUDSDK_HOME:-UNSET}"
"""], env=env)
    lines = {l.split("=", 1)[0]: l.split("=", 1)[1].strip("[]").strip()
             for l in out.splitlines() if "=" in l}
    sdk_unset = lines.get("SDK") == "UNSET"
    record("condition_d_directory_guard", "edge", sdk_unset,
           f"SDK={lines.get('SDK')} (regular file rejected by -d check)")
finally:
    shutil.rmtree(tmpdir, ignore_errors=True)

# ─── Case 6 (edge): Condition (( ${+CLOUDSDK_HOME} )) guard prevents errors ──
print("Case 6: condition_plus_guard_sdk_absent")
tmpdir = tempfile.mkdtemp(prefix="omz-gcloud-chk-")
try:
    env = {
        "HOME": tmpdir,
        "ZDOTDIR": tmpdir,
        "ZSH": str(REPO_ROOT),
        "PATH": "/bin:/usr/bin",
    }
    rc, out, err = run(["zsh", "-f", "-c", """
source "$ZSH/plugins/gcloud/gcloud.plugin.zsh"
printf 'RC=%s\\n' "$?"
printf 'SDK=[%s]\\n' "${CLOUDSDK_HOME:-UNSET}"
"""], env=env)
    lines = {l.split("=", 1)[0]: l.split("=", 1)[1].strip("[]").strip()
             for l in out.splitlines() if "=" in l}
    rc_zero = lines.get("RC") == "0"
    sdk_unset = lines.get("SDK") == "UNSET"
    record("condition_plus_guard_sdk_absent", "edge", rc_zero and sdk_unset and not err.strip(),
           f"RC={lines.get('RC')}, SDK={lines.get('SDK')}, stderr_empty={not err.strip()}")
finally:
    shutil.rmtree(tmpdir, ignore_errors=True)

# ─── Case 7 (edge): Mutant rejection verification ────────────────────────────
print("Case 7: mutant_rejection_verification")
tmpdir = tempfile.mkdtemp(prefix="omz-gcloud-chk-")
try:
    # Craft a mutant where -d is replaced with -f
    with open(PLUGIN_FILE, "r") as f:
        original_code = f.read()

    mutant_code = original_code.replace(
        'if [[ -d "${gcloud_sdk_location}" ]]; then',
        'if [[ -f "${gcloud_sdk_location}" ]]; then'
    )
    mutant_file = os.path.join(tmpdir, "mutant_gcloud.plugin.zsh")
    with open(mutant_file, "w") as f:
        f.write(mutant_code)

    # Valid input with regular file: original leaves UNSET, mutant erroneously sets SDK
    fake_sdk_file = os.path.join(tmpdir, "google-cloud-sdk")
    with open(fake_sdk_file, "w") as f:
        f.write("regular file")

    env = {
        "HOME": tmpdir,
        "ZDOTDIR": tmpdir,
        "ZSH": str(REPO_ROOT),
        "PATH": "/bin:/usr/bin",
    }

    # Run original
    _, out_orig, _ = run(["zsh", "-f", "-c", f"""
source {PLUGIN_FILE}
printf 'SDK=[%s]\\n' "${{CLOUDSDK_HOME:-UNSET}}"
"""], env=env)

    # Run mutant
    _, out_mutant, _ = run(["zsh", "-f", "-c", f"""
source {mutant_file}
printf 'SDK=[%s]\\n' "${{CLOUDSDK_HOME:-UNSET}}"
"""], env=env)

    orig_sdk = out_orig.strip()
    mutant_sdk = out_mutant.strip()

    mutant_detected = ("SDK=[UNSET]" in orig_sdk) and ("SDK=[UNSET]" not in mutant_sdk)
    record("mutant_rejection_verification", "edge", mutant_detected,
           f"original='{orig_sdk}', mutant='{mutant_sdk}' (mutant differentiated and rejected)")
finally:
    shutil.rmtree(tmpdir, ignore_errors=True)

# ─── Case 8 (edge): User config isolation ─────────────────────────────────────
print("Case 8: user_config_isolation")
tmpdir = tempfile.mkdtemp(prefix="omz-gcloud-chk-")
try:
    zshrc = os.path.join(tmpdir, ".zshrc")
    with open(zshrc, "w") as f:
        f.write("# sentinel\n")
    mtime_before = os.path.getmtime(zshrc)

    env = {
        "HOME": tmpdir,
        "ZDOTDIR": tmpdir,
        "ZSH": str(REPO_ROOT),
        "PATH": "/bin:/usr/bin",
    }
    run(["zsh", "-f", "-c", 'source "$ZSH/plugins/gcloud/gcloud.plugin.zsh"'], env=env)

    mtime_after = os.path.getmtime(zshrc)
    unchanged = abs(mtime_after - mtime_before) < 0.01

    with open(zshrc) as f:
        content = f.read()
    sentinel_ok = "# sentinel" in content

    record("user_config_isolation", "edge", unchanged and sentinel_ok,
           f"zshrc_unchanged={unchanged}, sentinel_intact={sentinel_ok}")
finally:
    shutil.rmtree(tmpdir, ignore_errors=True)

finalize_and_exit()
