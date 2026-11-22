#!/usr/bin/env bash
# Build the self-contained Windows x64 print-agent folder + zip.
#
# Output:
#   dist/win/tos-print-agent-win64/   (feed this to Inno Setup)
#   dist/tos-print-agent-win64.zip
#
# The bundle embeds a portable node.exe, so staff do not install Node.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
AGENT="$ROOT/print-agent"
OUT="$ROOT/dist/win/tos-print-agent-win64"
CACHE="$ROOT/dist/.cache"
NODE_VERSION="${NODE_VERSION:-v22.23.5}"
NODE_ZIP="$CACHE/node-$NODE_VERSION-win-x64.zip"

mkdir -p "$CACHE"
if [ ! -f "$NODE_ZIP" ]; then
  echo "Descargando Node $NODE_VERSION win-x64..."
  curl -fL --max-time 240 -o "$NODE_ZIP" \
    "https://nodejs.org/dist/$NODE_VERSION/node-$NODE_VERSION-win-x64.zip"
fi

rm -rf "$OUT"
mkdir -p "$OUT/node"

cp "$AGENT/agent.js" "$AGENT/agent.config.json" \
   "$AGENT/package.json" "$AGENT/package-lock.json" "$AGENT/README.md" \
   "$AGENT/start-agent.vbs" "$AGENT/install-autostart.bat" "$AGENT/uninstall-autostart.bat" \
   "$OUT/"
cp -R "$AGENT/windows" "$OUT/windows"

unzip -p "$NODE_ZIP" "node-$NODE_VERSION-win-x64/node.exe" > "$OUT/node/node.exe"
chmod +x "$OUT/node/node.exe"

# Pure-JS dependencies only (ws, iconv-lite), so no native rebuild is needed.
(cd "$OUT" && npm ci --omit=dev --ignore-scripts --no-audit --no-fund >/dev/null)

python3 - "$OUT" <<'PY'
from pathlib import Path
import sys

root = Path(sys.argv[1])
bat = """@echo off
title TOS Print Agent
cd /d "%~dp0"
if not exist "%~dp0node\\node.exe" (
  echo No se encontro node\\node.exe
  pause
  exit /b 1
)
"%~dp0node\\node.exe" agent.js
echo.
echo El agente se detuvo. Revise agent.log.
pause
"""
(root / "start-agent.bat").write_bytes(bat.replace("\n", "\r\n").encode("ascii"))

readme = """TOS PRINT AGENT - Windows x64

Inicio rapido
1. Conecte la impresora POS-80 por USB y enciendala.
2. Ejecute start-agent.bat para probar. Deje la ventana abierta.
3. Debe mostrar: "Impresora: <nombre de la cola>".
4. Pruebe una venta desde el POS.

Inicio automatico
- Doble clic en install-autostart.bat: crea un acceso directo en la carpeta
  Inicio del usuario actual (no requiere administrador).
- Para quitarlo: uninstall-autostart.bat.
- No se instala como servicio de Windows: los servicios no pueden usar
  de forma fiable las colas USB del usuario que inicio sesion.

Si no detecta la impresora:
  Get-Printer | Select-Object Name, PortName
y escriba el nombre exacto de la cola en agent.config.json ("printerName").

Registro: agent.log junto a agent.js.
"""
(root / "LEEME.txt").write_bytes(("\ufeff" + readme).encode("utf-8"))
PY

rm -f "$ROOT/dist/tos-print-agent-win64.zip"
(cd "$ROOT/dist/win" && zip -qr "$ROOT/dist/tos-print-agent-win64.zip" tos-print-agent-win64)

echo "OK: $OUT"
echo "OK: $ROOT/dist/tos-print-agent-win64.zip"
