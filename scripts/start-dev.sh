#!/usr/bin/env bash
# NOVA POS 本地开发启动器：后端 + Vite 前端 + 局域网/手机访问地址。
#
# 默认：
#   backend  0.0.0.0:8000
#   frontend 0.0.0.0:5173
#
# 用法：
#   ./scripts/start-dev.sh
#   ./scripts/start-dev.sh --restart
#   ./scripts/start-dev.sh --backend-port 8011 --frontend-port 5181
#   ./scripts/start-dev.sh --open
#
# Ctrl+C 会同时停止前后端。
set -Eeuo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LOG_DIR="$ROOT_DIR/logs"
BACKEND_LOG="$LOG_DIR/backend-dev.log"
FRONTEND_LOG="$LOG_DIR/frontend-dev.log"

BACKEND_HOST="${TK_BIND_HOST:-0.0.0.0}"
BACKEND_PORT="${TK_PORT:-8000}"
FRONTEND_HOST="${VITE_HOST:-0.0.0.0}"
FRONTEND_PORT="${VITE_PORT:-5173}"

RESTART=0
STOP=0
OPEN_BROWSER=0
BACKEND_PID=""
FRONTEND_PID=""
CLEANED=0

usage() {
  cat <<'EOF'
NOVA POS 开发启动器

Options:
  --backend-port PORT   后端端口，默认 8000
  --frontend-port PORT  前端端口，默认 5173
  --restart             启动前结束占用这两个端口的旧进程
  --stop                只停止占用这两个端口的旧进程，不启动
  --open                启动后打开电脑浏览器
  -h, --help            显示帮助

环境变量:
  TK_BIND_HOST          后端绑定地址，默认 0.0.0.0
  TK_PORT               后端端口，默认 8000
  VITE_HOST             前端绑定地址，默认 0.0.0.0
  VITE_PORT             前端端口，默认 5173
EOF
}

die() {
  echo "❌ $*" >&2
  exit 1
}

is_port() {
  case "$1" in
    ''|*[!0-9]*) return 1 ;;
    *) [ "$1" -ge 1 ] && [ "$1" -le 65535 ] ;;
  esac
}

port_pids() {
  local port="$1"
  if command -v lsof >/dev/null 2>&1; then
    lsof -nP -iTCP:"$port" -sTCP:LISTEN -t 2>/dev/null || true
  elif command -v ss >/dev/null 2>&1; then
    ss -ltnp "sport = :$port" 2>/dev/null | grep -o 'pid=[0-9]*' | cut -d= -f2 || true
  else
    return 0
  fi
}

kill_pids() {
  local signal="$1"
  shift
  local pid
  for pid in "$@"; do
    [ -n "$pid" ] && kill "-$signal" "$pid" 2>/dev/null || true
  done
}

ensure_port_free() {
  local port="$1"
  local label="$2"
  local pids
  pids="$(port_pids "$port" | tr '\n' ' ' | xargs)"
  [ -z "$pids" ] && return 0

  if [ "$RESTART" -eq 1 ]; then
    echo "♻️  $label 端口 $port 被占用，结束旧进程: $pids"
    # shellcheck disable=SC2086
    kill_pids TERM $pids
    for _ in $(seq 1 10); do
      [ -z "$(port_pids "$port")" ] && return 0
      sleep 0.2
    done
    # shellcheck disable=SC2086
    kill_pids KILL $pids
    sleep 0.3
    [ -z "$(port_pids "$port")" ] && return 0
    die "$label 端口 $port 仍被占用，请手动检查。"
  fi

  echo "❌ $label 端口 $port 已被占用: $pids"
  echo "   查看: lsof -nP -iTCP:$port -sTCP:LISTEN"
  echo "   重跑: ./scripts/start-dev.sh --restart"
  exit 1
}

