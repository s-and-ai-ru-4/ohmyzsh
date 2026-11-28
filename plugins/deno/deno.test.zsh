#!/usr/bin/env zsh
# Deterministic, isolated fixture test for plugins/deno/deno.plugin.zsh
# Covers:
#   - Entry points: dc -> deno compile, dca -> deno cache, dck -> deno check
#   - Argument quoting preservation with a stubbed `deno` command
#   - Completion registration and cache file creation in isolated ZSH_CACHE_DIR
#   - Missing-dependency branch when `deno` is absent from PATH

emulate -L zsh
setopt errexit nounset pipefail

SCRIPT_DIR=${0:A:h}
REPO_ROOT=${ZSH:-${SCRIPT_DIR:h:h}}
PLUGIN_FILE="$REPO_ROOT/plugins/deno/deno.plugin.zsh"
ZSH_BIN="${commands[zsh]:-zsh}"

if [[ ! -f "$PLUGIN_FILE" ]]; then
  print -u2 "ERROR: plugin file not found at $PLUGIN_FILE"
  exit 1
fi

TMP_ROOT=$(mktemp -d "${TMPDIR:-/tmp}/omz-deno-test.XXXXXX")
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

# Build a minimal utility PATH directory without `deno`
CLEAN_BIN="$TMP_ROOT/clean-bin"
mkdir -p "$CLEAN_BIN"
for util in mkdir rm cat sleep; do
  if (( $+commands[$util] )); then
    ln -s "$commands[$util]" "$CLEAN_BIN/$util"
  fi
done

# ---------------------------------------------------------------------------
# Case 1: Success path with stubbed `deno` in temporary PATH and ZDOTDIR
# ---------------------------------------------------------------------------
STUB_BIN="$TMP_ROOT/stub-bin"
mkdir -p "$STUB_BIN"
ARGV_LOG="$TMP_ROOT/deno-argv.log"

cat > "$STUB_BIN/deno" <<'EOF'
#!/bin/sh
if [ -n "${DENO_STUB_LOG:-}" ]; then
  printf 'CALL\n' >> "$DENO_STUB_LOG"
  for arg in "$@"; do
    printf 'ARG:%s\n' "$arg" >> "$DENO_STUB_LOG"
  done
  printf 'END\n' >> "$DENO_STUB_LOG"
fi
if [ "${1:-}" = "completions" ] && [ "${2:-}" = "zsh" ]; then
  printf '#compdef deno\n_deno() { :; }\n'
fi
exit 0
EOF
chmod +x "$STUB_BIN/deno"

ZDOT_OK="$TMP_ROOT/zdot-ok"
CACHE_OK="$TMP_ROOT/cache-ok"
WORK_OK="$TMP_ROOT/work-ok"
mkdir -p "$ZDOT_OK" "$CACHE_OK" "$WORK_OK"

cat > "$ZDOT_OK/.zshrc" <<'EOF'
setopt aliases
autoload -Uz compinit
compinit -i -d "$ZDOTDIR/.zcompdump"
source "$ZSH/plugins/deno/deno.plugin.zsh"

# Verify alias definitions
print "ALIAS_DC=${aliases[dc]}"
print "ALIAS_DCA=${aliases[dca]}"
print "ALIAS_DCK=${aliases[dck]}"
print "COMP_DENO=${_comps[deno]:-UNSET}"

# Exercise entry points with quoted arguments containing spaces
dc --output "dist/my binary" "src/hello world.ts"
dca --reload "deps/my module.ts"
dck --all "src/app main.ts"

# Wait briefly for background completion generation (&|)
integer tries=0
while [[ ! -s "$ZSH_CACHE_DIR/completions/_deno" && $tries -lt 40 ]]; do
  sleep 0.05
  (( tries += 1 ))
done
if [[ -s "$ZSH_CACHE_DIR/completions/_deno" ]]; then
  print "COMP_FILE=CREATED"
