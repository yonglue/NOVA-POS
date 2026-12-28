@echo off
REM ============================================================
REM  NOVA POS - Post-Install Automation
REM  Called by NovaPOS_Setup.exe
REM  Args: %1=PG superuser pwd, %2=Admin pwd (optional/empty), %3=Install dir, %4=PG bin, %5=PG service
REM ============================================================
set "PG_PASS=%~1"
set "ADMIN_PASS=%~2"
set "INSTALL_DIR=%~3"
set "PG_BIN=%~4"
set "PG_SERVICE=%~5"

REM Password may legitimately contain '!' (e.g. "MyStrong!Pass"). Assign it while
REM delayed expansion is still OFF, otherwise cmd eats everything from '!' on and
REM PostgreSQL init fails with "password authentication failed for user postgres".
set "PG_SUPER_PASS=%PG_PASS%"

if "%INSTALL_DIR%"=="" exit /b 1
if "%PG_BIN%"=="" set "PG_BIN=C:\Program Files\PostgreSQL\16\bin"
if "%PG_SERVICE%"=="" set "PG_SERVICE=postgresql-x64-16"

setlocal enabledelayedexpansion
chcp 65001 >nul 2>&1

if not exist "%INSTALL_DIR%" mkdir "%INSTALL_DIR%"
if not exist "%INSTALL_DIR%\logs" mkdir "%INSTALL_DIR%\logs"
if not exist "%INSTALL_DIR%\deploy" mkdir "%INSTALL_DIR%\deploy"

set "LOG_FILE=%INSTALL_DIR%\logs\post_install.log"
>> "%LOG_FILE%" echo [INFO] %DATE% %TIME% post_install start

echo [INFO] Generating random secrets...
for /f "delims=" %%P in ('powershell -NoProfile -Command "$r=[Security.Cryptography.RandomNumberGenerator]::Create();$b=New-Object byte[] 24;$r.GetBytes($b);[Convert]::ToBase64String($b).Replace('/','_').Replace('+','-')"') do set "DB_PWD=%%P"
for /f "delims=" %%P in ('powershell -NoProfile -Command "$r=[Security.Cryptography.RandomNumberGenerator]::Create();$b=New-Object byte[] 48;$r.GetBytes($b);[Convert]::ToBase64String($b).Replace('/','_').Replace('+','-')"') do set "JWT_SECRET=%%P"
for /f "delims=" %%P in ('powershell -NoProfile -Command "$r=[Security.Cryptography.RandomNumberGenerator]::Create();$b=New-Object byte[] 6;$r.GetBytes($b);[Convert]::ToBase64String($b).Replace('/','_').Replace('+','-')"') do set "MASTER_PIN=%%P"
REM Rescue account (superadmin): random per install, never hard-coded in the package.
for /f "delims=" %%P in ('powershell -NoProfile -Command "$r=[Security.Cryptography.RandomNumberGenerator]::Create();$b=New-Object byte[] 18;$r.GetBytes($b);[Convert]::ToBase64String($b).Replace('/','_').Replace('+','-')"') do set "SUPER_PASS=%%P"
REM Mobile payment sync token: shared with cloud mirror/business DB sync config.
for /f "delims=" %%P in ('powershell -NoProfile -Command "$r=[Security.Cryptography.RandomNumberGenerator]::Create();$b=New-Object byte[] 32;$r.GetBytes($b);[Convert]::ToBase64String($b).Replace('/','_').Replace('+','-')"') do set "MOBILE_SYNC_TOKEN=%%P"

