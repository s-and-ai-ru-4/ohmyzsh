## Standards checklist:

- [x] The PR title is descriptive.
- [x] The PR doesn't replicate another PR which is already open.
- [x] I have read the contribution guide and followed all the instructions.
- [x] The code follows the code style guide detailed in the wiki.
- [x] The code is mine or it's from somewhere with an MIT-compatible license.
- [x] If I used AI tools (ChatGPT, Claude, Gemini, etc.) to assist with this contribution, I've disclosed it below.
- [x] The code is efficient, to the best of my ability, and does not waste computer resources.
- [x] The code is stable and I have tested it myself, to the best of my abilities.
- [ ] If the code introduces new aliases, I provide a valid use case for all plugin users down below. (No new aliases added.)

## Changes:

- `plugins/npm/npm.plugin.zsh`: Simplified `npm_toggle_install_uninstall()` by replacing four duplicated multi-line `case` branches with a compact 4-row transition table (`from`, `to`, `cursor_delta`) and a single shared `BUFFER` rewrite and `CURSOR` update. This makes the prefix-matching state and cursor adjustment conditions immediately clear at a glance while preserving exact observable behavior across all four transitions and the `"npm install"` fallback.
- `plugins/npm/README.md`: Documented the `npm` prerequisite, missing-dependency behavior, complete alias table (including `npmg`, `npmS`, `npmD`), the `npm_toggle_install_uninstall` shortcut, and how to run the isolated fixture test.
- `plugins/npm/npm.test.zsh`: Added a deterministic, isolated zsh characterization and fixture test using temporary `ZDOTDIR`, `ZSH_CACHE_DIR`, working directory, and stubbed `npm` on a temporary `PATH` covering `npmg`, `npmS`, `npmD` argument quoting, all `npm_toggle_install_uninstall` transitions + fallback, stale cache cleanup, and the missing-`npm` branch.
- `work/R14-T046/`: Added `check.py` and generated verification evidence (`results.json`, `report.md`) for coursework task `R14-T046` (Shubh Khandelwal, `2601010348`); to be removed before any later upstream PR.

## Other comments:

- **Verification command**: `zsh -n plugins/npm/npm.plugin.zsh && python3 work/R14-T046/check.py` (7/7 checks passed).
- **AI-assisted disclosure**: Generated with Gemini and reviewed/tested manually.

Fixes #12
