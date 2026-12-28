@echo off
REM ============================================================
REM  NOVA POS - All-in-one installer
REM  Steps: check env -> copy exe -> create PG DB -> gen .env
REM         -> install service -> setup task -> open firewall
REM  Run as Administrator.
REM ============================================================
chcp 65001 >nul 2>&1
setlocal enabledelayedexpansion

echo ============================================================
echo  NOVA POS - All-in-one Installer
echo ============================================================
echo.

REM ---------- Admin check ----------
net session >nul 2>&1
if %errorLevel% neq 0 (
    echo [ERROR] Must run as Administrator.
    echo         Right-click this file -^> "Run as administrator"
    pause
    exit /b 1
)

REM ---------- Paths ----------
set "SCRIPT_DIR=%~dp0"
set "DIST_DIR=%SCRIPT_DIR%..\dist\NovaPOS"
set "INSTALL_DIR=C:\NovaPOS"
REM ---------- Detect PostgreSQL (common paths 14-18) ----------
set "PG_BIN="
set "PG_SERVICE="
for %%V in (18 17 16 15 14) do (
    if not defined PG_BIN if exist "C:\Program Files\PostgreSQL\%%V\bin\psql.exe" (
        set "PG_BIN=C:\Program Files\PostgreSQL\%%V\bin"
        set "PG_SERVICE=postgresql-x64-%%V"
    )
)
if not defined PG_BIN (
    set /p "PG_BIN=Enter full path to PostgreSQL bin (no quotes): "
)
if not defined PG_BIN (
    echo [ERROR] PG_BIN is required.
    pause
    exit /b 1
)
if not defined PG_SERVICE (
    set /p "PG_SERVICE=Enter PostgreSQL Windows service name: "
)
if not defined PG_SERVICE (
    echo [ERROR] PG_SERVICE is required.
    pause
    exit /b 1
)

REM ---------- Environment checks ----------
if not exist "%SCRIPT_DIR%nssm.exe" (
    echo [ERROR] nssm.exe missing in %SCRIPT_DIR%
    echo         See nssm_setup.md
    pause
    exit /b 1
)
if not exist "%DIST_DIR%\NovaPOS.exe" (
    echo [ERROR] %DIST_DIR%\NovaPOS.exe not found
    echo         Build first on a Windows machine: powershell -ExecutionPolicy Bypass -File scripts\build_windows.ps1
    echo         Then copy dist\NovaPOS next to this deploy\ folder.
    pause
    exit /b 1
)
sc query "%PG_SERVICE%" >nul 2>&1
if %errorLevel% neq 0 (
    echo [ERROR] PostgreSQL service not found: %PG_SERVICE%
    echo         Install PostgreSQL 16 from https://www.postgresql.org/download/windows/
    pause
    exit /b 1
)
if not exist "%PG_BIN%\psql.exe" (
    echo [ERROR] psql.exe not found in %PG_BIN%
    echo         Check your PostgreSQL installation path.
    pause
    exit /b 1
)

REM ---------- First-run: the customer sets the account in the browser ----------
echo.
echo ============================================================
echo  First-run account setup
echo ============================================================
echo  No admin password is asked here. On first launch the browser
echo  opens the Setup page and the customer creates the account.
echo  A rescue account (superadmin) is generated automatically and
echo  saved to %INSTALL_DIR%\superadmin.txt
echo ============================================================
echo.

REM ---------- Create install directory ----------
echo [INFO] Creating %INSTALL_DIR%...
if not exist "%INSTALL_DIR%" mkdir "%INSTALL_DIR%"
if not exist "%INSTALL_DIR%\logs" mkdir "%INSTALL_DIR%\logs"
if not exist "%INSTALL_DIR%\backups" mkdir "%INSTALL_DIR%\backups"
if not exist "%INSTALL_DIR%\uploads" mkdir "%INSTALL_DIR%\uploads"

REM ---------- Copy exe bundle ----------
echo [INFO] Copying application files...
xcopy "%DIST_DIR%\*" "%INSTALL_DIR%\" /E /I /Y /Q >nul
if %errorLevel% neq 0 (
    echo [ERROR] Failed to copy application files
    pause
    exit /b 1
)
echo [OK] Files copied.
if not exist "%INSTALL_DIR%\deploy" mkdir "%INSTALL_DIR%\deploy"
for %%F in (backup_daily.bat backup_pre_upgrade.ps1 install_service.bat uninstall_service.bat post_install.bat write_pgpass.ps1 verify_upgrade.ps1) do (
    if exist "%SCRIPT_DIR%%%F" copy /Y "%SCRIPT_DIR%%%F" "%INSTALL_DIR%\deploy\%%F" >nul
)

