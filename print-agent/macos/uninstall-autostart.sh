#!/usr/bin/env bash
# Remove the per-user LaunchAgent and stop the agent.
set -u

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
LABEL="com.tos.printagent"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"

launchctl bootout "gui/$(id -u)/$LABEL" >/dev/null 2>&1 || true
rm -f "$PLIST"
"$ROOT/macos/stop-agent.sh" --quiet || true

echo "OK: inicio automático eliminado"
