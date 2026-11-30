# Don't try to load nvm if command already available.
# nvm is a function, so use which rather than the commands hash.
which nvm &>/dev/null && return

# Resolve NVM_DIR in one place, keeping the documented precedence:
# explicit NVM_DIR, ~/.nvm, XDG config, then Homebrew.
function _omz_nvm_resolve_dir {
  if [[ -d "$HOME/.nvm" ]]; then
    NVM_DIR="$HOME/.nvm"
  else
    local xdg_nvm="${XDG_CONFIG_HOME:-$HOME/.config}/nvm"
    if [[ -d "$xdg_nvm" ]]; then
      NVM_DIR="$xdg_nvm"
    elif (( $+commands[brew] )); then
      NVM_HOMEBREW="${NVM_HOMEBREW:-${HOMEBREW_PREFIX:-$(brew --prefix)}/opt/nvm}"
      if [[ -d "$NVM_HOMEBREW" ]]; then
        NVM_DIR="$NVM_HOMEBREW"
      fi
    fi
  fi

  [[ -n "$NVM_DIR" ]] && export NVM_DIR
}

if [[ -z "$NVM_DIR" ]]; then
  _omz_nvm_resolve_dir
fi
unfunction _omz_nvm_resolve_dir

if [[ -z "$NVM_DIR" ]] || [[ ! -f "$NVM_DIR/nvm.sh" ]]; then
  return
fi

function _omz_nvm_setup_completion {
  local _nvm_completion
  # Load nvm bash completion.
  for _nvm_completion in "$NVM_DIR/bash_completion" "$NVM_HOMEBREW/etc/bash_completion.d/nvm"; do
    if [[ -f "$_nvm_completion" ]]; then
      autoload -U +X bashcompinit && bashcompinit
      # Bypass compinit in nvm's bash completion script.
      ZSH_VERSION= source "$_nvm_completion"
      break
    fi
  done
  unfunction _omz_nvm_setup_completion
}

function _omz_nvm_setup_autoload {
  if ! zstyle -t ':omz:plugins:nvm' autoload; then
    unfunction _omz_nvm_setup_autoload
    return
  fi

  # Load the version selected by a .nvmrc in the current directory.
  function load-nvmrc {
    local nvmrc_path="$(nvm_find_nvmrc)"
    local nvm_silent=""
    zstyle -t ':omz:plugins:nvm' silent-autoload && nvm_silent="--silent"

    if [[ -n "$nvmrc_path" ]]; then
      local nvmrc_node_version="$(nvm version "$(command cat "$nvmrc_path" | tr -dc '[:print:]')")"

      if [[ "$nvmrc_node_version" = "N/A" ]]; then
        nvm install
      elif [[ "$nvmrc_node_version" != "$(nvm version)" ]]; then
        nvm use $nvm_silent
      fi
    elif [[ -n "$(PWD=$OLDPWD nvm_find_nvmrc)" ]] && [[ "$(nvm version)" != "$(nvm version default)" ]]; then
      [[ -z $nvm_silent ]] && echo "Reverting to nvm default version"
      nvm use default $nvm_silent
    fi
  }

  autoload -U add-zsh-hook
  add-zsh-hook chpwd load-nvmrc
  load-nvmrc
  unfunction _omz_nvm_setup_autoload
}

if zstyle -t ':omz:plugins:nvm' lazy; then
  # Load nvm on first use of a Node.js-related command.
  zstyle -a ':omz:plugins:nvm' lazy-cmd nvm_lazy_cmd
  nvm_lazy_cmd=(_omz_nvm_load nvm node npm npx pnpm pnpx yarn corepack $nvm_lazy_cmd)
  eval "
    function $nvm_lazy_cmd {
      for func in $nvm_lazy_cmd; do
        if (( \$+functions[\$func] )); then
          unfunction \$func
        fi
      done
      [[ -f \"\$NVM_DIR/nvm.sh\" ]] && source \"\$NVM_DIR/nvm.sh\"
      _omz_nvm_setup_completion
      _omz_nvm_setup_autoload
      if [[ \"\$0\" != _omz_nvm_load ]]; then
        \"\$0\" \"\$@\"
      fi
    }
  "
  unset nvm_lazy_cmd
else
  source "$NVM_DIR/nvm.sh"
  _omz_nvm_setup_completion
  _omz_nvm_setup_autoload
fi
