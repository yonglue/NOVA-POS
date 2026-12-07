# 把本机打印队列指向另一台机器的 NOVA print relay（TCP 9100）。
# 客户端收银机跑一次即可，不再依赖 Windows 共享打印 / SMB / 账户密码。
#
# 例：powershell -NoProfile -ExecutionPolicy Bypass -File setup-network-printer.ps1 -HostAddress 192.168.0.8
param(
    [Parameter(Mandatory = $true)][string]$HostAddress,
    [int]$Port = 9100,
    [string]$QueueName = "POS-80",
    [string]$DriverName = "Generic / Text Only",
    [switch]$Force,
    [switch]$TestPrint
)

$ErrorActionPreference = "Stop"

function Write-Step([string]$Message) {
    Write-Host $Message
}

try {
    # 1) 驱动必须先在本地存在，否则建队列会失败。
    $driver = Get-PrinterDriver -Name $DriverName -ErrorAction SilentlyContinue
    if (-not $driver) {
        Write-Step "INFO: 本地没有驱动 $DriverName，正在注册"
        Add-PrinterDriver -Name $DriverName
    }

    # 2) 同名队列只允许一个，避免出现“名字对、端口错”的假队列。
    $existing = Get-Printer -Name $QueueName -ErrorAction SilentlyContinue
    if ($existing) {
        if (-not $Force) {
            throw "已存在同名队列 $QueueName（端口 $($existing.PortName)）。确认要覆盖请加 -Force"
        }
        Write-Step "INFO: 删除旧队列 $QueueName（端口 $($existing.PortName)）"
        Remove-Printer -Name $QueueName
    }

    # 3) TCP/IP RAW 端口。
    $portName = "NOVA_RELAY_$Port"
    $existingPort = Get-PrinterPort -Name $portName -ErrorAction SilentlyContinue
    if ($existingPort) {
        $sameTarget = ($existingPort.PrinterHostAddress -eq $HostAddress) -and ($existingPort.PortNumber -eq $Port)
        if (-not $sameTarget) {
            Write-Step "INFO: 端口 $portName 指向别处，重建"
            Remove-PrinterPort -Name $portName
            $existingPort = $null
        }
    }
    if (-not $existingPort) {
        Add-PrinterPort -Name $portName -PrinterHostAddress $HostAddress -PortNumber $Port
        Write-Step "OK: 端口 $portName → ${HostAddress}:$Port"
    }

    # 4) 队列。
    Add-Printer -Name $QueueName -DriverName $DriverName -PortName $portName
    $printer = Get-Printer -Name $QueueName
    Write-Step ("OK: 队列 {0} / 端口 {1} / 状态 {2}" -f $printer.Name, $printer.PortName, $printer.PrinterStatus)

    if ($TestPrint) {
        $root = Split-Path -Parent $PSScriptRoot
        $bin = Join-Path $env:TEMP "nova-selftest.bin"
        [System.IO.File]::WriteAllBytes($bin, [byte[]](0x1B, 0x40, 0x48, 0x45, 0x4C, 0x4C, 0x4F, 0x0A, 0x0A, 0x0A, 0x1D, 0x56, 0x00))
        & powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $root "windows\raw-print.ps1") -PrinterName $QueueName -FilePath $bin
        Remove-Item -LiteralPath $bin -Force -ErrorAction SilentlyContinue
    }

    exit 0
} catch {
    Write-Host ("ERROR: " + $_.Exception.Message)
    exit 1
}
