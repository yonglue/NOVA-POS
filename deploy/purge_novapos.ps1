# purge_novapos.ps1 - Borra TODO lo de NOVA POS: procesos, servicios, programa,
# datos (incluida la base PostgreSQL) y rastros en registro/tareas/firewall.
# Uso:  powershell -NoProfile -ExecutionPolicy Bypass -File purge_novapos.ps1
#       ... -DryRun   (solo muestra lo que borraria, no toca nada)
# No hace ninguna pregunta: ejecuta y sale.

param([switch]$DryRun)

$ErrorActionPreference = 'SilentlyContinue'
$ProgressPreference = 'SilentlyContinue'

$script:LogPath = Join-Path $env:SystemDrive ('novapos-purge-{0}.log' -f (Get-Date -Format 'yyyyMMdd-HHmmss'))
$script:Pattern = '(?i)novapos|nova[ _-]?pos|tos[ _-]?erp|nova-print|novaprint'

function Write-Log {
    param([string]$Message)
    $line = '[{0}] {1}' -f (Get-Date -Format 'HH:mm:ss'), $Message
    Write-Host $line
    Add-Content -LiteralPath $script:LogPath -Value $line -Encoding UTF8
}

function Remove-PathSafe {
    param([string]$Path, [string]$Label)
    if (-not (Test-Path -LiteralPath $Path)) { return }
    if ($DryRun) { Write-Log ("DRYRUN borrar {0} -> {1}" -f $Label, $Path); return }
    try {
        Remove-Item -LiteralPath $Path -Recurse -Force -ErrorAction Stop
        Write-Log ("Borrado {0} -> {1}" -f $Label, $Path)
    } catch {
        Write-Log ("FALLO al borrar {0} -> {1} : {2}" -f $Label, $Path, $_.Exception.Message)
    }
}

Write-Log '=============================================================='
Write-Log ("NOVA POS purge  |  DryRun={0}" -f [bool]$DryRun)
Write-Log ("Log: {0}" -f $script:LogPath)

$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $isAdmin) {
    Write-Log 'ERROR: se requieren permisos de administrador. Ejecute LIMPIAR_NOVAPOS.bat (se eleva solo).'
    exit 1
}

# ---------------------------------------------------------------- 1. procesos
Write-Log '--- 1/8 procesos ---'
$names = @('NovaPOS', 'nova_print_agent', 'novaprintagent', 'NovaPrintAgent')
foreach ($n in $names) {
    Get-Process -Name $n -ErrorAction SilentlyContinue | ForEach-Object {
        if ($DryRun) { Write-Log ("DRYRUN matar proceso {0} ({1})" -f $_.ProcessName, $_.Id) }
        else { Stop-Process -Id $_.Id -Force -ErrorAction SilentlyContinue; Write-Log ("Matado {0} ({1})" -f $_.ProcessName, $_.Id) }
    }
}
Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.Path -and ($_.Path -match $script:Pattern) } | ForEach-Object {
    if ($DryRun) { Write-Log ("DRYRUN matar proceso {0} ({1}) {2}" -f $_.ProcessName, $_.Id, $_.Path) }
    else { Stop-Process -Id $_.Id -Force -ErrorAction SilentlyContinue; Write-Log ("Matado {0} ({1})" -f $_.ProcessName, $_.Id) }
}

# ---------------------------------------------------------------- 2. servicios
Write-Log '--- 2/8 servicios ---'
$svcList = Get-CimInstance Win32_Service -ErrorAction SilentlyContinue | Where-Object {
    ($_.Name -match $script:Pattern) -or ($_.DisplayName -match $script:Pattern) -or ($_.PathName -match $script:Pattern)
}
foreach ($svc in $svcList) {
    if ($DryRun) { Write-Log ("DRYRUN quitar servicio {0} ({1})" -f $svc.Name, $svc.DisplayName); continue }
    & sc.exe stop $svc.Name | Out-Null
    for ($i = 0; $i -lt 10; $i++) {
        $state = (Get-Service -Name $svc.Name -ErrorAction SilentlyContinue).Status
        if (-not $state -or $state -eq 'Stopped') { break }
        Start-Sleep -Seconds 2
    }
    & sc.exe delete $svc.Name | Out-Null
    Write-Log ("Servicio eliminado: {0} ({1})" -f $svc.Name, $svc.DisplayName)
}

# ---------------------------------------------------------------- 3. PostgreSQL
Write-Log '--- 3/8 PostgreSQL ---'
$pgRoot = Join-Path $env:ProgramFiles 'PostgreSQL\16'
$psql = Join-Path $pgRoot 'bin\psql.exe'
$dbUser = ''
$dbPwd = ''
$dbPort = '5432'
$credFile = @(
    (Join-Path $env:SystemDrive 'NovaPOS\deploy\db_credentials.bat'),
    (Join-Path $env:SystemDrive 'TOSERP\deploy\db_credentials.bat')
) | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1

