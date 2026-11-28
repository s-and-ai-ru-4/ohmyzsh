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

- `plugins/conda/README.md`: Added a complete end-to-end usage example (setup with `environment.yml`, commands `cncf "environment.yml"`, `cna "ml-lab"`, `cnab`, expected output, and state verification) plus prerequisites and isolated testing instructions.
- `plugins/conda/conda.test.zsh`: Added a deterministic, isolated zsh fixture test that verifies the README usage example commands exist and executes them against a stubbed `conda` command in a temporary working directory and `ZDOTDIR`, asserting quoted `argv` preservation, state transitions, and the missing-`conda` edge state.
- `work/R14-T047/`: Added `check.py` and generated verification evidence (`results.json`, `report.md`) for coursework task `R14-T047` (Shubh Khandelwal, `2601010348`); to be removed before any later upstream PR.

## Other comments:

- **Verification command**: `zsh -n plugins/conda/conda.plugin.zsh && python3 work/R14-T047/check.py` (7/7 checks passed).
- **AI-assisted disclosure**: Generated with Gemini and reviewed/tested manually.

Fixes #13
