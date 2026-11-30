#!/usr/bin/env zsh
# Deterministic, isolated fixture test for plugins/history/history.plugin.zsh
# Covers:
#   - Alias definitions: h, hl, hs, hsi are present and correct
#   - h alias: invokes `history` and returns its output
#   - hs alias: pipes history output through grep (pattern match works)
#   - hsi alias: case-insensitive search (grep -i, matches uppercase input)
#   - hl alias: pipes history output through less (output preserved)
#   - Edge: hs with no match exits non-zero (grep exits 1 on no match)
#   - Edge: plugin source does not modify HISTFILE or HISTSIZE

emulate -L zsh
setopt nounset pipefail

SCRIPT_DIR=${0:A:h}
REPO_ROOT=${ZSH:-${SCRIPT_DIR:h:h}}
PLUGIN_FILE="$REPO_ROOT/plugins/history/history.plugin.zsh"
ZSH_BIN="${commands[zsh]:-zsh}"

if [[ ! -f "$PLUGIN_FILE" ]]; then
  print -u2 "ERROR: plugin file not found at $PLUGIN_FILE"
  exit 1
fi

TMP_ROOT=$(mktemp -d "${TMPDIR:-/tmp}/omz-history-test.XXXXXX")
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

# ---------------------------------------------------------------------------
# Build stub binaries
# - `history`: outputs a known, fixed history list (overrides zsh builtin via
#   `disable history` inside each test subshell)
# - `less`: cat passthrough (non-interactive)
# - `grep`: real system grep symlinked into stub PATH
# ---------------------------------------------------------------------------
STUB_BIN="$TMP_ROOT/stub-bin"
mkdir -p "$STUB_BIN"

cat > "$STUB_BIN/history" << 'STUB'
#!/bin/sh
printf '  1  git commit -m "first"\n'
printf '  2  git push origin main\n'
printf '  3  docker build .\n'
printf '  4  git status\n'
printf '  5  npm install\n'
STUB
chmod +x "$STUB_BIN/history"

cat > "$STUB_BIN/less" << 'STUB'
#!/bin/sh
# passthrough — avoids blocking on a terminal
cat
STUB
chmod +x "$STUB_BIN/less"

# Use real grep from system
if [[ -x /usr/bin/grep ]]; then
  ln -sf /usr/bin/grep "$STUB_BIN/grep"
elif [[ -x /bin/grep ]]; then
  ln -sf /bin/grep "$STUB_BIN/grep"
fi

# ---------------------------------------------------------------------------
# Helper: run a snippet in an isolated subshell with stub PATH and env-i
# The subshell disables the `history` builtin so the stub binary takes over.
# ---------------------------------------------------------------------------
run_isolated() {
  local script="$1"
  env -i \
    HOME="$TMP_ROOT" \
    ZDOTDIR="$TMP_ROOT" \
    ZSH="$REPO_ROOT" \
    PATH="$STUB_BIN:/bin:/usr/bin" \
    "$ZSH_BIN" -f -c "
      disable history
      source \"\$ZSH/plugins/history/history.plugin.zsh\"
      $script
    " 2>&1
}

