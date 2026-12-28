# NOVA POS 打印自检：一条命令说清“哪一层断了”。
# 退出码：0 全部通过（WARN 也算通过）；2 有 ERROR（打印一定不通）。
param(
    [switch]$Quiet,
    [switch]$FreshLog,
    [switch]$TestPrint,
    [int]$RelayPort = 9100,
    [string]$QueueName = "POS-80",
    [string]$LogPath = ""
)

$ErrorActionPreference = "Continue"

$Root = Split-Path -Parent $PSScriptRoot
$ConfigPath = Join-Path $Root "agent.config.json"
$App = Split-Path -Parent $Root
$JsonPath = if (Test-Path -LiteralPath (Join-Path $App "instance")) { Join-Path $App "instance\print_diag.json" } else { "" }

$script:Errors = @()
$script:Warns = @()
$script:Checks = @()

function Report([string]$Level, [string]$Name, [string]$Message) {
    $script:Checks += [pscustomobject]@{ level = $Level; check = $Name; message = $Message }
    if ($Level -eq "ERROR") { $script:Errors += "[$Name] $Message" }
    if ($Level -eq "WARN") { $script:Warns += "[$Name] $Message" }
    if (-not $Quiet) {
        $color = switch ($Level) { "OK" { "Green" } "WARN" { "Yellow" } default { "Red" } }
        Write-Host ("{0,-5} {1} - {2}" -f $Level, $Name, $Message) -ForegroundColor $color
    }
}

function Report-Summary([string]$Level, [string]$Message) {
    # 汇总只进 Checks，不再追加到 Errors；否则 errors 数组会自己多出一条 summary。
    $script:Checks += [pscustomobject]@{ level = $Level; check = "summary"; message = $Message }
    if (-not $Quiet) {
        $color = switch ($Level) { "OK" { "Green" } "WARN" { "Yellow" } default { "Red" } }
        Write-Host ("{0,-5} summary - {1}" -f $Level, $Message) -ForegroundColor $color
    }
}

function Read-Config {
    if (-not (Test-Path -LiteralPath $ConfigPath)) { return [pscustomobject]@{} }
    try { return (Get-Content -LiteralPath $ConfigPath -Raw | ConvertFrom-Json) } catch { return [pscustomobject]@{} }
}

$config = Read-Config

# 1) Node 运行时
$nodeExe = Join-Path $Root "node\node.exe"
if (Test-Path -LiteralPath $nodeExe) {
    Report "OK" "node" "内置运行时存在（node\node.exe）"
} else {
    $cmdNode = Get-Command node.exe -ErrorAction SilentlyContinue
    if ($cmdNode) { Report "WARN" "node" "没有内置 node\node.exe，靠 PATH 里的 node；开机自启可能因 PATH 失效而静默失败" }
    else { Report "ERROR" "node" "找不到 Node 运行时，代理无法启动" }
}

# 2) 代理端口 8899
$listening8899 = Get-NetTCPConnection -LocalPort 8899 -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
if ($listening8899) {
    Report "OK" "agent" "8899 已监听（PID $($listening8899.OwningProcess)）"
} else {
    Report "ERROR" "agent" "8899 没有监听，打印代理没在跑（NOVA POS 会提示 agente no se está ejecutando）"
}

# 3) 打印队列
$targetQueue = if ($config.PSObject.Properties.Name -contains "printerName" -and $config.printerName) { $config.printerName } else { $QueueName }
$printer = Get-Printer -Name $targetQueue -ErrorAction SilentlyContinue
if (-not $printer) {
    $candidates = Get-Printer -ErrorAction SilentlyContinue | Where-Object { $_.Name -match "pos|thermal|80mm" }
    if ($candidates) {
        $printer = $candidates | Select-Object -First 1
        Report "WARN" "queue" "配置的队列 $targetQueue 不存在，改为使用 $($printer.Name)"
    } else {
        Report "ERROR" "queue" "本机没有任何热敏队列（Get-Printer 里没有 POS / thermal / 80mm）"
    }
}
if ($printer) {
    $status = $printer.PrinterStatus
    if ($status -eq "Normal") { Report "OK" "queue" "$($printer.Name) 状态 Normal，端口 $($printer.PortName)" }
    else { Report "ERROR" "queue" "$($printer.Name) 状态 $status，端口 $($printer.PortName)" }
}

