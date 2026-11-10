#Requires -Version 5.1
<#
.SYNOPSIS
    Recopila la huella de este equipo y genera el machine_id requerido por la Licencia de TOS ERP.
.DESCRIPTION
    Salida JSON con machine_id (16 caracteres en mayusculas) y los valores crudos de cada fuente.
    Uso: obtener el codigo de maquina antes de entregar, o soporte tecnico cuando se cambian piezas.
.NOTES
    Autor: Equipo tecnico TOS ERP    Version: 1.0
#>

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'

function Get-MachineGuid {
    try {
        $v = (Get-ItemProperty -Path 'HKLM:\SOFTWARE\Microsoft\Cryptography' -Name MachineGuid -ErrorAction Stop).MachineGuid
        if ($v) { return $v.Trim() }
    } catch {}
    return $null
}

function Get-BaseBoardSerial {
    try {
        $v = (Get-CimInstance -ClassName Win32_BaseBoard -ErrorAction Stop).SerialNumber
        if ($v) { return $v.Trim() }
    } catch {}
    return $null
}

function Get-CpuId {
    try {
        $v = (Get-CimInstance -ClassName Win32_Processor -ErrorAction Stop | Select-Object -First 1).ProcessorId
        if ($v) { return $v.Trim() }
    } catch {}
    return $null
}

$INVALID = @('', '0', 'None', 'To be filled by O.E.M.', 'Default string', 'Not Specified', 'Unknown', 'System Serial Number')
function Test-Valid($v) { return $v -and ($INVALID -notcontains $v) }

$sources = [ordered]@{
    machine_guid = Get-MachineGuid
    baseboard    = Get-BaseBoardSerial
    cpu          = Get-CpuId
}

$valid = @()
$keys = @($sources.Keys); foreach ($k in $keys) {
    $v = $sources[$k]
    if (Test-Valid $v) { $valid += "$k=$v" } else { $sources[$k] = $null }
}

if ($valid.Count -lt 2) {
    Write-Host "ERROR: huella fallida, menos de 2 fuentes validas." -ForegroundColor Red
    Write-Host "   Recopilado:" ($sources | ConvertTo-Json -Compress)
    Write-Host "   Contacte al proveedor y envie los valores crudos anteriores."
    exit 1
}

$joined = ($valid -join [char]0x1f)
$sha    = [System.Security.Cryptography.SHA256]::Create()
$bytes  = [System.Text.Encoding]::UTF8.GetBytes($joined)
$hash   = ($sha.ComputeHash($bytes) | ForEach-Object { $_.ToString('x2') }) -join ''
$mid    = $hash.Substring(0,16).ToUpper()

$result = [ordered]@{
    machine_id         = $mid
    fingerprint_sources = @($sources.Keys | Where-Object { $sources[$_] })
    raw_values         = $sources
    generated_at       = (Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ')
}

Write-Host ""
Write-Host "========== Huella de maquina TOS ERP ==========" -ForegroundColor Cyan
Write-Host "Codigo de maquina: $mid" -ForegroundColor Green
Write-Host ""
Write-Host "Fuentes: $($result.fingerprint_sources -join ', ')"
Write-Host ""
Write-Host "Resultado completo (copie y envie al proveedor):"
$result | ConvertTo-Json -Depth 4
Write-Host ""
Write-Host "Sugerencia: envie el codigo de maquina al proveedor para emitir su Licencia." -ForegroundColor Yellow
