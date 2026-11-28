# Verification Report — R14-T046 (`plugins/npm`)

- **Timestamp (UTC)**: 2026-11-28T20:52:14.533481+00:00
- **Overall Status**: PASS
- **Cases Executed**: 7 (Success-path: 5, Failure/Edge-state: 2, Passed: 7, Failed: 0)

## Tool Versions

- **python3**: `Python 3.12.3`
- **zsh**: `zsh 5.9 (x86_64-ubuntu-linux-gnu)`
- **git**: `git version 2.56.1`
- **git_branch**: `R14-T046`
- **git_head**: `abfce729`
- **platform**: `Linux-6.8.0-1070-azure-x86_64-with-glibc2.39`

## Test Cases

### native_syntax_npm_plugin [PASS] (success)
- **Input**: `{"cmd": ["zsh", "-n", "plugins/npm/npm.plugin.zsh"]}`
- **Expected**: `{"returncode": 0}`
- **Actual**: `{"returncode": 0, "stderr": ""}`

### native_syntax_npm_fixture [PASS] (success)
- **Input**: `{"cmd": ["zsh", "-n", "plugins/npm/npm.test.zsh"]}`
- **Expected**: `{"returncode": 0}`
- **Actual**: `{"returncode": 0, "stderr": ""}`

### zsh_fixture_suite [PASS] (success)
- **Input**: `{"cmd": ["zsh", "plugins/npm/npm.test.zsh"]}`
- **Expected**: `{"returncode": 0, "contains": "ALL NPM FIXTURE TESTS PASSED"}`
- **Actual**: `{"returncode": 0, "stdout": "PASS: npmg alias expansion\nPASS: npmS alias expansion\nPASS: npmD alias expansion\nPASS: _comps[npm] binding\nPASS: stale npm_completion removed\nPASS: toggle install -> uninstall\nPASS: toggle uninstall -> install\nPASS: toggle i -> uninstall\nPASS: toggle un -> install\nPASS: toggle fallback -> npm install\nPASS: quoted argv preservation for npmg, npmS, npmD\nPASS: missing npm skips _npm_completion\nPASS: missing npm npmg exits 127\nALL NPM FIXTURE TESTS PASSED", "stderr": "compdump:138: command not found: mv\ncompdump:138: command not found: mv"}`

### entry_points_argv_quoting_and_completion [PASS] (success)
- **Input**: `{"commands": ["npmg \"my cli tool\" --tag \"next release\"", "npmS \"@scope/my pkg\"", "npmD \"eslint plugin\" --save-exact"], "npm_stubbed": true}`
- **Expected**: `{"returncode": 0, "argv_calls": [["i", "-g", "my cli tool", "--tag", "next release"], ["i", "-S", "@scope/my pkg"], ["i", "-D", "eslint plugin", "--save-exact"]], "comp_binding": "_npm_completion", "stale_npm_completion_exists": false}`
- **Actual**: `{"returncode": 0, "argv_calls": [["i", "-g", "my cli tool", "--tag", "next release"], ["i", "-S", "@scope/my pkg"], ["i", "-D", "eslint plugin", "--save-exact"]], "stdout": "COMP_BINDING=_npm_completion", "stderr": "compdump:138: command not found: mv"}`
- **Before state**: `{"stale_npm_completion_exists": true}`
- **After state**: `{"stale_npm_completion_exists": false}`

### characterization_npm_toggle_install_uninstall [PASS] (success)
- **Input**: `{"buffers": ["npm install lodash", "npm uninstall lodash", "npm i lodash", "npm un lodash", "echo hello"]}`
- **Expected**: `{"returncode": 0, "transitions": ["T1=npm uninstall lodash|2", "T2=npm install lodash|2", "T3=npm uninstall lodash|8", "T4=npm install lodash|5", "T5=npm install|11"]}`
- **Actual**: `{"returncode": 0, "transitions": ["T1=npm uninstall lodash|2", "T2=npm install lodash|2", "T3=npm uninstall lodash|8", "T4=npm install lodash|5", "T5=npm install|11"], "stderr": "/workspaces/ohmyzsh/plugins/npm/npm.plugin.zsh:14: command not found: compdef"}`

### missing_npm_dependency_branch [PASS] (edge)
- **Input**: `{"command": "npmg \"lodash\"", "npm_on_path": false}`
- **Expected**: `{"shell_returncode": 0, "source_ok": true, "fn_npm_completion_defined": false, "comp_binding_not_plugin": true, "npmg_exit_status": 127}`
- **Actual**: `{"shell_returncode": 0, "stdout": "SOURCE_OK=1\nFN_NPM_COMP=0\nCOMP_BINDING=_npm\nNPMG_EXIT=127", "stderr": "compdump:138: command not found: mv\n/tmp/r14_t046_n78wcjyi/zdot_miss/.zshrc:9: command not found: npm"}`
- **Before state**: `{"work_dir_entries": []}`
- **After state**: `{"work_dir_entries": []}`

### user_config_isolation [PASS] (edge)
- **Input**: `{"checked_path": "/home/vscode/.zshrc"}`
- **Expected**: `{"unchanged": true}`
- **Actual**: `{"unchanged": true}`
- **Before state**: `{"path": "/home/vscode/.zshrc", "exists": true, "size": 95, "mtime_ns": 1795893748275786495}`
- **After state**: `{"path": "/home/vscode/.zshrc", "exists": true, "size": 95, "mtime_ns": 1795893748275786495}`

