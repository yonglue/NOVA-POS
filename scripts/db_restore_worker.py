"""数据库恢复 CLI（兼容旧调用）。

主逻辑已迁移到 app/services/db_restore.py；本文件仅保留命令行入口，
方便运维在服务器上手动执行恢复。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.db_restore import restore_database


def log(msg):
    print(f"[DB_RESTORE_WORKER] {msg}", flush=True)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        log("Falta el parámetro de archivo .sql")
        sys.exit(1)
    ok, logs = restore_database(sys.argv[1])
    for line in logs:
        log(line)
    sys.exit(0 if ok else 1)