if ($credFile) {
    Get-Content -LiteralPath $credFile -ErrorAction SilentlyContinue | ForEach-Object {
        if ($_ -match 'set\s+"PGUSER=([^"]*)"') { $dbUser = $Matches[1] }
        if ($_ -match 'set\s+"PGPASSWORD=([^"]*)"') { $dbPwd = $Matches[1] }
        if ($_ -match 'set\s+"PGPORT=([^"]*)"') { $dbPort = $Matches[1] }
    }
    Write-Log ("Credenciales leidas de {0} (usuario={1})" -f $credFile, $dbUser)
}

$keepPg = $false
if ((Test-Path -LiteralPath $psql) -and $dbUser) {
    $env:PGPASSWORD = $dbPwd
    $dbs = & $psql -h localhost -p $dbPort -U $dbUser -d postgres -tAc "SELECT datname FROM pg_database WHERE datname NOT IN ('template0','template1','postgres');" 2>$null
    $dbs = @($dbs | ForEach-Object { $_.Trim() } | Where-Object { $_ })
    if ($dbs.Count -gt 0) {
        Write-Log ("Bases existentes: {0}" -f ($dbs -join ', '))
        $other = @($dbs | Where-Object { $_ -notmatch '^(tos_erp|novapos)' })
        if ($other.Count -gt 0) {
            $keepPg = $true
            Write-Log ("Hay bases ajenas a NOVA POS ({0}); se conserva PostgreSQL y solo se borra tos_erp." -f ($other -join ', '))
        }
        foreach ($db in @($dbs | Where-Object { $_ -match '^(tos_erp|novapos)' })) {
            if ($DryRun) { Write-Log ("DRYRUN DROP DATABASE {0}" -f $db); continue }
            $sql = 'DROP DATABASE IF EXISTS "{0}" WITH (FORCE);' -f $db
            & $psql -h localhost -p $dbPort -U $dbUser -d postgres -c $sql 2>&1 | Out-Null
            Write-Log ("Base borrada: {0}" -f $db)
        }
    } else {
        Write-Log 'No se pudieron listar bases (sin conexion); se tratara como instancia de NOVA POS.'
    }
}

if ((Test-Path -LiteralPath $pgRoot) -and (-not $keepPg)) {
    Write-Log 'Se elimina la instancia PostgreSQL 16 completa (sin otras bases detectadas).'
    if (-not $DryRun) {
        & sc.exe stop 'postgresql-x64-16' | Out-Null
        Start-Sleep -Seconds 5
        $uninst = Join-Path $pgRoot 'uninstall-postgresql.exe'
        if (Test-Path -LiteralPath $uninst) {
            Start-Process -FilePath $uninst -ArgumentList '--mode', 'unattended' -Wait -WindowStyle Hidden
            Write-Log 'Desinstalador de PostgreSQL ejecutado.'
        }
        & sc.exe delete 'postgresql-x64-16' | Out-Null
    } else {
        Write-Log 'DRYRUN desinstalar PostgreSQL 16'
    }
    Remove-PathSafe $pgRoot 'PostgreSQL 16'
    Remove-PathSafe (Join-Path $env:ProgramData 'PostgreSQL') 'PostgreSQL ProgramData'
}

# ---------------------------------------------------------------- 4. desinstaladores Inno
Write-Log '--- 4/8 desinstaladores ---'
$uninstRoots = @(
    'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall',
    'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall',
    'HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall'
)
foreach ($root in $uninstRoots) {
    Get-ChildItem -Path $root -ErrorAction SilentlyContinue | ForEach-Object {
        $props = Get-ItemProperty -Path $_.PSPath -ErrorAction SilentlyContinue
        if ($props.DisplayName -and ($props.DisplayName -match $script:Pattern)) {
            $cmd = $props.UninstallString
            if (-not $cmd) { $cmd = $props.QuietUninstallString }
            if ($DryRun) { Write-Log ("DRYRUN desinstalar {0} -> {1}" -f $props.DisplayName, $cmd); return }
            if ($cmd) {
                Start-Process -FilePath $env:ComSpec -ArgumentList '/c', ("{0} /VERYSILENT /SUPPRESSMSGBOXES /NORESTART" -f $cmd) -Wait -WindowStyle Hidden
                Write-Log ("Desinstalado: {0}" -f $props.DisplayName)
            }
        }
    }
}

# ---------------------------------------------------------------- 5. registro
Write-Log '--- 5/8 registro ---'
$regKeys = @(
    'HKLM:\SOFTWARE\NovaPOS',
    'HKLM:\SOFTWARE\WOW6432Node\NovaPOS',
    'HKCU:\SOFTWARE\NovaPOS',
    'HKLM:\SOFTWARE\NOVA POS',
    'HKCU:\SOFTWARE\NOVA POS',
    'HKLM:\SOFTWARE\TOS ERP',
    'HKCU:\SOFTWARE\TOS ERP'
)
foreach ($k in $regKeys) {
    if (-not (Test-Path -LiteralPath $k)) { continue }
    if ($DryRun) { Write-Log ("DRYRUN borrar clave {0}" -f $k); continue }
    Remove-Item -LiteralPath $k -Recurse -Force -ErrorAction SilentlyContinue
    Write-Log ("Clave borrada: {0}" -f $k)
}
foreach ($runKey in @('HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Run', 'HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\Run')) {
    $item = Get-ItemProperty -Path $runKey -ErrorAction SilentlyContinue
    if (-not $item) { continue }
    $item.PSObject.Properties | Where-Object {
        $_.Name -match $script:Pattern -or ($_.Value -is [string] -and $_.Value -match $script:Pattern)
    } | ForEach-Object {
        if ($DryRun) { Write-Log ("DRYRUN quitar Run:{0}" -f $_.Name) }
        else { Remove-ItemProperty -Path $runKey -Name $_.Name -ErrorAction SilentlyContinue; Write-Log ("Run eliminado: {0}" -f $_.Name) }
    }
}

