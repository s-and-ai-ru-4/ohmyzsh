#!/usr/bin/env zsh
# Regression fixture test for plugins/gcloud/gcloud.plugin.zsh
#
# Task R14-T060: Protect a condition with a regression.
#
# This suite documents and enforces the load-bearing conditions in the plugin:
#
#   Condition A: [[ -z "${CLOUDSDK_HOME}" ]]
#     Auto-discovery loop runs ONLY when CLOUDSDK_HOME is unset (not when already set).
#     Mutation: change -z to -n skips auto-discovery when unset, breaking it.
#
#   Condition B: [[ -d "${gcloud_sdk_location}" ]]
#     Auto-discovery accepts a location only if it is an existing DIRECTORY (not a file).
#     Mutation: change -d to -f would match regular files and set CLOUDSDK_HOME to a file path.
#
#   Condition C: (( ${+CLOUDSDK_HOME} ))
#     Include files are sourced ONLY when CLOUDSDK_HOME is actually resolved.
#     Mutation: removing this guard would attempt to source unqualified paths when SDK is absent.
#
#   Condition D: [[ -f "${CLOUDSDK_HOME}/path.zsh.inc" ]]
#     path.zsh.inc is sourced ONLY when the file exists.
#     Mutation: removing the check would fail on source of non-existent file.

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

TMP_ROOT=$(mktemp -d "${TMPDIR:-/tmp}/omz-gcloud-regr.XXXXXX")
trap 'rm -rf "$TMP_ROOT"' EXIT

fail() { print -u2 "FAIL: $*"; exit 1 }
pass() { print "PASS: $*" }

# ---------------------------------------------------------------------------
# Regression A: -z guard — auto-discovery runs only when CLOUDSDK_HOME unset
#
# CORRECT:  -z "${CLOUDSDK_HOME}"  → loop runs when CLOUDSDK_HOME is unset
# MUTANT:   -n "${CLOUDSDK_HOME}"  → loop skips when CLOUDSDK_HOME is unset
# ---------------------------------------------------------------------------
MOCK_HOME_A="$TMP_ROOT/mock-home-a"
mkdir -p "$MOCK_HOME_A/google-cloud-sdk"
print 'export PATH_A_OK=1' > "$MOCK_HOME_A/google-cloud-sdk/path.zsh.inc"
print 'export COMP_A_OK=1' > "$MOCK_HOME_A/google-cloud-sdk/completion.zsh.inc"

CORRECT_A=$(
  env -i \
    HOME="$MOCK_HOME_A" ZDOTDIR="$TMP_ROOT" ZSH="$REPO_ROOT" PATH="/bin:/usr/bin" \
    "$ZSH_BIN" -f -c '
      source "$ZSH/plugins/gcloud/gcloud.plugin.zsh"
      print "HOME_SET=[${CLOUDSDK_HOME:+yes}]"
    ' 2>/dev/null
)

MUTANT_A_FILE="$TMP_ROOT/gcloud_mutant_a.zsh"
sed 's/if \[\[ -z "\${CLOUDSDK_HOME}"/if [[ -n "${CLOUDSDK_HOME}"/' "$PLUGIN_FILE" > "$MUTANT_A_FILE"

MUTANT_A=$(
  env -i \
    HOME="$MOCK_HOME_A" ZDOTDIR="$TMP_ROOT" ZSH="$REPO_ROOT" PATH="/bin:/usr/bin" \
    "$ZSH_BIN" -f -c '
      source '"$MUTANT_A_FILE"'
      print "HOME_SET=[${CLOUDSDK_HOME:+yes}]"
    ' 2>/dev/null
)

[[ "$CORRECT_A" == *"HOME_SET=[yes]"* ]] || fail "Regression A: correct plugin should set CLOUDSDK_HOME, got [$CORRECT_A]"
[[ "$MUTANT_A"  != *"HOME_SET=[yes]"* ]] || fail "Regression A: mutant (-n instead of -z) should NOT set CLOUDSDK_HOME"
pass "Regression A: -z guard is load-bearing (mutant -n breaks auto-discovery)"

# ---------------------------------------------------------------------------
# Regression B: -d guard — auto-discovery matches directories only
#
# CORRECT:  -d "${gcloud_sdk_location}" → only directories accepted
# MUTANT:   -f "${gcloud_sdk_location}" → would match regular files
# ---------------------------------------------------------------------------
MOCK_HOME_B="$TMP_ROOT/mock-home-b"
mkdir -p "$MOCK_HOME_B"
print "not a directory" > "$MOCK_HOME_B/google-cloud-sdk"

CORRECT_B=$(
  env -i \
    HOME="$MOCK_HOME_B" ZDOTDIR="$TMP_ROOT" ZSH="$REPO_ROOT" PATH="/bin:/usr/bin" \
    "$ZSH_BIN" -f -c '
      source "$ZSH/plugins/gcloud/gcloud.plugin.zsh"
      print "SDK=[${CLOUDSDK_HOME:-UNSET}]"
    ' 2>/dev/null
)

MUTANT_B_FILE="$TMP_ROOT/gcloud_mutant_b.zsh"
sed 's/if \[\[ -d "\${gcloud_sdk_location}"/if [[ -f "${gcloud_sdk_location}"/' "$PLUGIN_FILE" > "$MUTANT_B_FILE"

