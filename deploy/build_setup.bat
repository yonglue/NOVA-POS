@echo off
setlocal
chcp 65001 >nul 2>&1

set "ISCC=C:\Program Files\Inno Setup 7\ISCC.exe"

if not exist "%ISCC%" (
    echo [ERROR] ISCC.exe not found at %ISCC%
    echo        Please install Inno Setup 7 from https://jrsoftware.org/isdl.php
    pause
    exit /b 1
)

echo ============================================================
echo  TOS ERP - Building TOSERP_Setup.exe
echo ============================================================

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
echo  Output: ..\build_setup\TOSERP_Setup_4.5.0.exe
echo ============================================================
pause
endlocal
exit /b 0
