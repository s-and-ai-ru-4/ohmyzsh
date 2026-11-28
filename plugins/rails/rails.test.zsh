#!/usr/bin/env zsh
# Deterministic, isolated fixture test for plugins/rails/rails.plugin.zsh
# Covers:
#   - Entry points: rails -> _rails_command, rake -> _rake_command, devlog -> tail -f log/development.log
#   - Failure branch: non-executable bin/rails exits 126 with diagnostic, then succeeds after chmod +x
#   - Argument quoting preservation across bin/rails, bin/rake, and stubbed tail (devlog)
#   - Missing-dependency branch when rails is absent from bin/, script/, and PATH (exit 127 + diagnostic)

emulate -L zsh
setopt errexit nounset pipefail

SCRIPT_DIR=${0:A:h}
REPO_ROOT=${ZSH:-${SCRIPT_DIR:h:h}}
PLUGIN_FILE="$REPO_ROOT/plugins/rails/rails.plugin.zsh"
ZSH_BIN="${commands[zsh]:-zsh}"

if [[ ! -f "$PLUGIN_FILE" ]]; then
  print -u2 "ERROR: plugin file not found at $PLUGIN_FILE"
  exit 1
fi

TMP_ROOT=$(mktemp -d "${TMPDIR:-/tmp}/omz-rails-test.XXXXXX")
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
for util in mkdir rm cat sed grep chmod; do
  if (( $+commands[$util] )); then
    ln -s "$commands[$util]" "$CLEAN_BIN/$util"
  fi
done

STUB_BIN="$TMP_ROOT/stub-bin"
mkdir -p "$STUB_BIN"
ARGV_LOG="$TMP_ROOT/rails-argv.log"

cat > "$STUB_BIN/tail" <<'EOF'
#!/bin/sh
if [ -n "${RAILS_STUB_LOG:-}" ]; then
  printf 'CMD:tail\n' >> "$RAILS_STUB_LOG"
  for arg in "$@"; do
    printf 'ARG:%s\n' "$arg" >> "$RAILS_STUB_LOG"
  done
fi
exit 0
EOF
chmod +x "$STUB_BIN/tail"

# ---------------------------------------------------------------------------
# Case 1: Failure branch (non-executable bin/rails -> 126 + diagnostic) then recovery
# ---------------------------------------------------------------------------
ZDOT_APP="$TMP_ROOT/zdot-app"
WORK_APP="$TMP_ROOT/work-app"
mkdir -p "$ZDOT_APP" "$WORK_APP/bin" "$WORK_APP/log"
print "boot ok" > "$WORK_APP/log/development.log"

cat > "$WORK_APP/bin/rails" <<'EOF'
#!/bin/sh
if [ -n "${RAILS_STUB_LOG:-}" ]; then
  printf 'CMD:bin/rails\n' >> "$RAILS_STUB_LOG"
  for arg in "$@"; do
    printf 'ARG:%s\n' "$arg" >> "$RAILS_STUB_LOG"
  done
fi
exit 0
EOF
chmod 644 "$WORK_APP/bin/rails"

cat > "$WORK_APP/bin/rake" <<'EOF'
#!/bin/sh
if [ -n "${RAILS_STUB_LOG:-}" ]; then
  printf 'CMD:bin/rake\n' >> "$RAILS_STUB_LOG"
  for arg in "$@"; do
    printf 'ARG:%s\n' "$arg" >> "$RAILS_STUB_LOG"
  done
fi
exit 0
EOF
chmod +x "$WORK_APP/bin/rake"

cat > "$ZDOT_APP/.zshrc" <<'EOF'
setopt aliases
autoload -Uz compinit
compinit -i -d "$ZDOTDIR/.zcompdump"
source "$ZSH/plugins/rails/rails.plugin.zsh"

print "ALIAS_RAILS=${aliases[rails]}"
print "ALIAS_RAKE=${aliases[rake]}"
print "ALIAS_DEVLOG=${aliases[devlog]}"

# 1. Trigger non-executable bin/rails failure branch
set +e
ERR_MSG=$(rails server -p 3000 "my app" 2>&1)
FAIL_RC=$?
set -e
print "FAIL_RC=$FAIL_RC"
print "FAIL_ERR=$ERR_MSG"

