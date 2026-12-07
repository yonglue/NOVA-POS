# Stop the print agent owned by this installation.
param(
    [switch]$Quiet
)

$ErrorActionPreference = "SilentlyContinue"
$root = Split-Path -Parent $PSScriptRoot
$pidFile = Join-Path $root "agent.pid"
$stopped = $false

if (Test-Path -LiteralPath $pidFile) {
    $agentPid = (Get-Content -LiteralPath $pidFile -Raw).Trim()
    if ($agentPid -match '^\d+$') {
        $proc = Get-Process -Id ([int]$agentPid) -ErrorAction SilentlyContinue
        if ($proc -and $proc.ProcessName -eq "node") {
            Stop-Process -Id $proc.Id -Force
            $stopped = $true
        }
    }
    Remove-Item -LiteralPath $pidFile -Force
}

# 同时清理本安装目录下的 agent.js 与 relay.js，绝不误杀其他 Node 程序。
# agent 用 PID 文件判断；relay 没有 PID 文件，只能按命令行匹配。
$escapedRoot = [Regex]::Escape($root)
Get-CimInstance Win32_Process -Filter "Name='node.exe'" | ForEach-Object {
    if ($_.CommandLine -and $_.CommandLine -match $escapedRoot -and $_.CommandLine -match '(agent|relay)\.js') {
        Stop-Process -Id $_.ProcessId -Force
        $stopped = $true
    }
}

if (-not $Quiet) {
    if ($stopped) { Write-Host "OK: agente detenido" }
    else { Write-Host "El agente no estaba en ejecucion" }
}
