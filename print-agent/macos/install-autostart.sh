#!/usr/bin/env bash
# Install the print agent as a per-user macOS LaunchAgent.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
NODE_BIN="${NODE_BIN:-}"
if [ -z "$NODE_BIN" ] || [ ! -x "$NODE_BIN" ]; then
  for candidate in /usr/local/bin/node /opt/homebrew/bin/node "$(command -v node || true)"; do
    case "$candidate" in
      *"/Application Support/Doubao/"*) continue ;;
    esac
    if [ -x "$candidate" ]; then NODE_BIN="$candidate"; break; fi
  done
fi
LABEL="com.tos.printagent"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"

if [ -z "$NODE_BIN" ] || [ ! -x "$NODE_BIN" ]; then
  echo "No se encontró Node. Instale Node 18+ o exporte NODE_BIN." >&2
  exit 1
fi

mkdir -p "$HOME/Library/LaunchAgents" "$HOME/Library/Logs"

cat > "$PLIST" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key>
  <array>
    <string>$NODE_BIN</string>
    <string>$ROOT/agent.js</string>
  </array>
  <key>WorkingDirectory</key><string>$ROOT</string>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>StandardOutPath</key><string>$HOME/Library/Logs/tos-print-agent.out.log</string>
  <key>StandardErrorPath</key><string>$HOME/Library/Logs/tos-print-agent.err.log</string>
</dict>
</plist>
EOF

plutil -lint "$PLIST" >/dev/null

# Drop a manually started agent first, otherwise the port is already taken.
"$ROOT/macos/stop-agent.sh" --quiet || true

launchctl bootout "gui/$(id -u)/$LABEL" >/dev/null 2>&1 || true
sleep 1
for _ in 1 2 3; do
  if launchctl bootstrap "gui/$(id -u)" "$PLIST" 2>/dev/null; then break; fi
  sleep 1
done
if ! launchctl print "gui/$(id -u)/$LABEL" >/dev/null 2>&1; then
  echo "No se pudo cargar el LaunchAgent. Revise: $PLIST" >&2
  exit 1
fi
launchctl kickstart -k "gui/$(id -u)/$LABEL"

echo "OK: LaunchAgent instalado ($PLIST)"
echo "Log: $HOME/Library/Logs/tos-print-agent.out.log"
