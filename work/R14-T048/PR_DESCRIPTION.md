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

- `plugins/rails/rails.plugin.zsh`: Added actionable stderr diagnostics in `_rails_command` and `_rake_command` when a local binstub (`bin/stubs/rails`, `bin/rails`, `bin/stubs/rake`, `bin/rake`) exists without execute permission (exiting `126` with a `chmod +x` remediation hint) or when `rails`/`rake` is missing from both project binstubs and `PATH` (exiting `127` with a troubleshooting message), and quoted `"$@"` to preserve arguments with spaces.
- `plugins/rails/rails.test.zsh`: Added a deterministic, isolated zsh fixture test exercising the non-executable `bin/rails` failure branch (`126` + diagnostic), applying `chmod +x bin/rails` and verifying the recovered invocation succeeds (`0`) with exact quoted `argv`, checking `rake` and `devlog` (stubbed `tail`), and testing the missing-`rails` (`127`) branch.
- `work/R14-T048/`: Added `check.py` and generated verification evidence (`results.json`, `report.md`) for coursework task `R14-T048` (Shubh Khandelwal, `2601010348`); to be removed before any later upstream PR.

## Other comments:

- **Verification command**: `zsh -n plugins/rails/rails.plugin.zsh && python3 work/R14-T048/check.py` (7/7 checks passed).
- **AI-assisted disclosure**: Generated with Gemini and reviewed/tested manually.

Fixes #14
