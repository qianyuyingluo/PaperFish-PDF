@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\pythonw.exe" (
    echo PaperFish Python environment is missing.
    pause
    exit /b 1
)
set PYTHONUTF8=1
start "" ".venv\Scripts\pythonw.exe" "app.py"