if exist "%SCRIPT_DIR%..\dist\win\novapos-print-agent-win64" (
    echo [INFO] Copying print-agent...
    if not exist "%INSTALL_DIR%\print-agent" mkdir "%INSTALL_DIR%\print-agent"
    xcopy "%SCRIPT_DIR%..\dist\win\novapos-print-agent-win64\*" "%INSTALL_DIR%\print-agent\" /E /I /Y /Q >nul
)

REM ---------- Copy client-setup (icono para otras cajas) ----------
if exist "%SCRIPT_DIR%client-setup" (
    echo [INFO] Copying client-setup...
    if not exist "%INSTALL_DIR%\client-setup" mkdir "%INSTALL_DIR%\client-setup"
    xcopy "%SCRIPT_DIR%client-setup\*" "%INSTALL_DIR%\client-setup\" /E /I /Y /Q >nul
)

REM ---------- Copy helper scripts (get_machine_id.ps1) ----------
echo [INFO] Copying helper scripts...
if not exist "%INSTALL_DIR%\scripts" mkdir "%INSTALL_DIR%\scripts"
if exist "%SCRIPT_DIR%..\scripts\get_machine_id.ps1" (
    xcopy "%SCRIPT_DIR%..\scripts\get_machine_id.ps1" "%INSTALL_DIR%\scripts\" /Y /Q >nul
    echo [OK] get_machine_id.ps1 copied to %INSTALL_DIR%\scripts\get_machine_id.ps1
) else (
    echo [WARN] get_machine_id.ps1 not found in deliverable package
    echo        Customer can request machine code via alternative method
)

REM ---------- Generate random secrets (URL-safe base64) ----------
echo [INFO] Generating random secrets...
for /f "delims=" %%P in ('powershell -NoProfile -Command "[Convert]::ToBase64String([Security.Cryptography.RandomNumberGenerator]::GetBytes(24)).Replace('/','_').Replace('+','-')"') do set "DB_PWD=%%P"
for /f "delims=" %%P in ('powershell -NoProfile -Command "[Convert]::ToBase64String([Security.Cryptography.RandomNumberGenerator]::GetBytes(48)).Replace('/','_').Replace('+','-')"') do set "JWT_SECRET=%%P"
for /f "delims=" %%P in ('powershell -NoProfile -Command "[Convert]::ToBase64String([Security.Cryptography.RandomNumberGenerator]::GetBytes(6)).Replace('/','_').Replace('+','-')"') do set "MASTER_PIN=%%P"
REM Rescue account (superadmin): random per install, never hard-coded.
for /f "delims=" %%P in ('powershell -NoProfile -Command "[Convert]::ToBase64String([Security.Cryptography.RandomNumberGenerator]::GetBytes(18)).Replace('/','_').Replace('+','-')"') do set "SUPER_PASS=%%P"
REM Mobile payment sync token: shared with cloud mirror/business DB sync config.
for /f "delims=" %%P in ('powershell -NoProfile -Command "[Convert]::ToBase64String([Security.Cryptography.RandomNumberGenerator]::GetBytes(32)).Replace('/','_').Replace('+','-')"') do set "MOBILE_SYNC_TOKEN=%%P"

REM Upgrade: keep the existing rescue password. This script rewrites both .env and
REM superadmin.txt; rotating the value would leave superadmin.txt showing a password
REM that no longer logs in (the account exists and is never re-hashed by init-db).
if exist "%INSTALL_DIR%\.env" (
    > "%TEMP%\nova_old_super.txt" powershell -NoProfile -Command "(Get-Content -LiteralPath '%INSTALL_DIR%\.env' | Where-Object {$_ -like 'TK_SUPERADMIN_PASSWORD=*'} | Select-Object -First 1) -replace 'TK_SUPERADMIN_PASSWORD=','' | ForEach-Object { $_.Trim() }"
    set "OLD_SUPER="
    set /p OLD_SUPER=<"%TEMP%\nova_old_super.txt"
    del /q "%TEMP%\nova_old_super.txt" >nul 2>&1
    if defined OLD_SUPER set "SUPER_PASS=!OLD_SUPER!"
    > "%TEMP%\nova_old_mobile.txt" powershell -NoProfile -Command "(Get-Content -LiteralPath '%INSTALL_DIR%\.env' | Where-Object {$_ -like 'TK_MOBILE_SYNC_TOKEN=*'} | Select-Object -First 1) -replace 'TK_MOBILE_SYNC_TOKEN=','' | ForEach-Object { $_.Trim() }"
    set "OLD_MOBILE="
    set /p OLD_MOBILE=<"%TEMP%\nova_old_mobile.txt"
    del /q "%TEMP%\nova_old_mobile.txt" >nul 2>&1
    if defined OLD_MOBILE set "MOBILE_SYNC_TOKEN=!OLD_MOBILE!"
    echo [INFO] upgrade: rescue password preserved; mobile sync token preserved
)

