# Verification Report — R14-T045 (`plugins/deno`)

- **Timestamp (UTC)**: 2026-11-28T19:55:12.597650+00:00
- **Overall Status**: PASS
- **Cases Executed**: 6 (Success-path: 4, Failure/Edge-state: 2, Passed: 6, Failed: 0)

## Tool Versions

- **python3**: `Python 3.12.3`
- **zsh**: `zsh 5.9 (x86_64-ubuntu-linux-gnu)`
- **git**: `git version 2.56.1`
- **git_branch**: `R14-T045`
- **git_head**: `60a8784e`
- **platform**: `Linux-6.8.0-1070-azure-x86_64-with-glibc2.39`

## Test Cases

### native_syntax_deno_plugin [PASS] (success)
- **Input**: `{"cmd": ["zsh", "-n", "plugins/deno/deno.plugin.zsh"]}`
- **Expected**: `{"returncode": 0}`
- **Actual**: `{"returncode": 0, "stderr": ""}`

### native_syntax_deno_fixture [PASS] (success)
- **Input**: `{"cmd": ["zsh", "-n", "plugins/deno/deno.test.zsh"]}`
- **Expected**: `{"returncode": 0}`
- **Actual**: `{"returncode": 0, "stderr": ""}`

### zsh_fixture_suite [PASS] (success)
- **Input**: `{"cmd": ["zsh", "plugins/deno/deno.test.zsh"]}`
- **Expected**: `{"returncode": 0, "contains": "ALL DENO FIXTURE TESTS PASSED"}`
- **Actual**: `{"returncode": 0, "stdout": "PASS: dc alias expansion\nPASS: dca alias expansion\nPASS: dck alias expansion\nPASS: _comps[deno] binding\nPASS: completion cache file created\nPASS: quoted argv preservation for dc, dca, dck\nPASS: missing deno skips _comps[deno]\nPASS: missing deno skips _deno cache file\nPASS: missing deno dc exits 127\nALL DENO FIXTURE TESTS PASSED", "stderr": "compdump:138: command not found: mv\ncompdump:138: command not found: mv"}`

### entry_points_argv_quoting_and_completions [PASS] (success)
- **Input**: `{"commands": ["dc --output \"dist/my app\" \"src/hello world.ts\"", "dca --reload \"deps/my module.ts\"", "dck --all \"src/app main.ts\""], "deno_stubbed": true}`
- **Expected**: `{"returncode": 0, "alias_argv_calls": [["compile", "--output", "dist/my app", "src/hello world.ts"], ["cache", "--reload", "deps/my module.ts"], ["check", "--all", "src/app main.ts"]], "completions_called": true, "comp_binding": "_deno", "completion_file_nonempty": true}`
- **Actual**: `{"returncode": 0, "alias_argv_calls": [["compile", "--output", "dist/my app", "src/hello world.ts"], ["cache", "--reload", "deps/my module.ts"], ["check", "--all", "src/app main.ts"]], "completions_called": true, "stdout": "COMP_BINDING=_deno", "stderr": "compdump:138: command not found: mv"}`
- **Before state**: `{"completion_file_exists": false}`
- **After state**: `{"completion_file_exists": true, "completion_file_nonempty": true}`

### missing_deno_dependency_branch [PASS] (edge)
- **Input**: `{"command": "dc \"src/main.ts\"", "deno_on_path": false}`
- **Expected**: `{"shell_returncode": 0, "source_ok": true, "comp_binding": "UNSET", "dc_exit_status": 127, "completion_file_exists": false}`
- **Actual**: `{"shell_returncode": 0, "stdout": "SOURCE_OK=1\nCOMP_BINDING=UNSET\nDC_EXIT=127", "stderr": "compdump:138: command not found: mv\n/tmp/r14_t045_2t6jrikf/zdot_miss/.zshrc:9: command not found: deno"}`
- **Before state**: `{"completion_file_exists": false, "work_dir_entries": []}`
- **After state**: `{"completion_file_exists": false, "work_dir_entries": []}`

### user_config_isolation [PASS] (edge)
- **Input**: `{"checked_path": "/home/vscode/.zshrc"}`
- **Expected**: `{"unchanged": true}`
- **Actual**: `{"unchanged": true}`
- **Before state**: `{"path": "/home/vscode/.zshrc", "exists": true, "size": 95, "mtime_ns": 1795893748275786495}`
- **After state**: `{"path": "/home/vscode/.zshrc", "exists": true, "size": 95, "mtime_ns": 1795893748275786495}`

