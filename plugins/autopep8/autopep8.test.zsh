#!/usr/bin/env zsh
# Deterministic, isolated fixture test for plugins/autopep8
# Covers:
#   - Executable verification of the usage example documented in plugins/autopep8/README.md
#   - State transitions and verification for --diff and --in-place --aggressive
#   - Argument quoting preservation with a stubbed `autopep8` command
#   - Autocompletion binding registration (_comps[autopep8] -> _autopep8)
#   - Missing-dependency edge state when `autopep8` is absent from PATH

emulate -L zsh
setopt errexit nounset pipefail

SCRIPT_DIR=${0:A:h}
REPO_ROOT=${ZSH:-${SCRIPT_DIR:h:h}}
PLUGIN_DIR="$REPO_ROOT/plugins/autopep8"
README_FILE="$PLUGIN_DIR/README.md"
COMP_FILE="$PLUGIN_DIR/_autopep8"
ZSH_BIN="${commands[zsh]:-zsh}"

if [[ ! -f "$README_FILE" ]] || [[ ! -f "$COMP_FILE" ]]; then
  print -u2 "ERROR: required autopep8 plugin files not found in $PLUGIN_DIR"
  exit 1
fi

TMP_ROOT=$(mktemp -d "${TMPDIR:-/tmp}/omz-autopep8-test.XXXXXX")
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
grep -qxF 'autopep8 --diff example.py' "$README_FILE" || fail "README missing autopep8 diff example command"
grep -qxF 'autopep8 --in-place --aggressive example.py' "$README_FILE" || fail "README missing autopep8 in-place example command"
print "PASS: README contains executable usage example commands"

CLEAN_BIN="$TMP_ROOT/clean-bin"
mkdir -p "$CLEAN_BIN"
for util in mkdir rm cat sed grep chmod mktemp env cp diff mv; do
  if (( $+commands[$util] )); then
    ln -s "$commands[$util]" "$CLEAN_BIN/$util"
  fi
done

# ---------------------------------------------------------------------------
# Setup Stubbed autopep8 Command
# ---------------------------------------------------------------------------
STUB_BIN="$TMP_ROOT/stub-bin"
mkdir -p "$STUB_BIN"
ARGV_LOG="$TMP_ROOT/autopep8-argv.log"

cat > "$STUB_BIN/autopep8" <<'EOF'
#!/bin/sh
set -e

if [ "$1" = "simulate_failure" ]; then
  exit 2
fi

if [ -n "${AUTOPEP8_STUB_LOG:-}" ]; then
  printf 'CALL\n' >> "$AUTOPEP8_STUB_LOG"
  for arg in "$@"; do
    printf 'ARG:%s\n' "$arg" >> "$AUTOPEP8_STUB_LOG"
  done
  printf 'END\n' >> "$AUTOPEP8_STUB_LOG"
fi

is_diff=0
is_inplace=0
target_file=""

for arg in "$@"; do
  case "$arg" in
    --diff|-d)
      is_diff=1
      ;;
    --in-place|-i)
      is_inplace=1
      ;;
    --aggressive|-a)
      ;;
    -*)
      ;;
    *)
      target_file="$arg"
      ;;
  esac
done

if [ -z "$target_file" ] || [ ! -f "$target_file" ]; then
  printf 'autopep8: error: file not found: %s\n' "$target_file" >&2
  exit 1
fi

unformatted="def calculate( x,  y ):
    result=x+y
    return  result"

formatted="def calculate(x, y):
    result = x + y
    return result"

if [ "$is_diff" -eq 1 ]; then
  printf -- '--- %s\n+++ %s\n@@ -1,3 +1,3 @@\n' "$target_file" "$target_file"
  printf -- '-def calculate( x,  y ):\n-    result=x+y\n-    return  result\n'
  printf -- '+def calculate(x, y):\n+    result = x + y\n+    return result\n'
  exit 0
fi

if [ "$is_inplace" -eq 1 ]; then
  content=$(cat "$target_file")
  if [ "$content" = "$unformatted" ]; then
    printf '%s\n' "$formatted" > "$target_file"
  else
    # Simple whitespace normalization
    printf '%s\n' "$content" | sed 's/( */(/g; s/ *, */, /g; s/ *)/)/g; s/ *= */ = /g; s/ *+ */ + /g' > "$target_file"
  fi
  exit 0
fi

# Default: print formatted output to stdout
printf '%s\n' "$formatted"
exit 0
EOF
chmod +x "$STUB_BIN/autopep8"

# ---------------------------------------------------------------------------
# Case 1: Execute README Usage Example & Verify State Transitions
# ---------------------------------------------------------------------------
ZDOT_OK="$TMP_ROOT/zdot-ok"
WORK_OK="$TMP_ROOT/work-ok"
mkdir -p "$ZDOT_OK" "$WORK_OK/nested dir"

# Setup sample unformatted Python file exactly as documented in README.md
cat > "$WORK_OK/example.py" <<'EOF'
def calculate( x,  y ):
    result=x+y
    return  result
EOF

# Copy for quoted argument testing
cp "$WORK_OK/example.py" "$WORK_OK/nested dir/my script.py"

