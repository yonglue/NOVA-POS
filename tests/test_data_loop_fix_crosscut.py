"""Cross-cut data-loop audit fixes: backup plaintext, upload permission, idempotency."""

import os
import zipfile
from pathlib import Path

import pytest
from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session

import app.main as main_module
from app.deps import Actor
from app.models import CashRegisterSession, OperationRequest, Order
from app.services import backup as backup_service
from app.services.idempotency import commit_idempotent


# ───────────────────────── backup: plaintext SQL must not survive/download ─────────────────────────

def test_backup_failure_path_cleans_plaintext_and_creates_private_sql(tmp_path, monkeypatch):
    monkeypatch.setattr(backup_service, "BACKUP_DIR", str(tmp_path))
    monkeypatch.setattr(backup_service, "_pg_dump_bin", lambda: "pg_dump")
    seen = {}
    # 上一次异常遗留的明文 dump 也会在下次备份开始时被清掉。
    (tmp_path / "backup_20261218_000000.sql").write_text("stale secret dump")

    def fake_run(cmd, **kwargs):
        path = Path(cmd[cmd.index("-f") + 1])
        seen["mode"] = os.stat(path).st_mode & 0o777
        path.write_bytes(b"sql-dump")
        return None

    def fail_zip(sql_path, zip_path):
        raise RuntimeError("zip failed")

    monkeypatch.setattr(backup_service.subprocess, "run", fake_run)
    monkeypatch.setattr(backup_service, "_zip_backup", fail_zip)

    assert backup_service._perform_backup_locked() is False
    assert seen["mode"] == 0o600
    assert not list(tmp_path.glob("backup_*.sql"))
    assert not list(tmp_path.glob("backup_*.zip"))
    assert backup_service.get_backup_state()["last_success"] is False


def test_backup_success_path_removes_plaintext_sql(tmp_path, monkeypatch):
    monkeypatch.setattr(backup_service, "BACKUP_DIR", str(tmp_path))
    monkeypatch.setattr(backup_service, "_pg_dump_bin", lambda: "pg_dump")
    monkeypatch.setattr(backup_service, "UPLOAD_DIR", str(tmp_path / "uploads"))

    def fake_run(cmd, **kwargs):
        Path(cmd[cmd.index("-f") + 1]).write_bytes(b"sql-dump")
        return None

    def fake_zip(sql_path, zip_path):
        with zipfile.ZipFile(zip_path, "w") as zf:
            zf.writestr("database.sql", b"sql-dump")

    def fake_encrypt(src, dst):
        Path(dst).write_bytes(Path(src).read_bytes())
        os.chmod(dst, 0o600)

    monkeypatch.setattr(backup_service.subprocess, "run", fake_run)
    monkeypatch.setattr(backup_service, "_zip_backup", fake_zip)
    monkeypatch.setattr(backup_service, "encrypt_file", fake_encrypt)

    assert backup_service._perform_backup_locked() is True
    assert not list(tmp_path.glob("backup_*.sql"))
    assert len(list(tmp_path.glob("backup_*.zip.enc"))) == 1
    assert backup_service.get_backup_state()["last_success"] is True


def test_backup_list_and_download_exclude_plaintext_sql(tmp_path, monkeypatch):
    from app.routers import backup as backup_router

    (tmp_path / "backup_20261218_000000.sql").write_text("secret dump")
    (tmp_path / "backup_20261218_000001.zip.enc").write_bytes(b"enc")
    monkeypatch.setattr(backup_router, "BACKUP_DIR", str(tmp_path))

    rows = backup_router.list_backups()
    assert [row["filename"] for row in rows] == ["backup_20261218_000001.zip.enc"]
    assert rows[0]["kind"] == "full"

    with pytest.raises(HTTPException) as exc:
        backup_router.download_backup("backup_20261218_000000.sql")
    assert exc.value.status_code == 400
    with pytest.raises(HTTPException) as exc:
        backup_router.download_backup("pre_restore_20261214_010301_tos_erp.sql")
    assert exc.value.status_code == 400
    ok = backup_router.download_backup("backup_20261218_000001.zip.enc")
    assert Path(ok.path).name == "backup_20261218_000001.zip.enc"


def test_exports_backup_download_candidate_excludes_plaintext_sql(tmp_path, monkeypatch):
    from app.routers import exports as exports_router

    sql = tmp_path / "backup_20261218_000010.sql"
    sql.write_text("secret dump")
    monkeypatch.setattr(backup_service, "BACKUP_DIR", str(tmp_path))
    monkeypatch.setattr(backup_service, "perform_backup", lambda: True)

    # 只剩明文 SQL 时不能作为候选被返回。
    with pytest.raises(HTTPException) as exc:
        exports_router.download_database_backup()
    assert exc.value.status_code == 500

    enc = tmp_path / "backup_20261218_000011.zip.enc"
    enc.write_bytes(b"enc")
    os.utime(enc, (sql.stat().st_atime + 10, sql.stat().st_mtime + 10))
    response = exports_router.download_database_backup()
    assert enc.name in response.headers.get("content-disposition", "")


def test_cleanup_purges_legacy_plaintext_sql(tmp_path, monkeypatch):
    monkeypatch.setattr(backup_service, "BACKUP_DIR", str(tmp_path))
    keep = tmp_path / "backup_20261218_000020.zip.enc"
    keep.write_bytes(b"enc")
    (tmp_path / "backup_20261218_000020.sql").write_text("secret dump")

    assert backup_service._purge_plaintext_sql_backups() == 1
    assert not list(tmp_path.glob("backup_*.sql"))
    assert keep.exists()


# ───────────────────────── uploads: resumen_caja permission + owner ─────────────────────────