# ---------------------------------------------------------------- 6. tareas y firewall
Write-Log '--- 6/8 tareas y firewall ---'
Get-ScheduledTask -ErrorAction SilentlyContinue | Where-Object { $_.TaskName -match $script:Pattern } | ForEach-Object {
    if ($DryRun) { Write-Log ("DRYRUN quitar tarea {0}" -f $_.TaskName) }
    else { Unregister-ScheduledTask -TaskName $_.TaskName -Confirm:$false -ErrorAction SilentlyContinue; Write-Log ("Tarea eliminada: {0}" -f $_.TaskName) }
}
Get-NetFirewallRule -ErrorAction SilentlyContinue | Where-Object { $_.DisplayName -match $script:Pattern } | ForEach-Object {
    if ($DryRun) { Write-Log ("DRYRUN quitar regla firewall {0}" -f $_.DisplayName) }
    else { Remove-NetFirewallRule -Name $_.Name -ErrorAction SilentlyContinue; Write-Log ("Regla firewall eliminada: {0}" -f $_.DisplayName) }
}

# ---------------------------------------------------------------- 7. carpetas y accesos
Write-Log '--- 7/8 carpetas y accesos directos ---'
$dirs = @(
    (Join-Path $env:SystemDrive 'NovaPOS'),
    (Join-Path $env:SystemDrive 'NovaBuild'),
    (Join-Path $env:SystemDrive '._novapos_backup'),
    (Join-Path $env:SystemDrive 'TOSERP'),
    (Join-Path $env:ProgramFiles 'NovaPOS'),
    (Join-Path ${env:ProgramFiles(x86)} 'NovaPOS'),
    (Join-Path $env:ProgramData 'NovaPOS'),
    (Join-Path $env:ProgramData 'NOVA POS'),
    (Join-Path $env:LOCALAPPDATA 'NOVA POS'),
    (Join-Path $env:APPDATA 'NOVA POS'),
    (Join-Path $env:LOCALAPPDATA 'NovaPOS'),
    (Join-Path $env:APPDATA 'NovaPOS')
)
foreach ($d in $dirs) { Remove-PathSafe $d 'carpeta' }

# cualquier carpeta/archivo con nombre novapos en la raiz de C:
Get-ChildItem -LiteralPath $env:SystemDrive -Force -ErrorAction SilentlyContinue | Where-Object {
    $_.Name -match $script:Pattern
} | ForEach-Object { Remove-PathSafe $_.FullName 'resto en raiz' }

# accesos directos y carpetas del menu inicio / escritorio
$shellDirs = @(
    [Environment]::GetFolderPath('Desktop'),
    [Environment]::GetFolderPath('CommonDesktopDirectory'),
    [Environment]::GetFolderPath('StartMenu'),
    [Environment]::GetFolderPath('CommonStartMenu')
) | Where-Object { $_ -and (Test-Path -LiteralPath $_) }
foreach ($sd in $shellDirs) {
    Get-ChildItem -LiteralPath $sd -Recurse -Force -ErrorAction SilentlyContinue | Where-Object {
        ($_.Name -match $script:Pattern) -and ($_.Extension -in @('.lnk', '.url') -or $_.PSIsContainer)
    } | ForEach-Object { Remove-PathSafe $_.FullName 'acceso directo' }
}

# ---------------------------------------------------------------- 8. verificacion
Write-Log '--- 8/8 verificacion ---'
$left = @()
$left += Get-CimInstance Win32_Service -ErrorAction SilentlyContinue | Where-Object {
    ($_.Name -match $script:Pattern) -or ($_.DisplayName -match $script:Pattern) -or ($_.PathName -match $script:Pattern)
} | ForEach-Object { "servicio:$($_.Name)" }
$left += Get-ChildItem -LiteralPath $env:SystemDrive -Force -ErrorAction SilentlyContinue | Where-Object { $_.Name -match $script:Pattern } | ForEach-Object { "raiz:$($_.Name)" }
foreach ($k in $regKeys) { if (Test-Path -LiteralPath $k) { $left += "registro:$k" } }
if ($left.Count -eq 0) { Write-Log 'OK: no quedan rastros de NOVA POS.' }
else { Write-Log ("QUEDAN: {0}" -f ($left -join ' | ')) }
Write-Log ("FIN. Log completo en {0}" -f $script:LogPath)
