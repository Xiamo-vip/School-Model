@echo off
setlocal
set "BL=%BLENDER_EXE%"
if not defined BL if exist "%ProgramFiles%\Blender Foundation\Blender 5.3\blender.exe" set "BL=%ProgramFiles%\Blender Foundation\Blender 5.3\blender.exe"
if not defined BL set "BL=blender.exe"
set "FILE=%~dp0Cultivar.json"
if not "%~1"=="" set "FILE=%~f1"
"%BL%" -b --factory-startup --disable-autoexec -t 4 --python-exit-code 5 -P "%~dp0cultivar.py" -- --spec "%FILE%"
set RC=%ERRORLEVEL%
echo Exit code: %RC%
if not "%V20_NONINTERACTIVE%"=="1" pause
exit /b %RC%
