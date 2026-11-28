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

- `plugins/composer/composer.plugin.zsh`: Guarded `export PATH="$PATH:$__composer_bin_dir"` with `[[ -n "$__composer_bin_dir" ]]` so an empty `composer global config bin-dir` result does not append a trailing colon (current directory) to `PATH`.
- `plugins/composer/composer.test.zsh`: Added a repeatable, self-cleaning zsh test entry point (`trap 'rm -rf "$TMP_ROOT"' EXIT INT TERM`) that runs `zsh -n`, verifies `c`, `ccp`, and `cdo` alias expansion and quoted `argv` preservation, checks global `bin-dir` `PATH` integration using a stubbed `composer` binary (no PHP, Composer, or network services required), tests the missing-`composer` (`127`) branch, and propagates failures with a non-zero exit status.
- `work/R14-T049/`: Added `check.py` and generated verification evidence (`results.json`, `report.md`) for coursework task `R14-T049` (Shubh Khandelwal, `2601010348`); to be removed before any later upstream PR.

## Other comments:

- **Verification command**: `zsh -n plugins/composer/composer.plugin.zsh && python3 work/R14-T049/check.py` (7/7 checks passed).
- **AI-assisted disclosure**: Generated with Gemini and reviewed/tested manually.

Fixes #15
