@echo off
setlocal
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0godot_project\launch.ps1"
if errorlevel 1 pause