# 2. Apply documented fix and re-run
chmod +x bin/rails
rails server -p 3000 "my app"
print "RECOVER_RC=$?"

# 3. Exercise rake and devlog entry points
rake db:migrate "SCOPE=my users"
devlog
EOF

APP_OUT=$(
  cd "$WORK_APP" && \
  env -i \
    HOME="$ZDOT_APP" \
    ZDOTDIR="$ZDOT_APP" \
    ZSH="$REPO_ROOT" \
    PATH="$STUB_BIN:$CLEAN_BIN" \
    RAILS_STUB_LOG="$ARGV_LOG" \
    "$ZSH_BIN" -f -c 'source "$ZDOTDIR/.zshrc"'
)

assert_eq "rails alias" "_rails_command" "$(print -r -- "$APP_OUT" | sed -n 's/^ALIAS_RAILS=//p')"
assert_eq "rake alias" "_rake_command" "$(print -r -- "$APP_OUT" | sed -n 's/^ALIAS_RAKE=//p')"
assert_eq "devlog alias" "tail -f log/development.log" "$(print -r -- "$APP_OUT" | sed -n 's/^ALIAS_DEVLOG=//p')"
assert_eq "non-executable bin/rails exits 126" "126" "$(print -r -- "$APP_OUT" | sed -n 's/^FAIL_RC=//p')"
print -r -- "$APP_OUT" | grep -qF "chmod +x bin/rails" || fail "missing chmod diagnostic in FAIL_ERR"
print "PASS: non-executable bin/rails diagnostic printed"
assert_eq "recovered bin/rails exits 0" "0" "$(print -r -- "$APP_OUT" | sed -n 's/^RECOVER_RC=//p')"

grep -qxF 'CMD:bin/rails' "$ARGV_LOG" || fail "bin/rails was not invoked after chmod +x"
grep -qxF 'ARG:my app' "$ARGV_LOG" || fail "missing quoted my app arg"
grep -qxF 'CMD:bin/rake' "$ARGV_LOG" || fail "bin/rake was not invoked"
grep -qxF 'ARG:SCOPE=my users' "$ARGV_LOG" || fail "missing quoted SCOPE=my users arg"
grep -qxF 'CMD:tail' "$ARGV_LOG" || fail "stubbed tail was not invoked by devlog"
grep -qxF 'ARG:log/development.log' "$ARGV_LOG" || fail "missing log/development.log arg"
print "PASS: quoted argv preservation for rails, rake, and devlog"

# ---------------------------------------------------------------------------
# Case 2: Missing-dependency branch (`rails` absent from bin/, script/, and PATH)
# ---------------------------------------------------------------------------
ZDOT_MISS="$TMP_ROOT/zdot-miss"
WORK_MISS="$TMP_ROOT/work-miss"
mkdir -p "$ZDOT_MISS" "$WORK_MISS"

cat > "$ZDOT_MISS/.zshrc" <<'EOF'
setopt aliases
autoload -Uz compinit
compinit -i -d "$ZDOTDIR/.zcompdump"
source "$ZSH/plugins/rails/rails.plugin.zsh"

set +e
MISS_ERR=$(rails --version 2>&1)
MISS_RC=$?
set -e
print "MISS_RC=$MISS_RC"
print "MISS_ERR=$MISS_ERR"
EOF

MISS_OUT=$(
  cd "$WORK_MISS" && \
  env -i \
    HOME="$ZDOT_MISS" \
    ZDOTDIR="$ZDOT_MISS" \
    ZSH="$REPO_ROOT" \
    PATH="$CLEAN_BIN" \
    "$ZSH_BIN" -f -c 'source "$ZDOTDIR/.zshrc"'
)

assert_eq "missing rails exits 127" "127" "$(print -r -- "$MISS_OUT" | sed -n 's/^MISS_RC=//p')"
print -r -- "$MISS_OUT" | grep -qF "not found in bin/, script/, or PATH" || fail "missing rails diagnostic"
print "PASS: missing rails diagnostic printed"

print "ALL RAILS FIXTURE TESTS PASSED"
