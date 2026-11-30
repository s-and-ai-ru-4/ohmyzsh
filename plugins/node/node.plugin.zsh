# Open the Node.js API documentation for the installed version.
# Keep the complete URL as one argument so section names containing spaces or
# glob characters are passed literally to the browser helper.
function node-docs {
  local section="${1:-all}"
  local version
  version=$(node --version) || return $?
  open_command "https://nodejs.org/docs/${version}/api/${section}.html"
}
