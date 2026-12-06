@echo off
cd /d "%~dp0"
echo Select OSM as the data source in the app. No third-party packages needed.
py -3 collector.py --osm
if errorlevel 1 pause
