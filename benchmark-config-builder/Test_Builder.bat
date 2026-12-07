@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if not errorlevel 1 (
    py -3 -m unittest -v test_builder
) else (
    python -m unittest -v test_builder
)
pause
