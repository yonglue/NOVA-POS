# NOVA POS - 客户机器码采集脚本
# 用途：生成与后端 app/license/fingerprint.py 完全一致的机器码和指纹源。
# 运行：右键“使用 PowerShell 运行”，或在管理员 PowerShell 中执行：
#   powershell -ExecutionPolicy Bypass -File .\get_machine_id.ps1

$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

$InvalidValues = @(
  "", "0", "none", "to be filled by o.e.m.", "default string",
  "not specified", "unknown", "system serial number"
)

function Clean-Value([string]$Value) {
  if ([string]::IsNullOrWhiteSpace($Value)) { return $null }
  $trimmed = $Value.Trim()
  if ($InvalidValues -contains $trimmed.ToLower()) { return $null }
  return $trimmed
}

function Get-MachineGuid {
  try {
    $base = [Microsoft.Win32.RegistryKey]::OpenBaseKey(
      [Microsoft.Win32.RegistryHive]::LocalMachine,
      [Microsoft.Win32.RegistryView]::Registry64
    )
    $key = $base.OpenSubKey("SOFTWARE\Microsoft\Cryptography")
    if ($key) { return Clean-Value ([string]$key.GetValue("MachineGuid")) }
  } catch {
    try {
      $key = Get-ItemProperty -Path "HKLM:\SOFTWARE\Microsoft\Cryptography" -ErrorAction Stop
      return Clean-Value ([string]$key.MachineGuid)
    } catch { return $null }
  }
  return $null
}

function Get-BaseboardSerial {
  try {
    $value = (Get-CimInstance -ClassName Win32_BaseBoard -ErrorAction Stop |
      Select-Object -First 1).SerialNumber
    return Clean-Value ([string]$value)
  } catch { return $null }
}

function Get-CpuId {
  try {
    $value = (Get-CimInstance -ClassName Win32_Processor -ErrorAction Stop |
      Select-Object -First 1).ProcessorId
    return Clean-Value ([string]$value)
  } catch { return $null }
}

function Get-MachineId {
  $parts = @()
  $guid = Get-MachineGuid
  if ($guid) { $parts += [PSCustomObject]@{ Name = "machine_guid"; Value = $guid } }
  $board = Get-BaseboardSerial
  if ($board) { $parts += [PSCustomObject]@{ Name = "baseboard"; Value = $board } }
  $cpu = Get-CpuId
  if ($cpu) { $parts += [PSCustomObject]@{ Name = "cpu"; Value = $cpu } }

  if ($parts.Count -lt 2) {
    if ($parts.Count -eq 1 -and $parts[0].Name -eq "machine_guid") {
      $joined = "machine_guid=$($parts[0].Value)" + [char]31 + "TOS-ERP-FALLBACK-2026"
    } else {
      throw "有效指纹源不足 2 个（采集到：$($parts | ForEach-Object { $_.Name })）"
    }
  } else {
    $joined = ($parts | ForEach-Object { "$($_.Name)=$($_.Value)" }) -join [char]31
  }

  $sha = [System.Security.Cryptography.SHA256]::Create()
  try {
    $bytes = [System.Text.Encoding]::UTF8.GetBytes($joined)
    $hash = $sha.ComputeHash($bytes)
  } finally {
    $sha.Dispose()
  }
  $mid = -join ($hash[0..7] | ForEach-Object { $_.ToString("X2") })
  return [PSCustomObject]@{
    MachineId = $mid.ToUpper()
    Sources = ($parts | ForEach-Object { $_.Name }) -join ","
  }
}

try {
  $result = Get-MachineId
  Write-Host ""
  Write-Host "==================================================" -ForegroundColor Cyan
  Write-Host " NOVA POS - 客户机器码" -ForegroundColor Yellow
  Write-Host "==================================================" -ForegroundColor Cyan
  Write-Host ""
  Write-Host "Machine ID : $($result.MachineId)" -ForegroundColor Green
  Write-Host "Sources    : $($result.Sources)" -ForegroundColor Green
  Write-Host ""
  Write-Host "请把上面两行或 machine_id.json 完整发给供应商，供应商会签发 license.json。" -ForegroundColor White
  Write-Host ""
  $saved = Join-Path $PSScriptRoot "machine_id.txt"
  $savedJson = Join-Path $PSScriptRoot "machine_id.json"
  try {
    "Machine ID: $($result.MachineId)`nSources: $($result.Sources)" |
      Set-Content -Path $saved -Encoding UTF8
    [PSCustomObject]@{
      machine_id = $result.MachineId
      sources    = @($result.Sources -split ",")
    } | ConvertTo-Json -Depth 3 |
      Set-Content -Path $savedJson -Encoding UTF8
    Write-Host "已保存：$saved" -ForegroundColor DarkGray
    Write-Host "已保存：$savedJson（可直接发给供应商）" -ForegroundColor DarkGray
  } catch {
    Write-Host "提示：无法写入同目录 machine_id.txt / machine_id.json，请手动复制上面两行。" -ForegroundColor DarkYellow
  }
  Read-Host "按回车关闭"
} catch {
  Write-Host "采集失败：$($_.Exception.Message)" -ForegroundColor Red
  Write-Host "请检查 PowerShell 是否存在，或以管理员身份重新运行。" -ForegroundColor Yellow
  Read-Host "按回车关闭"
  exit 1
}