cat > "$ZDOT_OK/.zshrc" <<EOF
fpath=("$PLUGIN_DIR" \$fpath)
autoload -Uz compinit
compinit -i -d "\$ZDOTDIR/.zcompdump"

print "COMP_AUTOPEP8=\${_comps[autopep8]:-UNSET}"

# 1. Preview with --diff
DIFF_OUTPUT=\$(autopep8 --diff example.py)
print "DIFF_RAN=1"

# Check file remains unchanged after --diff
[[ "\$(cat example.py)" == *"def calculate( x,  y ):"* ]] && print "DIFF_PRESERVED_FILE=1" || print "DIFF_PRESERVED_FILE=0"

# 2. Format in-place
autopep8 --in-place --aggressive example.py
[[ "\$(cat example.py)" == *"def calculate(x, y):"* ]] && print "INPLACE_FORMATTED_FILE=1" || print "INPLACE_FORMATTED_FILE=0"

# 3. Test quoted arguments containing spaces
autopep8 --in-place "nested dir/my script.py"
[[ "\$(cat 'nested dir/my script.py')" == *"def calculate(x, y):"* ]] && print "QUOTED_FORMATTED_FILE=1" || print "QUOTED_FORMATTED_FILE=0"
EOF

OK_OUT=$(
  cd "$WORK_OK" && \
  env -i \
    HOME="$ZDOT_OK" \
    ZDOTDIR="$ZDOT_OK" \
    ZSH="$REPO_ROOT" \
    PATH="$STUB_BIN:$CLEAN_BIN" \
    AUTOPEP8_STUB_LOG="$ARGV_LOG" \
    "$ZSH_BIN" -f -c 'source "$ZDOTDIR/.zshrc"'
)

assert_eq "autopep8 completion registered" "_autopep8" "$(print -r -- "$OK_OUT" | sed -n 's/^COMP_AUTOPEP8=//p')"
assert_eq "diff preview executed" "1" "$(print -r -- "$OK_OUT" | sed -n 's/^DIFF_RAN=//p')"
assert_eq "diff preserves original unformatted file" "1" "$(print -r -- "$OK_OUT" | sed -n 's/^DIFF_PRESERVED_FILE=//p')"
assert_eq "in-place aggressive formatting updates file" "1" "$(print -r -- "$OK_OUT" | sed -n 's/^INPLACE_FORMATTED_FILE=//p')"
assert_eq "quoted file path formatted correctly" "1" "$(print -r -- "$OK_OUT" | sed -n 's/^QUOTED_FORMATTED_FILE=//p')"

# Verify quoted arguments in stub log
grep -qxF 'ARG:nested dir/my script.py' "$ARGV_LOG" || fail "missing quoted argument in autopep8 log"
print "PASS: quoted argv preservation verified"

# ---------------------------------------------------------------------------
# Case 2: Failure State (Error propagation on invalid argument or file)
# ---------------------------------------------------------------------------
ZDOT_FAIL="$TMP_ROOT/zdot-fail"
WORK_FAIL="$TMP_ROOT/work-fail"
mkdir -p "$ZDOT_FAIL" "$WORK_FAIL"

cat > "$ZDOT_FAIL/.zshrc" <<'EOF'
set +e
autopep8 simulate_failure >/dev/null 2>&1
print "FAIL_RC=$?"
EOF

FAIL_OUT=$(
  cd "$WORK_FAIL" && \
  env -i \
    HOME="$ZDOT_FAIL" \
    ZDOTDIR="$ZDOT_FAIL" \
    PATH="$STUB_BIN:$CLEAN_BIN" \
    "$ZSH_BIN" -f -c 'source "$ZDOTDIR/.zshrc"'
)

assert_eq "failure return code propagated" "2" "$(print -r -- "$FAIL_OUT" | sed -n 's/^FAIL_RC=//p')"

# ---------------------------------------------------------------------------
# Case 3: Missing-dependency branch (`autopep8` absent from PATH)
# ---------------------------------------------------------------------------
ZDOT_MISS="$TMP_ROOT/zdot-miss"
WORK_MISS="$TMP_ROOT/work-miss"
mkdir -p "$ZDOT_MISS" "$WORK_MISS"

cat > "$ZDOT_MISS/.zshrc" <<EOF
fpath=("$PLUGIN_DIR" \$fpath)
autoload -Uz compinit
compinit -i -d "\$ZDOTDIR/.zcompdump"

print "MISS_COMP=\${_comps[autopep8]:-UNSET}"
set +e
autopep8 example.py >/dev/null 2>&1
print "MISS_AUTOPEP8_RC=\$?"
EOF

MISS_OUT=$(
  cd "$WORK_MISS" && \
  env -i \
    HOME="$ZDOT_MISS" \
    ZDOTDIR="$ZDOT_MISS" \
    PATH="$CLEAN_BIN" \
    "$ZSH_BIN" -f -c 'source "$ZDOTDIR/.zshrc"'
)

assert_eq "completion definition still registered in missing state" "_autopep8" "$(print -r -- "$MISS_OUT" | sed -n 's/^MISS_COMP=//p')"
assert_eq "missing autopep8 invocation exits 127" "127" "$(print -r -- "$MISS_OUT" | sed -n 's/^MISS_AUTOPEP8_RC=//p')"

print "ALL AUTOPEP8 FIXTURE TESTS PASSED"
