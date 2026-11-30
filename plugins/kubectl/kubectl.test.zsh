#!/usr/bin/env zsh
# Deterministic, isolated characterization & fixture test for plugins/kubectl/kubectl.plugin.zsh
# Covers:
#   - Entry points: kca -> _kca ("kubectl "$@" --all-namespaces"), kaf -> "kubectl apply -f", kapk -> "kubectl apply -k"
#   - Argument quoting preservation with a stubbed `kubectl` command
#   - Characterization of `_kca` helper and exit status propagation
#   - Wrapper functions and completion registration (kj, kjx, ky)
#   - Missing-dependency early return when `kubectl` is absent from PATH

emulate -L zsh
setopt errexit nounset pipefail

SCRIPT_DIR=${0:A:h}
REPO_ROOT=${ZSH:-${SCRIPT_DIR:h:h}}
PLUGIN_FILE="$REPO_ROOT/plugins/kubectl/kubectl.plugin.zsh"
ZSH_BIN="${commands[zsh]:-zsh}"

if [[ ! -f "$PLUGIN_FILE" ]]; then
  print -u2 "ERROR: plugin file not found at $PLUGIN_FILE"
  exit 1
fi

TMP_ROOT=$(mktemp -d "${TMPDIR:-/tmp}/omz-kubectl-test.XXXXXX")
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
for util in mkdir rm cat sed grep chmod mktemp env date mv; do
  if (( $+commands[$util] )); then
    ln -s "$commands[$util]" "$CLEAN_BIN/$util"
  fi
done

# ---------------------------------------------------------------------------
# Case 1: Success path with stubbed `kubectl` in temporary PATH and ZDOTDIR
# ---------------------------------------------------------------------------
STUB_BIN="$TMP_ROOT/stub-bin"
mkdir -p "$STUB_BIN"
ARGV_LOG="$TMP_ROOT/kubectl-argv.log"

cat > "$STUB_BIN/kubectl" <<'EOF'
#!/bin/sh
if [ "$1" = "simulate_failure" ]; then
  exit 7
fi
if [ "$1" = "completion" ]; then
  printf '#compdef kubectl\n_kubectl() { :; }\n'
  exit 0
fi
if [ -n "${KUBECTL_STUB_LOG:-}" ]; then
  printf 'CALL\n' >> "$KUBECTL_STUB_LOG"
  for arg in "$@"; do
    printf 'ARG:%s\n' "$arg" >> "$KUBECTL_STUB_LOG"
  done
  printf 'END\n' >> "$KUBECTL_STUB_LOG"
fi
exit 0
EOF
chmod +x "$STUB_BIN/kubectl"

ZDOT_OK="$TMP_ROOT/zdot-ok"
CACHE_OK="$TMP_ROOT/cache-ok"
WORK_OK="$TMP_ROOT/work-ok"
mkdir -p "$ZDOT_OK" "$CACHE_OK" "$WORK_OK"

cat > "$ZDOT_OK/.zshrc" <<'EOF'
setopt aliases
autoload -Uz compinit
compinit -i -d "$ZDOTDIR/.zcompdump"
source "$ZSH/plugins/kubectl/kubectl.plugin.zsh"

print "ALIAS_K=[${aliases[k]}]"
print "ALIAS_KCA=[${aliases[kca]}]"
print "ALIAS_KAF=[${aliases[kaf]}]"
print "ALIAS_KAPK=[${aliases[kapk]}]"
print "FN_KCA=$+functions[_kca]"
print "FN_KJ=$+functions[kj]"
print "FN_KJX=$+functions[kjx]"
print "FN_KY=$+functions[ky]"
print "COMP_KUBECTL=${_comps[kubectl]:-UNSET}"
print "COMP_KJ=${_comps[kj]:-UNSET}"
print "COMP_KJX=${_comps[kjx]:-UNSET}"
print "COMP_KY=${_comps[ky]:-UNSET}"

# Exercise entry points with quoted arguments containing spaces
kca "get pods" -l "app=my web app"
kaf "configs/my deployment.yaml"
kapk "overlays/staging env"
k "cluster-info" "--context" "production cluster"
EOF

OK_OUT=$(
  cd "$WORK_OK" && \
  env -i \
    HOME="$ZDOT_OK" \
    ZDOTDIR="$ZDOT_OK" \
    ZSH="$REPO_ROOT" \
    ZSH_CACHE_DIR="$CACHE_OK" \
    PATH="$STUB_BIN:$CLEAN_BIN" \
    KUBECTL_STUB_LOG="$ARGV_LOG" \
    "$ZSH_BIN" -f -c 'source "$ZDOTDIR/.zshrc"'
)

assert_eq "k alias expansion" "[kubectl]" "$(print -r -- "$OK_OUT" | sed -n 's/^ALIAS_K=//p')"
assert_eq "kca alias expansion" "[_kca]" "$(print -r -- "$OK_OUT" | sed -n 's/^ALIAS_KCA=//p')"
assert_eq "kaf alias expansion" "[kubectl apply -f]" "$(print -r -- "$OK_OUT" | sed -n 's/^ALIAS_KAF=//p')"
assert_eq "kapk alias expansion" "[kubectl apply -k]" "$(print -r -- "$OK_OUT" | sed -n 's/^ALIAS_KAPK=//p')"

assert_eq "_kca helper function defined" "1" "$(print -r -- "$OK_OUT" | sed -n 's/^FN_KCA=//p')"
assert_eq "kj wrapper defined" "1" "$(print -r -- "$OK_OUT" | sed -n 's/^FN_KJ=//p')"
assert_eq "kjx wrapper defined" "1" "$(print -r -- "$OK_OUT" | sed -n 's/^FN_KJX=//p')"
assert_eq "ky wrapper defined" "1" "$(print -r -- "$OK_OUT" | sed -n 's/^FN_KY=//p')"

