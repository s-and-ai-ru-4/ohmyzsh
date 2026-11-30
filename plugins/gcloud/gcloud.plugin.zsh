#####################################################
# gcloud plugin for oh-my-zsh                       #
# Author: Ian Chesal (github.com/ianchesal)         #
#####################################################

if [[ -z "${CLOUDSDK_HOME}" ]]; then
  search_locations=(
    "$HOME/google-cloud-sdk"
    "/usr/local/share/google-cloud-sdk"
    "/usr/local/google-cloud-sdk"
    "/usr/local/Caskroom/google-cloud-sdk/latest/google-cloud-sdk"
    "/opt/homebrew/Caskroom/google-cloud-sdk/latest/google-cloud-sdk"
    "/opt/homebrew/share/google-cloud-sdk"
    "/usr/share/google-cloud-sdk"
    "/snap/google-cloud-sdk/current"
    "/snap/google-cloud-cli/current"
    "/usr/lib/google-cloud-sdk"
    "/usr/lib64/google-cloud-sdk"
    "/opt/google-cloud-sdk"
    "/opt/google-cloud-cli"
    "/opt/local/libexec/google-cloud-sdk"
    "$HOME/.asdf/installs/gcloud/*/"
  )

  for gcloud_sdk_location in $search_locations; do
    if [[ -d "${gcloud_sdk_location}" ]]; then
      CLOUDSDK_HOME="${gcloud_sdk_location}"
      break
    fi
  done
  unset search_locations gcloud_sdk_location
elif [[ ! -d "${CLOUDSDK_HOME}" ]]; then
  print -u2 "gcloud plugin: CLOUDSDK_HOME is set to '${CLOUDSDK_HOME}', but the directory does not exist. Check your path or unset CLOUDSDK_HOME to use auto-detection."
  return 1
fi

if (( ${+CLOUDSDK_HOME} )); then
  # Source path file
  if [[ -e "${CLOUDSDK_HOME}/path.zsh.inc" ]]; then
    if [[ ! -r "${CLOUDSDK_HOME}/path.zsh.inc" ]]; then
      print -u2 "gcloud plugin: '${CLOUDSDK_HOME}/path.zsh.inc' exists but is not readable. Run 'chmod +r ${CLOUDSDK_HOME}/path.zsh.inc' and retry."
      return 126
    fi
    source "${CLOUDSDK_HOME}/path.zsh.inc"
  fi

  # Look for completion file in different paths
  for comp_file (
    "${CLOUDSDK_HOME}/completion.zsh.inc"             # default location
    "/usr/share/google-cloud-sdk/completion.zsh.inc"  # apt-based location
  ); do
    if [[ -e "${comp_file}" ]]; then
      if [[ ! -r "${comp_file}" ]]; then
        print -u2 "gcloud plugin: '${comp_file}' exists but is not readable. Run 'chmod +r ${comp_file}' and retry."
        return 126
      fi
      source "${comp_file}"
      break
    fi
  done
  unset comp_file

  export CLOUDSDK_HOME
fi
