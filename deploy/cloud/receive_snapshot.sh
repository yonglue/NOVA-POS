#!/usr/bin/env bash
# 云端接收门店快照：校验 → 恢复备用库 → 校验数据 → 原子切库 → 写 sync_state。
# 由 systemd timer 每分钟扫描 incoming；同一时间只允许一个实例。
set -euo pipefail

CONFIG="${1:-/etc/nova-pos/sync.env}"
# shellcheck source=/dev/null
. "$CONFIG"
export PGHOST PGPORT PGUSER PGPASSWORD

LOG_FILE="${LOG_FILE:-/var/log/nova-pos/sync.log}"
LOCK_FILE="${LOCK_FILE:-/var/lib/tos/sync.lock}"
mkdir -p "$(dirname "$LOG_FILE")" "$(dirname "$LOCK_FILE")" "$ARCHIVE_DIR" "$FAILED_DIR" "$(dirname "$SYNC_STATE_FILE")"
touch "$LOG_FILE" "$LOCK_FILE"

log() {
    printf '%s %s\n' "$(date -u '+%Y-%m-%dT%H:%M:%SZ')" "$*" | tee -a "$LOG_FILE"
}

API_STOPPED=0
SYSTEMCTL=/usr/bin/systemctl
restore_api_on_exit() {
    if [ "$API_STOPPED" = "1" ]; then
        sudo -n "$SYSTEMCTL" start tos-mirror-api || log "恢复 tos-mirror-api 失败，请手动检查"
        API_STOPPED=0
    fi
}
trap restore_api_on_exit EXIT

exec 9>"$LOCK_FILE"
if ! flock -n 9; then
    log "已有同步任务在运行，跳过"
    exit 0
fi

json_get() {
    python3 - "$1" "$2" <<'PY'
import json, sys
try:
    data = json.load(open(sys.argv[1], encoding="utf-8"))
except Exception:
    print("")
    raise SystemExit(0)
value = data
for part in sys.argv[2].split("."):
    if isinstance(value, dict):
        value = value.get(part)
    else:
        value = None
        break
print("" if value is None else value)
PY
}

write_state_failure() {
    python3 - "$SYNC_STATE_FILE" "$1" <<'PY'
import json, os, sys
from datetime import datetime, timezone
path, message = sys.argv[1], sys.argv[2]
try:
    data = json.load(open(path, encoding="utf-8"))
except Exception:
    data = {}
data["last_error"] = message
data["last_attempt_at"] = datetime.now(timezone.utc).isoformat()
data["failures"] = int(data.get("failures") or 0) + 1
tmp = path + ".tmp"
with open(tmp, "w", encoding="utf-8") as fh:
    json.dump(data, fh, ensure_ascii=False, indent=2, sort_keys=True)
os.replace(tmp, path)
try:
    os.chmod(path, 0o600)
except OSError:
    pass
PY
}

write_state_success() {
    python3 - "$SYNC_STATE_FILE" "$1" "$2" "$3" "$4" "$5" <<'PY'
import json, os, sys
from datetime import datetime, timezone
path, data_as_of, dump_name, dump_size, revision, sha256 = sys.argv[1:7]
data = {
    "data_as_of": data_as_of,
    "last_success_at": datetime.now(timezone.utc).isoformat(),
    "last_attempt_at": datetime.now(timezone.utc).isoformat(),
    "snapshot": dump_name,
    "dump_size": int(dump_size),
    "alembic_revision": revision,
    "sha256": sha256,
    "last_error": "",
    "failures": 0,
}
tmp = path + ".tmp"
with open(tmp, "w", encoding="utf-8") as fh:
    json.dump(data, fh, ensure_ascii=False, indent=2, sort_keys=True)
os.replace(tmp, path)
try:
    os.chmod(path, 0o600)
except OSError:
    pass
PY
}

manifest="$(ls -1t "$INCOMING_DIR"/*.json 2>/dev/null | head -1 || true)"
if [ -z "$manifest" ]; then
    exit 0
fi
dump="${manifest%.json}.dump"
if [ ! -f "$dump" ]; then
    log "发现 manifest 但没有 dump，等待下一次上传：$manifest"
    exit 0
fi

expected_sha="$(json_get "$manifest" sha256)"
actual_sha="$(sha256sum "$dump" | awk '{print $1}')"
if [ -n "$expected_sha" ] && [ "$expected_sha" != "$actual_sha" ]; then
    log "SHA256 不匹配，拒绝恢复：$dump"
    write_state_failure "sha256_mismatch"
    mv "$manifest" "$FAILED_DIR/$(basename "$manifest").failed" || true
    mv "$dump" "$FAILED_DIR/$(basename "$dump").failed" || true
    exit 1
fi

data_as_of="$(json_get "$manifest" data_as_of)"
if [ -z "$data_as_of" ]; then
    data_as_of="$(date -u -r "$dump" '+%Y-%m-%dT%H:%M:%SZ' 2>/dev/null || date -u '+%Y-%m-%dT%H:%M:%SZ')"
fi
expected_rev="$(json_get "$manifest" alembic_revision)"
expected_orders="$(json_get "$manifest" counts.orders)"
dump_size="$(stat -c '%s' "$dump" 2>/dev/null || stat -f '%z' "$dump")"

