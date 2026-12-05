# NOVA POS - cobertura de upgrade / reinstalacion
#
# Uso:
#   Antes de ejecutar el instalador de upgrade:
#     powershell -ExecutionPolicy Bypass -File .\deploy\verify_upgrade.ps1 `
#       -Phase Before -AdminPassword "la-clave-admin"
#   Despues de terminar el instalador:
#     powershell -ExecutionPolicy Bypass -File .\deploy\verify_upgrade.ps1 `
#       -Phase After -AdminPassword "la-clave-admin"
#
# Verifica: datos de negocio, login admin, license, .backup_key y el backup
# automatico de .env creado por post_install.bat.

param(
    [Parameter(Mandatory = $true)]
    [ValidateSet("Before", "After")]
    [string]$Phase,

    [string]$InstallDir = "C:\NovaPOS",
    [string]$SnapshotFile = "C:\NovaPOS\logs\upgrade-snapshot.json",
    [string]$AdminUser = "admin",
    [string]$AdminPassword,
    [string]$BaseUrl = "http://127.0.0.1:8000",
    [string]$PgBin = "C:\Program Files\PostgreSQL\16\bin"
)

$ErrorActionPreference = "Stop"

function Get-FileHashOrNull([string]$Path) {
    if (Test-Path -LiteralPath $Path) {
        return (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash
    }
    return $null
}

function Get-PsqlPath {
    $candidate = Join-Path $PgBin "psql.exe"
    if (Test-Path -LiteralPath $candidate) { return $candidate }
    $found = Get-ChildItem "C:\Program Files\PostgreSQL" -Recurse -Filter psql.exe -ErrorAction SilentlyContinue |
        Select-Object -First 1
    if ($found) { return $found.FullName }
    throw "No se encontro psql.exe. Indique -PgBin."
}

function Get-DbCredentials {
    $cred = Join-Path $InstallDir "deploy\db_credentials.bat"
    if (-not (Test-Path -LiteralPath $cred)) {
        throw "No existe $cred"
    }
    $raw = Get-Content -LiteralPath $cred -Raw
    $values = @{}
    foreach ($name in @("PGHOST", "PGPORT", "PGUSER", "PGPASSWORD", "PGDATABASE")) {
        if ($raw -match ('set "' + $name + '=(.*?)"')) {
            $values[$name] = $Matches[1]
        }
    }
    if (-not $values["PGUSER"] -or -not $values["PGDATABASE"]) {
        throw "db_credentials.bat no contiene PGUSER/PGDATABASE."
    }
    return $values
}

function Get-RowCount([string]$Psql, [hashtable]$Cred, [string]$Table) {
    $env:PGPASSWORD = $Cred["PGPASSWORD"]
    $psqlArgs = @(
        "-h", $(if ($Cred["PGHOST"]) { $Cred["PGHOST"] } else { "localhost" }),
        "-p", $(if ($Cred["PGPORT"]) { $Cred["PGPORT"] } else { "5432" }),
        "-U", $Cred["PGUSER"],
        "-d", $Cred["PGDATABASE"],
        "-t", "-A", "-c", "SELECT count(*) FROM $Table;"
    )
    $value = & $Psql @psqlArgs 2>$null
    if ($LASTEXITCODE -ne 0) { throw "psql count($Table) fallo." }
    return [int]($value.Trim())
}

function Get-ApiState {
    $loginBody = @{ username = $AdminUser; password = $AdminPassword } | ConvertTo-Json
    $login = Invoke-RestMethod -Method Post -Uri "$BaseUrl/api/auth/login" `
        -ContentType "application/json" -Body $loginBody
    $license = Invoke-RestMethod -Method Get -Uri "$BaseUrl/api/license/status"
    return @{
        login_status = $login.status
        login_user = $login.username
        license_status = $license.status
        license_valid = $license.valid
        license_edition = $license.edition
        license_read_only = $license.read_only
    }
}

if (-not $AdminPassword) {
    throw "Indique -AdminPassword para verificar el login del administrador."
}

$psql = Get-PsqlPath
$cred = Get-DbCredentials
$counts = [ordered]@{
    client = Get-RowCount $psql $cred "client"
    orders = Get-RowCount $psql $cred "orders"
    adminuser = Get-RowCount $psql $cred "adminuser"
}
$api = Get-ApiState
$envHash = Get-FileHashOrNull (Join-Path $InstallDir ".env")
$licenseHash = Get-FileHashOrNull (Join-Path $InstallDir "license.json")
$backupKeyHash = Get-FileHashOrNull (Join-Path $InstallDir ".backup_key")

if ($Phase -eq "Before") {
    $snapshot = [ordered]@{
        phase = "before"
        timestamp = (Get-Date).ToString("o")
        install_dir = $InstallDir
        env_sha256 = $envHash
        license_sha256 = $licenseHash
        backup_key_sha256 = $backupKeyHash
        counts = $counts
        api = $api
    }
    $snapshot | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $SnapshotFile -Encoding UTF8
    Write-Host "OK: snapshot guardado en $SnapshotFile" -ForegroundColor Green
    Write-Host ("  client={0} orders={1} adminuser={2}" -f $counts.client, $counts.orders, $counts.adminuser)
    exit 0
}

if (-not (Test-Path -LiteralPath $SnapshotFile)) {
    throw "No existe snapshot Before: $SnapshotFile. Ejecute -Phase Before antes del upgrade."
}
$before = Get-Content -LiteralPath $SnapshotFile -Raw | ConvertFrom-Json

$failures = New-Object System.Collections.Generic.List[string]

if ($before.license_sha256 -and ($before.license_sha256 -ne $licenseHash)) {
    $failures.Add("license.json cambio de contenido.")
}
if ($before.backup_key_sha256 -and ($before.backup_key_sha256 -ne $backupKeyHash)) {
    $failures.Add(".backup_key cambio de contenido; los backups cifrados quedarian ilegibles.")
}
foreach ($table in @("client", "orders", "adminuser")) {
    if ([int]$before.counts.$table -gt [int]$counts[$table]) {
        $failures.Add("La tabla $table perdio filas: antes $($before.counts.$table), ahora $($counts[$table]).")
    }
}
if ($before.api.login_status -ne "success" -or $api.login_status -ne "success") {
    $failures.Add("El login admin no funciona despues del upgrade.")
}
if ($before.api.license_valid -ne $api.license_valid -or $before.api.license_edition -ne $api.license_edition) {
    $failures.Add("El estado de License cambio: antes $($before.api.license_status)/$($before.api.license_edition), ahora $($api.license_status)/$($api.license_edition).")
}

$backupRoot = Join-Path $InstallDir "backups"
$latestBackup = Get-ChildItem -LiteralPath $backupRoot -Directory -Filter "pre-upgrade-*" -ErrorAction SilentlyContinue |
    Sort-Object LastWriteTime -Descending | Select-Object -First 1
if (-not $latestBackup) {
    $failures.Add("No se encontro backup pre-upgrade-* en $backupRoot.")
} else {
    $backupEnv = Join-Path $latestBackup.FullName ".env"
    if (-not (Test-Path -LiteralPath $backupEnv)) {
        $failures.Add("El backup $($latestBackup.Name) no contiene .env.")
    } elseif ($before.env_sha256 -and ((Get-FileHashOrNull $backupEnv) -ne $before.env_sha256)) {
        $failures.Add("El .env respaldado no coincide con el .env anterior al upgrade.")
    }
}

if ($failures.Count -gt 0) {
    Write-Host "FALLÓ la verificacion de upgrade:" -ForegroundColor Red
    foreach ($f in $failures) { Write-Host " - $f" -ForegroundColor Red }
    exit 1
}

Write-Host "OK: upgrade conserva datos, License, .backup_key y login admin." -ForegroundColor Green
Write-Host ("  backup .env: {0}" -f $latestBackup.FullName)
exit 0
