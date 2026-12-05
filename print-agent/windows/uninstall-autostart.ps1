# Remove the per-user startup shortcut and stop the running agent.
$ErrorActionPreference = "SilentlyContinue"
$startup = [Environment]::GetFolderPath("Startup")
$shortcutPath = Join-Path $startup "NOVA POS Print Agent.lnk"

if (Test-Path -LiteralPath $shortcutPath) {
    Remove-Item -LiteralPath $shortcutPath -Force
    Write-Host "OK: acceso directo eliminado"
} else {
    Write-Host "No existia el acceso directo de inicio"
}

& (Join-Path $PSScriptRoot "stop-agent.ps1")