REM Upgrade: keep the existing rescue password. superadmin.txt is rewritten below, so
REM rotating the value would leave the customer with a password that no longer logs in
REM (the account already exists and is never re-hashed).
if exist "%INSTALL_DIR%\.env" (
    > "%TEMP%\nova_old_super.txt" powershell -NoProfile -Command "(Get-Content -LiteralPath '%INSTALL_DIR%\.env' | Where-Object {$_ -like 'TK_SUPERADMIN_PASSWORD=*'} | Select-Object -First 1) -replace 'TK_SUPERADMIN_PASSWORD=','' | ForEach-Object { $_.Trim() }"
    set "OLD_SUPER="
    set /p OLD_SUPER=<"%TEMP%\nova_old_super.txt"
    del /q "%TEMP%\nova_old_super.txt" >nul 2>&1
    if defined OLD_SUPER set "SUPER_PASS=!OLD_SUPER!"
    >> "%TEMP%\nova_old_mobile.txt" powershell -NoProfile -Command "(Get-Content -LiteralPath '%INSTALL_DIR%\.env' | Where-Object {$_ -like 'TK_MOBILE_SYNC_TOKEN=*'} | Select-Object -First 1) -replace 'TK_MOBILE_SYNC_TOKEN=','' | ForEach-Object { $_.Trim() }"
    set "OLD_MOBILE="
    set /p OLD_MOBILE=<"%TEMP%\nova_old_mobile.txt"
    del /q "%TEMP%\nova_old_mobile.txt" >nul 2>&1
    if defined OLD_MOBILE set "MOBILE_SYNC_TOKEN=!OLD_MOBILE!"
    >> "%LOG_FILE%" echo [INFO] upgrade: rescue password preserved; mobile sync token preserved
)

REM Use a pgpass file to avoid PGPASSWORD quoting issues.
set "PGPASS_FILE=%TEMP%\tos_pgpass_%RANDOM%.conf"
powershell -NoProfile -ExecutionPolicy Bypass -File "%INSTALL_DIR%\deploy\write_pgpass.ps1"
if errorlevel 1 (
    echo [ERROR] Could not create the PostgreSQL password file.
    >> "%LOG_FILE%" echo [ERROR] Could not create the PostgreSQL password file.
    exit /b 1
)
set "PGPASSFILE=!PGPASS_FILE!"

echo [INFO] Writing .env (must exist before --init-db so app.config reads the same DB URL)...
set "ENV_FILE=%INSTALL_DIR%\.env"

REM ---------- Preserve existing install before rotating DB credentials ----------
if exist "%ENV_FILE%" (
    set "UPGRADE_MODE=1"
    for /f "delims=" %%T in ('powershell -NoProfile -Command "Get-Date -Format yyyyMMdd-HHmmss"') do set "STAMP=%%T"
    set "BACKUP_DIR=%INSTALL_DIR%\backups\pre-upgrade-!STAMP!"
    if not exist "%INSTALL_DIR%\backups" mkdir "%INSTALL_DIR%\backups"
    if not exist "!BACKUP_DIR!" mkdir "!BACKUP_DIR!"
    copy /y "%ENV_FILE%" "!BACKUP_DIR!\.env" >nul 2>&1
    if exist "%INSTALL_DIR%\license.json" copy /y "%INSTALL_DIR%\license.json" "!BACKUP_DIR!\license.json" >nul 2>&1
    if exist "%INSTALL_DIR%\.backup_key" copy /y "%INSTALL_DIR%\.backup_key" "!BACKUP_DIR!\.backup_key" >nul 2>&1
    if not exist "%INSTALL_DIR%\deploy\backup_pre_upgrade.ps1" (
        echo [ERROR] backup_pre_upgrade.ps1 missing; refusing to migrate without a DB snapshot.
        >> "%LOG_FILE%" echo [ERROR] backup_pre_upgrade.ps1 missing; refusing to migrate without a DB snapshot.
        exit /b 1
    )
    echo [INFO] Creating pre-upgrade database snapshot...
    >> "%LOG_FILE%" echo [INFO] Creating pre-upgrade database snapshot...
    powershell -NoProfile -ExecutionPolicy Bypass -File "%INSTALL_DIR%\deploy\backup_pre_upgrade.ps1" -InstallDir "%INSTALL_DIR%" -BackupDir "!BACKUP_DIR!" -PgBin "%PG_BIN%" >> "%LOG_FILE%" 2>&1
    if errorlevel 1 (
        echo [ERROR] Pre-upgrade database snapshot failed; aborting before migration.
        >> "%LOG_FILE%" echo [ERROR] Pre-upgrade database snapshot failed; aborting before migration.
        exit /b 1
    )
    icacls "!BACKUP_DIR!" /inheritance:r /grant:r "*S-1-5-32-544:(OI)(CI)F" "*S-1-5-18:(OI)(CI)F" >nul 2>&1
    icacls "!BACKUP_DIR!\*" /grant "*S-1-5-32-544:F" "*S-1-5-18:F" /T >nul 2>&1
    >> "%LOG_FILE%" echo [INFO] Pre-upgrade backup: !BACKUP_DIR!
)

