# node plugin

This plugin adds the `node-docs` function, which opens the Node.js API documentation
for the installed Node.js version.

To use it, add `node` to the plugins array in your zshrc file:

```zsh
plugins=(... node)
```

## Usage

```zsh
node-docs             # Open the API index
node-docs fs          # Open the fs API section
node-docs 'path'      # Open a named API section
```

The section is passed as one quoted URL argument to `open_command`. Quote section
names containing spaces or shell metacharacters:

```zsh
node-docs 'guides/my api'
```

The function does not perform shell glob expansion on the section value.


If `node --version` fails, `node-docs` returns that command's exit status and does not invoke the browser helper.
