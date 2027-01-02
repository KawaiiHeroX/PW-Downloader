#!/usr/bin/env bash
set -euo pipefail

# Always run from repository root regardless of where the script is invoked
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "${REPO_ROOT}"

PYTHON_BIN="${PYTHON:-python3}"
if ! command -v "${PYTHON_BIN}" >/dev/null 2>&1; then
    echo "[ERROR] python3 not found. Install Python 3.10+ (e.g. brew install python) and retry." >&2
    exit 1
fi

if [ ! -x ".venv/bin/python" ]; then
    echo "[Build] Creating virtual environment in .venv..."
    "${PYTHON_BIN}" -m venv .venv
fi

VENV_PY=".venv/bin/python"

echo "[Build] Installing dependencies and PyInstaller..."
"${VENV_PY}" -m pip install --upgrade pip
"${VENV_PY}" -m pip install -r requirements.txt pyinstaller

echo "[Build] Compiling dist/pw-downloader..."
"${VENV_PY}" -m PyInstaller --noconfirm --clean --onefile --console \
    --name pw-downloader \
    --exclude-module tkinter \
    --exclude-module PIL \
    --exclude-module unittest \
    --exclude-module pydoc \
    --exclude-module doctest \
    run.py

chmod +x dist/pw-downloader

ARCH="$(uname -m)"
echo ""
echo "[Done] Built standalone macOS (${ARCH}) executable: ${REPO_ROOT}/dist/pw-downloader"
