@echo off
title NOVA POS Print Agent - Instalar inicio automatico
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0windows\install-autostart.ps1" -StartNow
echo.
pause
