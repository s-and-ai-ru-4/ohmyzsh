#!/usr/bin/env zsh
# Deterministic, isolated fixture test for plugins/conda/conda.plugin.zsh
# Covers:
#   - Entry points: cna -> conda activate, cnab -> conda activate base, cncf -> conda env create -f
#   - Executable verification of the usage example documented in plugins/conda/README.md
#   - Argument quoting preservation with a stubbed `conda` command
#   - Missing-dependency edge state when `conda` is absent from PATH

emulate -L zsh
setopt errexit nounset pipefail

SCRIPT_DIR=${0:A:h}
REPO_ROOT=${ZSH:-${SCRIPT_DIR:h:h}}
PLUGIN_FILE="$REPO_ROOT/plugins/conda/conda.plugin.zsh"
README_FILE="$REPO_ROOT/plugins/conda/README.md"
ZSH_BIN="${commands[zsh]:-zsh}"

if [[ ! -f "$PLUGIN_FILE" ]]; then
  print -u2 "ERROR: plugin file not found at $PLUGIN_FILE"
  exit 1
fi

TMP_ROOT=$(mktemp -d "${TMPDIR:-/tmp}/omz-conda-test.XXXXXX")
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

# Verify README contains the documented usage example commands so docs cannot drift
grep -qxF 'cncf "environment.yml"' "$README_FILE" || fail "README missing cncf example command"
grep -qxF 'cna "ml-lab"' "$README_FILE" || fail "README missing cna example command"
grep -qxF 'cnab' "$README_FILE" || fail "README missing cnab example command"
print "PASS: README contains executable usage example commands"

CLEAN_BIN="$TMP_ROOT/clean-bin"
mkdir -p "$CLEAN_BIN"
for util in mkdir rm cat sed grep; do
  if (( $+commands[$util] )); then
    ln -s "$commands[$util]" "$CLEAN_BIN/$util"
  fi
done

# ---------------------------------------------------------------------------
# Case 1: Execute README usage example + quoted arguments with stubbed `conda`
# ---------------------------------------------------------------------------
STUB_BIN="$TMP_ROOT/stub-bin"
mkdir -p "$STUB_BIN"
ARGV_LOG="$TMP_ROOT/conda-argv.log"
STATE_FILE="$TMP_ROOT/conda-state.txt"

cat > "$STUB_BIN/conda" <<'EOF'
#!/bin/sh
if [ -n "${CONDA_STUB_LOG:-}" ]; then
  printf 'CALL\n' >> "$CONDA_STUB_LOG"
  for arg in "$@"; do
    printf 'ARG:%s\n' "$arg" >> "$CONDA_STUB_LOG"
  done
  printf 'END\n' >> "$CONDA_STUB_LOG"
fi
if [ "${1:-}" = "env" ] && [ "${2:-}" = "create" ] && [ "${3:-}" = "-f" ]; then
  env_file="${4:-}"
  if [ ! -f "$env_file" ]; then
    printf 'EnvironmentFileNotFound: %s\n' "$env_file" >&2
    exit 1
  fi
  printf 'CREATED:%s\n' "$env_file" >> "$CONDA_STATE_FILE"
  printf 'Created environment from %s\n' "$env_file"
elif [ "${1:-}" = "activate" ]; then
  printf 'ACTIVE:%s\n' "${2:-}" >> "$CONDA_STATE_FILE"
  printf 'Activated environment %s\n' "${2:-}"
fi
exit 0
EOF
chmod +x "$STUB_BIN/conda"

ZDOT_OK="$TMP_ROOT/zdot-ok"
WORK_OK="$TMP_ROOT/work-ok"
mkdir -p "$ZDOT_OK" "$WORK_OK/my configs"

# Setup from README.md usage example
cat > "$WORK_OK/environment.yml" <<'EOF'
name: ml-lab
dependencies:
  - python=3.11
EOF
cp "$WORK_OK/environment.yml" "$WORK_OK/my configs/env prod.yml"

cat > "$ZDOT_OK/.zshrc" <<'EOF'
setopt aliases
autoload -Uz compinit
compinit -i -d "$ZDOTDIR/.zcompdump"
source "$ZSH/plugins/conda/conda.plugin.zsh"

print "ALIAS_CNA=${aliases[cna]}"
print "ALIAS_CNAB=${aliases[cnab]}"
print "ALIAS_CNCF=${aliases[cncf]}"

# Execute exact README usage example commands
cncf "environment.yml"
cna "ml-lab"
cnab

# Exercise quoted arguments with spaces
cncf "my configs/env prod.yml"
cna "my data env"
EOF

OK_OUT=$(
  cd "$WORK_OK" && \
  env -i \
    HOME="$ZDOT_OK" \
    ZDOTDIR="$ZDOT_OK" \
    ZSH="$REPO_ROOT" \
    PATH="$STUB_BIN:$CLEAN_BIN" \
    CONDA_STUB_LOG="$ARGV_LOG" \
    CONDA_STATE_FILE="$STATE_FILE" \
    "$ZSH_BIN" -f -c 'source "$ZDOTDIR/.zshrc"'
)

assert_eq "cna alias expansion" "conda activate" "$(print -r -- "$OK_OUT" | sed -n 's/^ALIAS_CNA=//p')"
assert_eq "cnab alias expansion" "conda activate base" "$(print -r -- "$OK_OUT" | sed -n 's/^ALIAS_CNAB=//p')"
assert_eq "cncf alias expansion" "conda env create -f" "$(print -r -- "$OK_OUT" | sed -n 's/^ALIAS_CNCF=//p')"

# Verify documented output & state transitions
grep -qxF 'CREATED:environment.yml' "$STATE_FILE" || fail "missing CREATED:environment.yml state"
grep -qxF 'ACTIVE:ml-lab' "$STATE_FILE" || fail "missing ACTIVE:ml-lab state"
grep -qxF 'ACTIVE:base' "$STATE_FILE" || fail "missing ACTIVE:base state"
print "PASS: README usage example state transitions verified"

# Verify quoted argv preservation
grep -qxF 'ARG:my configs/env prod.yml' "$ARGV_LOG" || fail "missing quoted env prod.yml arg"
grep -qxF 'ARG:my data env' "$ARGV_LOG" || fail "missing quoted my data env arg"
print "PASS: quoted argv preservation for cncf, cna, cnab"

# ---------------------------------------------------------------------------
# Case 2: Missing-dependency branch (`conda` absent from PATH)
# ---------------------------------------------------------------------------
ZDOT_MISS="$TMP_ROOT/zdot-miss"
WORK_MISS="$TMP_ROOT/work-miss"
mkdir -p "$ZDOT_MISS" "$WORK_MISS"

cat > "$ZDOT_MISS/.zshrc" <<'EOF'
setopt aliases
source "$ZSH/plugins/conda/conda.plugin.zsh"
print "MISS_ALIAS_CNA=${aliases[cna]}"
set +e
cna "ml-lab" >/dev/null 2>&1
print "MISS_CNA_RC=$?"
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

assert_eq "missing conda still loads cna alias" "conda activate" "$(print -r -- "$MISS_OUT" | sed -n 's/^MISS_ALIAS_CNA=//p')"
assert_eq "missing conda cna exits 127" "127" "$(print -r -- "$MISS_OUT" | sed -n 's/^MISS_CNA_RC=//p')"

print "ALL CONDA FIXTURE TESTS PASSED"
