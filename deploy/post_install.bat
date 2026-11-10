@echo off
REM ============================================================
REM  TOS ERP - Post-Install Automation
REM  Called by TOSERP_Setup.exe
REM  Args: %1=PG superuser pwd, %2=Admin pwd, %3=Install dir, %4=PG bin, %5=PG service
REM ============================================================
set "PG_PASS=%~1"
set "ADMIN_PASS=%~2"
set "INSTALL_DIR=%~3"
set "PG_BIN=%~4"
set "PG_SERVICE=%~5"

if "%INSTALL_DIR%"=="" exit /b 1
if "%PG_BIN%"=="" set "PG_BIN=C:\Program Files\PostgreSQL\16\bin"
if "%PG_SERVICE%"=="" set "PG_SERVICE=postgresql-x64-16"

setlocal enabledelayedexpansion
chcp 65001 >nul 2>&1

if not exist "%INSTALL_DIR%" mkdir "%INSTALL_DIR%"
if not exist "%INSTALL_DIR%\logs" mkdir "%INSTALL_DIR%\logs"
if not exist "%INSTALL_DIR%\deploy" mkdir "%INSTALL_DIR%\deploy"

echo [INFO] Generating random secrets...
for /f "delims=" %%P in ('powershell -NoProfile -Command "$r=[Security.Cryptography.RandomNumberGenerator]::Create();$b=New-Object byte[] 24;$r.GetBytes($b);[Convert]::ToBase64String($b).Replace('/','_').Replace('+','-')"') do set "DB_PWD=%%P"
for /f "delims=" %%P in ('powershell -NoProfile -Command "$r=[Security.Cryptography.RandomNumberGenerator]::Create();$b=New-Object byte[] 48;$r.GetBytes($b);[Convert]::ToBase64String($b).Replace('/','_').Replace('+','-')"') do set "JWT_SECRET=%%P"
for /f "delims=" %%P in ('powershell -NoProfile -Command "$r=[Security.Cryptography.RandomNumberGenerator]::Create();$b=New-Object byte[] 6;$r.GetBytes($b);[Convert]::ToBase64String($b).Replace('/','_').Replace('+','-')"') do set "MASTER_PIN=%%P"

REM ---------- 使用 pgpass 文件，彻底绕过 PGPASSWORD 环境变量的转义坑 ----------
set "PGPASS_FILE=%TEMP%\tos_pgpass_%RANDOM%.conf"
echo localhost:5432:*:postgres:%PG_PASS%> "!PGPASS_FILE!"
set "PGPASSFILE=!PGPASS_FILE!"

echo [INFO] Creating PostgreSQL user tos_erp...
"%PG_BIN%\psql.exe" -U postgres -h localhost -tAc "SELECT 1 FROM pg_roles WHERE rolname='tos_erp'" > "%TEMP%\tos_check.txt" 2>nul
set /p USER_EXISTS=<"%TEMP%\tos_check.txt"
del /q "%TEMP%\tos_check.txt" 2>nul

if "!USER_EXISTS!"=="1" (
    "%PG_BIN%\psql.exe" -U postgres -h localhost -c "ALTER USER tos_erp WITH PASSWORD '!DB_PWD!';" >nul
) else (
    "%PG_BIN%\psql.exe" -U postgres -h localhost -c "CREATE USER tos_erp WITH PASSWORD '!DB_PWD!';" >nul
    if errorlevel 1 (
        echo [ERROR] Failed to create PG user (wrong superuser password?)
        del /q "!PGPASS_FILE!" 2>nul
        exit /b 1
    )
)

echo [INFO] Creating database tos_erp...
"%PG_BIN%\psql.exe" -U postgres -h localhost -tAc "SELECT 1 FROM pg_database WHERE datname='tos_erp'" > "%TEMP%\tos_db_check.txt" 2>nul
set /p DB_EXISTS=<"%TEMP%\tos_db_check.txt"
del /q "%TEMP%\tos_db_check.txt" 2>nul

