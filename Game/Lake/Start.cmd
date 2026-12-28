@echo off
setlocal
cd /d "%~dp0"
where python.exe >nul 2>nul
if errorlevel 1 goto manual
python -B "%~dp0serve.py"
if not errorlevel 1 exit /b
:manual
start "" "%~dp0index.html"
exit /b