> "%ENV_FILE%" echo TK_DATABASE_URL=postgresql+psycopg://tos_erp:!DB_PWD!@localhost:5432/tos_erp
>> "%ENV_FILE%" echo TK_JWT_SECRET=!JWT_SECRET!
>> "%ENV_FILE%" echo TK_MASTER_PIN=!MASTER_PIN!
>> "%ENV_FILE%" echo TK_ADMIN_USER=admin
if defined ADMIN_PASS >> "%ENV_FILE%" echo TK_ADMIN_PASSWORD=!ADMIN_PASS!
>> "%ENV_FILE%" echo TK_SUPERADMIN_USER=superadmin
>> "%ENV_FILE%" echo TK_SUPERADMIN_PASSWORD=!SUPER_PASS!
>> "%ENV_FILE%" echo TK_MOBILE_SYNC_TOKEN=!MOBILE_SYNC_TOKEN!
>> "%ENV_FILE%" echo TK_CORS_ORIGINS=http://localhost:8000,http://127.0.0.1:8000
>> "%ENV_FILE%" echo TK_STRICT_SECURITY=0
>> "%ENV_FILE%" echo TK_AUTO_CREATE_TABLES=1
>> "%ENV_FILE%" echo TK_STRICT_MIGRATION=0

REM Upgrade: keep deployment-specific keys from the previous .env (for example
REM TK_MOBILE_SYNC_TOKEN) instead of silently dropping them when .env is rewritten.
if not defined UPGRADE_MODE goto :env_merge_done
powershell -NoProfile -ExecutionPolicy Bypass -Command "$old='!BACKUP_DIR!\.env'; $new='%ENV_FILE%'; $cur=Get-Content -LiteralPath $new; $keys=@{}; foreach($l in $cur){ $i=$l.IndexOf('='); if($i -gt 0){ $keys[$l.Substring(0,$i).Trim()]=$true } }; $add=@(); foreach($l in (Get-Content -LiteralPath $old)){ $i=$l.IndexOf('='); if($i -gt 0){ $k=$l.Substring(0,$i).Trim(); if(-not $keys.ContainsKey($k)){ $add += $l; $keys[$k]=$true } } }; if($add.Count -gt 0){ Add-Content -LiteralPath $new -Value $add -Encoding UTF8 }"
if errorlevel 1 (
    echo [ERROR] Could not preserve custom .env settings.
    >> "%LOG_FILE%" echo [ERROR] Could not preserve custom .env settings.
    exit /b 1
)
>> "%LOG_FILE%" echo [INFO] upgrade: custom .env settings preserved
:env_merge_done

set "CRED_FILE=%INSTALL_DIR%\deploy\db_credentials.bat"
> "%CRED_FILE%" echo @echo off
>> "%CRED_FILE%" echo set "PGHOST=localhost"
>> "%CRED_FILE%" echo set "PGPORT=5432"
>> "%CRED_FILE%" echo set "PGUSER=tos_erp"
>> "%CRED_FILE%" echo set "PGPASSWORD=!DB_PWD!"
>> "%CRED_FILE%" echo set "PGDATABASE=tos_erp"

REM ---------- Rescue account (superadmin) credentials ----------
REM Random per install; this file is the only place the plaintext password exists.
set "SUPER_FILE=%INSTALL_DIR%\superadmin.txt"
> "%SUPER_FILE%" echo NOVA POS - cuenta de rescate (superadmin)
>> "%SUPER_FILE%" echo Usuario: superadmin
>> "%SUPER_FILE%" echo Contrasena: !SUPER_PASS!
>> "%SUPER_FILE%" echo.
>> "%SUPER_FILE%" echo El cliente crea su propia cuenta en el primer arranque.
>> "%SUPER_FILE%" echo Guarde este archivo; si se borra no se puede recuperar.
icacls "%SUPER_FILE%" /inheritance:r /grant:r "*S-1-5-32-544:F" "*S-1-5-18:F" >nul 2>&1

echo [INFO] Initializing PostgreSQL via built-in Python...
start /wait "" "%INSTALL_DIR%\NovaPOS.exe" --init-db
if errorlevel 1 (
    echo [ERROR] Failed to initialize PG database.
    >> "%LOG_FILE%" echo [ERROR] Failed to initialize PG database.
    if exist "%INSTALL_DIR%\logs\init_db.log" (
        >> "%LOG_FILE%" echo ----- init_db.log -----
        type "%INSTALL_DIR%\logs\init_db.log" >> "%LOG_FILE%" 2>nul
    )
    if defined PGPASS_FILE del /q "!PGPASS_FILE!" >nul 2>&1
    exit /b 1
)
if defined PGPASS_FILE del /q "!PGPASS_FILE!" >nul 2>&1

