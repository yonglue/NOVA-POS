@echo off
REM ============================================================
REM  TOS ERP - Post-Install Automation
REM  Called by TOSERP_Setup.exe
REM  Args: %1=PG superuser pwd, %2=Admin pwd, %3=Install dir
REM ============================================================
REM  IMPORTANT: capture args BEFORE enabling delayed expansion,
REM  otherwise ! and ^ in passwords get re-expanded and silently lost.
set "PG_PASS=%~1"
set "ADMIN_PASS=%~2"
set "INSTALL_DIR=%~3"
set "PG_BIN=%~4"
set "PG_SERVICE=%~5"
if "%PG_BIN%"=="" set "PG_BIN=C:\Program Files\PostgreSQL\16\bin"
if "%PG_SERVICE%"=="" set "PG_SERVICE=postgresql-x64-16"

setlocal enabledelayedexpansion
chcp 65001 >nul 2>&1

if "%INSTALL_DIR%"=="" (
    echo [ERROR] INSTALL_DIR not provided
    exit /b 1
)

REM ---------- Ensure target directory structure exists ----------
echo [INFO] Ensuring directory structure...
if not exist "%INSTALL_DIR%" mkdir "%INSTALL_DIR%"
if not exist "%INSTALL_DIR%\logs" mkdir "%INSTALL_DIR%\logs"
if not exist "%INSTALL_DIR%\backups" mkdir "%INSTALL_DIR%\backups"
if not exist "%INSTALL_DIR%\uploads" mkdir "%INSTALL_DIR%\uploads"
if not exist "%INSTALL_DIR%\deploy" mkdir "%INSTALL_DIR%\deploy"

echo [INFO] Generating random secrets...
for /f "delims=" %%P in ('powershell -NoProfile -Command "$r=[Security.Cryptography.RandomNumberGenerator]::Create();$b=New-Object byte[] 24;$r.GetBytes($b);[Convert]::ToBase64String($b).Replace('/','_').Replace('+','-')"') do set "DB_PWD=%%P"
for /f "delims=" %%P in ('powershell -NoProfile -Command "$r=[Security.Cryptography.RandomNumberGenerator]::Create();$b=New-Object byte[] 48;$r.GetBytes($b);[Convert]::ToBase64String($b).Replace('/','_').Replace('+','-')"') do set "JWT_SECRET=%%P"
for /f "delims=" %%P in ('powershell -NoProfile -Command "$r=[Security.Cryptography.RandomNumberGenerator]::Create();$b=New-Object byte[] 6;$r.GetBytes($b);[Convert]::ToBase64String($b).Replace('/','_').Replace('+','-')"') do set "MASTER_PIN=%%P"

if "!DB_PWD!"=="" (
    echo [ERROR] Failed to generate DB password
    exit /b 1
)

set "PGPASSWORD=%PG_PASS%"

if not exist "%PG_BIN%\psql.exe" (
    echo [ERROR] psql.exe not found at %PG_BIN%
    exit /b 1
)

echo [INFO] Creating PostgreSQL user tos_erp...
"%PG_BIN%\psql.exe" -U postgres -h localhost -tAc "SELECT 1 FROM pg_roles WHERE rolname='tos_erp'" > "%TEMP%\tos_erp_check.txt" 2>nul
set /p USER_EXISTS=<"%TEMP%\tos_erp_check.txt"
del /q "%TEMP%\tos_erp_check.txt" 2>nul

if "!USER_EXISTS!"=="1" (
    echo [INFO] User exists, updating password...
    "%PG_BIN%\psql.exe" -U postgres -h localhost -c "ALTER USER tos_erp WITH PASSWORD '!DB_PWD!';" >nul
) else (
    "%PG_BIN%\psql.exe" -U postgres -h localhost -c "CREATE USER tos_erp WITH PASSWORD '!DB_PWD!';" >nul
    if errorlevel 1 (
        echo [ERROR] Failed to create PG user (wrong superuser password?)
        exit /b 1
    )
)

echo [INFO] Creating database tos_erp...
"%PG_BIN%\psql.exe" -U postgres -h localhost -tAc "SELECT 1 FROM pg_database WHERE datname='tos_erp'" > "%TEMP%\tos_erp_db_check.txt" 2>nul
set /p DB_EXISTS=<"%TEMP%\tos_erp_db_check.txt"
del /q "%TEMP%\tos_erp_db_check.txt" 2>nul

if "!DB_EXISTS!"=="1" (
    echo [INFO] Database exists, keeping data.
) else (
    "%PG_BIN%\psql.exe" -U postgres -h localhost -c "CREATE DATABASE tos_erp OWNER tos_erp ENCODING 'UTF8';" >nul
)

"%PG_BIN%\psql.exe" -U postgres -h localhost -c "GRANT ALL PRIVILEGES ON DATABASE tos_erp TO tos_erp;" >nul
set "PGPASSWORD="

echo [INFO] Writing .env...
set "ENV_FILE=%INSTALL_DIR%\.env"
> "%ENV_FILE%" echo TK_DATABASE_URL=postgresql+psycopg://tos_erp:!DB_PWD!@localhost:5432/tos_erp
>> "%ENV_FILE%" echo TK_JWT_SECRET=!JWT_SECRET!
>> "%ENV_FILE%" echo TK_MASTER_PIN=!MASTER_PIN!
>> "%ENV_FILE%" echo TK_ADMIN_USER=admin
>> "%ENV_FILE%" echo TK_ADMIN_PASSWORD=!ADMIN_PASS!
>> "%ENV_FILE%" echo TK_CORS_ORIGINS=http://localhost:8000,http://127.0.0.1:8000
>> "%ENV_FILE%" echo TK_STRICT_SECURITY=0
>> "%ENV_FILE%" echo TK_TRUST_PROXY=0
>> "%ENV_FILE%" echo TK_AUTO_CREATE_TABLES=1
>> "%ENV_FILE%" echo TK_STRICT_MIGRATION=0
>> "%ENV_FILE%" echo TK_RATELIMIT_BACKEND=memory

