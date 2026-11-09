#Requires -Version 5.1
<#
.SYNOPSIS
    采集本机指纹，生成 TOS ERP License 所需的 machine_id。
.DESCRIPTION
    输出 JSON，包含 machine_id（16 位大写）和每项采集源原始值。
    用于交付前给客户取机器码，或技术支持排查换件后指纹是否漂移。
.NOTES
    作者：TOS ERP 技术团队    版本：1.0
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

$INVALID = @('', '0', 'None', 'To be filled by O.E.M.', 'Default string', 'Not Specified', 'Unknown')
function Test-Valid($v) { return $v -and ($INVALID -notcontains $v) }

$sources = [ordered]@{
    machine_guid = Get-MachineGuid
    baseboard    = Get-BaseBoardSerial
    cpu          = Get-CpuId
}

$valid = @()
foreach ($k in $sources.Keys) {
    $v = $sources[$k]
    if (Test-Valid $v) { $valid += "$k=$v" } else { $sources[$k] = $null }
}

if ($valid.Count -lt 2) {
    Write-Host "❌ 指纹采集失败：有效源不足 2 个" -ForegroundColor Red
    Write-Host "   已采集：" ($sources | ConvertTo-Json -Compress)
    Write-Host "   请联系供应商，提供上面的原始值"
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
Write-Host "========== TOS ERP 机器指纹 ==========" -ForegroundColor Cyan
Write-Host "机器码: $mid" -ForegroundColor Green
Write-Host ""
Write-Host "采集源: $($result.fingerprint_sources -join ', ')"
Write-Host ""
Write-Host "完整结果（请复制发给供应商）："
$result | ConvertTo-Json -Depth 4
Write-Host ""
Write-Host "提示：把上面的机器码发给我们，我们会签发 License 给您。" -ForegroundColor Yellow
