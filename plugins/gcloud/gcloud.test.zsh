#!/usr/bin/env zsh
# Deterministic, isolated fixture test for plugins/gcloud/gcloud.plugin.zsh
# Covers:
#   - Failure branch 1: Non-existent CLOUDSDK_HOME directory (exit status 1 + actionable stderr diagnostic)
#   - Failure branch 2: Unreadable path.zsh.inc file (exit status 126 + chmod +r diagnostic)
#   - Recovery: Corrected invocation succeeds with exit status 0, exports CLOUDSDK_HOME, and loads completion
#   - Auto-detection branch: Discovers SDK in standard location when CLOUDSDK_HOME is unset
#   - Clean absence branch: Returns 0 cleanly when no SDK is present

emulate -L zsh
setopt nounset pipefail

SCRIPT_DIR=${0:A:h}
REPO_ROOT=${ZSH:-${SCRIPT_DIR:h:h}}
PLUGIN_FILE="$REPO_ROOT/plugins/gcloud/gcloud.plugin.zsh"
ZSH_BIN="${commands[zsh]:-zsh}"

if [[ ! -f "$PLUGIN_FILE" ]]; then
  print -u2 "ERROR: plugin file not found at $PLUGIN_FILE"
  exit 1
fi

TMP_ROOT=$(mktemp -d "${TMPDIR:-/tmp}/omz-gcloud-test.XXXXXX")
trap 'rm -rf "$TMP_ROOT"' EXIT

fail() {
  print -u2 "FAIL: $*"
  exit 1
}

assert_eq() {
  local label="$1" expected="$2" actual="$3"
  if [[ "$expected" != "$actual" ]]; then
    fail "$label: expected=[$expected] actual=[$actual]"
  fi
  print "PASS: $label"
}

CLEAN_BIN="$TMP_ROOT/clean-bin"
mkdir -p "$CLEAN_BIN"
for util in mkdir rm cat sed grep chmod mktemp env cp mv; do
  if (( $+commands[$util] )); then
    ln -s "$commands[$util]" "$CLEAN_BIN/$util"
  fi
done

# ---------------------------------------------------------------------------
# Case 1: Failure Branch 1 - Non-existent CLOUDSDK_HOME directory (exit 1)
# Note: 'return' in a sourced file sets $? but doesn't exit the outer shell.
# We capture $? by wrapping the source in a named function so the return
# value is correctly propagated to the caller.
# ---------------------------------------------------------------------------
FAIL1_RESULT=$(
  env -i \
    HOME="$TMP_ROOT" \
    ZDOTDIR="$TMP_ROOT" \
    ZSH="$REPO_ROOT" \
    PATH="$CLEAN_BIN:/bin:/usr/bin" \
    CLOUDSDK_HOME="/nonexistent/gcloud-sdk-path" \
    "$ZSH_BIN" -f -c '
      _load() { source "$ZSH/plugins/gcloud/gcloud.plugin.zsh"; }
      _load 2>/tmp/_gcloud_test_stderr
      print -r -- "RC=$?"
      cat /tmp/_gcloud_test_stderr
    '
)

[[ "$FAIL1_RESULT" == *"gcloud plugin: CLOUDSDK_HOME is set to '/nonexistent/gcloud-sdk-path', but the directory does not exist"* ]] \
  || fail "missing non-existent directory diagnostic"
print "PASS: non-existent CLOUDSDK_HOME diagnostic verified"

FAIL1_RC=$(print -r -- "$FAIL1_RESULT" | sed -n 's/^RC=//p')
assert_eq "non-existent CLOUDSDK_HOME exit status" "1" "$FAIL1_RC"

# ---------------------------------------------------------------------------
# Case 2: Failure Branch 2 - Unreadable path.zsh.inc file (exit 126)
# ---------------------------------------------------------------------------
MOCK_SDK="$TMP_ROOT/mock-sdk"
mkdir -p "$MOCK_SDK"
print 'export MOCK_PATH_LOADED=1' > "$MOCK_SDK/path.zsh.inc"
print 'export MOCK_COMP_LOADED=1' > "$MOCK_SDK/completion.zsh.inc"
chmod 000 "$MOCK_SDK/path.zsh.inc"

FAIL2_RESULT=$(
  env -i \
    HOME="$TMP_ROOT" \
    ZDOTDIR="$TMP_ROOT" \
    ZSH="$REPO_ROOT" \
    PATH="$CLEAN_BIN:/bin:/usr/bin" \
    CLOUDSDK_HOME="$MOCK_SDK" \
    "$ZSH_BIN" -f -c '
      _load() { source "$ZSH/plugins/gcloud/gcloud.plugin.zsh"; }
      _load 2>/tmp/_gcloud_test_stderr
      print -r -- "RC=$?"
      cat /tmp/_gcloud_test_stderr
    '
)

[[ "$FAIL2_RESULT" == *"exists but is not readable. Run 'chmod +r"* ]] || fail "missing unreadable file diagnostic"
print "PASS: unreadable SDK file diagnostic verified"