if "!DB_EXISTS!"=="1" (
    echo [INFO] Database exists, keeping data.
) else (
    "%PG_BIN%\psql.exe" -U postgres -h localhost -c "CREATE DATABASE tos_erp OWNER tos_erp ENCODING 'UTF8';" >nul
)

"%PG_BIN%\psql.exe" -U postgres -h localhost -c "GRANT ALL PRIVILEGES ON DATABASE tos_erp TO tos_erp;" >nul
del /q "!PGPASS_FILE!" 2>nul

echo [INFO] Writing .env...
set "ENV_FILE=%INSTALL_DIR%\.env"
> "%ENV_FILE%" echo TK_DATABASE_URL=postgresql+psycopg://tos_erp:!DB_PWD!@localhost:5432/tos_erp
>> "%ENV_FILE%" echo TK_JWT_SECRET=!JWT_SECRET!
>> "%ENV_FILE%" echo TK_MASTER_PIN=!MASTER_PIN!
>> "%ENV_FILE%" echo TK_ADMIN_USER=admin
>> "%ENV_FILE%" echo TK_ADMIN_PASSWORD=!ADMIN_PASS!
>> "%ENV_FILE%" echo TK_CORS_ORIGINS=http://localhost:8000,http://127.0.0.1:8000
>> "%ENV_FILE%" echo TK_STRICT_SECURITY=0
>> "%ENV_FILE%" echo TK_AUTO_CREATE_TABLES=1
>> "%ENV_FILE%" echo TK_STRICT_MIGRATION=0

set "CRED_FILE=%INSTALL_DIR%\deploy\db_credentials.bat"
> "%CRED_FILE%" echo @echo off
>> "%CRED_FILE%" echo set "PGHOST=localhost"
>> "%CRED_FILE%" echo set "PGPORT=5432"
>> "%CRED_FILE%" echo set "PGUSER=tos_erp"
>> "%CRED_FILE%" echo set "PGPASSWORD=!DB_PWD!"
>> "%CRED_FILE%" echo set "PGDATABASE=tos_erp"

REM --- 权限收紧 ---
icacls "%ENV_FILE%" /inheritance:r /grant:r "Administrators:F" "SYSTEM:F" >nul 2>&1
icacls "%CRED_FILE%" /inheritance:r /grant:r "Administrators:F" "SYSTEM:F" >nul 2>&1

set "SERVICE_NAME=TOS-ERP-Backend"
set "NSSM=%INSTALL_DIR%\deploy\nssm.exe"

sc query "%SERVICE_NAME%" >nul 2>&1
if not errorlevel 1 (
    "%NSSM%" stop "%SERVICE_NAME%" >nul 2>&1
    timeout /t 2 /nobreak >nul
    "%NSSM%" remove "%SERVICE_NAME%" confirm >nul 2>&1
)

echo [INFO] Registering Windows service...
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

netsh advfirewall firewall delete rule name="TOS-ERP-8000" >nul 2>&1
netsh advfirewall firewall add rule name="TOS-ERP-8000" dir=in action=allow protocol=TCP localport=8000 >nul

if exist "%INSTALL_DIR%\deploy\backup_daily.bat" (
    schtasks /Delete /TN "TOS-ERP-Backup" /F >nul 2>&1
    schtasks /Create /TN "TOS-ERP-Backup" /TR "\"%INSTALL_DIR%\deploy\backup_daily.bat\"" /SC DAILY /ST 03:00 /RL HIGHEST /F >nul 2>&1
)

echo [INFO] Starting service...
"%NSSM%" start "%SERVICE_NAME%" >nul 2>&1
timeout /t 5 /nobreak >nul

set "SVC_STATUS="
for /f "delims=" %%s in ('powershell -NoProfile -Command "(Get-Service -Name '%SERVICE_NAME%' -ErrorAction SilentlyContinue).Status"') do set "SVC_STATUS=%%s"
if /i not "!SVC_STATUS!"=="Running" (
    echo [WARN] Service installed but NOT RUNNING yet.
) else (
    echo [OK] Service is RUNNING
)
exit /b 0
