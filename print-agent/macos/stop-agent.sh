#!/usr/bin/env bash
# Stop the agent started from this installation.
set -u

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PID_FILE="$ROOT/agent.pid"
QUIET="${1:-}"
STOPPED=0

if [ -f "$PID_FILE" ]; then
  PID="$(tr -d '[:space:]' < "$PID_FILE")"
  if [ -n "$PID" ] && kill -0 "$PID" 2>/dev/null; then
    kill "$PID" 2>/dev/null && STOPPED=1
  fi
  rm -f "$PID_FILE"
fi

# A manually started `node agent.js` has no PID file. Match the listening
# port, then require that the process working directory is this installation.
PORT="$(python3 - "$ROOT/agent.config.json" <<'PY'
import json, sys
port = 8899
try:
    with open(sys.argv[1]) as fh:
        port = int(json.load(fh).get("port", port))
except Exception:
    pass
print(port)
PY
)"

for PID in $(lsof -nP -iTCP:"$PORT" -sTCP:LISTEN -t 2>/dev/null || true); do
  CWD="$(lsof -a -p "$PID" -d cwd -Fn 2>/dev/null | sed -n 's/^n//p' | head -1)"
  if [ "$CWD" = "$ROOT" ]; then
    kill "$PID" 2>/dev/null && STOPPED=1
  fi
done

# Fallback for an absolute-path launch that is not listening yet.
while IFS= read -r PID; do
  [ -z "$PID" ] && continue
  kill "$PID" 2>/dev/null && STOPPED=1
done <<EOF
$(pgrep -f "$ROOT/agent.js" 2>/dev/null || true)
EOF

if [ "$QUIET" != "--quiet" ]; then
  if [ "$STOPPED" -eq 1 ]; then
    echo "OK: agente detenido"
  else
    echo "El agente no estaba en ejecución"
  fi
fi
