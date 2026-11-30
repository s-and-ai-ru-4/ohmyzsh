# R14-T034 verification evidence

This directory contains the task-specific executable contract check in `check.py`.

## Run and record evidence

From the repository root, run:

```sh
bash work/R14-T034/run.sh
```

The runner records the Zsh and Python versions, performs the native syntax check, executes
the isolated success and failure assertions, and writes the actual output to
`work/R14-T034/evidence.txt`. Fixtures are created in a temporary directory and removed
automatically.

## Inputs and expected results

The success case calls `node-docs 'guides/my api *'` with a matching file present. The
expected browser-helper input is exactly one URL argument containing the literal space and
wildcard, followed by the default `all` URL. The fixture file must remain unchanged.

The edge case makes `node --version` return status 37. `node-docs` must propagate status
37 and must not invoke `open_command`. The checker reports actual arguments, exit statuses,
stdout/stderr, and before/after fixture state; any mismatch exits non-zero.

Rerun `bash work/R14-T034/run.sh` after changing the plugin or checker to refresh the
recorded evidence.
