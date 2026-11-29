@echo off
setlocal
chcp 65001 >nul 2>&1

set "ISCC=C:\Program Files\Inno Setup 7\ISCC.exe"
if not exist "%ISCC%" set "ISCC=C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" set "ISCC=C:\Program Files\Inno Setup 6\ISCC.exe"

if not exist "%ISCC%" (
    echo [ERROR] ISCC.exe not found - Inno Setup 6 or 7 required.
    echo        Install Inno Setup from https://jrsoftware.org/isdl.php
    pause
    exit /b 1
)

echo ============================================================
echo  TOS ERP - Building TOSERP_Setup.exe
echo ============================================================

if not exist "%~dp0nssm.exe" (
    echo [ERROR] deploy\nssm.exe is missing.
    echo         Download NSSM 2.24 win64 from https://nssm.cc/download
    echo         Extract win64\nssm.exe and copy to: %~dp0nssm.exe
    echo         Verify SHA256 against deploy\nssm.exe.sha256.
    pause
    exit /b 1
)

if not exist "%~dp0redist\postgresql-16.x-windows-x64.exe" (
    echo [ERROR] PostgreSQL 16 offline installer is missing.
    echo         Put it here: %~dp0redist\postgresql-16.x-windows-x64.exe
    echo         Rename the official EDB installer to exactly this filename.
    pause
    exit /b 1
)

if not exist "%~dp0..\dist\win\tos-print-agent-win64\node\node.exe" (
    echo [INFO] Building print-agent payload...
    powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0..\packaging\build-print-agent.ps1"
    if errorlevel 1 (
        echo [ERROR] print-agent packaging failed.
        pause
        exit /b 1
    )
)

cd /d "%~dp0"

"%ISCC%" TOSERP.iss

if errorlevel 1 (
    echo.
    echo [ERROR] Build failed. Check the log above.
    pause
    exit /b 1
)

echo.
echo ============================================================
echo  BUILD SUCCESSFUL
echo  Output: ..\build_setup\TOSERP_Setup_4.11.1.exe
echo ============================================================
pause

REM ---------- Code signing (P1-15) ----------
REM   SmartScreen requiere certificado de firma; se omite si no esta configurado,
REM   firma automatica si SIGNTOOL_CERT (ruta pfx) + SIGNTOOL_PASSWORD estan definidos.
if defined SIGNTOOL_CERT (
    if exist "%SIGNTOOL_CERT%" (
        signtool sign /fd sha256 /f "%SIGNTOOL_CERT%" /p "%SIGNTOOL_PASSWORD%" ^
            /tr http://timestamp.digicert.com /td sha256 ^
            "..\build_setup\TOSERP_Setup_4.11.1.exe"
        if errorlevel 1 (
            echo [ERROR] Code signing failed.
            pause
            exit /b 1
        ) else (
            echo [OK] Setup signed.
        )
    ) else (
        echo [WARN] SIGNTOOL_CERT set but file not found: %SIGNTOOL_CERT%
    )
) else (
    echo [INFO] No code-signing cert configured. Skipping signing.
)

endlocal
exit /b 0
