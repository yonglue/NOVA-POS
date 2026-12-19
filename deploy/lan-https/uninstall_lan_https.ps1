# ============================================================
#  NOVA POS - 卸载局域网 HTTPS（只删本脚本装的东西）
#  用法：管理员 PowerShell
#        powershell -ExecutionPolicy Bypass -File uninstall_lan_https.ps1
#  不会动 NOVA POS 本体、数据库、8000 端口服务。
# ============================================================

[CmdletBinding()]
param(
    [string]$InstallDir = "C:\NovaHTTPS",
    [switch]$RemoveRootCA
)

$ErrorActionPreference = "Continue"
$ServiceName = "NovaHTTPS"
$FirewallRule = "NOVA POS HTTPS"

$id = [Security.Principal.WindowsIdentity]::GetCurrent()
$p  = New-Object Security.Principal.WindowsPrincipal($id)
if (-not $p.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    Write-Host "需要管理员权限，正在请求提权……" -ForegroundColor Yellow
    $argLine = "-NoProfile -ExecutionPolicy Bypass -File `"$PSCommandPath`" -InstallDir `"$InstallDir`""
    if ($RemoveRootCA) { $argLine = $argLine + " -RemoveRootCA" }
    Start-Process -FilePath "powershell.exe" -ArgumentList $argLine -Verb RunAs | Out-Null
    exit
}

Write-Host "==> 停止并删除服务 $ServiceName"
$svc = Get-Service -Name $ServiceName -ErrorAction SilentlyContinue
if ($svc -ne $null) {
    if ($svc.Status -ne "Stopped") { Stop-Service -Name $ServiceName -Force -ErrorAction SilentlyContinue }
    & sc.exe delete $ServiceName | Out-Null
    Write-Host "    已删除"
} else {
    Write-Host "    服务不存在，跳过"
}

Write-Host "==> 删除防火墙规则"
$rule = Get-NetFirewallRule -DisplayName $FirewallRule -ErrorAction SilentlyContinue
if ($rule -ne $null) {
    Remove-NetFirewallRule -DisplayName $FirewallRule -ErrorAction SilentlyContinue
    Write-Host "    已删除"
} else {
    Write-Host "    规则不存在，跳过"
}

if ($RemoveRootCA) {
    Write-Host "==> 从『受信任的根证书颁发机构』移除本地 CA"
    $mkcert = Join-Path $InstallDir "bin\mkcert.exe"
    if (Test-Path -LiteralPath $mkcert) {
        $env:CAROOT = Join-Path $InstallDir "certs"
        & $mkcert "-uninstall"
    } else {
        Write-Host "    找不到 mkcert.exe，请手动在 certlm.msc 里删掉含『mkcert』的证书"
    }
}

Write-Host ""
Write-Host "完成。证书文件仍保留在 $InstallDir（含 nova.pem / nova-key.pem / rootCA-for-clients.cer）。"
Write-Host "要彻底清掉：确认服务已停后手动删除该目录。"
Write-Host ""
Write-Host "提醒：已装过根证书的客户机，如果这里 -RemoveRootCA 了，客户机上的旧根证书要一并删除，否则会在 Chrome 里报证书告警。"
