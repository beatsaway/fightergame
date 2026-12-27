@echo off
setlocal EnableExtensions
title PRISM RIOT - Standalone

rem PRISM RIOT is a self-contained standalone build from the OpenLF2 source fork.
rem It uses the bundled game-data directory and generated art/audio; no external
rem OpenLF2 installation or LF2 installer download is required.
set "ROOT=%~dp0"
set "GAME_DIR=%ROOT%PrismRiot"
set "EXE=%GAME_DIR%\PrismRiot.exe"
set "GAME_DATA=%ROOT%game-data"
set "MOD=%ROOT%mods\prism-reskin"
set "CFG=%ROOT%userdata"

if not exist "%EXE%" (
    echo PrismRiot.exe was not found at:
    echo   %EXE%
    echo Re-download the repository; the PrismRiot runtime is part of it.
    pause
    exit /b 1
)
if not exist "%MOD%\package.manifest" (
    echo The Prism Riot reskin data is missing:
    echo   %MOD%
    pause
    exit /b 1
)
if not exist "%GAME_DATA%\data\data.txt" (
    echo The bundled gameplay data is missing:
    echo   %GAME_DATA%
    pause
    exit /b 1
)
if not exist "%CFG%" mkdir "%CFG%"

start "" /D "%GAME_DIR%" "%EXE%" --game-data "%GAME_DATA%" --config-dir "%CFG%" --mod "%MOD%"
if errorlevel 1 (
    echo Prism Riot could not be started.
    pause
    exit /b 1
)
exit /b 0
