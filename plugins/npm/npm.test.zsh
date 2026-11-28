#!/usr/bin/env zsh
# Deterministic, isolated characterization & fixture test for plugins/npm/npm.plugin.zsh
# Covers:
#   - Entry points: npmg -> "npm i -g ", npmS -> "npm i -S ", npmD -> "npm i -D "
#   - Argument quoting preservation with a stubbed `npm` command
#   - Characterization of `npm_toggle_install_uninstall` across all 4 transitions + fallback
#   - Completion registration with stubbed `npm` vs. missing-dependency branch when `npm` is absent

emulate -L zsh
setopt errexit nounset pipefail

SCRIPT_DIR=${0:A:h}
REPO_ROOT=${ZSH:-${SCRIPT_DIR:h:h}}
PLUGIN_FILE="$REPO_ROOT/plugins/npm/npm.plugin.zsh"
ZSH_BIN="${commands[zsh]:-zsh}"

if [[ ! -f "$PLUGIN_FILE" ]]; then
  print -u2 "ERROR: plugin file not found at $PLUGIN_FILE"
  exit 1
fi

TMP_ROOT=$(mktemp -d "${TMPDIR:-/tmp}/omz-npm-test.XXXXXX")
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
for util in mkdir rm cat; do
  if (( $+commands[$util] )); then
    ln -s "$commands[$util]" "$CLEAN_BIN/$util"
  fi
done

# ---------------------------------------------------------------------------
# Case 1: Success path with stubbed `npm` in temporary PATH and ZDOTDIR
# ---------------------------------------------------------------------------
STUB_BIN="$TMP_ROOT/stub-bin"
mkdir -p "$STUB_BIN"
ARGV_LOG="$TMP_ROOT/npm-argv.log"

cat > "$STUB_BIN/npm" <<'EOF'
#!/bin/sh
if [ -n "${NPM_STUB_LOG:-}" ]; then
  printf 'CALL\n' >> "$NPM_STUB_LOG"
  for arg in "$@"; do
    printf 'ARG:%s\n' "$arg" >> "$NPM_STUB_LOG"
  done
  printf 'END\n' >> "$NPM_STUB_LOG"
fi
exit 0
EOF
chmod +x "$STUB_BIN/npm"

ZDOT_OK="$TMP_ROOT/zdot-ok"
CACHE_OK="$TMP_ROOT/cache-ok"
WORK_OK="$TMP_ROOT/work-ok"
mkdir -p "$ZDOT_OK" "$CACHE_OK" "$WORK_OK"
# Pre-create stale npm_completion cache file to verify cleanup on load
print "stale" > "$CACHE_OK/npm_completion"

cat > "$ZDOT_OK/.zshrc" <<'EOF'
setopt aliases
autoload -Uz compinit
compinit -i -d "$ZDOTDIR/.zcompdump"
source "$ZSH/plugins/npm/npm.plugin.zsh"

print "ALIAS_NPMG=[${aliases[npmg]}]"
print "ALIAS_NPMS=[${aliases[npmS]}]"
print "ALIAS_NPMD=[${aliases[npmD]}]"
print "COMP_NPM=${_comps[npm]:-UNSET}"
[[ -e "$ZSH_CACHE_DIR/npm_completion" ]] && print "STALE_CACHE=EXISTS" || print "STALE_CACHE=REMOVED"

# Exercise entry points with quoted arguments containing spaces
npmg "my cli tool" --tag "next release"
npmS "@scope/my pkg"
npmD "eslint plugin" --save-exact

# Characterization of npm_toggle_install_uninstall
BUFFER="npm install lodash"; CURSOR=0; npm_toggle_install_uninstall
print "TOGGLE_INSTALL=${BUFFER}|${CURSOR}"

BUFFER="npm uninstall lodash"; CURSOR=0; npm_toggle_install_uninstall
print "TOGGLE_UNINSTALL=${BUFFER}|${CURSOR}"

BUFFER="npm i lodash"; CURSOR=0; npm_toggle_install_uninstall
print "TOGGLE_I=${BUFFER}|${CURSOR}"

BUFFER="npm un lodash"; CURSOR=0; npm_toggle_install_uninstall
print "TOGGLE_UN=${BUFFER}|${CURSOR}"

BUFFER="echo hello"; CURSOR=3; npm_toggle_install_uninstall
print "TOGGLE_FALLBACK=${BUFFER}|${CURSOR}"
EOF

