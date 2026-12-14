@echo off
setlocal
if not defined UE_ROOT set "UE_ROOT=%ProgramFiles%\Epic Games\UE_5.8"
set "BUILD=%UE_ROOT%\Engine\Build\BatchFiles\Build.bat"
set "EDITOR=%UE_ROOT%\Engine\Binaries\Win64\UnrealEditor.exe"
if not exist "%BUILD%" (
    echo Unreal Engine 5.8 introuvable. Definir UE_ROOT puis relancer.
    pause
    exit /b 1
)
call "%BUILD%" DouaEditor Win64 Development "-Project=%~dp0Doua.uproject" -WaitMutex -MaxParallelActions=5
if errorlevel 1 (
    pause
    exit /b 1
)
"%EDITOR%" "%~dp0Doua.uproject" -game -NoLiveCoding -nosplash %*
exit /b %errorlevel%
