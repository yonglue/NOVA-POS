@echo off
chcp 65001 >nul 2>&1
setlocal
title NOVA POS - Acceso directo

echo ============================================================
echo   NOVA POS - Crear icono en esta computadora
echo ============================================================
echo.
echo   Este archivo crea el icono NOVA POS en el escritorio.
echo   Se puede copiar con USB a cada caja de la tienda.
echo.
echo   En la computadora principal (servidor) la IP se ve asi:
echo     Sistema -^> Sistema -^> "Direccion de esta computadora"
echo.

if "%~1"=="" (
  set /p "HOSTIP=IP del servidor (ej. 192.168.1.50): "
) else (
  set "HOSTIP=%~1"
)
if not defined HOSTIP (
  echo [ERROR] Debe indicar la IP del servidor.
  pause
  exit /b 1
)

set "BASEURL=http://%HOSTIP%:8000"
set "APPNAME=NOVA POS"
echo.
echo   Servidor : %BASEURL%
echo.

set "EDGE="
if not defined EDGE if exist "%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe" set "EDGE=%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe"
if not defined EDGE if exist "%ProgramFiles%\Microsoft\Edge\Application\msedge.exe" set "EDGE=%ProgramFiles%\Microsoft\Edge\Application\msedge.exe"
if not defined EDGE if exist "%LocalAppData%\Microsoft\Edge\Application\msedge.exe" set "EDGE=%LocalAppData%\Microsoft\Edge\Application\msedge.exe"
if not defined EDGE (
  for /f "tokens=2,*" %%A in ('reg query "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\msedge.exe" /ve 2^>nul ^| findstr /i "REG_SZ"') do set "EDGE=%%B"
)
if not defined EDGE (
  echo [ERROR] Microsoft Edge no esta instalado en esta computadora.
  echo         Instale Edge y vuelva a ejecutar este archivo.
  pause
  exit /b 1
)

set "ICODIR=%LOCALAPPDATA%\NOVA POS"
set "ICO=%ICODIR%\nova-desktop.ico"
if not exist "%ICODIR%" mkdir "%ICODIR%"
if not exist "%ICO%" (
  powershell -NoProfile -ExecutionPolicy Bypass -Command "try { Invoke-WebRequest -UseBasicParsing -Uri '%BASEURL%/brand/windows/nova-desktop.ico' -OutFile '%ICO%' } catch { }" >nul 2>&1
)

set "LNK=%USERPROFILE%\Desktop\%APPNAME%.lnk"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ws=New-Object -ComObject WScript.Shell; $s=$ws.CreateShortcut('%LNK%'); $s.TargetPath='%EDGE%'; $s.Arguments='--app=%BASEURL%'; $s.WorkingDirectory='%USERPROFILE%'; $s.Description='NOVA POS'; if (Test-Path '%ICO%') { $s.IconLocation='%ICO%' }; $s.Save()"
if errorlevel 1 (
  echo [ERROR] No se pudo crear el acceso directo.
  pause
  exit /b 1
)

echo [OK] Icono creado en el escritorio: %APPNAME%
echo      Doble clic para abrir NOVA POS en modo aplicacion.
echo.
pause
exit /b 0