# NOVA POS - Windows Authenticode 签名脚本（CI 与本地通用）
#
# 用法（GitHub Actions）：
#   pwsh deploy/sign_windows.ps1 -PfxBase64 $env:WIN_CERT_PFX_BASE64 -Password $env:WIN_CERT_PASSWORD -Files "dist/NovaPOS/NovaPOS.exe"
# 用法（本地）：
#   pwsh deploy/sign_windows.ps1 -PfxPath .\cert.pfx -Password "***" -Files .\build_setup\NovaPOS_Setup_4.12.8.exe
#
# 证书不落盘到仓库：base64 只在临时目录解码，结束时删除。
param(
  [string]$PfxBase64 = "",
  [string]$PfxPath = "",
  [Parameter(Mandatory = $true)][string]$Password,
  [Parameter(Mandatory = $true)][string[]]$Files,
  [string]$TimestampUrl = "http://timestamp.digicert.com"
)

$ErrorActionPreference = "Stop"

$tempPfx = $null
if ($PfxPath) {
  $pfx = $PfxPath
} elseif ($PfxBase64) {
  $tempPfx = Join-Path $env:TEMP ("nova-codesign-" + [guid]::NewGuid().ToString("N") + ".pfx")
  [IO.File]::WriteAllBytes($tempPfx, [Convert]::FromBase64String($PfxBase64))
  $pfx = $tempPfx
} else {
  throw "PfxBase64 or PfxPath is required"
}

try {
  $signtool = Get-ChildItem "C:\Program Files (x86)\Windows Kits\10\bin\*\x64\signtool.exe" -ErrorAction SilentlyContinue |
    Sort-Object FullName -Descending | Select-Object -First 1
  if (-not $signtool) { throw "signtool.exe not found (install Windows SDK Signing Tools)" }

  foreach ($f in $Files) {
    if (-not (Test-Path -LiteralPath $f)) { throw "file not found: $f" }
    & $signtool.FullName sign /fd sha256 /f $pfx /p $Password /tr $TimestampUrl /td sha256 $f
    if ($LASTEXITCODE -ne 0) { throw "signtool failed: $f" }
    Write-Host "Signed: $f"
  }
} finally {
  if ($tempPfx -and (Test-Path -LiteralPath $tempPfx)) {
    Remove-Item -LiteralPath $tempPfx -Force -ErrorAction SilentlyContinue
  }
}
