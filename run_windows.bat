@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" py -3 -m venv .venv
.venv\Scripts\python.exe -c "import PySide6, polars, sqlalchemy, httpx, bs4, matplotlib, xlsxwriter, jinja2, pydantic, platformdirs, keyring" >nul 2>nul
if errorlevel 1 (
  .venv\Scripts\python.exe -m pip install --upgrade pip
  .venv\Scripts\python.exe -m pip install -e .
)
.venv\Scripts\python.exe run.py %*
endlocal