if not exist "%INSTALL_DIR%\deploy" mkdir "%INSTALL_DIR%\deploy"
set "CRED_FILE=%INSTALL_DIR%\deploy\db_credentials.bat"
> "%CRED_FILE%" echo @echo off
>> "%CRED_FILE%" echo set "PGHOST=localhost"
>> "%CRED_FILE%" echo set "PGPORT=5432"
>> "%CRED_FILE%" echo set "PGUSER=tos_erp"
>> "%CRED_FILE%" echo set "PGPASSWORD=!DB_PWD!"
>> "%CRED_FILE%" echo set "PGDATABASE=tos_erp"

REM ---------- Restrict permissions on secrets (P2-10) ----------
icacls "%ENV_FILE%" /inheritance:r /grant:r "Administrators:F" "SYSTEM:F" >nul 2>&1
icacls "%CRED_FILE%" /inheritance:r /grant:r "Administrators:F" "SYSTEM:F" >nul 2>&1


if not exist "%INSTALL_DIR%\logs" mkdir "%INSTALL_DIR%\logs"
if not exist "%INSTALL_DIR%\backups" mkdir "%INSTALL_DIR%\backups"
if not exist "%INSTALL_DIR%\uploads" mkdir "%INSTALL_DIR%\uploads"

set "SERVICE_NAME=TOS-ERP-Backend"
set "NSSM=%INSTALL_DIR%\deploy\nssm.exe"

if not exist "%NSSM%" (
    echo [ERROR] nssm.exe not found at %NSSM%
    exit /b 1
)

echo [INFO] Registering Windows service...
sc query "%SERVICE_NAME%" >nul 2>&1
if not errorlevel 1 (
    "%NSSM%" stop "%SERVICE_NAME%" >nul 2>&1
    timeout /t 2 /nobreak >nul
    "%NSSM%" remove "%SERVICE_NAME%" confirm >nul 2>&1
)

"%NSSM%" install "%SERVICE_NAME%" "%INSTALL_DIR%\TOSERP.exe"
"%NSSM%" set "%SERVICE_NAME%" AppParameters "--service"
"%NSSM%" set "%SERVICE_NAME%" AppDirectory "%INSTALL_DIR%"
"%NSSM%" set "%SERVICE_NAME%" DisplayName "TOS ERP Backend Service"
"%NSSM%" set "%SERVICE_NAME%" Start SERVICE_AUTO_START
"%NSSM%" set "%SERVICE_NAME%" AppStdout "%INSTALL_DIR%\logs\service-stdout.log"
"%NSSM%" set "%SERVICE_NAME%" AppStderr "%INSTALL_DIR%\logs\service-stderr.log"
"%NSSM%" set "%SERVICE_NAME%" AppRotateFiles 1
"%NSSM%" set "%SERVICE_NAME%" AppRotateOnline 1
"%NSSM%" set "%SERVICE_NAME%" AppRotateBytes 10485760
"%NSSM%" set "%SERVICE_NAME%" AppRestartDelay 10000
"%NSSM%" set "%SERVICE_NAME%" AppThrottle 5000
"%NSSM%" set "%SERVICE_NAME%" AppExit Default Restart
"%NSSM%" set "%SERVICE_NAME%" DependOnService %PG_SERVICE%

echo [INFO] Configuring firewall...
netsh advfirewall firewall delete rule name="TOS-ERP-8000" >nul 2>&1
netsh advfirewall firewall add rule name="TOS-ERP-8000" dir=in action=allow protocol=TCP localport=8000 >nul

echo [INFO] Registering backup task...
schtasks /Delete /TN "TOS-ERP-Backup" /F >nul 2>&1
if exist "%INSTALL_DIR%\deploy\backup_daily.bat" (
    schtasks /Create /TN "TOS-ERP-Backup" /TR "\"%INSTALL_DIR%\deploy\backup_daily.bat\"" /SC DAILY /ST 03:00 /RL HIGHEST /F >nul 2>&1
)

echo [INFO] Starting service...
"%NSSM%" start "%SERVICE_NAME%" >nul 2>&1
timeout /t 5 /nobreak >nul

set "SVC_STATUS="
for /f "delims=" %%s in ('powershell -NoProfile -Command "(Get-Service -Name '%SERVICE_NAME%' -ErrorAction SilentlyContinue).Status"') do set "SVC_STATUS=%%s"
if /i not "!SVC_STATUS!"=="Running" (
    echo [WARN] Service installed but NOT RUNNING yet.
    echo        This is NORMAL if license.json is not yet present.
    echo        Place license.json in %INSTALL_DIR% and restart service.
) else (
    echo [OK] Service is RUNNING
)

echo.
echo ============================================================
echo  TOS ERP - Installation Complete
echo ============================================================
echo  Install Dir: %INSTALL_DIR%
echo  Database   : tos_erp (user: tos_erp)
echo  Service    : TOS-ERP-Backend
echo  URL        : http://localhost:8000
echo.
echo  Next step: activate license by running
echo    powershell -ExecutionPolicy Bypass -File "%INSTALL_DIR%\scripts\get_machine_id.ps1"
echo ============================================================

endlocal
exit /b 0
