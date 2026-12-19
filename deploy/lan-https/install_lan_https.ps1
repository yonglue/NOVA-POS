# ============================================================
#  NOVA POS - 局域网 HTTPS 一键部署（自签 CA + Caddy 反向代理）
#  用法：右键「使用 PowerShell 运行」，或管理员 PowerShell 里执行
#        powershell -ExecutionPolicy Bypass -File install_lan_https.ps1
#  作用：给 http://<局域网IP>:8000 套一层 https://<局域网IP>，让 Chrome
#        认为它是"安全上下文"，从而出现"安装到桌面"的 PWA 图标。
#  不会改动 NOVA POS 本体、数据库和 8000 端口上的任何东西。
# ============================================================

[CmdletBinding()]
param(
    [string]$LanIp     = "",
    [int]   $HttpsPort = 443,
    [int]   $AppPort   = 8000,
    [string]$InstallDir = "C:\NovaHTTPS"
)

$ErrorActionPreference = "Stop"
$ServiceName = "NovaHTTPS"
$FirewallRule = "NOVA POS HTTPS"

function Write-Step($msg) { Write-Host ""; Write-Host "==> $msg" -ForegroundColor Cyan }
function Write-Ok($msg)   { Write-Host "    OK  $msg" -ForegroundColor Green }
function Write-Warn2($msg){ Write-Host "    注意 $msg" -ForegroundColor Yellow }