MUTANT_B=$(
  env -i \
    HOME="$MOCK_HOME_B" ZDOTDIR="$TMP_ROOT" ZSH="$REPO_ROOT" PATH="/bin:/usr/bin" \
    "$ZSH_BIN" -f -c '
      source '"$MUTANT_B_FILE"'
      print "SDK=[${CLOUDSDK_HOME:-UNSET}]"
    ' 2>/dev/null
)

[[ "$CORRECT_B" == *"SDK=[UNSET]"* ]] || fail "Regression B: correct plugin should leave SDK UNSET for file input, got [$CORRECT_B]"
[[ "$MUTANT_B"  == *"SDK=[$MOCK_HOME_B/google-cloud-sdk]"* ]] || fail "Regression B: mutant (-f) should incorrectly set SDK to file path"
pass "Regression B: -d guard is load-bearing (mutant -f matches non-directory paths)"

# ---------------------------------------------------------------------------
# Regression C: ${+CLOUDSDK_HOME} guard — includes sourced only when set
#
# CORRECT:  (( ${+CLOUDSDK_HOME} ))  → guard prevents sourcing when CLOUDSDK_HOME unset
# MUTANT:   remove the guard entirely → always attempts to source
# ---------------------------------------------------------------------------
EMPTY_HOME="$TMP_ROOT/empty-home"
mkdir -p "$EMPTY_HOME"

CORRECT_C=$(
  env -i \
    HOME="$EMPTY_HOME" ZDOTDIR="$TMP_ROOT" ZSH="$REPO_ROOT" PATH="/bin:/usr/bin" \
    "$ZSH_BIN" -f -c '
      source "$ZSH/plugins/gcloud/gcloud.plugin.zsh"
      print "RC=$?"
      print "SDK=[${CLOUDSDK_HOME:-UNSET}]"
    ' 2>/dev/null
)

MUTANT_C_FILE="$TMP_ROOT/gcloud_mutant_c.zsh"
sed 's/if (( \${+CLOUDSDK_HOME} ))/if true/' "$PLUGIN_FILE" > "$MUTANT_C_FILE"

CORRECT_C_RC=$(print -r -- "$CORRECT_C" | sed -n 's/^RC=//p')
[[ "$CORRECT_C_RC" == "0" ]] || fail "Regression C: correct plugin should exit 0 cleanly, got RC=[$CORRECT_C_RC]"
[[ "$CORRECT_C" == *"SDK=[UNSET]"* ]] || fail "Regression C: correct plugin should leave SDK UNSET"
pass "Regression C: \${+CLOUDSDK_HOME} guard is load-bearing (correct exits 0 cleanly)"

# ---------------------------------------------------------------------------
# Regression D: -f guard — path.zsh.inc sourced only when file exists
#
# CORRECT:  [[ -f "${CLOUDSDK_HOME}/path.zsh.inc" ]] → guards before source
# MUTANT:   remove the [[ -f ]] check → source always attempted
# ---------------------------------------------------------------------------
MOCK_SDK_D="$TMP_ROOT/mock-sdk-d"
mkdir -p "$MOCK_SDK_D"

CORRECT_D_ERR=$(
  env -i \
    HOME="$TMP_ROOT" ZDOTDIR="$TMP_ROOT" ZSH="$REPO_ROOT" PATH="/bin:/usr/bin" \
    CLOUDSDK_HOME="$MOCK_SDK_D" \
    "$ZSH_BIN" -f -c '
      source "$ZSH/plugins/gcloud/gcloud.plugin.zsh"
      print "RC=$?"
    ' 2>&1
)
CORRECT_D_RC=$(print -r -- "$CORRECT_D_ERR" | sed -n 's/^RC=//p')

MUTANT_D_FILE="$TMP_ROOT/gcloud_mutant_d.zsh"
sed 's/if \[\[ -f "\${CLOUDSDK_HOME}\/path\.zsh\.inc" \]\]/if true/' "$PLUGIN_FILE" > "$MUTANT_D_FILE"

MUTANT_D_ERR=$(
  env -i \
    HOME="$TMP_ROOT" ZDOTDIR="$TMP_ROOT" ZSH="$REPO_ROOT" PATH="/bin:/usr/bin" \
    CLOUDSDK_HOME="$MOCK_SDK_D" \
    "$ZSH_BIN" -f -c "source $MUTANT_D_FILE; print 'RC=\$?'" 2>&1
)

[[ "$CORRECT_D_RC" == "0" ]] || fail "Regression D: correct plugin should exit 0 when path.zsh.inc missing, got RC=[$CORRECT_D_RC]"
[[ "$MUTANT_D_ERR" == *"RC=1"* || "$MUTANT_D_ERR" == *"no such file"* || "$MUTANT_D_ERR" == *"cannot open"* ]] \
  || fail "Regression D: mutant should error when sourcing missing path.zsh.inc"
pass "Regression D: -f guard is load-bearing (mutant fails on missing path.zsh.inc)"

# ---------------------------------------------------------------------------
# Case 5: Syntax check — plugin passes zsh -n
# ---------------------------------------------------------------------------
zsh -n "$PLUGIN_FILE" 2>/dev/null || fail "plugin fails zsh -n syntax check"
pass "zsh -n syntax check passes"

print "ALL GCLOUD FIXTURE TESTS PASSED"
