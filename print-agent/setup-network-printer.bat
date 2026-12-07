@echo off
setlocal
title NOVA POS - Configurar impresora de red
if "%~1"=="" (
  echo Uso: setup-network-printer.bat ^<IP-del-servidor^> [puerto] [nombre-cola]
  echo Ejemplo: setup-network-printer.bat 192.168.0.8
  pause
  exit /b 1
)
set "HOST=%~1"
set "PORT=%~2"
if "%PORT%"=="" set "PORT=9100"
set "QUEUE=%~3"
if "%QUEUE%"=="" set "QUEUE=POS-80"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0windows\setup-network-printer.ps1" -HostAddress %HOST% -Port %PORT% -QueueName "%QUEUE%" -Force -TestPrint
echo.
pause