# ---------- 0. 管理员权限 ----------
function Test-Admin {
    $id = [Security.Principal.WindowsIdentity]::GetCurrent()
    $p  = New-Object Security.Principal.WindowsPrincipal($id)
    return $p.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

if (-not (Test-Admin)) {
    Write-Host "需要管理员权限（要装根证书、开 443、注册服务）。正在请求提权……" -ForegroundColor Yellow
    $argLine = "-NoProfile -ExecutionPolicy Bypass -File `"$PSCommandPath`" -LanIp `"$LanIp`" -HttpsPort $HttpsPort -AppPort $AppPort -InstallDir `"$InstallDir`""
    Start-Process -FilePath "powershell.exe" -ArgumentList $argLine -Verb RunAs | Out-Null
    exit
}

[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

Write-Host ""
Write-Host "NOVA POS 局域网 HTTPS 部署" -ForegroundColor White
Write-Host "安装目录: $InstallDir   HTTPS 端口: $HttpsPort   后端: 127.0.0.1:$AppPort"

# ---------- 1. 探测局域网 IP ----------
Write-Step "探测本机局域网 IP"
if ([string]::IsNullOrWhiteSpace($LanIp)) {
    $cfg = Get-NetIPConfiguration -ErrorAction SilentlyContinue |
           Where-Object { $_.IPv4DefaultGateway -ne $null -and $_.NetAdapter.Status -eq "Up" } |
           Select-Object -First 1
    if ($cfg -ne $null -and $cfg.IPv4Address -ne $null) {
        $LanIp = ($cfg.IPv4Address | Select-Object -First 1).IPAddress
    }
    if ([string]::IsNullOrWhiteSpace($LanIp)) {
        $LanIp = (Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
                  Where-Object { $_.IPAddress -notlike "127.*" -and $_.IPAddress -notlike "169.254.*" } |
                  Select-Object -First 1).IPAddress
    }
}
if ([string]::IsNullOrWhiteSpace($LanIp)) {
    throw "探测不到局域网 IP，请用 -LanIp 192.168.x.x 手动指定。"
}
Write-Ok "局域网 IP = $LanIp"

# ---------- 2. 目标端口占用检查 ----------
Write-Step "检查 $HttpsPort 端口是否被占用"
$busy = Get-NetTCPConnection -LocalPort $HttpsPort -State Listen -ErrorAction SilentlyContinue
if ($busy -ne $null) {
    $svcInfo = (Get-CimInstance Win32_Service -Filter "ProcessId=$($busy[0].OwningProcess)" -ErrorAction SilentlyContinue).Name
    Write-Warn2 "端口 $HttpsPort 已被占用（进程 PID=$($busy[0].OwningProcess) $svcInfo）。"
    Write-Warn2 "如果占用者是 IIS，先停掉它，或改参数：-HttpsPort 8443（访问地址会变成 https://$LanIp`:8443）"
} else {
    Write-Ok "端口空闲"
}

# ---------- 3. 目录 ----------
Write-Step "创建目录"
foreach ($d in @($InstallDir, "$InstallDir\bin", "$InstallDir\certs", "$InstallDir\logs")) {
    if (-not (Test-Path -LiteralPath $d)) { New-Item -ItemType Directory -Path $d -Force | Out-Null }
}
Write-Ok $InstallDir

# ---------- 4. 下载 mkcert ----------
Write-Step "准备 mkcert（生成本地 CA 和证书）"
$mkcert = Join-Path $InstallDir "bin\mkcert.exe"
if (-not (Test-Path -LiteralPath $mkcert)) {
    try {
        $rel = Invoke-RestMethod -Uri "https://api.github.com/repos/FiloSottile/mkcert/releases/latest" -UseBasicParsing -Headers @{ "User-Agent" = "NovaPOS-Setup" }
        $asset = $rel.assets | Where-Object { $_.name -like "*windows-amd64.exe" } | Select-Object -First 1
        if ($asset -eq $null) { throw "GitHub 上没找到 windows-amd64 版本" }
        Write-Host "    下载 $($asset.browser_download_url)"
        Invoke-WebRequest -Uri $asset.browser_download_url -OutFile $mkcert -UseBasicParsing -Headers @{ "User-Agent" = "NovaPOS-Setup" }
    } catch {
        throw "mkcert 下载失败：$($_.Exception.Message)。可手动把 mkcert.exe 放到 $mkcert 后重跑本脚本。"
    }
}
Write-Ok "mkcert 就绪"

# ---------- 5. 生成本地 CA 并装进系统信任库 ----------
Write-Step "生成本地 CA（只在这台服务器上生效，不会联网）"
$env:CAROOT = Join-Path $InstallDir "certs"
& $mkcert "-install"
if ($LASTEXITCODE -ne 0) { throw "mkcert -install 失败" }
Write-Ok "根证书已装入本机『受信任的根证书颁发机构』"

# ---------- 6. 签证书（必须带 IP，Chrome 不认只有 CN 的证书） ----------
Write-Step "为 $LanIp 签发证书"
$crt = Join-Path $InstallDir "certs\nova.pem"
$key = Join-Path $InstallDir "certs\nova-key.pem"
& $mkcert "-cert-file" $crt "-key-file" $key $LanIp "localhost" "127.0.0.1"
if ($LASTEXITCODE -ne 0) { throw "证书签发失败" }
Write-Ok "nova.pem / nova-key.pem 已生成"

# 导出给客户机用的根证书（DER 格式，双击即可装）
$rootPem = Join-Path $env:CAROOT "rootCA.pem"
if (-not (Test-Path -LiteralPath $rootPem)) { throw "找不到 $rootPem" }
$cerOut = Join-Path $InstallDir "rootCA-for-clients.cer"
$c = New-Object System.Security.Cryptography.X509Certificates.X509Certificate2($rootPem)
[System.IO.File]::WriteAllBytes($cerOut, $c.Export([System.Security.Cryptography.X509Certificates.X509ContentType]::Cert))
Write-Ok "客户机根证书：$cerOut"

# ---------- 7. 下载 Caddy ----------
Write-Step "准备 Caddy（反向代理，负责 https）"
$caddy = Join-Path $InstallDir "bin\caddy.exe"
if (-not (Test-Path -LiteralPath $caddy)) {
    try {
        $rel = Invoke-RestMethod -Uri "https://api.github.com/repos/caddyserver/caddy/releases/latest" -UseBasicParsing -Headers @{ "User-Agent" = "NovaPOS-Setup" }
        $asset = $rel.assets | Where-Object { $_.name -like "*windows_amd64.zip" } | Select-Object -First 1
        if ($asset -eq $null) { throw "GitHub 上没找到 windows_amd64 包" }
        $zip = Join-Path $env:TEMP "caddy_lan.zip"
        Write-Host "    下载 $($asset.browser_download_url)"
        Invoke-WebRequest -Uri $asset.browser_download_url -OutFile $zip -UseBasicParsing -Headers @{ "User-Agent" = "NovaPOS-Setup" }
        $tmpDir = Join-Path $env:TEMP ("caddy_" + [guid]::NewGuid().ToString("N"))
        Expand-Archive -LiteralPath $zip -DestinationPath $tmpDir -Force
        Copy-Item -LiteralPath (Join-Path $tmpDir "caddy.exe") -Destination $caddy -Force
        Remove-Item -LiteralPath $tmpDir -Recurse -Force -ErrorAction SilentlyContinue
        Remove-Item -LiteralPath $zip -Force -ErrorAction SilentlyContinue
    } catch {
        throw "Caddy 下载失败：$($_.Exception.Message)。可手动把 caddy.exe 放到 $caddy 后重跑。"
    }
}
Write-Ok "caddy 就绪"

# ---------- 8. 写 Caddyfile ----------
Write-Step "生成 Caddyfile"
$crtFwd = $crt.Replace("\", "/")
$keyFwd = $key.Replace("\", "/")
$logFwd = ($InstallDir + "\logs\access.log").Replace("\", "/")
$sitePort = ""
if ($HttpsPort -ne 443) { $sitePort = ":$HttpsPort" }
$caddyfile = @"
{
	admin off
	auto_https disable_redirects
}

https://$LanIp$sitePort {
	tls $crtFwd $keyFwd
	encode gzip
	reverse_proxy 127.0.0.1:$AppPort
	log {
		output file $logFwd {
			roll_size 10mb
			roll_keep 5
		}
		level INFO
	}
}
"@
$caddyfilePath = Join-Path $InstallDir "Caddyfile"
Set-Content -LiteralPath $caddyfilePath -Value $caddyfile -Encoding ASCII
Write-Ok $caddyfilePath

Write-Step "校验 Caddyfile"
& $caddy "validate" "--config" $caddyfilePath "--adapter" "caddyfile"
if ($LASTEXITCODE -ne 0) { throw "Caddyfile 校验失败，见上面的报错" }
Write-Ok "配置有效"

# ---------- 9. 防火墙 ----------
Write-Step "放行 TCP $HttpsPort"
$existRule = Get-NetFirewallRule -DisplayName $FirewallRule -ErrorAction SilentlyContinue
if ($existRule -eq $null) {
    New-NetFirewallRule -DisplayName $FirewallRule -Direction Inbound -Protocol TCP -LocalPort $HttpsPort -Action Allow -Profile Any | Out-Null
    Write-Ok "已新增防火墙规则"
} else {
    Write-Ok "防火墙规则已存在"
}

# ---------- 10. 注册为 Windows 服务 ----------
Write-Step "注册服务 $ServiceName（开机自启、崩溃自动重启）"
$svc = Get-Service -Name $ServiceName -ErrorAction SilentlyContinue
if ($svc -ne $null) {
    if ($svc.Status -ne "Stopped") { Stop-Service -Name $ServiceName -Force }
    & sc.exe delete $ServiceName | Out-Null
    Start-Sleep -Seconds 2
}

$nssm = "C:\NovaPOS\deploy\nssm.exe"
if (Test-Path -LiteralPath $nssm) {
    & $nssm install $ServiceName $caddy | Out-Null
    & $nssm set $ServiceName AppParameters "run --config `"$caddyfilePath`" --adapter caddyfile" | Out-Null
    & $nssm set $ServiceName AppDirectory $InstallDir | Out-Null
    & $nssm set $ServiceName AppStdout (Join-Path $InstallDir "logs\caddy.out.log") | Out-Null
    & $nssm set $ServiceName AppStderr (Join-Path $InstallDir "logs\caddy.err.log") | Out-Null
    & $nssm set $ServiceName AppRotateFiles 1 | Out-Null
    & $nssm set $ServiceName AppRotateBytes 10485760 | Out-Null
    & $nssm set $ServiceName Start SERVICE_AUTO_START | Out-Null
    & $nssm set $ServiceName AppStopMethodConsole 3000 | Out-Null
    Write-Ok "已用 nssm 注册"
} else {
    $svcObj = New-Service -Name $ServiceName -BinaryPathName "`"$caddy`" run --config `"$caddyfilePath`" --adapter caddyfile" -DisplayName "NOVA POS HTTPS" -StartupType Automatic
    Write-Warn2 "没找到 nssm.exe，已用 sc 注册（没有崩溃自动重启，建议后续换 nssm）"
}

Start-Service -Name $ServiceName
Start-Sleep -Seconds 3

# ---------- 11. 自检 ----------
Write-Step "自检"
$ok = $false
for ($i = 0; $i -lt 10; $i++) {
    try {
        $null = Invoke-WebRequest -Uri ("https://" + $LanIp + $sitePort + "/") -UseBasicParsing -TimeoutSec 5
        $ok = $true
        break
    } catch {
        Start-Sleep -Seconds 2
    }
}
if ($ok) { Write-Ok "https://$LanIp$sitePort 可以访问" }
else {
    Write-Warn2 "https 还没响应。查看日志：$InstallDir\logs\caddy.err.log"
    Write-Warn2 "常见原因：443 被 IIS/其它服务占用、或 NOVA POS 后端不在 127.0.0.1:$AppPort"
}

try {
    $h = Invoke-WebRequest -Uri ("http://127.0.0.1:" + $AppPort + "/api/health") -UseBasicParsing -TimeoutSec 5
    Write-Ok "后端 http://127.0.0.1:$AppPort/api/health 正常"
} catch {
    Write-Warn2 "后端 http://127.0.0.1:$AppPort 没响应，先把 NOVA POS 服务起起来"
}

# ---------- 12. 汇总 ----------
Write-Host ""
Write-Host "================ 完成 ================" -ForegroundColor Green
Write-Host " 桌面端 / 手机访问:  https://$LanIp$sitePort"
Write-Host " 客户机根证书:       $cerOut"
Write-Host " 客户端安装命令:     certutil -addstore -f Root `"$cerOut`"   （每台机器一次，需管理员）"
Write-Host ""
Write-Host " 每台客户机装完根证书后：重启 Chrome -> 打开 https://$LanIp$sitePort"
Write-Host " 地址栏出现安装图标（或 ⋮ -> 保存并分享 -> 安装页面为应用）即可装到桌面。"
Write-Host ""
Write-Warn2 "如果页面能打开但无数据，检查前端构建是否把 API 写成了 http://127.0.0.1:$AppPort（https 页面会被 mixed content 拦），应使用相对路径 /api。"
Write-Warn2 "服务器 IP 变更后证书失效，需重跑本脚本。"
Write-Host ""
