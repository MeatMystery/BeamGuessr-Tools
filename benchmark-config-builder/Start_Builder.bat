@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if not errorlevel 1 (
    py -3 builder.py
    if errorlevel 1 pause
    exit /b
)
where python >nul 2>nul
if not errorlevel 1 (
    python builder.py
    if errorlevel 1 pause
    exit /b
)
echo Python 3 with Tkinter is required. Install from https://www.python.org/downloads/windows/
pause
