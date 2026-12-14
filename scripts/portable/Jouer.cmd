@echo off
setlocal
pushd "%~dp0" || exit /b 1
title Rhone Rush - Lyon
set "NODE_OPTIONS="
set "NODE_PATH="
if not exist "dist\index.html" goto :incomplete
if not exist "scripts\server.mjs" goto :incomplete
node -e "process.exit(Number(process.versions.node.split('.')[0]) >= 22 ? 0 : 1)" >nul 2>&1
if errorlevel 1 goto :missing
if /I "%~1"=="--configure-tcl" goto :configure
if /I "%~1"=="--no-open" goto :manual
node "scripts\server.mjs" --local --open
goto :end
:manual
node "scripts\server.mjs" --local
goto :end
:configure
node "scripts\server.mjs" --local --configure-tcl
goto :end
:incomplete
echo Extrais d'abord tout le ZIP dans un dossier puis relance Jouer.cmd.
goto :end
:missing
echo Node.js 22 ou plus recent est necessaire. Installe la version LTS de https://nodejs.org/
:end
popd
pause
