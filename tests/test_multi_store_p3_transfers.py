"""多门店 P3：仓间调拨全流程（锁库/发出/接收/拒收/取消/要货审批）。"""

from decimal import Decimal

from sqlmodel import select

from app.models import InventoryBalance, InventoryTransaction, Product, Warehouse
from app.services import stock_transfers
from app.services.inventory_balance import create_initial_balance, ensure_default_context


def _setup(session):
    store, wh, ledger = ensure_default_context(session)
    target = Warehouse(code="W-S02T", name="Sucursal 2", kind="STORE", ledger_id=ledger.id, is_active=True)
    product = Product(code="TR-001", name="Artículo traslado", brand="GENERAL", stock=0, cost_price=0, price=10)
    session.add_all([target, product])
    session.commit()
    session.refresh(target)
    session.refresh(product)
    create_initial_balance(session, product, Decimal("10"), avg_cost=Decimal("5"), warehouse_id=wh.id)
    session.commit()
    return store, wh, target, product


def _balance(session, product_id, warehouse_id):
    return session.exec(
        select(InventoryBalance).where(
            InventoryBalance.product_id == product_id,
            InventoryBalance.warehouse_id == warehouse_id,
        )
    ).first()


def test_transfer_direct_dispatch_and_receive_via_api(client, session):
    _store, source, target, product = _setup(session)
    resp = client.post(
        "/api/transfers",
        json={
            "from_warehouse_id": source.id,
            "to_warehouse_id": target.id,
            "items": [{"part_id": product.id, "quantity": 4}],
        },
    )
    assert resp.status_code == 200, resp.text
    tr = resp.json()
    assert tr["status"] == "PENDING"
    assert tr["transfer_no"].startswith("TR-W-S01-")
    src = _balance(session, product.id, source.id)
    assert float(src.qty) == 10.0 and float(src.reserved_qty) == 4.0

    resp = client.post(f"/api/transfers/{tr['id']}/dispatch")
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "IN_TRANSIT"
    session.expire_all()
    src = _balance(session, product.id, source.id)
    assert float(src.qty) == 6.0 and float(src.reserved_qty) == 0.0

    resp = client.post(f"/api/transfers/{tr['id']}/receive")
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "RECEIVED"
    session.expire_all()
    dst = _balance(session, product.id, target.id)
    assert float(dst.qty) == 4.0 and float(dst.avg_cost) == 5.0
    p = session.get(Product, product.id)
    assert float(p.stock) == 10.0
    types = session.exec(select(InventoryTransaction.type)).all()
    assert "TRANSFER_OUT" in types and "TRANSFER_IN" in types


def test_transfer_request_approve_reject_and_cancel(session):
    _store, source, target, product = _setup(session)
    # 无调出权限：REQUESTED，不锁库存
    tr = stock_transfers.create_transfer(
        session,
        from_warehouse_id=source.id,
        to_warehouse_id=target.id,
        items=[{"part_id": product.id, "quantity": 3}],
        actor_name="cajero",
        can_dispatch=False,
    )
    session.commit()
    assert tr.status == "REQUESTED"
    assert float(_balance(session, product.id, source.id).reserved_qty) == 0.0

    stock_transfers.approve_transfer(session, tr.id, "gerente")
    session.commit()
    assert tr.status == "PENDING"
    assert float(_balance(session, product.id, source.id).reserved_qty) == 3.0

    stock_transfers.dispatch_transfer(session, tr.id, "gerente")
    session.commit()
    stock_transfers.reject_transfer(session, tr.id, "sucursal", "No coincide")
    session.commit()
    assert tr.status == "REJECTED"
    src = _balance(session, product.id, source.id)
    assert float(src.qty) == 10.0

    tr2 = stock_transfers.create_transfer(
        session,
        from_warehouse_id=source.id,
        to_warehouse_id=target.id,
        items=[{"part_id": product.id, "quantity": 5}],
        actor_name="gerente",
        can_dispatch=True,
    )
    session.commit()
    assert float(_balance(session, product.id, source.id).reserved_qty) == 5.0
    stock_transfers.cancel_transfer(session, tr2.id, "gerente", can_manage=True)
    session.commit()
    assert tr2.status == "CANCELLED"
    assert float(_balance(session, product.id, source.id).reserved_qty) == 0.0


def test_transfer_rejects_insufficient_reserved_stock(client, session):
    _store, source, target, product = _setup(session)
    resp = client.post(
        "/api/transfers",
        json={
            "from_warehouse_id": source.id,
            "to_warehouse_id": target.id,
            "items": [{"part_id": product.id, "quantity": 99}],
        },
    )
    assert resp.status_code == 400


def test_transfer_voucher_pdf_after_dispatch(client, session):
    _store, source, target, product = _setup(session)
    resp = client.post(
        "/api/transfers",
        json={
            "from_warehouse_id": source.id,
            "to_warehouse_id": target.id,
            "items": [{"part_id": product.id, "quantity": 2}],
            "notes": "Reposición sucursal",
        },
    )
    tr = resp.json()
    early = client.get(f"/api/transfers/{tr['id']}/voucher.pdf")
    assert early.status_code == 409

    assert client.post(f"/api/transfers/{tr['id']}/dispatch").status_code == 200
    pdf = client.get(f"/api/transfers/{tr['id']}/voucher.pdf")
    assert pdf.status_code == 200, pdf.text
    assert pdf.headers["content-type"].startswith("application/pdf")
    assert pdf.content.startswith(b"%PDF")
    assert len(pdf.content) > 1000