REM ---------- Verify the app DB user can actually connect ----------
set "PGPASSFILE="
call "%CRED_FILE%"
"%PG_BIN%\psql.exe" -h %PGHOST% -p %PGPORT% -U %PGUSER% -d %PGDATABASE% -c "SELECT 1;" >nul 2>&1
if errorlevel 1 (
    echo [ERROR] tos_erp cannot connect to the database after --init-db.
    echo         .env and PostgreSQL role password are out of sync.
    >> "%LOG_FILE%" echo [ERROR] tos_erp cannot connect after --init-db.
    if exist "%INSTALL_DIR%\logs\init_db.log" (
        >> "%LOG_FILE%" echo ----- init_db.log -----
        type "%INSTALL_DIR%\logs\init_db.log" >> "%LOG_FILE%" 2>nul
    )
    if defined PGPASS_FILE del /q "!PGPASS_FILE!" >nul 2>&1
    exit /b 1
)
REM Existing accounts mean this is an upgrade: do NOT force Setup again.
REM NOTE: run psql with a quoted path into a temp file; inside `for /f` the unquoted
REM "C:\Program Files\..." path is parsed as C:\Program and the query silently fails,
REM which used to make every upgrade look like a fresh install.
set "ADMIN_COUNT="
>"%TEMP%\nova_admin_count.txt" (
    "%PG_BIN%\psql.exe" -h %PGHOST% -p %PGPORT% -U %PGUSER% -d %PGDATABASE% -tAc "select count(*) from adminuser" 2>nul
)
if exist "%TEMP%\nova_admin_count.txt" set /p ADMIN_COUNT=<"%TEMP%\nova_admin_count.txt"
del /q "%TEMP%\nova_admin_count.txt" >nul 2>&1
if not defined ADMIN_COUNT set "ADMIN_COUNT=0"
set "PGPASSWORD="

REM Tighten file permissions.
icacls "%ENV_FILE%" /inheritance:r /grant:r "*S-1-5-32-544:F" "*S-1-5-18:F" >nul 2>&1
icacls "%CRED_FILE%" /inheritance:r /grant:r "*S-1-5-32-544:F" "*S-1-5-18:F" >nul 2>&1

set "SERVICE_NAME=NovaPOS-Backend"
set "NSSM=%INSTALL_DIR%\deploy\nssm.exe"

sc query "%SERVICE_NAME%" >nul 2>&1
if not errorlevel 1 (
    "%NSSM%" stop "%SERVICE_NAME%" >nul 2>&1
    ping -n 3 127.0.0.1 >nul
    "%NSSM%" remove "%SERVICE_NAME%" confirm >nul 2>&1
)

echo [INFO] Registering Windows service...
"%NSSM%" install "%SERVICE_NAME%" "%INSTALL_DIR%\NovaPOS.exe"
"%NSSM%" set "%SERVICE_NAME%" AppParameters "--service"
"%NSSM%" set "%SERVICE_NAME%" AppDirectory "%INSTALL_DIR%"
"%NSSM%" set "%SERVICE_NAME%" DisplayName "NOVA POS Backend Service"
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

netsh advfirewall firewall delete rule name="NovaPOS-8000" >nul 2>&1
netsh advfirewall firewall add rule name="NovaPOS-8000" dir=in action=allow protocol=TCP localport=8000 >nul

if exist "%INSTALL_DIR%\deploy\backup_daily.bat" (
    schtasks /Delete /TN "NovaPOS-Backup" /F >nul 2>&1
    schtasks /Create /TN "NovaPOS-Backup" /TR "\"%INSTALL_DIR%\deploy\backup_daily.bat\"" /SC DAILY /ST 03:00 /RL HIGHEST /F >nul 2>&1
)

