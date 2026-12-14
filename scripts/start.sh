#!/usr/bin/env bash
# NOVA POS 兼容旧入口：统一走 start-dev.sh（前后端 + 局域网/手机访问）。
set -Eeuo pipefail
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec "$ROOT_DIR/start-dev.sh" "$@"
