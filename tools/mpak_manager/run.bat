@echo off
rem Set up a virtualenv on first run, then launch MPAK Manager. Extra args are passed through.
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    python -m venv .venv || exit /b 1
)
".venv\Scripts\python.exe" -c "import mpak_manager, PySide6" >nul 2>&1
if errorlevel 1 (
    ".venv\Scripts\python.exe" -m pip install -e . || exit /b 1
)
".venv\Scripts\python.exe" -m mpak_manager %*