if "!DB_PWD!"=="" (
    echo [ERROR] DB password generation failed
    pause
    exit /b 1
)
if "!JWT_SECRET!"=="" (
    echo [ERROR] JWT secret generation failed
    pause
    exit /b 1
)
if "!MASTER_PIN!"=="" (
    echo [ERROR] MASTER_PIN generation failed
    pause
    exit /b 1
)
echo [OK] Secrets generated.

REM ---------- Write .env ----------
echo [INFO] Writing .env file...
set "ENV_FILE=%INSTALL_DIR%\.env"
> "%ENV_FILE%" echo # NOVA POS .env - generated by install_all.bat
>> "%ENV_FILE%" echo TK_DATABASE_URL=postgresql+psycopg://tos_erp:!DB_PWD!@localhost:5432/tos_erp
>> "%ENV_FILE%" echo TK_JWT_SECRET=!JWT_SECRET!
>> "%ENV_FILE%" echo TK_MASTER_PIN=!MASTER_PIN!
>> "%ENV_FILE%" echo TK_ADMIN_USER=admin
>> "%ENV_FILE%" echo TK_SUPERADMIN_USER=superadmin
>> "%ENV_FILE%" echo TK_SUPERADMIN_PASSWORD=!SUPER_PASS!
>> "%ENV_FILE%" echo TK_MOBILE_SYNC_TOKEN=!MOBILE_SYNC_TOKEN!
>> "%ENV_FILE%" echo TK_CORS_ORIGINS=http://localhost:8000,http://127.0.0.1:8000
>> "%ENV_FILE%" echo TK_STRICT_SECURITY=0
>> "%ENV_FILE%" echo TK_TRUST_PROXY=0
>> "%ENV_FILE%" echo TK_AUTO_CREATE_TABLES=1
>> "%ENV_FILE%" echo TK_STRICT_MIGRATION=0
>> "%ENV_FILE%" echo TK_RATELIMIT_BACKEND=memory
echo [OK] .env written to %ENV_FILE%

if not exist "%INSTALL_DIR%\instance" mkdir "%INSTALL_DIR%\instance"
set "MOBILE_SYNC_FILE=%INSTALL_DIR%\instance\mobile_sync_token.txt"
powershell -NoProfile -Command "[System.IO.File]::WriteAllText($env:MOBILE_SYNC_FILE, $env:MOBILE_SYNC_TOKEN, (New-Object System.Text.UTF8Encoding($false)))" >nul 2>&1
if errorlevel 1 (
    echo [WARN] could not write instance\mobile_sync_token.txt
) else (
    icacls "%MOBILE_SYNC_FILE%" /inheritance:r /grant:r "*S-1-5-32-544:F" "*S-1-5-18:F" >nul 2>&1
    echo [OK] Mobile sync token saved to %MOBILE_SYNC_FILE%
)

REM ---------- Write db_credentials.bat (used by backup_daily.bat) ----------
if not exist "%INSTALL_DIR%\deploy" mkdir "%INSTALL_DIR%\deploy"
set "CRED_FILE=%INSTALL_DIR%\deploy\db_credentials.bat"
echo [INFO] Writing db credentials to %CRED_FILE%
> "%CRED_FILE%" echo @echo off
>> "%CRED_FILE%" echo set "PGHOST=localhost"
>> "%CRED_FILE%" echo set "PGPORT=5432"
>> "%CRED_FILE%" echo set "PGUSER=tos_erp"
>> "%CRED_FILE%" echo set "PGPASSWORD=!DB_PWD!"
>> "%CRED_FILE%" echo set "PGDATABASE=tos_erp"

