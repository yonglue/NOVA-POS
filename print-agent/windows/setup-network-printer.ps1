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

function Resolve-PrinterDriver([string]$Preferred, [string]$Fallback = "") {
    $names = @(
        $Preferred,
        "Generic / Text Only",
        "Genérico / Solo texto",
        "Generico / Solo texto"
    ) | Where-Object { $_ } | Select-Object -Unique
    foreach ($name in $names) {
        $driver = Get-PrinterDriver -Name $name -ErrorAction SilentlyContinue
        if ($driver) { return $driver.Name }
    }
    $candidate = Get-PrinterDriver -ErrorAction SilentlyContinue |
        Where-Object { $_.Name -match "Generic|Gen[eé]rico|Text|Texto" } |
        Select-Object -First 1
    if ($candidate) { return $candidate.Name }
    # 有些精简系统没装 Generic / Text Only；如果本机已有同名队列，沿用它的驱动，
    # 不要因为缺这个通用驱动把原本能用的队列删掉后建不回来。
    if ($Fallback) {
        $fallbackDriver = Get-PrinterDriver -Name $Fallback -ErrorAction SilentlyContinue
        if ($fallbackDriver) { return $fallbackDriver.Name }
    }
    Add-PrinterDriver -Name $Preferred
    return $Preferred
}

try {
    # 同名队列先看一眼：升级客户端时如果缺通用文本驱动，可沿用旧队列的驱动。
    $existing = Get-Printer -Name $QueueName -ErrorAction SilentlyContinue
    $previousDriver = if ($existing) { $existing.DriverName } else { "" }

    # 1) 驱动必须先在本地存在，否则建队列会失败。西语 Windows 的驱动名不是英文。
    $DriverName = Resolve-PrinterDriver $DriverName $previousDriver
    Write-Step "INFO: 使用打印驱动 $DriverName"

    # 2) 同名队列只允许一个，避免出现“名字对、端口错”的假队列。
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
