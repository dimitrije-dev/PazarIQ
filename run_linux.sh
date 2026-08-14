#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [[ ! -x .venv/bin/python ]]; then
  python3 -m venv .venv
fi
if ! .venv/bin/python -c 'import PySide6, polars, sqlalchemy, httpx, bs4, matplotlib, xlsxwriter, jinja2, pydantic, platformdirs, keyring' 2>/dev/null; then
  .venv/bin/python -m pip install --upgrade pip
  .venv/bin/python -m pip install -e .
fi
exec .venv/bin/python run.py "$@"

