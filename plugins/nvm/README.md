# nvm plugin

This plugin adds autocompletions for [nvm](https://github.com/nvm-sh/nvm), a Node.js version
manager. It automatically sources nvm, so you do not need to source it manually.

To use it, add `nvm` to the plugins array in your zshrc file:

```zsh
plugins=(... nvm)
```

## Installation directory lookup

If `NVM_DIR` is already set, the plugin uses it. Otherwise it checks these locations in order:

1. `$HOME/.nvm`
2. `$XDG_CONFIG_HOME/nvm` (or `$HOME/.config/nvm` when XDG_CONFIG_HOME is unset)
3. Homebrew's `$NVM_HOMEBREW`, or `${HOMEBREW_PREFIX}/opt/nvm` / `$(brew --prefix)/opt/nvm`

The first existing directory is selected. The plugin then checks for `nvm.sh` in that
directory; if it is missing, the plugin returns without loading nvm. It does not continue
searching later locations. Set and export `NVM_DIR` before Oh My Zsh is sourced to select
a non-default installation directory.

For a custom Homebrew installation, set `NVM_HOMEBREW` before loading the plugin. Otherwise,
the plugin derives the Homebrew prefix from `HOMEBREW_PREFIX` or `brew --prefix`. The
resolved Homebrew directory remains available for locating its nvm completion script.

## Customization

### Lazy startup

Defer loading nvm until a Node.js-related command is first used:

```zsh
zstyle ':omz:plugins:nvm' lazy yes
```

Additional commands can be configured with:

```zsh
zstyle ':omz:plugins:nvm' lazy-cmd eslint prettier typescript
```

The `_omz_nvm_load` function is available to load nvm without executing a trigger command.

### .nvmrc autoload

Automatically switch Node.js versions when entering a directory containing `.nvmrc`:

```zsh
zstyle ':omz:plugins:nvm' autoload yes
zstyle ':omz:plugins:nvm' silent-autoload yes
```

When used together with `lazy`, autoload starts after nvm has been loaded.
