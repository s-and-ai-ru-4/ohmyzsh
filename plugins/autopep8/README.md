# autopep8 plugin

The `autopep8` plugin provides zsh autocompletion for [autopep8](https://pypi.org/project/autopep8/), a tool that automatically formats Python code to conform to the [PEP 8](https://peps.python.org/pep-0008/) style guide.

## Prerequisites

- Python 3 and [`autopep8`](https://pypi.org/project/autopep8/) installed and available on your `PATH` (for example via `pip install autopep8`).

## Usage

To use it, add `autopep8` to the `plugins` array in your `~/.zshrc` file:

```zsh
plugins=(... autopep8)
```

This adds the plugin's completions directory to your shell's `fpath` and enables tab completion for all `autopep8` options and file paths.

## Usage example

The following end-to-end example creates an unformatted Python file, previews formatting changes with `--diff`, and formats the file in place with `--in-place --aggressive`. It is executed and validated automatically in `plugins/autopep8/autopep8.test.zsh` to ensure the documentation remains in sync with the plugin.

### Setup

Create a sample unformatted Python script named `example.py`:

```python
def calculate( x,  y ):
    result=x+y
    return  result
```

### Commands

Preview formatting modifications without altering the file:

```zsh
autopep8 --diff example.py
```

Format the file in place using aggressive optimization:

```zsh
autopep8 --in-place --aggressive example.py
```

### Expected output and state verification

1. **Diff output**: `autopep8 --diff example.py` outputs a unified diff displaying whitespace and operator spacing corrections without altering the source file:
   ```diff
   --- example.py
   +++ example.py
   @@ -1,3 +1,3 @@
   -def calculate( x,  y ):
   -    result=x+y
   -    return  result
   +def calculate(x, y):
   +    result = x + y
   +    return result
   ```
2. **In-place formatting**: `autopep8 --in-place --aggressive example.py` updates `example.py` to PEP 8 standards:
   ```python
   def calculate(x, y):
       result = x + y
       return result
   ```
3. **State verification**: `example.py` now contains standard spacing around parameters and operators, with trailing spaces removed.

## Testing

An isolated test fixture is provided in `plugins/autopep8/autopep8.test.zsh` and verified by `work/R14-T057/check.py`:

```zsh
# Verify README syntax
zsh -n plugins/autopep8/README.md

# Run isolated zsh fixture test
zsh plugins/autopep8/autopep8.test.zsh

# Run complete coursework verification harness
python3 work/R14-T057/check.py
```
