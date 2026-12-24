#!/usr/bin/env sh
cd "$(dirname "$0")" || exit 1
KIT=../_repos/claude-animation-skills/kit
PY="$KIT/.venv/bin/python"; [ -x "$PY" ] || PY="$KIT/.venv/Scripts/python.exe"; [ -x "$PY" ] || PY=python3
echo "Open http://127.0.0.1:8770"
exec "$PY" -m vstudio.server