REM ---------- Rescue account file ----------
set "SUPER_FILE=%INSTALL_DIR%\superadmin.txt"
> "%SUPER_FILE%" echo NOVA POS - cuenta de rescate (superadmin)
>> "%SUPER_FILE%" echo Usuario: superadmin
>> "%SUPER_FILE%" echo Contrasena: !SUPER_PASS!
>> "%SUPER_FILE%" echo.
>> "%SUPER_FILE%" echo El cliente crea su propia cuenta en el primer arranque.
>> "%SUPER_FILE%" echo Guarde este archivo; si se borra no se puede recuperar.
echo [OK] Rescue account saved to %SUPER_FILE%
echo [OK] db_credentials.bat written.

REM ---------- Create PostgreSQL user and database ----------
echo [INFO] Creating PostgreSQL user and database...
set "PG_SUPER_PWD="
set /p "PG_SUPER_PWD=Enter PostgreSQL superuser (postgres) password: "
if "!PG_SUPER_PWD!"=="" (
    echo [ERROR] PostgreSQL superuser password required.
    pause
    exit /b 1
)
set "PGPASSWORD=!PG_SUPER_PWD!"

REM Check if user exists
"%PG_BIN%\psql.exe" -U postgres -h localhost -tAc "SELECT 1 FROM pg_roles WHERE rolname='tos_erp'" > "%TEMP%\tos_erp_check.txt" 2>nul
set /p USER_EXISTS=<"%TEMP%\tos_erp_check.txt"
del /q "%TEMP%\tos_erp_check.txt" 2>nul

if "!USER_EXISTS!"=="1" (
    echo [INFO] User tos_erp already exists, updating password...
    "%PG_BIN%\psql.exe" -U postgres -h localhost -c "ALTER USER tos_erp WITH PASSWORD '!DB_PWD!';" >nul 2>&1
) else (
    echo [INFO] Creating user tos_erp...
    "%PG_BIN%\psql.exe" -U postgres -h localhost -c "CREATE USER tos_erp WITH PASSWORD '!DB_PWD!';" >nul 2>&1
    if !errorLevel! neq 0 (
        echo [ERROR] Failed to create PostgreSQL user (wrong superuser password?)
        pause
        exit /b 1
    )
)

REM Check if database exists
"%PG_BIN%\psql.exe" -U postgres -h localhost -tAc "SELECT 1 FROM pg_database WHERE datname='tos_erp'" > "%TEMP%\tos_erp_db_check.txt" 2>nul
set /p DB_EXISTS=<"%TEMP%\tos_erp_db_check.txt"
del /q "%TEMP%\tos_erp_db_check.txt" 2>nul

if "!DB_EXISTS!"=="1" (
    echo [INFO] Database tos_erp already exists, keeping data.
) else (
    echo [INFO] Creating database tos_erp...
    "%PG_BIN%\psql.exe" -U postgres -h localhost -c "CREATE DATABASE tos_erp OWNER tos_erp ENCODING 'UTF8';" >nul 2>&1
    if !errorLevel! neq 0 (
        echo [ERROR] Failed to create database
        pause
        exit /b 1
    )
)
"%PG_BIN%\psql.exe" -U postgres -h localhost -c "GRANT ALL PRIVILEGES ON DATABASE tos_erp TO tos_erp;" >nul 2>&1
echo [OK] PostgreSQL ready.

REM ---------- Firewall ----------
echo [INFO] Configuring firewall (TCP 8000 for LAN clients)...
netsh advfirewall firewall delete rule name="NovaPOS-8000" >nul 2>&1
netsh advfirewall firewall add rule name="NovaPOS-8000" dir=in action=allow protocol=TCP localport=8000 >nul
if %errorLevel% neq 0 (
    echo [WARN] Failed to add firewall rule. LAN clients may not connect.
    echo        Add manually: netsh advfirewall firewall add rule name="NovaPOS-8000" dir=in action=allow protocol=TCP localport=8000
) else (
    echo [OK] Firewall rule added (TCP 8000).
)

REM ---------- Clear superuser password (security) ----------
set "PGPASSWORD="
set "PG_SUPER_PWD="

