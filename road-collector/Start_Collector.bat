@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto deps
where py >nul 2>nul
if errorlevel 1 goto missing
py -3 -c "import sys; assert sys.version_info >= (3,11)" || goto missing
py -3 -m venv .venv || goto failed
:deps
".venv\Scripts\python.exe" -c "import overturemaps, shapely, tkinter" >nul 2>nul
if not errorlevel 1 goto launch
echo Installing Overture Maps dependencies. This is only needed on first run.
".venv\Scripts\python.exe" -m pip install "overturemaps==2.1.1" "shapely>=2,<3" || goto failed
:launch
".venv\Scripts\python.exe" collector.py
if errorlevel 1 goto failed
exit /b 0
:missing
echo Install Python 3.11 or newer from https://www.python.org/downloads/windows/ with the Python launcher and Tcl/Tk enabled.
pause
exit /b 1
:failed
echo Setup or execution failed. See the message above. You can also use Start_OSM_Only.bat without installing Overture dependencies.
pause
exit /b 1
