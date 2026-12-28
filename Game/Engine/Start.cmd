@echo off
setlocal
cd /d "%~dp0"
where python.exe >nul 2>nul
if errorlevel 1 goto need
python -B "%~dp0serve.py"
if not errorlevel 1 exit /b
:need
echo This viewing mode requires Python 3 and Chromium with hardware WebGL 2.
echo You can instead open ..\..\Campus.blend in Blender.
pause
exit /b 1
