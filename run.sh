#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

export PYTHONDONTWRITEBYTECODE=1
export PYTHONUTF8=1
export PYTHONIOENCODING=utf-8

PORT="${MKV_EXTRACTOR_PORT:-5000}"
SUBKIT_URL="http://127.0.0.1:${PORT}"

if command -v python3 >/dev/null 2>&1; then
    PYTHON_CMD="python3"
elif command -v python >/dev/null 2>&1; then
    PYTHON_CMD="python"
else
    echo "[ERROR] Python 3.10 or newer was not found on PATH."
    exit 1
fi

if ! "$PYTHON_CMD" -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)"; then
    echo "[ERROR] Python 3.10 or newer is required."
    exit 1
fi

if [ ! -x ".venv/bin/python" ]; then
    echo "Setting up SubKit environment (first run only)..."
    "$PYTHON_CMD" -m venv .venv
fi

if ! ".venv/bin/python" -B -c "import flask, py_subtitle_extractor, rich" >/dev/null 2>&1; then
    echo "Installing required packages (first run only)..."
    ".venv/bin/python" -B -m pip install --quiet --disable-pip-version-check -r requirements.txt
fi

clear || true
".venv/bin/python" -B -m utils.terminal_ui "$SUBKIT_URL"

(
    sleep 2
    if command -v open >/dev/null 2>&1; then
        open "$SUBKIT_URL" >/dev/null 2>&1 || true
    elif command -v xdg-open >/dev/null 2>&1; then
        xdg-open "$SUBKIT_URL" >/dev/null 2>&1 || true
    fi
) &

exec ".venv/bin/python" -B app.py