wait_http() {
  local url="$1"
  local name="$2"
  local pid="$3"
  local log="$4"
  local tries="${5:-120}"

  for _ in $(seq 1 "$tries"); do
    if curl -fsS --max-time 2 "$url" >/dev/null 2>&1; then
      return 0
    fi
    if ! kill -0 "$pid" 2>/dev/null; then
      echo "❌ $name 启动失败，最后日志:" >&2
      tail -n 30 "$log" >&2 || true
      return 1
    fi
    sleep 0.5
  done

  echo "❌ $name 在 $((tries / 2)) 秒内未就绪，最后日志:" >&2
  tail -n 30 "$log" >&2 || true
  return 1
}

detect_lan_ip() {
  local ip=""
  if command -v ipconfig >/dev/null 2>&1; then
    for iface in en0 en1 en2; do
      ip="$(ipconfig getifaddr "$iface" 2>/dev/null || true)"
      [ -n "$ip" ] && { printf '%s' "$ip"; return 0; }
    done
  fi
  if command -v hostname >/dev/null 2>&1; then
    ip="$(hostname -I 2>/dev/null | awk '{print $1}' || true)"
    [ -n "$ip" ] && { printf '%s' "$ip"; return 0; }
  fi
  "$ROOT_DIR/.venv/bin/python" - <<'PY' 2>/dev/null || true
import socket
try:
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.connect(("8.8.8.8", 80))
    print(s.getsockname()[0])
    s.close()
except OSError:
    pass
PY
}

stop_proc() {
  local pid="${1:-}"
  local name="${2:-process}"
  [ -z "$pid" ] && return 0
  kill -0 "$pid" 2>/dev/null || return 0

  echo "🛑 停止 $name (PID $pid)..."
  pkill -TERM -P "$pid" 2>/dev/null || true
  kill -TERM "$pid" 2>/dev/null || true
  for _ in $(seq 1 10); do
    kill -0 "$pid" 2>/dev/null || return 0
    sleep 0.2
  done
  pkill -KILL -P "$pid" 2>/dev/null || true
  kill -KILL "$pid" 2>/dev/null || true
}

kill_port_listeners() {
  local port="${1:-}"
  [ -z "$port" ] && return 0
  local pids
  pids="$(port_pids "$port" | tr '\n' ' ' | xargs)"
  [ -z "$pids" ] && return 0
  # shellcheck disable=SC2086
  kill_pids TERM $pids
  sleep 0.4
  pids="$(port_pids "$port" | tr '\n' ' ' | xargs)"
  [ -z "$pids" ] && return 0
  # shellcheck disable=SC2086
  kill_pids KILL $pids
}

cleanup() {
  local code="${1:-0}"
  [ "$CLEANED" -eq 1 ] && exit "$code"
  CLEANED=1
  trap - EXIT INT TERM HUP
  echo
  stop_proc "$FRONTEND_PID" "前端"
  stop_proc "$BACKEND_PID" "后端"
  # uvicorn --reload 会再开子进程；端口兜底确保不会留下监听。
  kill_port_listeners "$FRONTEND_PORT"
  kill_port_listeners "$BACKEND_PORT"
  echo "✅ 前后端已停止。"
  exit "$code"
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --backend-port)
      BACKEND_PORT="${2:-}"
      shift 2
      ;;
    --frontend-port)
      FRONTEND_PORT="${2:-}"
      shift 2
      ;;
    --restart)
      RESTART=1
      shift
      ;;
    --stop)
      STOP=1
      shift
      ;;
    --open)
      OPEN_BROWSER=1
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      die "未知参数: $1（用 --help 查看用法）"
      ;;
  esac
done

is_port "$BACKEND_PORT" || die "后端端口无效: $BACKEND_PORT"
is_port "$FRONTEND_PORT" || die "前端端口无效: $FRONTEND_PORT"

