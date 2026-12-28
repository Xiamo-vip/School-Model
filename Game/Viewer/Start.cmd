@echo off
setlocal
cd /d "%~dp0"
where python.exe >nul 2>nul
if errorlevel 1 (
  start "" "%~dp0index.html"
  exit /b
)
python -B "%~dp0serve.py"
if errorlevel 1 pause
