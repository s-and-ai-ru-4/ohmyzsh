# npm plugin

The `npm` plugin provides completion as well as adding many useful aliases for [npm](https://www.npmjs.com/).

## Prerequisites

- [Node.js / npm](https://www.npmjs.com/) (`npm` binary available on `PATH`).

If `npm` is not installed or not on `PATH`, the plugin skips completion registration while still defining the aliases and the `npm_toggle_install_uninstall` widget.

## Usage

To use it, add `npm` to the `plugins` array in your `~/.zshrc` file:

```zsh
plugins=(... npm)
```

## Aliases

| Alias | Command | Description |
| :--- | :--- | :--- |
| `npmg` | `npm i -g ` | Install dependencies globally |
| `npmS` | `npm i -S ` | Install and save to dependencies in your `package.json` |
| `npmD` | `npm i -D ` | Install and save to dev-dependencies in your `package.json` |
| `npmF` | `npm i -f` | Force npm to fetch remote resources even if a local copy exists on disk |
| `npmE` | `PATH="$(npm root)/.bin":"$PATH"` | Run command from `node_modules` folder based on current directory |
| `npmO` | `npm outdated` | Check which npm modules are outdated |
| `npmU` | `npm update` | Update all the packages listed to the latest version |
| `npmV` | `npm -v` | Check package versions |
| `npmL` | `npm list` | List installed packages |
| `npmL0` | `npm ls --depth=0` | List top-level installed packages |
| `npmst` | `npm start` | Run `npm start` |
| `npmt` | `npm test` | Run `npm test` |
| `npmR` | `npm run` | Run `npm` scripts |
| `npmP` | `npm publish` | Run `npm publish` |
| `npmI` | `npm init` | Run `npm init` |
| `npmi` | `npm info` | Run `npm info` |
| `npmSe` | `npm search` | Run `npm search` |
| `npmrd` | `npm run dev` | Run `npm run dev` |
| `npmrb` | `npm run build` | Run `npm run build` |

## Toggle install/uninstall shortcut

Pressing `F2` twice (`npm_toggle_install_uninstall`) toggles the current command buffer (or the previous two history entries) between `npm install` / `npm i ` and `npm uninstall` / `npm un `, defaulting to `npm install` when no matching command is found.

## Testing

A deterministic, isolated fixture test is provided in `plugins/npm/npm.test.zsh`. It uses a temporary `ZDOTDIR`, `ZSH_CACHE_DIR`, working directory, and stubbed `npm` binary on a temporary `PATH`:

```zsh
zsh -n plugins/npm/npm.plugin.zsh && zsh plugins/npm/npm.test.zsh
```
