# conda plugin

The conda plugin provides aliases for `conda`, usually installed via anaconda or miniconda.

## Prerequisites

- `conda` CLI available on `PATH` (for example via Anaconda or Miniconda).

To use it, add `conda` to the plugins array in your zshrc file:

```zsh
plugins=(... conda)
```

## Aliases

| Alias | Command | Description |
| :--- | :--- | :--- |
| `cna` | `conda activate` | Activate the specified conda environment |
| `cnab` | `conda activate base` | Activate the base conda environment |
| `cncf` | `conda env create -f` | Create a new conda environment from a YAML file |
| `cncn` | `conda create -y -n` | Create a new conda environment with the given name |
| `cnconf` | `conda config` | View or modify conda configuration |
| `cncp` | `conda create -y -p` | Create a new conda environment with the given prefix |
| `cncr` | `conda create -n` | Create new virtual environment with given name |
| `cncss` | `conda config --show-source` | Show the locations of conda configuration sources |
| `cnde` | `conda deactivate` | Deactivate the current conda environment |
| `cnel` | `conda env list` | List all available conda environments |
| `cni` | `conda install` | Install given package |
| `cniy` | `conda install -y` | Install given package without confirmation |
| `cnl` | `conda list` | List installed packages in the current environment |
| `cnle` | `conda list --export` | Export the list of installed packages in the current environment |
| `cnles` | `conda list --explicit > spec-file.txt` | Export the list of installed packages in the current environment to a spec file |
| `cnr` | `conda remove` | Remove given package |
| `cnrn` | `conda remove -y -all -n` | Remove all packages in the specified environment |
| `cnrp` | `conda remove -y -all -p` | Remove all packages in the specified prefix |
| `cnry` | `conda remove -y` | Remove given package without confirmation |
| `cnsr` | `conda search` | Search conda repositories for package |
| `cnu` | `conda update` | Update conda package manager |
| `cnua` | `conda update --all` | Update all installed packages |
| `cnuc` | `conda update conda` | Update conda package manager |

## Usage example

The following end-to-end example creates a conda environment from a local YAML file, activates it, and switches back to `base`. It is executed automatically in `plugins/conda/conda.test.zsh` (using a temporary directory and a stubbed `conda` command) so the documentation stays in sync with the plugin.

### Setup

Create a minimal `environment.yml` file in your project directory:

```yaml
name: ml-lab
dependencies:
  - python=3.11
```

### Commands

```zsh
cncf "environment.yml"
cna "ml-lab"
cnab
```

### Expected output and state verification

1. `cncf "environment.yml"` expands to `conda env create -f "environment.yml"` and creates the `ml-lab` environment from `environment.yml`.
2. `cna "ml-lab"` expands to `conda activate "ml-lab"` and sets the active environment to `ml-lab`.
3. `cnab` expands to `conda activate base` and switches the active environment back to `base`.

## Testing

Run the isolated fixture test (which uses a temporary `ZDOTDIR`, working directory, and stubbed `conda` on a temporary `PATH` without touching any real conda installation or user configuration):

```zsh
zsh -n plugins/conda/conda.plugin.zsh && zsh plugins/conda/conda.test.zsh
```