# 3b) A4 队列与 PDF 依赖：A4 静默打印不能落到 POS-80
$pdfName = if ($config.PSObject.Properties.Name -contains "pdfPrinterName" -and $config.pdfPrinterName) { $config.pdfPrinterName } else { "" }
$nonThermal = @(Get-Printer -ErrorAction SilentlyContinue | Where-Object { $_.Name -notmatch "pos|thermal|80mm|microsoft print to pdf|onenote|fax|xps|adobe pdf|pdf creator|cutepdf" })
if ($pdfName) {
    $pdfPrinter = Get-Printer -Name $pdfName -ErrorAction SilentlyContinue
    if (-not $pdfPrinter) {
        Report "ERROR" "pdfQueue" "配置的 A4 队列 $pdfName 不存在，A4 会降级为浏览器预览"
    } elseif ($pdfPrinter.Name -match "pos|thermal|80mm|microsoft print to pdf|onenote|fax|xps|adobe pdf|pdf creator|cutepdf") {
        Report "ERROR" "pdfQueue" "pdfPrinterName=$pdfName 是热敏/虚拟队列，不能用来打 A4"
    } elseif ($pdfPrinter.PrinterStatus -ne "Normal") {
        Report "WARN" "pdfQueue" "$pdfName 状态 $($pdfPrinter.PrinterStatus)，A4 可能打不出来"
    } else {
        Report "OK" "pdfQueue" "A4 队列 $pdfName 状态 Normal"
    }
} elseif ($nonThermal.Count -eq 1) {
    Report "OK" "pdfQueue" "未配置 pdfPrinterName；只有一台非热敏队列 $($nonThermal[0].Name)，代理会自动选它"
} else {
    Report "WARN" "pdfQueue" "未配置 pdfPrinterName，且本机有 $($nonThermal.Count) 台非热敏队列；多台时必须在 agent.config.json 指定 A4 队列"
}
$sumatra = Get-ChildItem -LiteralPath (Join-Path $Root "node_modules\pdf-to-printer\dist") -Filter "SumatraPDF-*.exe" -ErrorAction SilentlyContinue
if ($sumatra) {
    Report "OK" "pdfEngine" "pdf-to-printer 内置 SumatraPDF 存在"
} else {
    Report "WARN" "pdfEngine" "缺少 pdf-to-printer 内置 SumatraPDF；Windows A4 静默打印会失败"
}

# 4) 角色相关：主机看 9100 与防火墙；客户端看端口是不是中继
$relayEnabled = $false
if ($config.PSObject.Properties.Name -contains "relayEnabled") { $relayEnabled = [bool]$config.relayEnabled }

if ($relayEnabled) {
    $relayPort = if ($config.relayPort) { [int]$config.relayPort } else { $RelayPort }
    $listening = Get-NetTCPConnection -LocalPort $relayPort -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($listening) { Report "OK" "relay" "TCP $relayPort 已监听（打印主机模式）" }
    else { Report "ERROR" "relay" "TCP $relayPort 没有监听，中继没起来；主机模式下所有客户端都打不出来" }

    $rule = Get-NetFirewallRule -DisplayName "NOVA Print Relay $relayPort" -ErrorAction SilentlyContinue
    if ($rule) { Report "OK" "firewall" "入站规则已存在（TCP $relayPort）" }
    else { Report "WARN" "firewall" "缺少入站规则，别的机器可能连不上 9100" }

    $relayPrinter = if ($config.relayPrinter) { $config.relayPrinter } else { "PrinterPOS-80" }
    $relayQueue = Get-Printer -Name $relayPrinter -ErrorAction SilentlyContinue
    if ($relayQueue) { Report "OK" "relayPrinter" "中继写入队列 $relayPrinter 存在" }
    else { Report "ERROR" "relayPrinter" "配置里 relayPrinter=$relayPrinter，但本机没有这条队列，中继会打印失败" }
} else {
    if ($printer) {
        $expectedPort = "NOVA_RELAY_$RelayPort"
        $portObj = Get-PrinterPort -Name $printer.PortName -ErrorAction SilentlyContinue
        if ($printer.PortName -eq $expectedPort) {
            Report "OK" "queuePort" "队列端口是 $expectedPort（TCP 中继，正确）"
        } elseif ($portObj -and $portObj.PrinterHostAddress -and ([int]$portObj.PortNumber -eq $RelayPort)) {
            Report "OK" "queuePort" "队列端口是 $($printer.PortName) → $($portObj.PrinterHostAddress):$($portObj.PortNumber)（早期手工端口，同样正确）"
        } elseif ($printer.PortName -match '^\\\\') {
            Report "ERROR" "queuePort" "队列端口是共享路径 $($printer.PortName)，任务会被静默丢弃；请重跑 setup-network-printer.bat"
        } else {
            Report "ERROR" "queuePort" "队列端口是 $($printer.PortName)，应为 $expectedPort；请重跑 setup-network-printer.bat"
        }

        if ($portObj -and $portObj.PrinterHostAddress) {
            $probe = Test-NetConnection -ComputerName $portObj.PrinterHostAddress -Port $portObj.PortNumber -WarningAction SilentlyContinue
            if ($probe.TcpTestSucceeded) { Report "OK" "relayReach" "主机 $($portObj.PrinterHostAddress):$($portObj.PortNumber) 可达" }
            else { Report "ERROR" "relayReach" "主机 $($portObj.PrinterHostAddress):$($portObj.PortNumber) 连不上（主机没开机、IP 变了或防火墙未放行）" }
        } else {
            Report "ERROR" "relayReach" "端口 $($printer.PortName) 不是 TCP/IP 端口，客户端不知道该往哪台机器打"
        }
    }
}

