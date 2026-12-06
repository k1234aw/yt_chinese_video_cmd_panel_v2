#!/usr/bin/env bash
set -e

CDPATH= cd -- "$(dirname -- "${BASH_SOURCE[0]}")"

venv_dir=".venv-linux"
venv_python="$venv_dir/bin/python"
setup_marker="$venv_dir/.setup-complete"

if [[ ! -x "$venv_python" || ! -s "$setup_marker" ]]; then
    printf '%s\n\n' 'FIRST TIME SETUP REQUIRED'
    printf '%s\n' 'Setup creates the Python environment and installs yt-dlp and faster-whisper.'
    printf '%s' 'Run setup now? [y/N] '
    if ! IFS= read -r answer; then
        printf '\n%s\n' 'Run bash INSTALL.sh to set up the Python environment.' >&2
        exit 1
    fi
    case "$answer" in
        [Yy]|[Yy][Ee][Ss]) bash ./INSTALL.sh ;;
        *) exit 0 ;;
    esac
fi

"$venv_python" panel.py || {
    status=$?
    printf '\n%s\n' '[ERROR] Panel failed. Try running bash INSTALL.sh again.' >&2
    exit "$status"
}
