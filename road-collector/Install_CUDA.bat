@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
 echo Run Start_Collector.bat first to create the environment.
 pause
 exit /b 1
)
".venv\Scripts\python.exe" -m pip install "cupy-cuda12x[ctk]"
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -c "import cupy as c; print(c.cuda.runtime.getDeviceCount()); print(c.arange(10).sum().item())"
if errorlevel 1 goto failed
echo CUDA test passed.
pause
exit /b 0
:failed
echo CUDA setup failed. CPU mode remains available. Check NVIDIA driver and CUDA compatibility.
pause
exit /b 1
