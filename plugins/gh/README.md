# GitHub CLI plugin

This plugin adds completion for the [GitHub CLI](https://cli.github.com/).

To use it, add `gh` to the plugins array in your zshrc file:

```zsh
plugins=(... gh)
```

This plugin does not add aliases or command wrappers, so arguments passed to `gh` retain the boundaries chosen by your shell quoting.

## Cache

This plugin caches the completion script and is automatically updated when the
plugin is loaded, which is usually when you start up a new terminal emulator.

The cache is stored at:

- `$ZSH_CACHE_DIR/completions/_gh` completions script
