#!/bin/sh
# Install Agentic Shortcut parser into a dedicated, non-execution virtualenv.
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
DATA="${AGENTOS_DATA:-$HOME/.seals-agentos}"
VENV="$DATA/shortcut-venv"
mkdir -p "$DATA/shortcuts"
chmod 700 "$DATA" "$DATA/shortcuts"
python3 -m venv "$VENV"
"$VENV/bin/python" -m pip install "setuptools==75.8.0" "pytest==8.3.5"
"$VENV/bin/python" -m pip install --no-build-isolation -r "$ROOT/requirements-agentic-shortcut.txt"
printf '%s\n' "Installed metadata-only parser in: $VENV" "Catalog directory: $DATA/shortcuts" "No shortcut target resolution or execution is enabled."
