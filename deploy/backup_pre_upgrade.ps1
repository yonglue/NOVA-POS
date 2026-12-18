# NOVA POS - pre-upgrade database snapshot
# Called by post_install.bat BEFORE .env is rotated and BEFORE --init-db runs.
# Produces a plain-SQL database.sql plus uploads/ inside the pre-upgrade-* directory,
# so a failed migration can be rolled back without relying on the old installer.
param(
    [Parameter(Mandatory = $true)][string]$InstallDir,
    [Parameter(Mandatory = $true)][string]$BackupDir,
    [string]$PgBin = ""
)

$ErrorActionPreference = "Stop"

function Fail([string]$Message) {
    Write-Error $Message
    exit 1
}

try {
    if (-not (Test-Path -LiteralPath $InstallDir)) {
        Fail "InstallDir not found: $InstallDir"
    }
    $InstallDir = (Resolve-Path -LiteralPath $InstallDir).Path

    $backupsRoot = Join-Path $InstallDir "backups"
    if (-not (Test-Path -LiteralPath $backupsRoot)) {
        New-Item -ItemType Directory -Path $backupsRoot -Force | Out-Null
    }
    if (-not (Test-Path -LiteralPath $BackupDir)) {
        New-Item -ItemType Directory -Path $BackupDir -Force | Out-Null
    }
    $BackupDir = (Resolve-Path -LiteralPath $BackupDir).Path

    # Safety: never write/delete outside <install>\backups\pre-upgrade-*.
    $rootFull = [IO.Path]::GetFullPath($backupsRoot).TrimEnd('\')
    $backupFull = [IO.Path]::GetFullPath($BackupDir).TrimEnd('\')
    if (-not $backupFull.StartsWith($rootFull + '\', [StringComparison]::OrdinalIgnoreCase)) {
        Fail "Refusing backup outside $backupsRoot : $BackupDir"
    }
    if ((Split-Path -Leaf $backupFull) -notlike "pre-upgrade-*") {
        Fail "Refusing backup directory not named pre-upgrade-*: $BackupDir"
    }

    $envFile = Join-Path $InstallDir ".env"
    if (-not (Test-Path -LiteralPath $envFile)) {
        Fail ".env not found: $envFile"
    }
    $line = Get-Content -LiteralPath $envFile -Encoding UTF8 |
        Where-Object { $_ -match '^\s*TK_DATABASE_URL\s*=' } |
        Select-Object -First 1
    if (-not $line) {
        Fail "TK_DATABASE_URL missing from $envFile"
    }
    $url = ($line -split '=', 2)[1].Trim().Trim('"').Trim("'")
    if ($url -notmatch '^postgresql\+psycopg://([^:]+):([^@]+)@([^:]+):(\d+)/([^?]+)') {
        Fail "Cannot parse TK_DATABASE_URL (expected postgresql+psycopg://user:pass@host:port/db)"
    }
    $dbUser = $Matches[1]
    $dbPass = [Uri]::UnescapeDataString($Matches[2])
    $dbHost = $Matches[3]
    $dbPort = $Matches[4]
    $dbName = $Matches[5]

    if (-not $PgBin) {
        $PgBin = "C:\Program Files\PostgreSQL\16\bin"
    }
    $pgDump = Join-Path $PgBin "pg_dump.exe"
    if (-not (Test-Path -LiteralPath $pgDump)) {
        $detected = $null
        foreach ($v in 18, 17, 16, 15, 14) {
            $candidate = "C:\Program Files\PostgreSQL\$v\bin\pg_dump.exe"
            if (Test-Path -LiteralPath $candidate) {
                $detected = $candidate
                break
            }
        }
        if ($detected) {
            $pgDump = $detected
        } else {
            $cmd = Get-Command pg_dump.exe -ErrorAction SilentlyContinue
            if (-not $cmd) {
                Fail "pg_dump.exe not found"
            }
            $pgDump = $cmd.Source
        }
    }

    $sqlFile = Join-Path $BackupDir "database.sql"
    if (Test-Path -LiteralPath $sqlFile) {
        Remove-Item -LiteralPath $sqlFile -Force
    }

    Write-Host "[INFO] Pre-upgrade DB dump: $dbName @ $dbHost`:$dbPort -> $sqlFile"
    $previousPassword = $env:PGPASSWORD
    try {
        $env:PGPASSWORD = $dbPass
        & $pgDump -h $dbHost -p $dbPort -U $dbUser -d $dbName -Fp --no-owner --no-privileges -f $sqlFile
        if ($LASTEXITCODE -ne 0) {
            Fail "pg_dump failed with exit code $LASTEXITCODE"
        }
    }
    finally {
        if ($null -eq $previousPassword) {
            Remove-Item Env:PGPASSWORD -ErrorAction SilentlyContinue
        } else {
            $env:PGPASSWORD = $previousPassword
        }
    }

    if (-not (Test-Path -LiteralPath $sqlFile)) {
        Fail "pg_dump did not create database.sql"
    }
    $sqlSize = (Get-Item -LiteralPath $sqlFile).Length
    if ($sqlSize -le 0) {
        Fail "database.sql is empty"
    }

    $uploads = Join-Path $InstallDir "uploads"
    $uploadsTarget = Join-Path $BackupDir "uploads"
    $uploadsCount = 0
    if (Test-Path -LiteralPath $uploads) {
        New-Item -ItemType Directory -Path $uploadsTarget -Force | Out-Null
        Get-ChildItem -LiteralPath $uploads -Force | ForEach-Object {
            Copy-Item -LiteralPath $_.FullName -Destination $uploadsTarget -Recurse -Force
        }
        $uploadsCount = @(Get-ChildItem -LiteralPath $uploads -File -Recurse -Force).Count
    }

    $info = @(
        "created_at=$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')",
        "database=$dbName",
        "database_sql_bytes=$sqlSize",
        "uploads_files=$uploadsCount",
        "version=4.12.8"
    )
    Set-Content -LiteralPath (Join-Path $BackupDir "backup-info.txt") -Value $info -Encoding UTF8

    Write-Host "[OK] Pre-upgrade snapshot: database.sql ($sqlSize bytes), uploads files: $uploadsCount"
    exit 0
}
catch {
    Write-Error $_.Exception.Message
    exit 1
}
