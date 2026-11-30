# Man plugin

This plugin adds a shortcut to insert man before the previous command.

To use it, add `man` to the plugins array in your zshrc file:

```zsh
plugins=(... man)
```
# Keyboard Shortcuts
| Shortcut                          | Description                                                            |
|-----------------------------------|------------------------------------------------------------------------|
| <kbd>Esc</kbd> + man              | add man before the previous command to see the manual for this command |

## Existing `man` commands

The shortcut leaves the command line unchanged when it already starts with `man `. Otherwise, it checks whether a manual page exists for the command and its first argument, then falls back to the command's manual page.