OK_OUT=$(
  cd "$WORK_OK" && \
  env -i \
    HOME="$ZDOT_OK" \
    ZDOTDIR="$ZDOT_OK" \
    ZSH="$REPO_ROOT" \
    ZSH_CACHE_DIR="$CACHE_OK" \
    PATH="$STUB_BIN:$CLEAN_BIN" \
    NPM_STUB_LOG="$ARGV_LOG" \
    "$ZSH_BIN" -f -c 'source "$ZDOTDIR/.zshrc"'
)

assert_eq "npmg alias expansion" "[npm i -g ]" "$(print -r -- "$OK_OUT" | sed -n 's/^ALIAS_NPMG=//p')"
assert_eq "npmS alias expansion" "[npm i -S ]" "$(print -r -- "$OK_OUT" | sed -n 's/^ALIAS_NPMS=//p')"
assert_eq "npmD alias expansion" "[npm i -D ]" "$(print -r -- "$OK_OUT" | sed -n 's/^ALIAS_NPMD=//p')"
assert_eq "_comps[npm] binding" "_npm_completion" "$(print -r -- "$OK_OUT" | sed -n 's/^COMP_NPM=//p')"
assert_eq "stale npm_completion removed" "REMOVED" "$(print -r -- "$OK_OUT" | sed -n 's/^STALE_CACHE=//p')"

assert_eq "toggle install -> uninstall" "npm uninstall lodash|2" "$(print -r -- "$OK_OUT" | sed -n 's/^TOGGLE_INSTALL=//p')"
assert_eq "toggle uninstall -> install" "npm install lodash|2" "$(print -r -- "$OK_OUT" | sed -n 's/^TOGGLE_UNINSTALL=//p')"
assert_eq "toggle i -> uninstall" "npm uninstall lodash|8" "$(print -r -- "$OK_OUT" | sed -n 's/^TOGGLE_I=//p')"
assert_eq "toggle un -> install" "npm install lodash|5" "$(print -r -- "$OK_OUT" | sed -n 's/^TOGGLE_UN=//p')"
assert_eq "toggle fallback -> npm install" "npm install|11" "$(print -r -- "$OK_OUT" | sed -n 's/^TOGGLE_FALLBACK=//p')"

grep -qxF 'ARG:my cli tool' "$ARGV_LOG" || fail "missing quoted my cli tool arg"
grep -qxF 'ARG:next release' "$ARGV_LOG" || fail "missing quoted next release arg"
grep -qxF 'ARG:@scope/my pkg' "$ARGV_LOG" || fail "missing quoted @scope/my pkg arg"
grep -qxF 'ARG:eslint plugin' "$ARGV_LOG" || fail "missing quoted eslint plugin arg"
print "PASS: quoted argv preservation for npmg, npmS, npmD"

# ---------------------------------------------------------------------------
# Case 2: Missing-dependency branch (`npm` absent from PATH)
# ---------------------------------------------------------------------------
ZDOT_MISS="$TMP_ROOT/zdot-miss"
CACHE_MISS="$TMP_ROOT/cache-miss"
WORK_MISS="$TMP_ROOT/work-miss"
mkdir -p "$ZDOT_MISS" "$CACHE_MISS" "$WORK_MISS"

cat > "$ZDOT_MISS/.zshrc" <<'EOF'
setopt aliases
autoload -Uz compinit
compinit -i -d "$ZDOTDIR/.zcompdump"
source "$ZSH/plugins/npm/npm.plugin.zsh"

print "MISS_FN_NPM_COMP=$+functions[_npm_completion]"
set +e
npmg "lodash" >/dev/null 2>&1
print "MISS_NPMG_RC=$?"
EOF

MISS_OUT=$(
  cd "$WORK_MISS" && \
  env -i \
    HOME="$ZDOT_MISS" \
    ZDOTDIR="$ZDOT_MISS" \
    ZSH="$REPO_ROOT" \
    ZSH_CACHE_DIR="$CACHE_MISS" \
    PATH="$CLEAN_BIN" \
    "$ZSH_BIN" -f -c 'source "$ZDOTDIR/.zshrc"'
)

assert_eq "missing npm skips _npm_completion" "0" "$(print -r -- "$MISS_OUT" | sed -n 's/^MISS_FN_NPM_COMP=//p')"
assert_eq "missing npm npmg exits 127" "127" "$(print -r -- "$MISS_OUT" | sed -n 's/^MISS_NPMG_RC=//p')"

print "ALL NPM FIXTURE TESTS PASSED"