if [ "$STOP" -eq 1 ]; then
  echo "🛑 停止占用端口 $BACKEND_PORT / $FRONTEND_PORT 的进程..."
  kill_port_listeners "$BACKEND_PORT"
  kill_port_listeners "$FRONTEND_PORT"
  echo "✅ 已停止（如端口已空闲则无需处理）。"
  exit 0
fi

[ -x "$ROOT_DIR/.venv/bin/uvicorn" ] || die "缺少 .venv/bin/uvicorn，请先安装后端依赖。"
[ -x "$ROOT_DIR/frontend/node_modules/.bin/vite" ] || die "缺少 frontend/node_modules，请先执行 npm install。"
command -v curl >/dev/null 2>&1 || die "缺少 curl，无法检查服务是否就绪。"

cd "$ROOT_DIR"
mkdir -p "$LOG_DIR"
: > "$BACKEND_LOG"
: > "$FRONTEND_LOG"

ensure_port_free "$BACKEND_PORT" "后端"
ensure_port_free "$FRONTEND_PORT" "前端"

trap 'cleanup $?' EXIT
trap 'cleanup 130' INT
trap 'cleanup 143' TERM
trap 'cleanup 129' HUP

echo "🐍 启动后端: $BACKEND_HOST:$BACKEND_PORT"
(
  cd "$ROOT_DIR"
  exec "$ROOT_DIR/.venv/bin/uvicorn" app.main:app \
    --host "$BACKEND_HOST" --port "$BACKEND_PORT" \
    --reload --reload-dir "$ROOT_DIR/app"
) >"$BACKEND_LOG" 2>&1 &
BACKEND_PID=$!

wait_http "http://127.0.0.1:$BACKEND_PORT/api/health" "后端" "$BACKEND_PID" "$BACKEND_LOG" 120

echo "🎨 启动前端: $FRONTEND_HOST:$FRONTEND_PORT"
(
  cd "$ROOT_DIR/frontend"
  exec env PW_API_BASE="http://127.0.0.1:$BACKEND_PORT" \
    "$ROOT_DIR/frontend/node_modules/.bin/vite" \
    --host "$FRONTEND_HOST" --port "$FRONTEND_PORT" --strictPort
) >"$FRONTEND_LOG" 2>&1 &
FRONTEND_PID=$!

wait_http "http://127.0.0.1:$FRONTEND_PORT/" "前端" "$FRONTEND_PID" "$FRONTEND_LOG" 120

LAN_IP="$(detect_lan_ip)"
if [ -z "$LAN_IP" ] || [ "$LAN_IP" = "127.0.0.1" ]; then
  LAN_IP="<本机局域网IP>"
  LAN_WARN="⚠️  没检测到局域网 IP，手机访问请手动查 Wi-Fi 地址。"
else
  LAN_WARN=""
fi

cat <<EOF

============================================================
✅ NOVA POS 已启动

电脑访问 : http://127.0.0.1:$FRONTEND_PORT
手机访问 : http://$LAN_IP:$FRONTEND_PORT
后端 API : http://127.0.0.1:$BACKEND_PORT
接口文档 : http://127.0.0.1:$BACKEND_PORT/docs

日志:
  tail -f $BACKEND_LOG
  tail -f $FRONTEND_LOG

手机和电脑需要连同一个 Wi-Fi；macOS 防火墙要允许 node/python。
按 Ctrl+C 同时停止前后端。
============================================================
$LAN_WARN

EOF

if [ "$OPEN_BROWSER" -eq 1 ]; then
  if command -v open >/dev/null 2>&1; then
    open "http://127.0.0.1:$FRONTEND_PORT"
  elif command -v xdg-open >/dev/null 2>&1; then
    xdg-open "http://127.0.0.1:$FRONTEND_PORT" >/dev/null 2>&1 || true
  fi
fi

while kill -0 "$BACKEND_PID" 2>/dev/null && kill -0 "$FRONTEND_PID" 2>/dev/null; do
  sleep 1
done

echo "⚠️  有服务提前退出，正在停止另一端..."
exit 1
