@echo off
REM ============================================================
REM  TOS ERP - Install Windows Service (NSSM)
REM  Run as Administrator. Requires nssm.exe in same directory.
REM ============================================================
chcp 65001 >nul 2>&1
setlocal enabledelayedexpansion

net session >nul 2>&1
if %errorLevel% neq 0 (
    echo [ERROR] Must run as Administrator.
    echo         Right-click this file -^> "Run as administrator"
    pause
    exit /b 1
)

set "SCRIPT_DIR=%~dp0"
set "NSSM=%SCRIPT_DIR%nssm.exe"
set "INSTALL_DIR=C:\TOS-ERP"
set "SERVICE_NAME=TOS-ERP-Backend"
set "EXE=%INSTALL_DIR%\TOSERP.exe"
if not defined PG_SERVICE set "PG_SERVICE=postgresql-x64-16"

if not exist "%NSSM%" (
    echo [ERROR] nssm.exe not found in %SCRIPT_DIR%
    echo         Download NSSM 2.24 from https://nssm.cc/download
    echo         Copy win64\nssm.exe to %SCRIPT_DIR%
    pause
    exit /b 1
)
if not exist "%EXE%" (
    echo [ERROR] %EXE% not found
    echo         Copy dist\TOSERP\* into %INSTALL_DIR%\ first
    pause
    exit /b 1
)
sc query "%PG_SERVICE%" >nul 2>&1
if %errorLevel% neq 0 (
    echo [ERROR] PostgreSQL service "%PG_SERVICE%" not found.
    echo         Install PostgreSQL and verify the service name, then re-run.
    pause
    exit /b 1
)
if not exist "%INSTALL_DIR%\.env" (
    echo [ERROR] %INSTALL_DIR%\.env not found
    echo         Run install_all.bat first, or create .env manually.
    pause
    exit /b 1
)

REM ---------- Remove old service if exists ----------
sc query "%SERVICE_NAME%" >nul 2>&1
if %errorLevel% equ 0 (
    echo [INFO] Existing service found, removing it first...
    "%NSSM%" stop "%SERVICE_NAME%" >nul 2>&1
    timeout /t 2 /nobreak >nul
    "%NSSM%" remove "%SERVICE_NAME%" confirm >nul 2>&1
    timeout /t 1 /nobreak >nul
)

REM ---------- Install service ----------
echo [INFO] Installing service %SERVICE_NAME%...
"%NSSM%" install "%SERVICE_NAME%" "%EXE%"
"%NSSM%" set "%SERVICE_NAME%" AppParameters "--service"
if %errorLevel% neq 0 (
    echo [ERROR] Failed to install service
    pause
    exit /b 1
)

REM ---------- Configure: paths and identity ----------
"%NSSM%" set "%SERVICE_NAME%" AppDirectory "%INSTALL_DIR%"
"%NSSM%" set "%SERVICE_NAME%" DisplayName "TOS ERP Backend Service"
"%NSSM%" set "%SERVICE_NAME%" Description "TOS ERP FastAPI backend (port 8000)"
"%NSSM%" set "%SERVICE_NAME%" Start SERVICE_AUTO_START

REM ---------- Configure: log rotation (10MB, daily) ----------
"%NSSM%" set "%SERVICE_NAME%" AppStdout "%INSTALL_DIR%\logs\service-stdout.log"
"%NSSM%" set "%SERVICE_NAME%" AppStderr "%INSTALL_DIR%\logs\service-stderr.log"
"%NSSM%" set "%SERVICE_NAME%" AppRotateFiles 1
"%NSSM%" set "%SERVICE_NAME%" AppRotateOnline 1
"%NSSM%" set "%SERVICE_NAME%" AppRotateBytes 10485760
"%NSSM%" set "%SERVICE_NAME%" AppRotateSeconds 86400

REM ---------- Configure: crash restart policy ----------
"%NSSM%" set "%SERVICE_NAME%" AppRestartDelay 10000
"%NSSM%" set "%SERVICE_NAME%" AppThrottle 5000
"%NSSM%" set "%SERVICE_NAME%" AppExit Default Restart

REM ---------- Configure: start after PostgreSQL ----------
"%NSSM%" set "%SERVICE_NAME%" DependOnService "%PG_SERVICE%"

REM ---------- Start service ----------
echo [INFO] Starting service...
"%NSSM%" start "%SERVICE_NAME%" >nul 2>&1
timeout /t 8 /nobreak >nul

set "SVC_STATUS="
for /f "delims=" %%s in ('powershell -NoProfile -Command "(Get-Service -Name '%SERVICE_NAME%' -ErrorAction SilentlyContinue).Status"') do set "SVC_STATUS=%%s"
if /i not "!SVC_STATUS!"=="Running" (
    echo.
    if not exist "%INSTALL_DIR%\license.json" (
        echo ============================================================
        echo  SERVICE INSTALLED, LICENSE REQUIRED
        echo ============================================================
        echo.
        echo  This is a fresh install. A License is required to start.
        echo.
        echo  Step 1 - Generate machine ID:
        echo    powershell -ExecutionPolicy Bypass -File "%INSTALL_DIR%\scripts\get_machine_id.ps1"
        echo.
        echo  Step 2 - Send the machine code to your vendor.
        echo.
        echo  Step 3 - Save received license.json to:
        echo    %INSTALL_DIR%\license.json
        echo.
        echo  Step 4 - Start service:
        echo    "%NSSM%" start %SERVICE_NAME%
        echo.
        echo ============================================================
        pause
        exit /b 0
    ) else (
        echo [ERROR] Service failed to start even with license.json present.
        echo         Check: %INSTALL_DIR%\logs\service-stderr.log
        pause
        exit /b 1
    )
)

REM ---------- Health check (wait up to 30s) ----------
echo [INFO] Waiting for backend to be ready...
set /a RETRY=0
:WAIT_LOOP
timeout /t 2 /nobreak >nul
for /f "delims=" %%c in ('powershell -NoProfile -Command "try { (Invoke-WebRequest -Uri 'http://127.0.0.1:8000/' -UseBasicParsing -TimeoutSec 2).StatusCode } catch { 0 }"') do set "HTTP=%%c"
if "!HTTP!"=="200" goto :READY
set /a RETRY+=1
if !RETRY! lss 15 goto :WAIT_LOOP
echo [WARN] Backend not responding after 30s. Check logs in %INSTALL_DIR%\logs
pause
exit /b 0

:READY
echo.
echo ============================================================
echo  TOS ERP Backend Service - INSTALLED AND RUNNING
echo ============================================================
echo  Service    : %SERVICE_NAME%
echo  Install Dir: %INSTALL_DIR%
echo  Local URL  : http://localhost:8000
echo  LAN URL    : http://THIS-PC-IP:8000
echo.
echo  Remember to open firewall for LAN clients:
echo    netsh advfirewall firewall add rule name="TOS-ERP-8000" dir=in action=allow protocol=TCP localport=8000
echo ============================================================
pause
exit /b 0