restored=0
for attempt in 1 2 3; do
    log "恢复备用库，第 $attempt/3 次"
    dropdb --if-exists --force "$NEXT_DB" >/dev/null 2>&1 || true
    if ! createdb -O "$DB_OWNER" "$NEXT_DB"; then
        log "创建 $NEXT_DB 失败"
        sleep $((attempt * 10))
        continue
    fi
    psql -d postgres -v ON_ERROR_STOP=1 -c \
        "GRANT CONNECT ON DATABASE \"$NEXT_DB\" TO \"$DB_READONLY_ROLE\";" >/dev/null
    if ! pg_restore --no-owner --no-privileges --exit-on-error -d "$NEXT_DB" "$dump"; then
        log "pg_restore 失败"
        dropdb --if-exists --force "$NEXT_DB" >/dev/null 2>&1 || true
        sleep $((attempt * 10))
        continue
    fi

    # 新库是新建的，默认权限不会从 tos_mirror 继承；必须逐库重新授权。
    if ! psql -d "$NEXT_DB" -v ON_ERROR_STOP=1 -c \
        "GRANT USAGE ON SCHEMA public TO \"$DB_READONLY_ROLE\"; GRANT SELECT ON ALL TABLES IN SCHEMA public TO \"$DB_READONLY_ROLE\"; GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO \"$DB_READONLY_ROLE\";" >/dev/null; then
        log "只读账号授权失败"
        dropdb --if-exists --force "$NEXT_DB" >/dev/null 2>&1 || true
        sleep $((attempt * 10))
        continue
    fi

    actual_rev="$(psql -d "$NEXT_DB" -tAc 'SELECT version_num FROM alembic_version LIMIT 1' 2>/dev/null | tr -d '[:space:]' || true)"
    actual_orders="$(psql -d "$NEXT_DB" -tAc 'SELECT count(*) FROM orders' 2>/dev/null | tr -d '[:space:]' || true)"
    table_count="$(psql -d "$NEXT_DB" -tAc "SELECT count(*) FROM information_schema.tables WHERE table_schema='public'" 2>/dev/null | tr -d '[:space:]' || true)"
    case "$table_count" in ''|*[!0-9]*) table_count=0 ;; esac

    if [ -n "$expected_rev" ] && [ "$actual_rev" != "$expected_rev" ]; then
        log "Alembic 版本不一致：期望 $expected_rev，实际 $actual_rev"
        dropdb --if-exists --force "$NEXT_DB" >/dev/null 2>&1 || true
        sleep $((attempt * 10))
        continue
    fi
    if [ -n "$expected_orders" ] && [ "$actual_orders" != "$expected_orders" ]; then
        log "订单数不一致：期望 $expected_orders，实际 $actual_orders"
        dropdb --if-exists --force "$NEXT_DB" >/dev/null 2>&1 || true
        sleep $((attempt * 10))
        continue
    fi
    if [ "${table_count:-0}" -lt 20 ]; then
        log "恢复后的表数量异常：$table_count"
        dropdb --if-exists --force "$NEXT_DB" >/dev/null 2>&1 || true
        sleep $((attempt * 10))
        continue
    fi

    restored=1
    break
done

if [ "$restored" -ne 1 ]; then
    log "三次恢复均失败，保留当前库不动"
    write_state_failure "restore_failed"
    mv "$manifest" "$FAILED_DIR/$(basename "$manifest").failed" || true
    mv "$dump" "$FAILED_DIR/$(basename "$dump").failed" || true
    exit 1
fi

log "恢复校验通过，准备原子切库"
# 先停 API，确保没有连接占着当前库；EXIT trap 会在任何失败路径把 API 拉起来。
if [ "${RESTART_API:-1}" = "1" ]; then
    if ! sudo -n "$SYSTEMCTL" stop tos-mirror-api; then
        log "停止 tos-mirror-api 失败，取消切库（检查 /etc/sudoers.d/nova-pos-sync）"
        exit 1
    fi
    API_STOPPED=1
fi
psql -d postgres -v ON_ERROR_STOP=1 -c \
    "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname IN ('$DB_NAME','$NEXT_DB') AND pid <> pg_backend_pid();" >/dev/null
dropdb --if-exists --force "$PREV_DB" >/dev/null 2>&1 || true
psql -d postgres -v ON_ERROR_STOP=1 -c "ALTER DATABASE \"$DB_NAME\" RENAME TO \"$PREV_DB\";" >/dev/null
psql -d postgres -v ON_ERROR_STOP=1 -c "ALTER DATABASE \"$NEXT_DB\" RENAME TO \"$DB_NAME\";" >/dev/null

# 切库会断开旧连接，重启 API 让连接池重新指向新库；短暂 2–5 秒只读中断。
if [ "$API_STOPPED" = "1" ]; then
    if sudo -n "$SYSTEMCTL" start tos-mirror-api; then
        API_STOPPED=0
    else
        log "重启 tos-mirror-api 失败，请检查 systemd"
    fi
fi

write_state_success "$data_as_of" "$(basename "$dump")" "$dump_size" "$expected_rev" "$actual_sha"
log "切库成功：$data_as_of → $DB_NAME"

stamp="$(date -u '+%Y%m%d-%H%M%S')"
mv "$dump" "$ARCHIVE_DIR/${stamp}-snapshot.dump"
mv "$manifest" "$ARCHIVE_DIR/${stamp}-snapshot.json"
# 保留最近 3 份 dump（对应 manifest 也保留 3 份）。
ls -1t "$ARCHIVE_DIR"/*.dump 2>/dev/null | tail -n +4 | while read -r old; do
    rm -f "$old" "${old%.dump}.json"
done
ls -1t "$ARCHIVE_DIR"/*.json 2>/dev/null | tail -n +4 | while read -r old; do
    rm -f "$old" "${old%.json}.dump"
done

exit 0