FAIL2_RC=$(print -r -- "$FAIL2_RESULT" | sed -n 's/^RC=//p')
assert_eq "unreadable SDK file exit status" "126" "$FAIL2_RC"

# ---------------------------------------------------------------------------
# Case 3: Recovery - Corrected invocation succeeds (exit 0)
# ---------------------------------------------------------------------------
chmod 644 "$MOCK_SDK/path.zsh.inc"

ZDOT_OK="$TMP_ROOT/zdot-ok"
mkdir -p "$ZDOT_OK"

OK_OUT=$(
  env -i \
    HOME="$ZDOT_OK" \
    ZDOTDIR="$ZDOT_OK" \
    ZSH="$REPO_ROOT" \
    PATH="$CLEAN_BIN:/bin:/usr/bin" \
    CLOUDSDK_HOME="$MOCK_SDK" \
    "$ZSH_BIN" -f -c '
      _load() { source "$ZSH/plugins/gcloud/gcloud.plugin.zsh"; }
      _load
      print "RC=$?"
      print "SDK_HOME=[$CLOUDSDK_HOME]"
      print "PATH_OK=[${MOCK_PATH_LOADED:-0}]"
      print "COMP_OK=[${MOCK_COMP_LOADED:-0}]"
    '
)

assert_eq "corrected invocation exit status" "0" "$(print -r -- "$OK_OUT" | sed -n 's/^RC=//p')"
assert_eq "CLOUDSDK_HOME exported correctly" "[$MOCK_SDK]" "$(print -r -- "$OK_OUT" | sed -n 's/^SDK_HOME=//p')"
assert_eq "path.zsh.inc sourced" "[1]" "$(print -r -- "$OK_OUT" | sed -n 's/^PATH_OK=//p')"
assert_eq "completion.zsh.inc sourced" "[1]" "$(print -r -- "$OK_OUT" | sed -n 's/^COMP_OK=//p')"

# ---------------------------------------------------------------------------
# Case 4: Auto-discovery in standard search location ($HOME/google-cloud-sdk)
# ---------------------------------------------------------------------------
MOCK_HOME="$TMP_ROOT/mock-home"
mkdir -p "$MOCK_HOME/google-cloud-sdk"
print 'export AUTO_PATH_LOADED=1' > "$MOCK_HOME/google-cloud-sdk/path.zsh.inc"
print 'export AUTO_COMP_LOADED=1' > "$MOCK_HOME/google-cloud-sdk/completion.zsh.inc"

AUTO_OUT=$(
  env -i \
    HOME="$MOCK_HOME" \
    ZDOTDIR="$MOCK_HOME" \
    ZSH="$REPO_ROOT" \
    PATH="$CLEAN_BIN:/bin:/usr/bin" \
    "$ZSH_BIN" -f -c '
      source "$ZSH/plugins/gcloud/gcloud.plugin.zsh"
      print "AUTO_RC=$?"
      print "AUTO_HOME=[$CLOUDSDK_HOME]"
      print "AUTO_PATH=[${AUTO_PATH_LOADED:-0}]"
      print "AUTO_COMP=[${AUTO_COMP_LOADED:-0}]"
    '
)

assert_eq "auto-discovery exit status" "0" "$(print -r -- "$AUTO_OUT" | sed -n 's/^AUTO_RC=//p')"
assert_eq "auto-discovery CLOUDSDK_HOME" "[$MOCK_HOME/google-cloud-sdk]" "$(print -r -- "$AUTO_OUT" | sed -n 's/^AUTO_HOME=//p')"
assert_eq "auto-discovery path sourced" "[1]" "$(print -r -- "$AUTO_OUT" | sed -n 's/^AUTO_PATH=//p')"
assert_eq "auto-discovery completion sourced" "[1]" "$(print -r -- "$AUTO_OUT" | sed -n 's/^AUTO_COMP=//p')"

# ---------------------------------------------------------------------------
# Case 5: Clean absence (no SDK found, CLOUDSDK_HOME unset)
# ---------------------------------------------------------------------------
EMPTY_HOME="$TMP_ROOT/empty-home"
mkdir -p "$EMPTY_HOME"

ABSENT_OUT=$(
  env -i \
    HOME="$EMPTY_HOME" \
    ZDOTDIR="$EMPTY_HOME" \
    ZSH="$REPO_ROOT" \
    PATH="$CLEAN_BIN:/bin:/usr/bin" \
    "$ZSH_BIN" -f -c '
      source "$ZSH/plugins/gcloud/gcloud.plugin.zsh"
      print "ABSENT_RC=$?"
      print "ABSENT_HOME=[${CLOUDSDK_HOME:-UNSET}]"
    '
)

assert_eq "clean absence returns 0" "0" "$(print -r -- "$ABSENT_OUT" | sed -n 's/^ABSENT_RC=//p')"
assert_eq "clean absence leaves CLOUDSDK_HOME unset" "[UNSET]" "$(print -r -- "$ABSENT_OUT" | sed -n 's/^ABSENT_HOME=//p')"

print "ALL GCLOUD FIXTURE TESTS PASSED"
