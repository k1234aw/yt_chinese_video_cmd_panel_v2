#!/usr/bin/env bash
set -e

CDPATH= cd -- "$(dirname -- "${BASH_SOURCE[0]}")"

venv_dir=".venv-linux"
venv_python="$venv_dir/bin/python"
setup_marker="$venv_dir/.setup-complete"

printf '%s\n\n' 'FIRST TIME SETUP'

if ! command -v python3 >/dev/null 2>&1 ||
   ! python3 -c 'import sys; sys.exit(sys.version_info < (3, 10))'; then
    printf '%s\n' '[ERROR] Install Python 3.10 or newer and make python3 available on PATH.' >&2
    exit 1
fi

printf '%s\n' '[1/3] Creating virtual environment...'
mkdir -p "$venv_dir"
: > "$setup_marker"
if ! python3 -m venv "$venv_dir"; then
    printf '%s\n' '[ERROR] Check that venv and pip are installed for python3, then rerun bash INSTALL.sh.' >&2
    exit 1
fi

printf '\n%s\n' '[2/3] Updating pip...'
"$venv_python" -m pip install --upgrade pip

printf '\n%s\n' '[3/3] Installing packages...'
"$venv_python" -m pip install -r requirements.txt
printf '%s\n' complete > "$setup_marker"

printf '\n%s\n' \
    'Python setup complete.' \
    'Install FFmpeg (ffmpeg and ffprobe) on PATH or put both Linux binaries in tools/ffmpeg/bin.' \
    'Install the Noto Sans SC SemiBold subtitle font.' \
    'Run bash START.sh and select [3] SYSTEM CHECK.'
