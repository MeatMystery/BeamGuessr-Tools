@echo off
setlocal
cd /d "%~dp0"
powershell.exe -NoLogo -NoProfile -STA -ExecutionPolicy RemoteSigned -File "%~dp0Monitor-GUI.ps1"
if errorlevel 1 (
  echo.
  echo Monitor could not start. See README.md for troubleshooting.
  pause
)
