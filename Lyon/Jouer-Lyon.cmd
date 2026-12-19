@echo off
setlocal
cd /d "%~dp0"
set "UE=%LYON_UNREAL%"
if not defined UE set "UE=%USERPROFILE%\Epic Games\UE_5.9"
if not exist "%UE%\Engine\Binaries\Win64\UnrealEditor.exe" set "UE=%ProgramFiles%\Epic Games\UE_5.9"
if not exist "%UE%\Engine\Binaries\Win64\UnrealEditor.exe" goto moteur
if not exist "Jeu\Content\Territoire\parcours.json" goto donnees
if not exist "Jeu\Binaries\Win64\UnrealEditor-Rives.dll" goto compiler
start "" "%UE%\Engine\Binaries\Win64\UnrealEditor.exe" "%~dp0Jeu\Lyon.uproject" -game -NoSplash -NoP4 -NoLiveCoding -NoAnalytics -NoRestoreOpenAssetTabs -LyonDistance=.63 -NoLyonPCG -NoLyonNatif
exit /b
:moteur
echo Unreal Engine 5.9 introuvable. Definir LYON_UNREAL vers le dossier UE_5.9.
goto fin
:donnees
echo Dossier Jeu\Content\Territoire absent. Consulter README.md.
goto fin
:compiler
echo Module Rives absent. Compiler avec Outils\Moteur.ps1 compiler dans PowerShell.
:fin
pause
exit /b 1
