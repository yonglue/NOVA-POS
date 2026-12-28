# Start / stop the print agent for the current Windows user.
# The agent is a normal user process (not a Windows service), because services
# in Session 0 cannot reliably reach the interactive user's USB print queue.
param(
    [switch]$StartNow,
    [string]$LogPath = ""
)

$ErrorActionPreference = "Stop"

function Write-Log([string]$Message) {
    if (-not $LogPath) { return }
    try {
        $dir = Split-Path -Parent $LogPath
        if ($dir -and -not (Test-Path -LiteralPath $dir)) {
            New-Item -ItemType Directory -Force -Path $dir | Out-Null
        }
        $line = "{0} {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $Message
        Add-Content -LiteralPath $LogPath -Value $line -Encoding UTF8
    } catch { }
}

try {
    $root = Split-Path -Parent $PSScriptRoot
    $vbs = Join-Path $root "start-agent.vbs"
    $startup = [Environment]::GetFolderPath("Startup")
    $shortcutPath = Join-Path $startup "NOVA POS Print Agent.lnk"

    if (-not (Test-Path -LiteralPath $vbs)) {
        throw "No se encontró start-agent.vbs en $root"
    }

    $shell = New-Object -ComObject WScript.Shell
    $shortcut = $shell.CreateShortcut($shortcutPath)
    $shortcut.TargetPath = Join-Path $env:WINDIR "System32\wscript.exe"
    $shortcut.Arguments = "`"$vbs`""
    $shortcut.WorkingDirectory = $root
    $shortcut.WindowStyle = 7
    $shortcut.Description = "NOVA POS local print agent"
    $shortcut.Save()

    Write-Log "OK: acceso directo creado en $shortcutPath"
    Write-Host "OK: acceso directo creado en $shortcutPath"

    if ($StartNow) {
        & (Join-Path $PSScriptRoot "stop-agent.ps1") -Quiet
        Start-Process -FilePath (Join-Path $env:WINDIR "System32\wscript.exe") -ArgumentList "`"$vbs`""

        # 进程刚拉起时端口还没绑定；安装器接下来会立刻跑 doctor，
        # 不等就绪会被误判成「代理没在跑 / 中继没起来」。
        function Wait-PortListening([int]$Port, [int]$TimeoutSeconds) {
            $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
            do {
                if (Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1) {
                    return $true
                }
                Start-Sleep -Milliseconds 250
            } while ((Get-Date) -lt $deadline)
            return $false
        }

        if (-not (Wait-PortListening 8899 15)) {
            Write-Log "ERROR: el agente no abrio el puerto 8899 en 15 segundos"
            Write-Host "ERROR: el agente no abrio el puerto 8899 en 15 segundos"
            exit 1
        }

        $cfgPath = Join-Path $root "agent.config.json"
        if (Test-Path -LiteralPath $cfgPath) {
            try {
                $cfg = Get-Content -LiteralPath $cfgPath -Raw -Encoding UTF8 | ConvertFrom-Json
                if ($cfg.relayEnabled) {
                    $relayPort = if ($cfg.relayPort) { [int]$cfg.relayPort } else { 9100 }
                    if (-not (Wait-PortListening $relayPort 15)) {
                        Write-Log "ERROR: el relevo no abrio el puerto $relayPort en 15 segundos"
                        Write-Host "ERROR: el relevo no abrio el puerto $relayPort en 15 segundos"
                        exit 1
                    }
                }
            } catch {
                Write-Log "WARN: no se pudo leer agent.config.json: $($_.Exception.Message)"
            }
        }
        Write-Log "OK: agente iniciado y puertos listos"
        Write-Host "OK: agente iniciado y puertos listos"
    }

    exit 0
} catch {
    $message = $_.Exception.Message
    Write-Log ("ERROR: " + $message)
    Write-Host ("ERROR: " + $message)
    exit 1
}
