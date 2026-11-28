# Pull Request Description — R14-T045

## Suggested PR Title
`fix(deno): ensure completions directory exists and add isolated fixture test`

## Suggested Commit Message (Conventional Commits)
```text
fix(deno): ensure completions dir exists and add isolated fixture test

Ensure `plugins/deno/deno.plugin.zsh` creates the completions cache
directory locally without leaking variables when sourced in isolated
environments, document prerequisites and isolated testing in
`plugins/deno/README.md`, and add a deterministic zsh fixture test
covering `dc`, `dca`, `dck`, argument quoting, and the missing-`deno`
branch.
```

---

## Summary

- **Task**: `R14-T045` (1 of 5) — Environment isolation for `plugins/deno`
- **Student**: Shubh Khandelwal (`2601010348`)
- **Base Repository**: `https://github.com/s-and-ai-ru-4/ohmyzsh` (organization fork; do **not** submit assignment PRs directly to upstream `ohmyzsh/ohmyzsh`)
- **Head Branch**: `R14-T045`

## What Changed

1. **`plugins/deno/deno.plugin.zsh`**:
   - Wrapped completion setup in an anonymous function so no temporary variable leaks into the caller's shell.
   - Added a safe fallback for `ZSH_CACHE_DIR` (`${ZSH_CACHE_DIR:-${ZSH:-.}/cache}/completions`) and ensured the completions directory is created (`mkdir -p`) before writing `_deno`, making standalone/isolated plugin sourcing deterministic.
   - Preserved the early return when `deno` is absent (`if (( ! $+commands[deno] )); then return; fi`) and all existing aliases (`dc`, `dca`, `dck`, etc.).
2. **`plugins/deno/README.md`**:
   - Documented the `deno` CLI prerequisite and missing-dependency behavior.
   - Documented all aliases (including `dc` -> `deno compile`, `dca` -> `deno cache`, `dck` -> `deno check`) and how to run the isolated fixture test.
3. **`plugins/deno/deno.test.zsh`**:
   - Added a deterministic zsh fixture test using temporary `ZDOTDIR`, `ZSH_CACHE_DIR`, working directory, and stubbed `deno` on a temporary `PATH` (no real `deno` runtime invoked, no user/global config touched).
   - Verifies `dc`, `dca`, and `dck` alias expansion, quoting preservation for arguments with spaces, completion registration (`_comps[deno]=_deno`) and cache creation, and the missing-`deno` edge state (exit status `127`, no `_comps[deno]` binding, no `_deno` file).
4. **`work/R14-T045/check.py`** *(coursework evidence — remove `work/R14-T045/` before any later upstream PR)*:
   - Automated check invoking `zsh -n plugins/deno/deno.plugin.zsh`, `zsh -n plugins/deno/deno.test.zsh`, `zsh plugins/deno/deno.test.zsh`, and isolated Python-driven `zsh` checks.
   - Logs stubbed `argv` as JSON arrays to strictly assert quoting, records before/after state and tool versions in `work/R14-T045/results.json` and `work/R14-T045/report.md`, rejects zero-case runs, and exits non-zero on any failure.

## Verification Command

```zsh
zsh -n plugins/deno/deno.plugin.zsh && python3 work/R14-T045/check.py
```

## AI-Assisted Disclosure (per `CONTRIBUTING.md`)

Generated with Gemini and then reviewed and tested manually.
