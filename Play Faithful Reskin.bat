@echo off
setlocal
title PRISM RIOT - Faithful OpenLF2 Reskin

rem Runs the real, unmodified OpenLF2 executable with the original LF2 rules
rem and loads only the original-art Prism reskin mod.
set "ROOT=%~dp0"
set "EXE=%ROOT%..\OpenLF2\openlf2.exe"
set "INSTALLER=%ROOT%..\OpenLF2-main\LF2_v2.0a.exe"
set "MOD=%ROOT%mods\prism-reskin"
set "CFG=%ROOT%userdata"

if not exist "%EXE%" (
    echo OpenLF2 was not found at:
    echo   %EXE%
    pause
    exit /b 1
)
if not exist "%INSTALLER%" (
    echo The supplied LF2 v2.0a game-data installer was not found at:
    echo   %INSTALLER%
    pause
    exit /b 1
)
if not exist "%MOD%\package.manifest" (
    echo The Prism reskin mod is missing:
    echo   %MOD%
    pause
    exit /b 1
)
if not exist "%CFG%" mkdir "%CFG%"

start "" /D "%ROOT%..\OpenLF2" "%EXE%" --installer "%INSTALLER%" --config-dir "%CFG%" --mod "%MOD%"
if errorlevel 1 (
    echo OpenLF2 could not be started.
    pause
    exit /b 1
)
exit /b 0
