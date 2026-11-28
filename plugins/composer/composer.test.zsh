#!/usr/bin/env zsh
# Repeatable, self-cleaning test entry point for plugins/composer/composer.plugin.zsh
# Runs independently of PHP, Composer, Packagist, or network services.
# Covers:
#   - Native syntax check (`zsh -n`)
#   - Entry points: c -> composer, ccp -> composer create-project, cdo -> composer dump-autoload -o
#   - Argument quoting preservation with a stubbed `composer` command
#   - Global bin-dir PATH integration via stubbed `composer global config bin-dir --absolute`
#   - Missing-dependency branch (`composer` absent from PATH -> exit 127)
#   - Automatic cleanup of all temporary directories via EXIT/INT/TERM trap

emulate -L zsh
setopt errexit nounset pipefail

SCRIPT_DIR=${0:A:h}
REPO_ROOT=${ZSH:-${SCRIPT_DIR:h:h}}
PLUGIN_FILE="$REPO_ROOT/plugins/composer/composer.plugin.zsh"
ZSH_BIN="${commands[zsh]:-zsh}"

if [[ ! -f "$PLUGIN_FILE" ]]; then
  print -u2 "ERROR: plugin file not found at $PLUGIN_FILE"
  exit 1
fi

TMP_ROOT=$(mktemp -d "${TMPDIR:-/tmp}/omz-composer-test.XXXXXX")
trap 'rm -rf "$TMP_ROOT"' EXIT INT TERM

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

# 0. Native syntax check
"$ZSH_BIN" -n "$PLUGIN_FILE" || fail "zsh -n failed on $PLUGIN_FILE"
print "PASS: zsh -n syntax check"

CLEAN_BIN="$TMP_ROOT/clean-bin"
mkdir -p "$CLEAN_BIN"
for util in mkdir rm cat sed grep; do
  if (( $+commands[$util] )); then
    ln -s "$commands[$util]" "$CLEAN_BIN/$util"
  fi
done

# ---------------------------------------------------------------------------
# Case 1: Success path with stubbed `composer` in temporary PATH and ZDOTDIR
# ---------------------------------------------------------------------------
STUB_BIN="$TMP_ROOT/stub-bin"
FAKE_GLOBAL_BIN="$TMP_ROOT/fake-composer-global-bin"
mkdir -p "$STUB_BIN" "$FAKE_GLOBAL_BIN"
ARGV_LOG="$TMP_ROOT/composer-argv.log"

cat > "$STUB_BIN/composer" <<'EOF'
#!/bin/sh
if [ -n "${COMPOSER_STUB_LOG:-}" ]; then
  printf 'CALL\n' >> "$COMPOSER_STUB_LOG"
  for arg in "$@"; do
    printf 'ARG:%s\n' "$arg" >> "$COMPOSER_STUB_LOG"
  done
  printf 'END\n' >> "$COMPOSER_STUB_LOG"
fi
if [ "${1:-}" = "global" ] && [ "${2:-}" = "config" ] && [ "${3:-}" = "bin-dir" ]; then
  printf '%s\n' "${COMPOSER_STUB_GLOBAL_BIN:-}"
fi
exit 0
EOF
chmod +x "$STUB_BIN/composer"

ZDOT_OK="$TMP_ROOT/zdot-ok"
CACHE_OK="$TMP_ROOT/cache-ok"
WORK_OK="$TMP_ROOT/work-ok"
mkdir -p "$ZDOT_OK" "$CACHE_OK" "$WORK_OK"

cat > "$ZDOT_OK/.zshrc" <<'EOF'
setopt aliases
autoload -Uz is-at-least compinit
compinit -i -d "$ZDOTDIR/.zcompdump"
zstyle ':completion:*' use-cache on
zstyle ':completion:*' cache-path "$ZSH_CACHE_DIR"

source "$ZSH/plugins/composer/composer.plugin.zsh"

print "ALIAS_C=${aliases[c]}"
print "ALIAS_CCP=${aliases[ccp]}"
print "ALIAS_CDO=${aliases[cdo]}"
print "PATH_AFTER=$PATH"

# Exercise named entry points with quoted arguments containing spaces
c --working-dir="my project" status
ccp "laravel/laravel" "my blog app"
cdo --no-dev
EOF

OK_OUT=$(
  cd "$WORK_OK" && \
  env -i \
    HOME="$ZDOT_OK" \
    ZDOTDIR="$ZDOT_OK" \
    ZSH="$REPO_ROOT" \
    ZSH_CACHE_DIR="$CACHE_OK" \
    PATH="$STUB_BIN:$CLEAN_BIN" \
    COMPOSER_STUB_LOG="$ARGV_LOG" \
    COMPOSER_STUB_GLOBAL_BIN="$FAKE_GLOBAL_BIN" \
    "$ZSH_BIN" -f -c 'source "$ZDOTDIR/.zshrc"'
)

assert_eq "c alias expansion" "composer" "$(print -r -- "$OK_OUT" | sed -n 's/^ALIAS_C=//p')"
assert_eq "ccp alias expansion" "composer create-project" "$(print -r -- "$OK_OUT" | sed -n 's/^ALIAS_CCP=//p')"
assert_eq "cdo alias expansion" "composer dump-autoload -o" "$(print -r -- "$OK_OUT" | sed -n 's/^ALIAS_CDO=//p')"
print -r -- "$OK_OUT" | grep -qF "$FAKE_GLOBAL_BIN" || fail "PATH missing stubbed composer global bin-dir"
print "PASS: PATH includes stubbed composer global bin-dir"

grep -qxF 'ARG:--working-dir=my project' "$ARGV_LOG" || fail "missing quoted --working-dir arg"
grep -qxF 'ARG:create-project' "$ARGV_LOG" || fail "missing create-project arg"
grep -qxF 'ARG:my blog app' "$ARGV_LOG" || fail "missing quoted my blog app arg"
grep -qxF 'ARG:dump-autoload' "$ARGV_LOG" || fail "missing dump-autoload arg"
grep -qxF 'ARG:-o' "$ARGV_LOG" || fail "missing -o arg"
print "PASS: quoted argv preservation for c, ccp, cdo"

# ---------------------------------------------------------------------------
# Case 2: Missing-dependency branch (`composer` absent from PATH)
# ---------------------------------------------------------------------------
ZDOT_MISS="$TMP_ROOT/zdot-miss"
CACHE_MISS="$TMP_ROOT/cache-miss"
WORK_MISS="$TMP_ROOT/work-miss"
mkdir -p "$ZDOT_MISS" "$CACHE_MISS" "$WORK_MISS"

cat > "$ZDOT_MISS/.zshrc" <<'EOF'
setopt aliases
autoload -Uz is-at-least compinit
compinit -i -d "$ZDOTDIR/.zcompdump"
source "$ZSH/plugins/composer/composer.plugin.zsh"

print "MISS_SOURCE_OK=1"
set +e
c --version >/dev/null 2>&1
print "MISS_C_RC=$?"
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

assert_eq "missing composer sources cleanly" "1" "$(print -r -- "$MISS_OUT" | sed -n 's/^MISS_SOURCE_OK=//p')"
assert_eq "missing composer c exits 127" "127" "$(print -r -- "$MISS_OUT" | sed -n 's/^MISS_C_RC=//p')"

print "ALL COMPOSER FIXTURE TESTS PASSED"