assert_eq "_comps[kubectl] binding" "_kubectl" "$(print -r -- "$OK_OUT" | sed -n 's/^COMP_KUBECTL=//p')"
assert_eq "_comps[kj] binding" "_kj" "$(print -r -- "$OK_OUT" | sed -n 's/^COMP_KJ=//p')"
assert_eq "_comps[kjx] binding" "_kjx" "$(print -r -- "$OK_OUT" | sed -n 's/^COMP_KJX=//p')"
assert_eq "_comps[ky] binding" "_ky" "$(print -r -- "$OK_OUT" | sed -n 's/^COMP_KY=//p')"

grep -qxF 'ARG:get pods' "$ARGV_LOG" || fail "missing quoted 'get pods' arg in kca"
grep -qxF 'ARG:app=my web app' "$ARGV_LOG" || fail "missing quoted 'app=my web app' arg in kca"
grep -qxF 'ARG:--all-namespaces' "$ARGV_LOG" || fail "missing '--all-namespaces' arg in kca"
grep -qxF 'ARG:configs/my deployment.yaml' "$ARGV_LOG" || fail "missing quoted config arg in kaf"
grep -qxF 'ARG:overlays/staging env' "$ARGV_LOG" || fail "missing quoted overlay arg in kapk"
grep -qxF 'ARG:production cluster' "$ARGV_LOG" || fail "missing quoted context arg in k"
print "PASS: quoted argv preservation for k, kca, kaf, kapk"

# ---------------------------------------------------------------------------
# Case 2: Exit code propagation for _kca and kca
# ---------------------------------------------------------------------------
ZDOT_FAIL="$TMP_ROOT/zdot-fail"
CACHE_FAIL="$TMP_ROOT/cache-fail"
WORK_FAIL="$TMP_ROOT/work-fail"
mkdir -p "$ZDOT_FAIL" "$CACHE_FAIL" "$WORK_FAIL"

cat > "$ZDOT_FAIL/.zshrc" <<'EOF'
setopt aliases
autoload -Uz compinit
compinit -i -d "$ZDOTDIR/.zcompdump"
source "$ZSH/plugins/kubectl/kubectl.plugin.zsh"

set +e
kca simulate_failure
print "KCA_FAIL_RC=$?"
_kca simulate_failure
print "HELPER_FAIL_RC=$?"
EOF

FAIL_OUT=$(
  cd "$WORK_FAIL" && \
  env -i \
    HOME="$ZDOT_FAIL" \
    ZDOTDIR="$ZDOT_FAIL" \
    ZSH="$REPO_ROOT" \
    ZSH_CACHE_DIR="$CACHE_FAIL" \
    PATH="$STUB_BIN:$CLEAN_BIN" \
    "$ZSH_BIN" -f -c 'source "$ZDOTDIR/.zshrc"'
)

assert_eq "kca propagates non-zero exit code" "7" "$(print -r -- "$FAIL_OUT" | sed -n 's/^KCA_FAIL_RC=//p')"
assert_eq "_kca propagates non-zero exit code" "7" "$(print -r -- "$FAIL_OUT" | sed -n 's/^HELPER_FAIL_RC=//p')"

# ---------------------------------------------------------------------------
# Case 3: Missing-dependency branch (`kubectl` absent from PATH)
# ---------------------------------------------------------------------------
ZDOT_MISS="$TMP_ROOT/zdot-miss"
CACHE_MISS="$TMP_ROOT/cache-miss"
WORK_MISS="$TMP_ROOT/work-miss"
mkdir -p "$ZDOT_MISS" "$CACHE_MISS" "$WORK_MISS"

cat > "$ZDOT_MISS/.zshrc" <<'EOF'
setopt aliases
autoload -Uz compinit
compinit -i -d "$ZDOTDIR/.zcompdump"
source "$ZSH/plugins/kubectl/kubectl.plugin.zsh"

print "SOURCE_OK=1"
print "MISS_FN_KCA=$+functions[_kca]"
print "MISS_ALIAS_KCA=${aliases[kca]:-UNSET}"
print "MISS_ALIAS_KAF=${aliases[kaf]:-UNSET}"
print "MISS_ALIAS_KAPK=${aliases[kapk]:-UNSET}"
set +e
kca "get pods" >/dev/null 2>&1
print "MISS_KCA_RC=$?"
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

assert_eq "missing kubectl returns 0 on source" "1" "$(print -r -- "$MISS_OUT" | sed -n 's/^SOURCE_OK=//p')"
assert_eq "missing kubectl skips _kca definition" "0" "$(print -r -- "$MISS_OUT" | sed -n 's/^MISS_FN_KCA=//p')"
assert_eq "missing kubectl leaves kca alias unset" "UNSET" "$(print -r -- "$MISS_OUT" | sed -n 's/^MISS_ALIAS_KCA=//p')"
assert_eq "missing kubectl leaves kaf alias unset" "UNSET" "$(print -r -- "$MISS_OUT" | sed -n 's/^MISS_ALIAS_KAF=//p')"
assert_eq "missing kubectl leaves kapk alias unset" "UNSET" "$(print -r -- "$MISS_OUT" | sed -n 's/^MISS_ALIAS_KAPK=//p')"
assert_eq "missing kubectl kca invocation exits 127" "127" "$(print -r -- "$MISS_OUT" | sed -n 's/^MISS_KCA_RC=//p')"

print "ALL KUBECTL FIXTURE TESTS PASSED"