def _make_shift(session: Session, operator: str = "alice") -> int:
    shift = CashRegisterSession(operator=operator, opened_by=operator)
    session.add(shift)
    session.commit()
    session.refresh(shift)
    return shift.id


def _upload_actor(monkeypatch, actor: Actor):
    def fake_get_current_actor(authorization: str = "", session=None, auth_session=None):
        return actor

    monkeypatch.setattr(main_module, "get_current_actor", fake_get_current_actor)


def test_resumen_caja_upload_requires_shift_permission(client, session, tmp_path, monkeypatch):
    sid = _make_shift(session)
    (tmp_path / f"resumen_caja_{sid}.pdf").write_bytes(b"%PDF-fake")
    monkeypatch.setattr(main_module, "UPLOAD_DIR", str(tmp_path))
    _upload_actor(monkeypatch, Actor(username="cashier1", role="cashier", permissions=["pos:checkout"]))

    response = client.get(f"/uploads/resumen_caja_{sid}.pdf")
    assert response.status_code == 403, response.text


def test_resumen_caja_upload_enforces_owner_scope(client, session, tmp_path, monkeypatch):
    sid = _make_shift(session, operator="alice")
    payload = b"%PDF-fake"
    (tmp_path / f"resumen_caja_{sid}.pdf").write_bytes(payload)
    monkeypatch.setattr(main_module, "UPLOAD_DIR", str(tmp_path))

    # shift:manage 有功能权限，但不是该班次经手人 → owner 范围拒绝。
    _upload_actor(monkeypatch, Actor(username="bob", role="staff", permissions=["shift:manage"]))
    assert client.get(f"/uploads/resumen_caja_{sid}.pdf").status_code == 403

    # 本人可读。
    _upload_actor(monkeypatch, Actor(username="alice", role="staff", permissions=["shift:manage"]))
    ok = client.get(f"/uploads/resumen_caja_{sid}.pdf")
    assert ok.status_code == 200, ok.text
    assert ok.content == payload

    # 店长（store scope）可读他人班次。
    _upload_actor(monkeypatch, Actor(username="boss", role="manager", permissions=["shift:report"]))
    assert client.get(f"/uploads/resumen_caja_{sid}.pdf").status_code == 200


# ───────────────────────── initial stock idempotency includes part_id ─────────────────────────

def _create_part(client, code: str, stock: int) -> int:
    response = client.post(
        "/api/parts/json",
        json={
            "code": code,
            "name": f"Producto {code}",
            "brand": "GENERAL",
            "category": "General",
            "stock": stock,
            "price": "12.00",
            "cost_price": "5.00",
            "tax_rate": "0.16",
        },
    )
    assert response.status_code == 200, response.text
    return response.json()["id"]


def test_initial_stock_correction_idempotency_binds_part_id(client, session):
    from app.models import Product

    part_a = _create_part(client, "CROSS-A", 10)
    part_b = _create_part(client, "CROSS-B", 10)
    payload = {"new_quantity": 5, "reason": "conteo", "request_id": "cross-shared-rid"}

    first = client.post(f"/api/parts/{part_a}/initial-stock/correction", json=payload)
    assert first.status_code == 200, first.text
    assert first.json()["part_id"] == part_a

    # 同一 request_id 用在另一个商品上，不能回放 A 的成功结果。
    second = client.post(f"/api/parts/{part_b}/initial-stock/correction", json=payload)
    assert second.status_code == 409, second.text
    assert second.json()["detail"]["code"] == "IDEMPOTENCY_CONFLICT"

    session.expire_all()
    assert session.get(Product, part_a).stock == 5
    assert session.get(Product, part_b).stock == 10


# ───────────────────────── commit_idempotent: only PK conflicts replay ─────────────────────────

def test_commit_idempotent_replays_operation_key_primary_conflict(session):
    result, replayed = commit_idempotent(session, "otest:rid-1", "otest", {"n": 1}, {"v": 1})
    assert replayed is False
    assert result == {"v": 1}

    with Session(session.get_bind()) as other:
        # 绕过入口的 replay_or_conflict，直接触发 operation_requests PK 冲突。
        replayed_result, did_replay = commit_idempotent(
            other, "otest:rid-1", "otest", {"n": 1}, {"v": 2}
        )
    assert did_replay is True
    assert replayed_result == {"v": 1, "idempotent": True}


def test_commit_idempotent_reraises_other_integrity_errors(session):
    session.add(Order(
        order_no="CROSS-DUP-ORDER", client_name="x", operator="test",
        total_usd=1.0, total_bs=1.0, bcv_rate=1.0, payment_method="Cash_USD",
    ))
    session.commit()
    session.add(Order(
        order_no="CROSS-DUP-ORDER", client_name="x", operator="test",
        total_usd=1.0, total_bs=1.0, bcv_rate=1.0, payment_method="Cash_USD",
    ))

    with pytest.raises(IntegrityError):
        commit_idempotent(session, "otest:rid-2", "otest", {"n": 1}, {"v": 1})

    session.rollback()
    assert session.get(OperationRequest, "otest:rid-2") is None


def test_operation_request_conflict_detector_uses_pg_constraint_name():
    from types import SimpleNamespace
    from app.services.idempotency import _is_operation_request_key_conflict

    class PgOrig(Exception):
        diag = SimpleNamespace(constraint_name="operation_requests_pkey")

    class OtherOrig(Exception):
        diag = SimpleNamespace(constraint_name="ix_orders_order_no")

    assert _is_operation_request_key_conflict(IntegrityError("stmt", {}, PgOrig("dup"))) is True
    assert _is_operation_request_key_conflict(IntegrityError("stmt", {}, OtherOrig("dup"))) is False