REM ---------- First-run Setup only on a fresh install ----------
set "ADMIN_COUNT=0"
call "%CRED_FILE%"
for /f "delims=" %%c in ('"%PG_BIN%\psql.exe" -h %PGHOST% -p %PGPORT% -U %PGUSER% -d %PGDATABASE% -tAc "select count(*) from adminuser" 2^>nul') do set "ADMIN_COUNT=%%c"
if not defined ADMIN_COUNT set "ADMIN_COUNT=0"
set "PGPASSWORD="
if not exist "%INSTALL_DIR%\instance" mkdir "%INSTALL_DIR%\instance"
if "!ADMIN_COUNT!"=="0" (
    type nul > "%INSTALL_DIR%\instance\setup_required"
    echo [OK] Fresh install: customer sets the account on first launch
) else (
    del /q "%INSTALL_DIR%\instance\setup_required" 2>nul
    echo [OK] Existing accounts found: keep normal login (no Setup)
)

REM ---------- Install service ----------
echo.
echo [INFO] Installing Windows service...
call "%SCRIPT_DIR%install_service.bat"
if %errorLevel% neq 0 (
    echo [ERROR] Service installation failed. See logs in %INSTALL_DIR%\logs
    pause
    exit /b 1
)

REM ---------- Register daily backup task ----------
echo.
echo [INFO] Registering daily backup task (03:00)...
schtasks /Delete /TN "NovaPOS-Backup" /F >nul 2>&1
schtasks /Create /TN "NovaPOS-Backup" /TR "\"%INSTALL_DIR%\deploy\backup_daily.bat\"" /SC DAILY /ST 03:00 /RL HIGHEST /F >nul
if %errorLevel% neq 0 (
    echo [WARN] Failed to register backup task.
    echo        Register manually: Task Scheduler -^> Create Basic Task
    echo        Program: %SCRIPT_DIR%backup_daily.bat  Time: 03:00 daily
) else (
    echo [OK] Backup task registered (daily 03:00).
)

REM ---------- Detect LAN IP ----------
set "LAN_IP="
for /f "delims=" %%A in ('powershell -NoProfile -Command "try { (Get-NetIPAddress -AddressFamily IPv4 ^| Where-Object { $_.IPAddress -notlike '127.*' -and $_.IPAddress -notlike '169.254.*' } ^| Select-Object -First 1).IPAddress } catch { }"') do set "LAN_IP=%%A"
if not defined LAN_IP (
    for /f "tokens=2 delims=:" %%A in ('ipconfig ^| findstr /c:"IPv4"') do if not defined LAN_IP set "LAN_IP=%%A"
)

REM ---------- Final summary ----------
echo.
echo ============================================================
echo  NOVA POS INSTALLATION COMPLETE
echo ============================================================
echo.
echo  Install dir : %INSTALL_DIR%
echo  Accounts    : customer creates their own on first launch (Setup page)
echo  Rescue acct : superadmin - password in %INSTALL_DIR%\superadmin.txt
echo.
echo  IMPORTANT - Save these now:
echo    1. %INSTALL_DIR%\superadmin.txt (rescue account, cannot be recovered)
echo    2. %INSTALL_DIR%\.env contains database secrets - DO NOT DELETE
echo    3. %INSTALL_DIR%\deploy\db_credentials.bat - backup tool depends on it
echo.
echo  Next steps:
echo    1. Generate machine ID:
echo       powershell -ExecutionPolicy Bypass -File "%INSTALL_DIR%\scripts\get_machine_id.ps1"
echo       Muestra el ID de maquina y las fuentes validas. Envie ambos al proveedor.
echo    2. Send the machine code to your vendor
echo    3. Save license.json to %INSTALL_DIR%\license.json
echo    4. Restart service: net stop NovaPOS-Backend ^&^& net start NovaPOS-Backend
echo.
echo  Access URL:
echo    Local : http://localhost:8000
echo    LAN   : http://%LAN_IP%:8000   (firewall port 8000 already open)
echo.
echo  Otras cajas de la tienda (red local):
echo    1. En el router: reserve una IP fija por MAC para esta computadora.
echo       Se hace una sola vez; sin esto la IP puede cambiar y las cajas
echo       dejan de conectar.
echo    2. En cada caja abra http://%LAN_IP%:8000
echo       -^> Sistema -^> "Descargar icono NOVA POS" y ejecute el archivo.
echo    3. Sin red: copie por USB %INSTALL_DIR%\client-setup\crear-acceso-novapos.bat
echo       y ejecutelo en la otra computadora (pide la IP del servidor).
echo.
echo ============================================================
pause
exit /b 0
