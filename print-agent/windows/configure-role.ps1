# 按角色一次性配好 print-agent（由安装器调用，也可手动跑）。
#   -Role host    这台机器插着 USB 热敏机：开中继、探测队列名、放行 9100
#   -Role client  这台机器通过另一台机器打印：建 TCP/IP 端口 + 队列，关中继
#   -Role auto    读现有配置判断（升级时用，避免把主机配置冲掉）
param(
    [ValidateSet("host", "client", "auto")][string]$Role = "auto",
    [string]$HostAddress = "",
    [string]$HostFile = "",
    [int]$RelayPort = 9100,
    [string]$QueueName = "POS-80",
    [string]$DriverName = "Generic / Text Only",
    [string]$LogPath = "",
    [switch]$FreshLog
)

$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
$ConfigPath = Join-Path $Root "agent.config.json"
$App = Split-Path -Parent $Root
$DiagPath = if (Test-Path -LiteralPath (Join-Path $App "instance")) { Join-Path $App "instance\print_diag.json" } else { "" }

function Write-Line([string]$Line) {
    Write-Host $Line
    if ($LogPath) {
        try {
            $dir = Split-Path -Parent $LogPath
            if ($dir -and -not (Test-Path -LiteralPath $dir)) { New-Item -ItemType Directory -Force -Path $dir | Out-Null }
            Add-Content -LiteralPath $LogPath -Value ("{0} {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $Line) -Encoding UTF8
        } catch { }
    }
}

function Read-AgentConfig {
    if (-not (Test-Path -LiteralPath $ConfigPath)) { return @{} }
    try { return (Get-Content -LiteralPath $ConfigPath -Raw | ConvertFrom-Json) } catch { return @{} }
}

function Save-AgentConfig($Config) {
    $json = $Config | ConvertTo-Json -Depth 6
    [System.IO.File]::WriteAllText($ConfigPath, $json, (New-Object System.Text.UTF8Encoding($false)))
}

function Set-ConfigMap($Config, [hashtable]$Patch) {
    $result = @{}
    if ($Config -is [System.Management.Automation.PSCustomObject]) {
        $Config.PSObject.Properties | ForEach-Object { $result[$_.Name] = $_.Value }
    } elseif ($Config -is [hashtable]) {
        $Config.Keys | ForEach-Object { $result[$_] = $Config[$_] }
    }
    foreach ($key in $Patch.Keys) { $result[$key] = $Patch[$key] }
    return [pscustomobject]$result
}

function Find-ThermalQueue {
    $queues = Get-Printer -ErrorAction SilentlyContinue
    if (-not $queues) { return $null }
    # 主机必须写到本机队列，不能误选旧客户端留下的 TCP/IP 中继队列（会形成回环）。
    $local = $queues | Where-Object {
        $_.PortName -and
        ($_.PortName -notmatch '^NOVA_RELAY_') -and
        ($_.PortName -notmatch '^\\\\')
    }
    if (-not $local) { return $null }
    $exact = $local | Where-Object { $_.Name -eq "PrinterPOS-80" } | Select-Object -First 1
    if ($exact) { return $exact }
    $pos80 = $local | Where-Object { $_.Name -match "pos[-_]?80" -or $_.ShareName -match "pos[-_]?80" } | Select-Object -First 1
    if ($pos80) { return $pos80 }
    return ($local | Where-Object { $_.Name -match "pos|thermal|80mm" } | Select-Object -First 1)
}

function Get-RelayQueueTarget {
    # 客户端已有的端口指向哪台主机（"192.168.0.8:9100"），没有返回空
    $port = Get-PrinterPort -Name "NOVA_RELAY_$RelayPort" -ErrorAction SilentlyContinue
    if ($port -and $port.PrinterHostAddress) { return ("{0}:{1}" -f $port.PrinterHostAddress, $port.PortNumber) }
    return ""
}

function Test-ClientReady {
    $p = Get-Printer -Name $QueueName -ErrorAction SilentlyContinue
    if (-not $p) { return $false }
    if ($p.PortName -eq "NOVA_RELAY_$RelayPort") { return $true }
    # 现场早期手工建的端口名是 POS9100。只要它指向某台主机的中继端口，就算配好了，
    # 免得每次升级都要求安装员重填 IP。
    $legacy = Get-PrinterPort -Name $p.PortName -ErrorAction SilentlyContinue
    if ($legacy -and $legacy.PrinterHostAddress -and ([int]$legacy.PortNumber -eq $RelayPort)) { return $true }
    return $false
}

try {
    if ($FreshLog -and $LogPath -and (Test-Path -LiteralPath $LogPath)) {
        Remove-Item -LiteralPath $LogPath -Force -ErrorAction SilentlyContinue
    }
    $config = Read-AgentConfig
    $mode = $Role

    # 安装器把向导里填的 IP 写在文件里传进来：命令行传空值会被 PowerShell 当成"缺少参数"
    if (-not $HostAddress -and $HostFile -and (Test-Path -LiteralPath $HostFile)) {
        $fromFile = Get-Content -LiteralPath $HostFile -Raw -ErrorAction SilentlyContinue
        if ($fromFile) { $HostAddress = $fromFile.Trim() }
    }

    if ($mode -eq "auto") {
        $relayOn = $false
        if ($config.PSObject.Properties.Name -contains "relayEnabled") { $relayOn = [bool]$config.relayEnabled }
        # 安装向导明确给了主机 IP 时以它为准；否则保留已有的主机/客户端角色。
        if ($HostAddress) {
            $mode = "client"
        } elseif ($relayOn) {
            $mode = "host"
        } elseif (Test-ClientReady) {
            Write-Line "OK: 已是客户端配置（队列 $QueueName 指向 NOVA_RELAY_$RelayPort = $(Get-RelayQueueTarget)），无需改动"
            $mode = "keep"
        } else {
            Write-Line "ERROR: 这台机器既不是打印主机，也没有配置主机 IP，无法打印"
            exit 3
        }
    }

    if ($mode -eq "host") {
        $queue = Find-ThermalQueue
        if (-not $queue -and $config.PSObject.Properties.Name -contains "relayPrinter" -and $config.relayPrinter) {
            # 升级时打印机暂时离线/改名，不拿旧队列名强行失败；优先复用上次探测结果。
            # 但旧配置可能来自客户端，必须排除 NOVA_RELAY_* 和 \\ 网络端口，避免把中继指回自己。
            $reuse = Get-Printer -Name $config.relayPrinter -ErrorAction SilentlyContinue
            if ($reuse -and $reuse.PortName -and
                ($reuse.PortName -notmatch '^NOVA_RELAY_') -and
                ($reuse.PortName -notmatch '^\\\\')) {
                $queue = $reuse
                Write-Line "OK: 复用已配置的打印队列 $($queue.Name)"
            }
        }
        if (-not $queue) {
            Write-Line "ERROR: 本机没有找到热敏打印队列（期望名字含 PrinterPOS-80 / POS / thermal / 80mm）"
            Write-Line "       先建队列：Add-Printer -Name ""PrinterPOS-80"" -DriverName ""$DriverName"" -PortName ""USB001"""
            exit 2
        }

        $config = Set-ConfigMap $config @{
            relayEnabled = $true
            relayPort    = $RelayPort
            relayPrinter = $queue.Name
        }
        Save-AgentConfig $config

        $ruleName = "NOVA Print Relay $RelayPort"
        $rule = Get-NetFirewallRule -DisplayName $ruleName -ErrorAction SilentlyContinue
        if (-not $rule) {
            New-NetFirewallRule -DisplayName $ruleName -Direction Inbound -Protocol TCP -LocalPort $RelayPort -Action Allow | Out-Null
            Write-Line "OK: 已放行入站 TCP $RelayPort"
        } else {
            Write-Line "OK: 防火墙规则已存在（TCP $RelayPort）"
        }

        Write-Line "OK: 已设为打印主机（relayEnabled=true，队列 $($queue.Name) → TCP $RelayPort）"
        $mode = "host-done"
    }

    if ($mode -eq "client") {
        if (-not $HostAddress) {
            Write-Line "ERROR: 客户端模式缺少主机 IP"
            exit 3
        }
        if ($HostAddress -notmatch '^(\d{1,3}\.){3}\d{1,3}$') {
            Write-Line "ERROR: 主机 IP 格式不对：$HostAddress"
            exit 2
        }

        $config = Set-ConfigMap $config @{ relayEnabled = $false; printerName = $QueueName; relayPort = $RelayPort }
        Save-AgentConfig $config

        $setupOut = & powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot "setup-network-printer.ps1") `
            -HostAddress $HostAddress -Port $RelayPort -QueueName $QueueName -DriverName $DriverName -Force 2>&1
        $setupCode = $LASTEXITCODE
        if ($setupOut) { $setupOut | ForEach-Object { Write-Line ([string]$_) } }
        if ($setupCode -ne 0) {
            Write-Line "ERROR: 建打印机队列失败（退出码 $setupCode）"
            exit 2
        }

        $probe = Test-NetConnection -ComputerName $HostAddress -Port $RelayPort -WarningAction SilentlyContinue
        if ($probe.TcpTestSucceeded) {
            Write-Line "OK: 已设为打印客户端，主机 $HostAddress`:$RelayPort 可达"
        } else {
            Write-Line "WARN: 已建队列，但 $HostAddress`:$RelayPort 现在连不上（主机没开机或防火墙未放行）"
        }
        $mode = "client-done"
    }

    if ($DiagPath -and ($mode -ne "keep")) {
        $diag = [pscustomobject]@{
            role           = if ($mode -eq "host-done") { "host" } else { "client" }
            queueName      = $QueueName
            relayPort      = $RelayPort
            hostAddress    = $HostAddress
            configuredAt   = (Get-Date).ToString("o")
            queuePort      = (Get-Printer -Name $QueueName -ErrorAction SilentlyContinue).PortName
            queueStatus    = (Get-Printer -Name $QueueName -ErrorAction SilentlyContinue).PrinterStatus
            relayTarget    = (Get-RelayQueueTarget)
        }
        [System.IO.File]::WriteAllText($DiagPath, ($diag | ConvertTo-Json -Depth 4), (New-Object System.Text.UTF8Encoding($false)))
    }

    exit 0
} catch {
    Write-Line ("ERROR: " + $_.Exception.Message)
    exit 2
}
