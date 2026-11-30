# history plugin

Provides a couple of convenient aliases for using the `history` command to examine your command line history.

To use it, add `history` to the plugins array in your zshrc file:

```zsh
plugins=(... history)
```

## Aliases

| Alias | Command              | Description                                                      |
|-------|----------------------|------------------------------------------------------------------|
| `h`   | `history`            | Prints your command history                                      |
| `hl`  | `history \| less`    | Pipe history output to less to search and navigate it easily     |
| `hs`  | `history \| grep`    | Use grep to search your command history                          |
| `hsi` | `history \| grep -i` | Use grep to do a case-insensitive search of your command history |

## Usage

```zsh
# Print full history
h

# Page through history interactively
hl

# Search history for a keyword
hs git

# Case-insensitive search
hsi GIT

# Check exit status when no match found (grep exits 1 on no match)
hs NOMATCH_TERM; echo $?   # prints 1
```

## Prerequisites

- `zsh` — required (this is a zsh plugin)
- `less` — required for `hl` (usually pre-installed)
- `grep` — required for `hs` / `hsi` (usually pre-installed)

No external services or network access are required.

## Testing

An isolated fixture test is included at `plugins/history/history.test.zsh`.
It stubs `history`, `less`, and `grep` using temporary binaries so no real
shell history is read and no external services are needed.

```zsh
# Syntax check
zsh -n plugins/history/history.plugin.zsh

# Run full fixture suite
zsh plugins/history/history.test.zsh
```

Expected output:

```
PASS: all four aliases defined correctly
PASS: h alias invokes history command
PASS: hs alias filters history output with grep
PASS: hsi alias performs case-insensitive grep
PASS: hs with no match exits non-zero
PASS: plugin does not alter HISTFILE or HISTSIZE
ALL HISTORY FIXTURE TESTS PASSED
```