# ---------------------------------------------------------------------------
# Case 1: Alias definitions — h, hl, hs, hsi all defined with correct values
# ---------------------------------------------------------------------------
ALIAS_OUT=$(run_isolated '
  print "H=[${aliases[h]}]"
  print "HL=[${aliases[hl]}]"
  print "HS=[${aliases[hs]}]"
  print "HSI=[${aliases[hsi]}]"
')

assert_eq "h alias value"   "H=[history]"             "$(print -r -- "$ALIAS_OUT" | grep '^H=')"
assert_eq "hl alias value"  "HL=[history | less]"     "$(print -r -- "$ALIAS_OUT" | grep '^HL=')"
assert_eq "hs alias value"  "HS=[history | grep]"     "$(print -r -- "$ALIAS_OUT" | grep '^HS=')"
assert_eq "hsi alias value" "HSI=[history | grep -i]" "$(print -r -- "$ALIAS_OUT" | grep '^HSI=')"

# ---------------------------------------------------------------------------
# Case 2: h alias — invokes stub history, returns its output
# ---------------------------------------------------------------------------
H_OUT=$(run_isolated 'eval "${aliases[h]}"')
[[ "$H_OUT" == *"git commit"*  ]] || fail "h: stub history output missing 'git commit'"
[[ "$H_OUT" == *"docker build"* ]] || fail "h: stub history output missing 'docker build'"
print "PASS: h alias invokes history and returns output"

# ---------------------------------------------------------------------------
# Case 3: hs alias — filters history output with grep (pattern match)
# ---------------------------------------------------------------------------
HS_OUT=$(run_isolated 'eval "${aliases[hs]} git"')
[[ "$HS_OUT" == *"git commit"*     ]] || fail "hs: expected 'git commit' in output"
[[ "$HS_OUT" == *"git push"*       ]] || fail "hs: expected 'git push' in output"
[[ "$HS_OUT" == *"git status"*     ]] || fail "hs: expected 'git status' in output"
[[ "$HS_OUT" != *"docker build"*   ]] || fail "hs: 'docker build' should be filtered out"
[[ "$HS_OUT" != *"npm install"*    ]] || fail "hs: 'npm install' should be filtered out"
print "PASS: hs alias filters history output with grep"

# ---------------------------------------------------------------------------
# Case 4: hsi alias — case-insensitive grep (uppercase pattern matches lowercase)
# ---------------------------------------------------------------------------
HSI_OUT=$(run_isolated 'eval "${aliases[hsi]} GIT"')
[[ "$HSI_OUT" == *"git commit"* ]] || fail "hsi: case-insensitive search missed 'git commit'"
[[ "$HSI_OUT" == *"git push"*   ]] || fail "hsi: case-insensitive search missed 'git push'"
[[ "$HSI_OUT" == *"git status"* ]] || fail "hsi: case-insensitive search missed 'git status'"
[[ "$HSI_OUT" != *"docker"*     ]] || fail "hsi: 'docker' should be filtered out"
print "PASS: hsi alias performs case-insensitive grep"

# ---------------------------------------------------------------------------
# Case 5: hl alias — pipes history through less (passthrough cat stub)
# ---------------------------------------------------------------------------
HL_OUT=$(run_isolated 'eval "${aliases[hl]}"')
[[ "$HL_OUT" == *"git commit"*  ]] || fail "hl: stub history output not piped through less"
[[ "$HL_OUT" == *"docker build"* ]] || fail "hl: docker line missing from hl output"
print "PASS: hl alias pipes history output through less"

# ---------------------------------------------------------------------------
# Case 6: Edge — hs with no match exits non-zero (grep returns 1)
# ---------------------------------------------------------------------------
HS_NOMATCH=$(run_isolated '
  eval "${aliases[hs]} NOMATCH_XYZ_UNLIKELY_12345"
  print "RC=$?"
')
HS_RC=$(print -r -- "$HS_NOMATCH" | grep '^RC=')
assert_eq "hs no-match exit status" "RC=1" "$HS_RC"

# ---------------------------------------------------------------------------
# Case 7: Edge — plugin source does not alter HISTFILE or HISTSIZE
# ---------------------------------------------------------------------------
HIST_STATE=$(
  env -i \
    HOME="$TMP_ROOT" \
    ZDOTDIR="$TMP_ROOT" \
    ZSH="$REPO_ROOT" \
    PATH="$STUB_BIN:/bin:/usr/bin" \
    HISTFILE="/tmp/sentinel_histfile_xyz" \
    HISTSIZE="9999" \
    "$ZSH_BIN" -f -c '
      disable history
      source "$ZSH/plugins/history/history.plugin.zsh"
      print "HISTFILE=[$HISTFILE]"
      print "HISTSIZE=[$HISTSIZE]"
    '
)

assert_eq "HISTFILE unchanged" "HISTFILE=[/tmp/sentinel_histfile_xyz]" \
  "$(print -r -- "$HIST_STATE" | grep '^HISTFILE=')"
assert_eq "HISTSIZE unchanged" "HISTSIZE=[9999]" \
  "$(print -r -- "$HIST_STATE" | grep '^HISTSIZE=')"

print "ALL HISTORY FIXTURE TESTS PASSED"
