@echo off
setlocal
set "GEO=%~dp0.venv\Scripts\python.exe"
if not exist "%GEO%" set "GEO=%USERPROFILE%\Dev\NoHesi\Outils\geo\Scripts\python.exe"
"%GEO%" -I -X utf8 -B "%~dp0Outils\Test-Geo.py"
if errorlevel 1 (
 pause
 exit /b 1
)
if not "%1"=="--sans-pause" pause
