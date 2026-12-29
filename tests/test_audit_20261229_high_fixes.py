"""2026-12-29 审计高优先级修复的回归测试。"""

from __future__ import annotations

import io
import json
import zipfile
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine, inspect, text
from sqlmodel import SQLModel, select

from app.models import (
    AdminUser,
    ClientPaymentRecord,
    InventoryTransaction,
    Order,
    Product,
)


def test_safe_spa_file_rejects_encoded_absolute_and_dotdot_paths(tmp_path):
    from app.main import _safe_spa_file

    dist = tmp_path / "dist"
    dist.mkdir()
    index = dist / "index.html"
    index.write_text("index", encoding="utf-8")
    secret = tmp_path / "secret.txt"
    secret.write_text("secret", encoding="utf-8")

    assert _safe_spa_file("index.html", dist) == index.resolve()
    assert _safe_spa_file("../secret.txt", dist) is None
    assert _safe_spa_file(str(secret), dist) is None
    assert _safe_spa_file("/secret.txt", dist) is None
    assert _safe_spa_file("assets/../../secret.txt", dist) is None


def test_diagnostics_masks_pin_keys_without_masking_unrelated_words():
    from app.services.diagnostics import redact_env, redact_json

    out = redact_env("TK_MASTER_PIN=super-secret\nSHIPPING_MODE=fast\nTK_ADMIN_PASSWORD=pw\n")
    assert "super-secret" not in out
    assert "TK_MASTER_PIN=***" in out
    assert "TK_ADMIN_PASSWORD=***" in out
    assert "SHIPPING_MODE=fast" in out

    raw = json.dumps({"printerName": "POS-80", "apiPin": "1234", "nested": {"password": "x"}})
    redacted = json.loads(redact_json(raw))
    assert redacted["printerName"] == "POS-80"
    assert redacted["apiPin"] == "***"
    assert redacted["nested"]["password"] == "***"


def test_diagnostics_bundle_redacts_master_pin_and_agent_config_pin(tmp_path):
    from app.services.diagnostics import build_diagnostics_zip

    (tmp_path / ".env").write_text("TK_MASTER_PIN=master-pin-plain\n", encoding="utf-8")
    (tmp_path / "print-agent").mkdir()
    (tmp_path / "print-agent" / "agent.config.json").write_text(
        json.dumps({"printerName": "POS-80", "pin": "9999"}), encoding="utf-8"
    )
    data, _ = build_diagnostics_zip(tmp_path, include_printers=False)
    zf = zipfile.ZipFile(io.BytesIO(data))
    assert b"master-pin-plain" not in zf.read("env.redacted.txt")
    assert b"9999" not in zf.read("config/print-agent.config.json")
    assert json.loads(zf.read("config/print-agent.config.json"))["printerName"] == "POS-80"


def test_mirror_upload_route_passes_auth_session(real_auth_client, session, monkeypatch, tmp_path):
    import app.deps as deps
    import app.main as main
    from app.auth_database import get_auth_session
    from app.main import app
    from app.security import create_access_token, hash_password

    (tmp_path / "supplier_payment_abc.pdf").write_bytes(b"%PDF-1.4 pay")
    monkeypatch.setattr(main, "UPLOAD_DIR", tmp_path)
    monkeypatch.setattr(deps, "IS_MIRROR", True)
    admin = AdminUser(
        username="mirror_admin",
        password_hash=hash_password("mirror-pass-123456"),
        role="super_admin",
    )
    session.add(admin)
    session.commit()
    token = create_access_token("mirror_admin", "super_admin", token_version=0)
    app.dependency_overrides[get_auth_session] = lambda: session
    res = real_auth_client.get(
        "/uploads/supplier_payment_abc.pdf",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert res.status_code == 200, res.text


def test_checkout_fx_failure_leaves_stock_untouched(client, session, monkeypatch):
    def fail_rate(**kwargs):
        raise HTTPException(status_code=400, detail="FX_RATE_UNAVAILABLE")

    monkeypatch.setattr("app.routers.pos_orders.fx.get_effective_rate", fail_rate)
    p = Product(
        code="AUDIT-FX-STOCK", name="x", brand="GENERAL", stock=7,
        price=10.0, cost_price=5.0, tax_rate=0.0,
    )
    session.add(p)
    session.commit()
    res = client.post("/api/pos/orders", json={
        "client_name": "Walk-in",
        "payment_method": "Cash_USD",
        "items": [{"code": p.code, "name": "x", "brand": "GENERAL", "quantity": 2, "price": "10"}],
    })
    assert res.status_code == 400, res.text
    session.expire_all()
    assert session.get(Product, p.id).stock == 7
    assert not session.exec(
        select(InventoryTransaction).where(InventoryTransaction.part_id == p.id)
    ).all()


def test_dashboard_collections_normalizes_zone_before_sorting(client, session):
    order = Order(
        order_no="AUDIT-TZ-ORDER",
        client_name="Cliente TZ",
        operator="test_bot",
        total_usd=100.0,
        total_bs=10000.0,
        bcv_rate=100.0,
        payment_method="Cash_USD",
        status="COMPLETED",
        payment_status="PAID",
        paid_at_sale_usd=100.0,
        paid_amount_usd=100.0,
        created_at=datetime(2026, 12, 29, 12, 0),  # VE naive 12:00 = 16:00Z
    )
    earlier_payment = ClientPaymentRecord(
        client_name="Cliente TZ",
        amount_usd=10.0,
        payment_method="Pago_Movil",
        reference_no="AUDIT-TZ-EARLIER",
        timestamp=datetime(2026, 12, 29, 15, 0),  # 11:00 VE，早于订单
    )
    same_instant_payment = ClientPaymentRecord(
        client_name="Cliente TZ",
        amount_usd=20.0,
        payment_method="Pago_Movil",
        reference_no="AUDIT-TZ-SAME",
        timestamp=datetime(2026, 12, 29, 16, 0),  # 12:00 VE，与订单同一时刻
    )
    session.add_all([order, earlier_payment, same_instant_payment])
    session.commit()

    res = client.get("/api/dashboard/collections?limit=20")
    assert res.status_code == 200, res.text
    items = res.json()["items"]
    refs = [i["reference_no"] for i in items]
    assert refs.index("AUDIT-TZ-EARLIER") > refs.index("AUDIT-TZ-SAME")
    assert refs.index("AUDIT-TZ-EARLIER") > refs.index(order.order_no)
    for item in items:
        ts = datetime.fromisoformat(item["timestamp"])
        assert ts.tzinfo is not None
        assert ts.utcoffset() == timedelta(hours=-4)


def test_legacy_stamp_requires_exact_metadata_fingerprint(tmp_path):
    from alembic.config import Config
    from app import plugins
    from app.db_migrate import stamp_legacy_if_needed
    from app.main import app  # noqa: F401  确保完整元数据已加载

    plugins.install_models()
    engine = create_engine(f"sqlite:///{tmp_path / 'legacy-drift.db'}")
    SQLModel.metadata.create_all(engine)
    # 模拟一个「有 units/categories 但少了后续表」的旧库：以前会被直接 stamp head。
    victim = next(
        name for name in SQLModel.metadata.tables
        if name not in {"orders", "products", "units", "categories", "alembic_version"}
    )
    with engine.begin() as conn:
        conn.execute(text(f'DROP TABLE "{victim}"'))

    cfg = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    with pytest.raises(RuntimeError, match="拒绝直接 stamp"):
        stamp_legacy_if_needed(cfg, engine)
    assert "alembic_version" not in inspect(engine).get_table_names()
