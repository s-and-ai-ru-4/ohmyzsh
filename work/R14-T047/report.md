# Verification Report — R14-T047 (`plugins/conda`)

- **Timestamp (UTC)**: 2026-11-28T21:02:38.354463+00:00
- **Overall Status**: PASS
- **Cases Executed**: 7 (Success-path: 5, Failure/Edge-state: 2, Passed: 7, Failed: 0)

## Tool Versions

- **python3**: `Python 3.12.3`
- **zsh**: `zsh 5.9 (x86_64-ubuntu-linux-gnu)`
- **git**: `git version 2.56.1`
- **git_branch**: `R14-T047`
- **git_head**: `abfce729`
- **platform**: `Linux-6.8.0-1070-azure-x86_64-with-glibc2.39`

## Test Cases

### native_syntax_conda_plugin [PASS] (success)
- **Input**: `{"cmd": ["zsh", "-n", "plugins/conda/conda.plugin.zsh"]}`
- **Expected**: `{"returncode": 0}`
- **Actual**: `{"returncode": 0, "stderr": ""}`

### native_syntax_conda_fixture [PASS] (success)
- **Input**: `{"cmd": ["zsh", "-n", "plugins/conda/conda.test.zsh"]}`
- **Expected**: `{"returncode": 0}`
- **Actual**: `{"returncode": 0, "stderr": ""}`

### zsh_fixture_suite [PASS] (success)
- **Input**: `{"cmd": ["zsh", "plugins/conda/conda.test.zsh"]}`
- **Expected**: `{"returncode": 0, "contains": "ALL CONDA FIXTURE TESTS PASSED"}`
- **Actual**: `{"returncode": 0, "stdout": "PASS: README contains executable usage example commands\nPASS: cna alias expansion\nPASS: cnab alias expansion\nPASS: cncf alias expansion\nPASS: README usage example state transitions verified\nPASS: quoted argv preservation for cncf, cna, cnab\nPASS: missing conda still loads cna alias\nPASS: missing conda cna exits 127\nALL CONDA FIXTURE TESTS PASSED", "stderr": "compdump:138: command not found: mv"}`

### readme_usage_example_present [PASS] (success)
- **Input**: `{"file": "plugins/conda/README.md", "expected_commands": ["cncf \"environment.yml\"", "cna \"ml-lab\"", "cnab"]}`
- **Expected**: `{"present_commands": ["cncf \"environment.yml\"", "cna \"ml-lab\"", "cnab"]}`
- **Actual**: `{"present_commands": ["cncf \"environment.yml\"", "cna \"ml-lab\"", "cnab"]}`

### executable_readme_example_and_quoting [PASS] (success)
- **Input**: `{"commands": ["cncf \"environment.yml\"", "cna \"ml-lab\"", "cnab", "cncf \"my configs/env prod.yml\"", "cna \"my data env\""], "conda_stubbed": true}`
- **Expected**: `{"returncode": 0, "argv_calls": [["env", "create", "-f", "environment.yml"], ["activate", "ml-lab"], ["activate", "base"], ["env", "create", "-f", "my configs/env prod.yml"], ["activate", "my data env"]], "state_transitions": ["CREATED:environment.yml", "ACTIVE:ml-lab", "ACTIVE:base", "CREATED:my configs/env prod.yml", "ACTIVE:my data env"]}`
- **Actual**: `{"returncode": 0, "argv_calls": [["env", "create", "-f", "environment.yml"], ["activate", "ml-lab"], ["activate", "base"], ["env", "create", "-f", "my configs/env prod.yml"], ["activate", "my data env"]], "stdout": "Created environment from environment.yml\nActivated environment ml-lab\nActivated environment base\nCreated environment from my configs/env prod.yml\nActivated environment my data env", "stderr": ""}`
- **Before state**: `{"state_file_exists": false}`
- **After state**: `{"state_file_exists": true, "state_transitions": ["CREATED:environment.yml", "ACTIVE:ml-lab", "ACTIVE:base", "CREATED:my configs/env prod.yml", "ACTIVE:my data env"]}`

### missing_conda_dependency_branch [PASS] (edge)
- **Input**: `{"command": "cna \"ml-lab\"", "conda_on_path": false}`
- **Expected**: `{"shell_returncode": 0, "source_ok": true, "cna_exit_status": 127}`
- **Actual**: `{"shell_returncode": 0, "stdout": "SOURCE_OK=1\nCNA_EXIT=127", "stderr": "/tmp/r14_t047_uygve667/zdot_miss/.zshrc:5: command not found: conda"}`
- **Before state**: `{"work_dir_entries": []}`
- **After state**: `{"work_dir_entries": []}`

### user_config_isolation [PASS] (edge)
- **Input**: `{"checked_path": "/home/vscode/.zshrc"}`
- **Expected**: `{"unchanged": true}`
- **Actual**: `{"unchanged": true}`
- **Before state**: `{"path": "/home/vscode/.zshrc", "exists": true, "size": 95, "mtime_ns": 1795893748275786495}`
- **After state**: `{"path": "/home/vscode/.zshrc", "exists": true, "size": 95, "mtime_ns": 1795893748275786495}`

