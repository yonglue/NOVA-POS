"""P0 ④：支付方式级配置 + Pago Móvil 核验接口。"""

import json
from decimal import Decimal

from app.services import pago_movil, pos_checkout


def test_payment_methods_seed_and_list(client):
    resp = client.get("/api/payment-methods")
    assert resp.status_code == 200, resp.text
    methods = {m["code"]: m for m in resp.json()["methods"]}
    assert len(methods) >= 8
    assert methods["CASH_USD"]["igtf_enabled"] is True
    assert methods["CASH_USD"]["currency"] == "USD"
    assert methods["PAGO_MOVIL"]["igtf_enabled"] is False
    assert methods["PAGO_MOVIL"]["enabled"] is True


def test_payment_method_update_and_restore(client):
    resp = client.put(
        "/api/payment-methods/CASH_USD",
        json={"igtf_enabled": False, "sort_order": 5},
    )
    assert resp.status_code == 200, resp.text
    updated = resp.json()["method"]
    assert updated["igtf_enabled"] is False
    assert updated["sort_order"] == 5
    # 列表只读能看到变更
    listing = client.get("/api/payment-methods").json()["methods"]
    cash = next(m for m in listing if m["code"] == "CASH_USD")
    assert cash["igtf_enabled"] is False
    # 非法币种被拒
    bad = client.put("/api/payment-methods/CASH_USD", json={"currency": "EUR"})
    assert bad.status_code == 400
    # 不存在编码 404
    missing = client.put("/api/payment-methods/NOPE", json={"enabled": False})
    assert missing.status_code == 404
    # 恢复默认，避免影响同库其他测试
    restore = client.put(
        "/api/payment-methods/CASH_USD",
        json={"igtf_enabled": True, "sort_order": 10},
    )
    assert restore.status_code == 200


def test_calculate_igtf_respects_channel_toggle():
    splits = {"cashUsd": Decimal("100"), "cashBs": 0, "cardPos": 0}
    # 开启时照常对现金美元计征
    enabled = pos_checkout.calculate_igtf(
        Decimal("100"), "Cash_USD", splits, rate=Decimal("0.03"), cash_usd_igtf_enabled=True
    )
    assert enabled == Decimal("3.00")
    # 关闭后为 0；四参旧调用不传开关时仍按开启计算
    disabled = pos_checkout.calculate_igtf(
        Decimal("100"), "Cash_USD", splits, rate=Decimal("0.03"), cash_usd_igtf_enabled=False
    )
    assert disabled == Decimal("0.00")


def test_pago_movil_verify_not_configured(monkeypatch):
    monkeypatch.delenv("PAGO_MOVIL_VERIFY_URL", raising=False)
    result = pago_movil.verify_payment(reference="1", amount_bs=10)
    assert result.status == "not_configured"
    assert result.verified is None


def test_pago_movil_verify_requires_reference(monkeypatch):
    monkeypatch.setenv("PAGO_MOVIL_VERIFY_URL", "https://verify.example.test/api")
    result = pago_movil.verify_payment(reference="", amount_bs=100)
    assert result.status == "rejected"
    assert result.verified is False


def test_pago_movil_verify_with_gateway(monkeypatch):
    monkeypatch.setenv("PAGO_MOVIL_VERIFY_URL", "https://verify.example.test/api")
    monkeypatch.setenv("PAGO_MOVIL_VERIFY_TOKEN", "tok")

    class _FakeResponse:
        def __init__(self, payload):
            self._payload = payload

        def read(self):
            return json.dumps(self._payload).encode("utf-8")

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    seen = {}

    def fake_urlopen(req, timeout=None):
        seen["url"] = req.full_url
        seen["body"] = json.loads(req.data.decode("utf-8"))
        seen["auth"] = req.headers.get("Authorization")
        return _FakeResponse({"verified": True, "message": "OK"})

    monkeypatch.setattr(pago_movil.urllib.request, "urlopen", fake_urlopen)
    result = pago_movil.verify_payment(
        reference="123456", amount_bs=250.5, phone="04141234567", bank="BDV"
    )
    assert result.status == "verified"
    assert result.verified is True
    assert seen["body"]["reference"] == "123456"
    assert seen["auth"] == "Bearer tok"


def test_pago_movil_verify_endpoint(client, monkeypatch):
    monkeypatch.delenv("PAGO_MOVIL_VERIFY_URL", raising=False)
    resp = client.post(
        "/api/pos/pago-movil/verify",
        json={"reference": "999", "amount_bs": 120},
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "not_configured"

def test_ensure_defaults_does_not_commit_external_transaction(session):
    """首次补齐默认支付方式不能提交收银/业务事务（否则会提前释放行锁）。"""
    from sqlmodel import Session, select
    from app.models import PaymentMethodConfig
    from app.services import payment_methods

    assert session.exec(select(PaymentMethodConfig)).all() == []
    payment_methods.ensure_defaults(session)
    rows = session.exec(select(PaymentMethodConfig)).all()
    assert len(rows) == len(payment_methods.DEFAULT_METHODS)
    session.rollback()

    with Session(session.get_bind()) as fresh:
        assert fresh.exec(select(PaymentMethodConfig)).all() == []


def test_cash_usd_igtf_failure_does_not_rollback_outer_transaction(
    session, monkeypatch
):
    """读取支付方式异常时仅回滚 savepoint，外层订单事务必须保持可用。"""
    from sqlalchemy import text
    from sqlmodel import Session, select
    from app.models import PaymentMethodConfig
    from app.services import payment_methods

    marker = PaymentMethodConfig(
        code="OUTER-TX-MARKER",
        name="Outer",
        currency="USD",
        igtf_enabled=False,
        enabled=True,
        sort_order=999,
        updated_at="2026-12-31 00:00:00",
    )
    session.add(marker)
    session.flush()

    def _broken_get_method(session, code):
        session.execute(text("SELECT * FROM table_that_does_not_exist"))
        return None

    monkeypatch.setattr(payment_methods, "get_method", _broken_get_method)
    assert payment_methods.cash_usd_igtf_enabled(session) is True

    # 外层事务没有被 rollback，挂起写入仍可查询并最终提交。
    row = session.exec(
        select(PaymentMethodConfig).where(
            PaymentMethodConfig.code == "OUTER-TX-MARKER"
        )
    ).first()
    assert row is not None
    session.commit()
    with Session(session.get_bind()) as fresh:
        persisted = fresh.exec(
            select(PaymentMethodConfig).where(
                PaymentMethodConfig.code == "OUTER-TX-MARKER"
            )
        ).first()
        assert persisted is not None


def test_cash_usd_igtf_reads_configured_toggle(session):
    from app.services import payment_methods

    assert payment_methods.cash_usd_igtf_enabled(session) is True
    payment_methods.update_method(session, "CASH_USD", {"igtf_enabled": False})
    assert payment_methods.cash_usd_igtf_enabled(session) is False
