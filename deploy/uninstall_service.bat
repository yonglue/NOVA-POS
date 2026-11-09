@echo off
chcp 65001 >nul 2>&1
setlocal

net session >nul 2>&1
if %errorLevel% neq 0 (
    echo [ERROR] Must run as Administrator.
    pause
    exit /b 1
)

set "NSSM=%~dp0nssm.exe"
set "SERVICE_NAME=TOS-ERP-Backend"

if not exist "%NSSM%" (
    echo [ERROR] nssm.exe not found in %~dp0
    pause
    exit /b 1
)

sc query "%SERVICE_NAME%" >nul 2>&1
if %errorLevel% neq 0 (
    echo [INFO] Service not installed. Nothing to do.
    pause
    exit /b 0
)

echo [INFO] Stopping service...
"%NSSM%" stop "%SERVICE_NAME%" >nul 2>&1
timeout /t 3 /nobreak >nul

echo [INFO] Removing service...
"%NSSM%" remove "%SERVICE_NAME%" confirm
if %errorLevel% neq 0 (
    echo [ERROR] Failed to remove service
    pause
    exit /b 1
)

echo.
echo [OK] Service removed. Data in C:\TOS-ERP\ was NOT deleted.
pause
exit /b 0
