# Build a self-contained Windows x64 print-agent payload for the NOVA POS installer.
#
# Output:
#   dist\win\novapos-print-agent-win64\
#   dist\novapos-print-agent-win64.zip
#
# The bundle embeds a portable node.exe, so the customer does not install Node.
# Run from a Windows build machine with npm available.

$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
$Agent = Join-Path $Root "print-agent"
$Out = Join-Path $Root "dist\win\novapos-print-agent-win64"
$Cache = Join-Path $Root "dist\.cache"
$NodeVersion = if ($env:NODE_VERSION) { $env:NODE_VERSION } else { "v22.23.5" }
$NodeZip = Join-Path $Cache "node-$NodeVersion-win-x64.zip"
$NodeDir = Join-Path $Cache "node-$NodeVersion-win-x64"

Write-Host "NOVA POS print-agent packaging" -ForegroundColor Cyan
Write-Host "Root: $Root" -ForegroundColor DarkGray

New-Item -ItemType Directory -Force -Path $Cache | Out-Null

if (-not (Test-Path -LiteralPath $NodeZip)) {
    Write-Host "Downloading Node $NodeVersion win-x64..." -ForegroundColor Yellow
    Invoke-WebRequest `
        -Uri "https://nodejs.org/dist/$NodeVersion/node-$NodeVersion-win-x64.zip" `
        -OutFile $NodeZip `
        -UseBasicParsing
}

if (-not (Test-Path -LiteralPath (Join-Path $NodeDir "node.exe"))) {
    Write-Host "Expanding Node runtime..." -ForegroundColor Yellow
    Expand-Archive -LiteralPath $NodeZip -DestinationPath $Cache -Force
}

if (-not (Test-Path -LiteralPath (Join-Path $NodeDir "node.exe"))) {
    throw "No se encontró node.exe en $NodeDir"
}

if (Test-Path -LiteralPath $Out) {
    Remove-Item -LiteralPath $Out -Recurse -Force
}
New-Item -ItemType Directory -Force -Path (Join-Path $Out "node") | Out-Null

$Files = @(
    "agent.js",
    "relay.js",
    "agent.config.json",
    "package.json",
    "package-lock.json",
    "README.md",
    "start-agent.vbs",
    "install-autostart.bat",
    "uninstall-autostart.bat"
)
foreach ($File in $Files) {
    Copy-Item -LiteralPath (Join-Path $Agent $File) -Destination $Out
}
Copy-Item -LiteralPath (Join-Path $Agent "windows") -Destination $Out -Recurse
Copy-Item -LiteralPath (Join-Path $NodeDir "node.exe") -Destination (Join-Path $Out "node\node.exe")

Write-Host "Installing pure-JS dependencies..." -ForegroundColor Yellow
Push-Location $Out
try {
    npm ci --omit=dev --ignore-scripts --no-audit --no-fund
    if ($LASTEXITCODE -ne 0) { throw "npm ci falló en print-agent." }
} finally {
    Pop-Location
}

if (-not (Test-Path -LiteralPath (Join-Path $Out "node_modules\ws"))) {
    throw "print-agent no contiene node_modules\ws después de npm ci."
}
if (-not (Test-Path -LiteralPath (Join-Path $Out "node_modules\pdf-to-printer"))) {
    throw "print-agent no contiene pdf-to-printer después de npm ci; A4 静默打印会失效."
}
$Sumatra = Get-ChildItem -LiteralPath (Join-Path $Out "node_modules\pdf-to-printer\dist") -Filter "SumatraPDF-*.exe" -ErrorAction SilentlyContinue
if (-not $Sumatra) {
    throw "pdf-to-printer 缺少 SumatraPDF 二进制，Windows A4 打印会失效."
}

$StartBat = @"
@echo off
title NOVA POS Print Agent
cd /d "%~dp0"
if not exist "%~dp0node\node.exe" (
  echo No se encontro node\node.exe
  pause
  exit /b 1
)
"%~dp0node\node.exe" agent.js
echo.
echo El agente se detuvo. Revise agent.log.
pause
"@
[System.IO.File]::WriteAllText(
    (Join-Path $Out "start-agent.bat"),
    ($StartBat -replace "`n", "`r`n"),
    [System.Text.Encoding]::ASCII
)

$Readme = @"
NOVA POS PRINT AGENT - Windows x64

Inicio rapido
1. Conecte la impresora POS-80 por USB y enciendala.
2. Ejecute start-agent.bat para probar. Deje la ventana abierta.
3. Debe mostrar: "Impresora: <nombre de la cola>".
4. Pruebe una venta desde el POS.

Inicio automatico
- El instalador de NOVA POS crea el acceso directo en Inicio del usuario actual.
- Para repararlo manualmente: install-autostart.bat.
- Para quitarlo: uninstall-autostart.bat.
- No se instala como servicio de Windows: los servicios no pueden usar
  de forma fiable las colas USB del usuario que inicio sesion.

Si no detecta la impresora:
  Get-Printer | Select-Object Name, PortName
y escriba el nombre exacto de la cola en agent.config.json ("printerName").

Registro: agent.log junto a agent.js.
"@
$Utf8Bom = New-Object System.Text.UTF8Encoding($true)
[System.IO.File]::WriteAllText(
    (Join-Path $Out "LEEME.txt"),
    ($Readme -replace "`n", "`r`n"),
    $Utf8Bom
)

$Zip = Join-Path $Root "dist\novapos-print-agent-win64.zip"
if (Test-Path -LiteralPath $Zip) {
    Remove-Item -LiteralPath $Zip -Force
}
Compress-Archive -Path $Out -DestinationPath $Zip -CompressionLevel Optimal

Write-Host "OK: $Out" -ForegroundColor Green
Write-Host "OK: $Zip" -ForegroundColor Green
