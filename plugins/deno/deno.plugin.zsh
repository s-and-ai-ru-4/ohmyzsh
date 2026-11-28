# ALIASES
alias dc='deno compile'
alias dca='deno cache'
alias dck='deno check'
alias dfmt='deno fmt'
alias dh='deno help'
alias dli='deno lint'
alias drn='deno run'
alias drA='deno run -A'
alias drw='deno run --watch'
alias dsv='deno serve'
alias dts='deno test'
alias dup='deno upgrade'

# COMPLETION FUNCTION
if (( ! $+commands[deno] )); then
  return
fi

() {
  local completions_dir="${ZSH_CACHE_DIR:-${ZSH:-.}/cache}/completions"
  [[ -d "$completions_dir" ]] || command mkdir -p "$completions_dir"

  # If the completion file doesn't exist yet, we need to autoload it and
  # bind it to `deno`. Otherwise, compinit will have already done that.
  if [[ ! -f "$completions_dir/_deno" ]]; then
    typeset -g -A _comps
    autoload -Uz _deno
    _comps[deno]=_deno
  fi

  zmodload -F zsh/files b:zf_mv
  () {
    local TMPPREFIX="$completions_dir/._deno"
    zf_mv -f -- =( deno completions zsh ) "$completions_dir/_deno"
  } &|
}