REM ---------- Save PostgreSQL superuser password for in-app auto-update ----------
REM Stored only for the local Windows service (ACL: Administrators + SYSTEM); the in-app
REM updater reads it to pass /PGPASSWORD= to the silent installer. Written on every
REM install/upgrade (password is the installer's /PGPASSWORD= or the wizard value).
if not exist "%INSTALL_DIR%\instance" mkdir "%INSTALL_DIR%\instance"
set "PG_SUPER_FILE=%INSTALL_DIR%\instance\pg_super.txt"
powershell -NoProfile -Command "[System.IO.File]::WriteAllText($env:PG_SUPER_FILE, $env:PG_PASS, (New-Object System.Text.UTF8Encoding($false)))" >nul 2>&1
if errorlevel 1 (
    >> "%LOG_FILE%" echo [WARN] could not write instance\pg_super.txt (auto-update will ask for the PostgreSQL password)
) else (
    icacls "%INSTALL_DIR%\instance\pg_super.txt" /inheritance:r /grant:r "*S-1-5-32-544:F" "*S-1-5-18:F" >nul 2>&1
    >> "%LOG_FILE%" echo [INFO] pg_super.txt saved for in-app auto-update
)
REM Copy this token to cloud mirror.env (TK_MOBILE_SYNC_TOKEN) and store sync.env.ps1 ($MobileSyncToken).
set "MOBILE_SYNC_FILE=%INSTALL_DIR%\instance\mobile_sync_token.txt"
powershell -NoProfile -Command "[System.IO.File]::WriteAllText($env:MOBILE_SYNC_FILE, $env:MOBILE_SYNC_TOKEN, (New-Object System.Text.UTF8Encoding($false)))" >nul 2>&1
if errorlevel 1 (
    >> "%LOG_FILE%" echo [WARN] could not write instance\mobile_sync_token.txt
) else (
    icacls "%MOBILE_SYNC_FILE%" /inheritance:r /grant:r "*S-1-5-32-544:F" "*S-1-5-18:F" >nul 2>&1
    >> "%LOG_FILE%" echo [INFO] mobile_sync_token.txt saved
)
REM One-shot task created by the in-app updater: remove it after a successful run.
schtasks /Delete /TN "NovaPOS-Update" /F >nul 2>&1

REM ---------- First-run Setup only on a fresh install ----------
if not exist "%INSTALL_DIR%\instance" mkdir "%INSTALL_DIR%\instance"
if defined UPGRADE_MODE (
    REM Upgrade over an existing install: never force Setup again.
    del /q "%INSTALL_DIR%\instance\setup_required" 2>nul
    >> "%LOG_FILE%" echo [INFO] upgrade detected accounts=!ADMIN_COUNT! - normal login, no Setup
) else if "!ADMIN_COUNT!"=="0" (
    type nul > "%INSTALL_DIR%\instance\setup_required"
    >> "%LOG_FILE%" echo [INFO] fresh install: setup_required marker written
) else (
    del /q "%INSTALL_DIR%\instance\setup_required" 2>nul
    >> "%LOG_FILE%" echo [INFO] existing accounts count=!ADMIN_COUNT! - normal login, no Setup
)

echo [INFO] Starting service...
"%NSSM%" start "%SERVICE_NAME%" >nul 2>&1
ping -n 6 127.0.0.1 >nul

set "SVC_STATUS="
for /f "delims=" %%s in ('powershell -NoProfile -Command "(Get-Service -Name '%SERVICE_NAME%' -ErrorAction SilentlyContinue).Status"') do set "SVC_STATUS=%%s"
if /i not "!SVC_STATUS!"=="Running" (
    echo [WARN] Service installed but NOT RUNNING yet.
    >> "%LOG_FILE%" echo [WARN] Service installed but NOT RUNNING yet.
) else (
    echo [OK] Service is RUNNING
    >> "%LOG_FILE%" echo [OK] Service is RUNNING
)
REM ---------- LAN IP (multi-PC: esta PC es el servidor) ----------
set "LAN_IP="
for /f "delims=" %%A in ('powershell -NoProfile -ExecutionPolicy Bypass -File "%INSTALL_DIR%\deploy\get_lan_ip.ps1"') do set "LAN_IP=%%A"
if not defined LAN_IP set "LAN_IP=localhost"
> "%INSTALL_DIR%\instance\lan_info.txt" echo !LAN_IP!
>> "%INSTALL_DIR%\instance\lan_info.txt" echo http://!LAN_IP!:8000
>> "%LOG_FILE%" echo [INFO] LAN IP: !LAN_IP!
echo [INFO] LAN URL: http://!LAN_IP!:8000

>> "%LOG_FILE%" echo [INFO] %DATE% %TIME% post_install done
exit /b 0