else
  print "COMP_FILE=MISSING"
fi
EOF

OK_OUT=$(
  cd "$WORK_OK" && \
  env -i \
    HOME="$ZDOT_OK" \
    ZDOTDIR="$ZDOT_OK" \
    ZSH="$REPO_ROOT" \
    ZSH_CACHE_DIR="$CACHE_OK" \
    PATH="$STUB_BIN:$CLEAN_BIN" \
    DENO_STUB_LOG="$ARGV_LOG" \
    "$ZSH_BIN" -f -c 'source "$ZDOTDIR/.zshrc"'
)

assert_eq "dc alias expansion" "deno compile" "$(print -r -- "$OK_OUT" | sed -n 's/^ALIAS_DC=//p')"
assert_eq "dca alias expansion" "deno cache" "$(print -r -- "$OK_OUT" | sed -n 's/^ALIAS_DCA=//p')"
assert_eq "dck alias expansion" "deno check" "$(print -r -- "$OK_OUT" | sed -n 's/^ALIAS_DCK=//p')"
assert_eq "_comps[deno] binding" "_deno" "$(print -r -- "$OK_OUT" | sed -n 's/^COMP_DENO=//p')"
assert_eq "completion cache file created" "CREATED" "$(print -r -- "$OK_OUT" | sed -n 's/^COMP_FILE=//p')"

# Assert quoted arguments were logged verbatim as separate argv entries
grep -qxF 'ARG:compile' "$ARGV_LOG" || fail "missing compile arg"
grep -qxF 'ARG:dist/my binary' "$ARGV_LOG" || fail "missing quoted dist/my binary arg"
grep -qxF 'ARG:src/hello world.ts' "$ARGV_LOG" || fail "missing quoted src/hello world.ts arg"
grep -qxF 'ARG:cache' "$ARGV_LOG" || fail "missing cache arg"
grep -qxF 'ARG:deps/my module.ts' "$ARGV_LOG" || fail "missing quoted deps/my module.ts arg"
grep -qxF 'ARG:check' "$ARGV_LOG" || fail "missing check arg"
grep -qxF 'ARG:src/app main.ts' "$ARGV_LOG" || fail "missing quoted src/app main.ts arg"
print "PASS: quoted argv preservation for dc, dca, dck"

# ---------------------------------------------------------------------------
# Case 2: Missing-dependency branch (`deno` absent from PATH)
# ---------------------------------------------------------------------------
ZDOT_MISS="$TMP_ROOT/zdot-miss"
CACHE_MISS="$TMP_ROOT/cache-miss"
WORK_MISS="$TMP_ROOT/work-miss"
mkdir -p "$ZDOT_MISS" "$CACHE_MISS" "$WORK_MISS"

cat > "$ZDOT_MISS/.zshrc" <<'EOF'
setopt aliases
autoload -Uz compinit
compinit -i -d "$ZDOTDIR/.zcompdump"
source "$ZSH/plugins/deno/deno.plugin.zsh"

print "MISS_COMP_DENO=${_comps[deno]:-UNSET}"
if [[ -e "$ZSH_CACHE_DIR/completions/_deno" ]]; then
  print "MISS_COMP_FILE=EXISTS"
else
  print "MISS_COMP_FILE=ABSENT"
fi

set +e
dc "src/main.ts" >/dev/null 2>&1
print "MISS_DC_RC=$?"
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

assert_eq "missing deno skips _comps[deno]" "UNSET" "$(print -r -- "$MISS_OUT" | sed -n 's/^MISS_COMP_DENO=//p')"
assert_eq "missing deno skips _deno cache file" "ABSENT" "$(print -r -- "$MISS_OUT" | sed -n 's/^MISS_COMP_FILE=//p')"
assert_eq "missing deno dc exits 127" "127" "$(print -r -- "$MISS_OUT" | sed -n 's/^MISS_DC_RC=//p')"

print "ALL DENO FIXTURE TESTS PASSED"
