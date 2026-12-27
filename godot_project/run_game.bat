@echo off
setlocal
set "PROJ=%~dp0"
if "%PROJ:~-1%"=="\" set "PROJ=%PROJ:~0,-1%"

set "GODOT="

rem 1. Check if godot is on PATH
where godot >nul 2>&1 && set "GODOT=godot"
if not defined GODOT (where godot4 >nul 2>&1 && set "GODOT=godot4")

rem 2. Search the extracted folder, parent folder, Downloads, Desktop, and Program Files
if not defined GODOT (
    for %%D in ("%PROJ%" "%PROJ%\.." "%USERPROFILE%\Downloads" "%USERPROFILE%\Desktop" "C:\Program Files" "C:\Godot") do (
        if exist "%%~D" (
            for /f "delims=" %%F in ('dir /b /s "%%~D\Godot_v4*win64.exe" 2^>nul') do (
                if not defined GODOT set "GODOT=%%F"
            )
        )
    )
)

if not defined GODOT (
    echo [ERROR] Could not find Godot_v4*win64.exe automatically.
    echo Open Godot directly, click Import, and choose:
    echo   "%PROJ%\project.godot"
    echo Then press F5 to play!
    pause
    exit /b 1
)

echo Launching: "%GODOT%" --path "%PROJ%"
start "" "%GODOT%" --path "%PROJ%"
