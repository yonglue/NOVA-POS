import pytest
from sqlmodel import Session, select, update
from types import SimpleNamespace
from app.models import Client, Supplier
from decimal import Decimal

def test_float_precision_client_repay(concurrent_client, concurrent_engine, monkeypatch):
    """测试客户连续还款 10 次 0.1 USD，验证欠款精度不丢失"""
    monkeypatch.setattr(
        "app.services.fx.get_effective_rate",
        lambda session=None, force_refresh=False: SimpleNamespace(rate=Decimal("100.0")),
    )
    
    with Session(concurrent_engine) as session:
        c = Client(name="PrecisionClient", debt=1.0)
        session.add(c)
        session.commit()
        session.refresh(c)
        
    for _ in range(10):
        res = concurrent_client.post("/api/clients/repay", json={
            "client_name": "PrecisionClient", 
            "amount_paid": 0.1, 
            "currency": "USD"
        })
        assert res.status_code == 200, f"还款失败: {res.json()}"
        
    with Session(concurrent_engine) as session:
        c = session.exec(select(Client).where(Client.name == "PrecisionClient")).first()
        assert c.debt == 0.0, f"❌ 客户欠款精度丢失，最终结果为: {c.debt}"

def test_float_precision_supplier_debt(concurrent_engine):
    """测试供应商欠款累加 100 次 0.01 USD，验证精度"""
    with Session(concurrent_engine) as session:
        s = Supplier(name="PrecisionSupplier", debt_usd=0.0)
        session.add(s)
        session.commit()
        session.refresh(s)
        s_id = s.id

    from sqlalchemy import func, cast, Numeric, Float
    for _ in range(100):
        with Session(concurrent_engine) as session:
            session.exec(update(Supplier).where(Supplier.id == s_id).values(
                debt_usd=cast(func.round(cast(Supplier.debt_usd + 0.01, Numeric), 2), Float)
            ))
            session.commit()

    with Session(concurrent_engine) as session:
        s = session.get(Supplier, s_id)
        assert s.debt_usd == 1.0, f"❌ 供应商欠款精度丢失，最终结果为: {s.debt_usd}"

def test_decimal_vs_float_check():
    """底层环境浮点数精度验证"""
    assert (0.1 + 0.2) != 0.3
    assert Decimal('0.1') + Decimal('0.2') == Decimal('0.3')


@pytest.fixture(autouse=True)
def _open_drawer(request):
    """4.12.0 起不再自动开班：这些用例都假定抽屉已开，先点钞开班。"""
    if request.node.get_closest_marker("no_drawer"):
        return
    from tests.shift_helpers import open_cash_shift

    if "concurrent_client" in request.fixturenames:
        open_cash_shift(request.getfixturevalue("concurrent_client"))
    else:
        open_cash_shift(request.getfixturevalue("client"))
