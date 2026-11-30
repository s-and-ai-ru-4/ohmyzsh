# gcloud

This plugin provides completion support and environment setup for the
[Google Cloud SDK CLI](https://cloud.google.com/sdk/gcloud/).

To use it, add `gcloud` to the plugins array in your zshrc file:

```zsh
plugins=(... gcloud)
```

It relies on you having installed the SDK using one of the supported options
listed [here](https://cloud.google.com/sdk/install).

## Plugin Options

* Set `CLOUDSDK_HOME` in your `zshrc` file before you load oh-my-zsh if you have
your GCloud SDK installed in a non-standard location. The plugin will use this
as the base for your SDK if it finds it set already.

* If you do not have a `python2` in your `PATH` you'll also need to set the
`CLOUDSDK_PYTHON` environment variable at the end of your `.zshrc`. This is
used by the SDK to call a compatible interpreter when you run one of the
SDK commands.

## Troubleshooting & Diagnostics

If `CLOUDSDK_HOME` is misconfigured or SDK files cannot be accessed, the plugin reports actionable diagnostic messages to stderr:

1. **Non-existent `CLOUDSDK_HOME` directory**:
   - **Diagnostic**: `gcloud plugin: CLOUDSDK_HOME is set to '...', but the directory does not exist. Check your path or unset CLOUDSDK_HOME to use auto-detection.`
   - **Exit status**: `1`
   - **Resolution**: Verify that the configured directory path exists or unset `CLOUDSDK_HOME` in your `.zshrc` to fall back to auto-detection.

2. **Unreadable SDK files (`path.zsh.inc` or `completion.zsh.inc`)**:
   - **Diagnostic**: `gcloud plugin: '...' exists but is not readable. Run 'chmod +r ...' and retry.`
   - **Exit status**: `126`
   - **Resolution**: Fix file permissions with `chmod +r <file>`.

## Testing

An isolated test fixture is provided in `plugins/gcloud/gcloud.test.zsh` and verified by `work/R14-T058/check.py`:

```zsh
# Verify syntax
zsh -n plugins/gcloud/gcloud.plugin.zsh

# Run standalone fixture test
zsh plugins/gcloud/gcloud.test.zsh

# Run complete coursework verification harness
python3 work/R14-T058/check.py
```
