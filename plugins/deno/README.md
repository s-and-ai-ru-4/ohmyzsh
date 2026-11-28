# Deno plugin

This plugin adds completion for [Deno](https://deno.com/) as well as aliases for common Deno commands.

## Prerequisites

- [Deno](https://deno.com/) (`deno` binary available on `PATH`).

If `deno` is not installed or not on `PATH`, the plugin still defines the aliases below and exits early before registering completions or writing to `$ZSH_CACHE_DIR/completions/_deno`.

## Usage

Add `deno` to the `plugins` array in your `~/.zshrc`:

```zsh
plugins=(... deno)
```

## Aliases

| Alias | Command | Description |
| :--- | :--- | :--- |
| `dc` | `deno compile` | Compile a script into a self-contained executable |
| `dca` | `deno cache` | Cache dependencies |
| `dck` | `deno check` | Type-check dependencies |
| `dfmt` | `deno fmt` | Format source files |
| `dh` | `deno help` | Print help information |
| `dli` | `deno lint` | Lint source files |
| `drn` | `deno run` | Run a JavaScript or TypeScript program |
| `drA` | `deno run -A` | Run a program with all permissions enabled |
| `drw` | `deno run --watch` | Run a program in watch mode |
| `dsv` | `deno serve` | Run a server |
| `dts` | `deno test` | Run tests |
| `dup` | `deno upgrade` | Upgrade Deno executable to the given version |

## Testing

A deterministic, isolated fixture test is provided in `plugins/deno/deno.test.zsh`. It uses a temporary `ZDOTDIR`, `ZSH_CACHE_DIR`, working directory, and stubbed `deno` binary on a temporary `PATH` so no real Deno runtime or user configuration is touched:

```zsh
zsh -n plugins/deno/deno.plugin.zsh && zsh plugins/deno/deno.test.zsh
```
