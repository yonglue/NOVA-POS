# Start / stop the print agent for the current Windows user.
# The agent is a normal user process (not a Windows service), because services
# in Session 0 cannot reliably reach the interactive user's USB print queue.
param(
    [switch]$StartNow
)

$ErrorActionPreference = "Stop"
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

Write-Host "OK: acceso directo creado en $shortcutPath"

if ($StartNow) {
    & (Join-Path $PSScriptRoot "stop-agent.ps1") -Quiet
    Start-Process -FilePath (Join-Path $env:WINDIR "System32\wscript.exe") -ArgumentList "`"$vbs`""
}
