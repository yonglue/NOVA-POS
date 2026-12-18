"""手机回款收件箱（云端独立 SQLite）。

镜像业务库每 5 分钟整库替换，手机回款不能写进被替换的库里。这里用独立
SQLite 文件保存手机端提交的待处理回款；门店端同步脚本拉取后写入正式
clientpaymentrecord，再回写状态。表结构故意保持扁平，方便 PowerShell
同步脚本和后续替换为独立 PostgreSQL 库。
"""

from __future__ import annotations

import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from app.config import BASE_DIR, IS_MIRROR

DEFAULT_DB_PATH = (
    Path("/var/lib/tos/mobile_payments.db")
    if IS_MIRROR
    else BASE_DIR / "instance" / "mobile_payments.db"
)


def db_path() -> Path:
    raw = (os.getenv("TK_MOBILE_DB_PATH") or "").strip()
    return Path(raw) if raw else DEFAULT_DB_PATH


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _connect() -> sqlite3.Connection:
    path = db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=5000")
    return conn


def init_db() -> None:
    with _connect() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS mobile_payment (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                request_id TEXT NOT NULL UNIQUE,
                client_id INTEGER NOT NULL,
                client_name TEXT NOT NULL,
                amount REAL NOT NULL,
                currency TEXT NOT NULL,
                amount_usd REAL NOT NULL,
                bcv_rate REAL NOT NULL DEFAULT 0,
                payment_method TEXT NOT NULL,
                reference_no TEXT NOT NULL DEFAULT '',
                notes TEXT NOT NULL DEFAULT '',
                target_order_id INTEGER,
                status TEXT NOT NULL DEFAULT 'PENDING',
                created_by TEXT NOT NULL,
                created_at TEXT NOT NULL,
                applied_at TEXT,
                local_payment_id INTEGER,
                receipt_no TEXT NOT NULL DEFAULT '',
                error TEXT NOT NULL DEFAULT ''
            )
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS ix_mobile_payment_status "
            "ON mobile_payment(status, created_at)"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS ix_mobile_payment_client "
            "ON mobile_payment(client_id, created_at)"
        )


def _row_to_dict(row: sqlite3.Row | None) -> Optional[dict[str, Any]]:
    return dict(row) if row is not None else None


def get_payment(request_id: str) -> Optional[dict[str, Any]]:
    init_db()
    with _connect() as conn:
        row = conn.execute(
            "SELECT * FROM mobile_payment WHERE request_id = ?", (request_id,)
        ).fetchone()
    return _row_to_dict(row)


def create_payment(
    *,
    request_id: str,
    client_id: int,
    client_name: str,
    amount: float,
    currency: str,
    amount_usd: float,
    bcv_rate: float,
    payment_method: str,
    reference_no: str = "",
    notes: str = "",
    target_order_id: Optional[int] = None,
    created_by: str,
) -> dict[str, Any]:
    init_db()
    with _connect() as conn:
        existing = conn.execute(
            "SELECT * FROM mobile_payment WHERE request_id = ?", (request_id,)
        ).fetchone()
        if existing is not None:
            return dict(existing)
        conn.execute(
            """
            INSERT INTO mobile_payment (
                request_id, client_id, client_name, amount, currency,
                amount_usd, bcv_rate, payment_method, reference_no, notes,
                target_order_id, status, created_by, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'PENDING', ?, ?)
            """,
            (
                request_id,
                client_id,
                client_name,
                float(amount),
                currency,
                float(amount_usd),
                float(bcv_rate),
                payment_method,
                reference_no or "",
                notes or "",
                target_order_id,
                created_by,
                _now(),
            ),
        )
        row = conn.execute(
            "SELECT * FROM mobile_payment WHERE request_id = ?", (request_id,)
        ).fetchone()
    return dict(row)


def list_payments(
    *,
    limit: int = 50,
    status: Optional[str] = None,
    client_id: Optional[int] = None,
) -> list[dict[str, Any]]:
    init_db()
    clauses = []
    params: list[Any] = []
    if status:
        clauses.append("status = ?")
        params.append(status)
    if client_id:
        clauses.append("client_id = ?")
        params.append(client_id)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    params.append(max(1, min(int(limit), 500)))
    with _connect() as conn:
        rows = conn.execute(
            f"SELECT * FROM mobile_payment {where} ORDER BY id DESC LIMIT ?", params
        ).fetchall()
    return [dict(row) for row in rows]


def mark_applied(
    request_id: str,
    *,
    local_payment_id: int,
    receipt_no: str,
) -> Optional[dict[str, Any]]:
    init_db()
    with _connect() as conn:
        conn.execute(
            """
            UPDATE mobile_payment
               SET status = 'APPLIED', applied_at = ?, local_payment_id = ?,
                   receipt_no = ?, error = ''
             WHERE request_id = ?
            """,
            (_now(), int(local_payment_id), receipt_no or "", request_id),
        )
        row = conn.execute(
            "SELECT * FROM mobile_payment WHERE request_id = ?", (request_id,)
        ).fetchone()
    return _row_to_dict(row)


def mark_error(request_id: str, message: str) -> Optional[dict[str, Any]]:
    init_db()
    with _connect() as conn:
        conn.execute(
            "UPDATE mobile_payment SET status = 'ERROR', error = ? WHERE request_id = ?",
            ((message or "")[:1000], request_id),
        )
        row = conn.execute(
            "SELECT * FROM mobile_payment WHERE request_id = ?", (request_id,)
        ).fetchone()
    return _row_to_dict(row)


def pending_payments(limit: int = 100) -> list[dict[str, Any]]:
    return list_payments(limit=limit, status="PENDING")