# 5) 可选：真打一张
if ($TestPrint) {
    $bin = Join-Path $env:TEMP "nova-selftest.bin"
    try {
        [System.IO.File]::WriteAllBytes($bin, [byte[]](0x1B, 0x40, 0x4E, 0x4F, 0x56, 0x41, 0x20, 0x50, 0x4F, 0x53, 0x0A, 0x0A, 0x0A, 0x1D, 0x56, 0x00))
        $out = & powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $Root "windows\raw-print.ps1") -PrinterName $targetQueue -FilePath $bin 2>&1
        if ($LASTEXITCODE -eq 0) { Report "OK" "testPrint" "自检页已送出，检查是否出纸" }
        else { Report "ERROR" "testPrint" ("自检页发送失败：{0}" -f ($out -join " ")) }
    } catch {
        Report "ERROR" "testPrint" $_.Exception.Message
    } finally {
        Remove-Item -LiteralPath $bin -Force -ErrorAction SilentlyContinue
    }
}

# 汇总
$summaryLevel = "OK"
$summary = "OK: 打印链路自检通过（{0} 项检查，{1} 项提醒）" -f $script:Checks.Count, $script:Warns.Count
if ($script:Errors.Count -gt 0) {
    $summaryLevel = "ERROR"
    $summary = "ERROR: 打印链路自检发现 {0} 个问题" -f $script:Errors.Count
}
Report-Summary $summaryLevel $summary

if ($LogPath) {
    try {
        $dir = Split-Path -Parent $LogPath
        if ($dir -and -not (Test-Path -LiteralPath $dir)) { New-Item -ItemType Directory -Force -Path $dir | Out-Null }
        $body = ($script:Checks | ForEach-Object { "{0,-5} {1} - {2}" -f $_.level, $_.check, $_.message }) -join "`r`n"
        if ($FreshLog) {
            [System.IO.File]::WriteAllText($LogPath, ("{0}`r`n{1}`r`n" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $body), (New-Object System.Text.UTF8Encoding($false)))
        } else {
            Add-Content -LiteralPath $LogPath -Value ("{0}`r`n{1}`r`n" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $body) -Encoding UTF8
        }
    } catch { }
}

if ($JsonPath) {
    try {
        $existing = @{}
        if (Test-Path -LiteralPath $JsonPath) {
            try { (Get-Content -LiteralPath $JsonPath -Raw | ConvertFrom-Json).PSObject.Properties | ForEach-Object { $existing[$_.Name] = $_.Value } } catch { }
        }
        $existing["doctor"] = [pscustomobject]@{
            checkedAt = (Get-Date).ToString("o")
            passed    = ($script:Errors.Count -eq 0)
            errors    = $script:Errors
            warnings  = $script:Warns
            checks    = $script:Checks
        }
        [System.IO.File]::WriteAllText($JsonPath, ($existing | ConvertTo-Json -Depth 6), (New-Object System.Text.UTF8Encoding($false)))
    } catch { }
}

if ($script:Errors.Count -gt 0) { exit 2 } else { exit 0 }
