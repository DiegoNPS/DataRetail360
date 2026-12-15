@echo off
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0src\preparar_ia_local.ps1"
if errorlevel 1 pause
