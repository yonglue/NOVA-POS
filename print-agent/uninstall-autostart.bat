@echo off
title TOS Print Agent - Quitar inicio automatico
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0windows\uninstall-autostart.ps1"
echo.
pause
