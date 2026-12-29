"""POS 多单位集成测试：直接调 create_pos_order，绕过权限链。

覆盖 6 种场景：
1. 不传 unit_code（老路径）→ 行为不变
2. 传 unit_code 但商品无 unit 定义（旧版单单位）→ 回落恒等，不报错
3. 传 box（qty_per_base=24）qty=2 → 扣 48 库存
4. 传主单位 code → 恒等
5. 库存不足应拒绝
6. 传未知 unit_code → 400
"""
from datetime import datetime
from decimal import Decimal
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from sqlmodel import Session, SQLModel, create_engine, select

from app import plugins  # noqa: F401
plugins.install_models()

from app.models import (
    CashRegisterSession,
    InventoryTransaction,
    Order,
    OrderItem,
    OrderRefundLine,
    OrderRefundRecord,
    Product,
    Unit,
    _VENEZUELA_TZ,
)
from app.plugins.fmcg.models import ProductUnit
from app.routers.pos_order_history import get_pos_orders
from app.routers.pos_orders import create_pos_order
from app.schemas import POSItemPayload, POSOrderCreatePayload
from app.services.pos_checkout import process_refund_transactions


@pytest.fixture()
def engine(tmp_path):
    eng = create_engine(f"sqlite:///{tmp_path}/pos.db")
    wanted = (
        "products", "units", "client", "orders", "order_items", "categories",
        "payment_method_configs", "ledgers", "stores", "warehouses", "inventory_balances", "store_prices",
        "inventorytransaction", "auditlog", "fmcg_product_unit",
        "cashregistersession", "cash_movements", "system_settings",
        "order_refund_records", "order_refund_lines", "order_number_counter",
        "fiscal_document",
    )
    tables = [
        t for name, t in SQLModel.metadata.tables.items()
        if name in wanted
    ]
    SQLModel.metadata.create_all(eng, tables=tables)
    # 4.12.0 起不再自动开班：结账前先放一个已点钞的 OPEN 钱箱。
    with Session(eng) as s:
        s.add(
            CashRegisterSession(
                opened_at=datetime.now(_VENEZUELA_TZ).strftime("%Y-%m-%d %H:%M:%S"),
                closed_at=None,
                status="OPEN",
                opened_by="tester",
                operator="tester",
                opening_counted=True,
            )
        )
        s.commit()
    return eng


def _actor():
    return SimpleNamespace(username="tester", role="super_admin")


def _payload(items, **over):
    base = dict(
        client_name="Cliente General",
        payment_method="Cash_USD",
        bcv_rate=Decimal("36.50"),
        items=items,
    )
    base.update(over)
    return POSOrderCreatePayload(**base)


def _item(code="SKU-1", name="Test Item", qty=2, price=Decimal("10"),
          unit_code=None, brand="GENERAL"):
    return POSItemPayload(
        code=code, name=name, brand=brand,
        quantity=qty, price=price, unit_code=unit_code,
    )


def test_no_unit_code_falls_back_to_legacy_behavior(engine):
    with Session(engine) as s:
        p = Product(code="SKU-A", name="Producto", stock=100, price=10)
        s.add(p); s.commit()

        result = create_pos_order(
            payload=_payload([_item(code="SKU-A", qty=3)]),
            actor=_actor(), session=s,
        )
        assert result["status"] == "success"

        oi = s.exec(select(OrderItem)).first()
        assert oi.quantity == 3
        assert oi.base_quantity == 3
        assert oi.unit_code is None

        s.refresh(p)
        assert p.stock == 97


def test_with_unit_code_but_no_units_defined_falls_back(engine):
    with Session(engine) as s:
        p = Product(code="SKU-B", name="Filtro", stock=50, price=8)
        s.add(p); s.commit()

        result = create_pos_order(
            payload=_payload([_item(code="SKU-B", qty=2, price=Decimal("8"), unit_code="box")]),
            actor=_actor(), session=s,
        )
        assert result["status"] == "success"
        s.refresh(p)
        assert p.stock == 48

        oi = s.exec(select(OrderItem)).first()
        assert oi.quantity == 2
        assert oi.base_quantity == 2


def test_box_unit_multiplies_stock_deduction(engine):
    with Session(engine) as s:
        p = Product(code="SKU-C", name="Aceite", stock=100, price=120)
        s.add(p); s.commit(); s.refresh(p)
        s.add(ProductUnit(product_id=p.id, code="unit", name="Unidad",
                          is_base=True, qty_per_base=Decimal("1")))
        s.add(ProductUnit(product_id=p.id, code="box", name="Caja",
                          is_base=False, qty_per_base=Decimal("24")))
        s.commit()

        create_pos_order(
            payload=_payload([_item(code="SKU-C", qty=2, price=Decimal("2880"),
                                    unit_code="box")]),
            actor=_actor(), session=s,
        )

        s.refresh(p)
        assert p.stock == 52

        oi = s.exec(select(OrderItem)).first()
        assert oi.quantity == 2
        assert oi.base_quantity == 48
        assert oi.unit_code == "box"

        it = s.exec(select(InventoryTransaction)).first()
        assert it.quantity == 48


def test_base_unit_code_equals_quantity(engine):
    with Session(engine) as s:
        p = Product(code="SKU-D", name="Item", stock=20, price=5)
        s.add(p); s.commit(); s.refresh(p)
        s.add(ProductUnit(product_id=p.id, code="unit", name="Unidad",
                          is_base=True, qty_per_base=Decimal("1")))
        s.add(ProductUnit(product_id=p.id, code="box", name="Caja",
                          is_base=False, qty_per_base=Decimal("24")))
        s.commit()

        create_pos_order(
            payload=_payload([_item(code="SKU-D", qty=5, price=Decimal("5"),
                                    unit_code="unit")]),
            actor=_actor(), session=s,
        )
        s.refresh(p)
        assert p.stock == 15
        oi = s.exec(select(OrderItem)).first()
        assert oi.quantity == 5
        assert oi.base_quantity == 5


def test_insufficient_stock_with_unit_conversion(engine):
    with Session(engine) as s:
        p = Product(code="SKU-E", name="Item", stock=20, price=120)
        s.add(p); s.commit(); s.refresh(p)
        s.add(ProductUnit(product_id=p.id, code="unit", name="Unidad",
                          is_base=True, qty_per_base=Decimal("1")))
        s.add(ProductUnit(product_id=p.id, code="box", name="Caja",
                          is_base=False, qty_per_base=Decimal("24")))
        s.commit()

        with pytest.raises(HTTPException) as ei:
            create_pos_order(
                payload=_payload([_item(code="SKU-E", qty=2,
                                        price=Decimal("2880"), unit_code="box")]),
                actor=_actor(), session=s,
            )
        assert ei.value.status_code == 400
        assert "Stock insuficiente" in ei.value.detail

        s.refresh(p)
        assert p.stock == 20


def test_unknown_unit_code_rejected(engine):
    with Session(engine) as s:
        p = Product(code="SKU-F", name="Item", stock=10, price=10)
        s.add(p); s.commit(); s.refresh(p)
        s.add(ProductUnit(product_id=p.id, code="unit", name="Unidad",
                          is_base=True, qty_per_base=Decimal("1")))
        s.commit()

        with pytest.raises(HTTPException) as ei:
            create_pos_order(
                payload=_payload([_item(code="SKU-F", qty=1, unit_code="pallet")]),
                actor=_actor(), session=s,
            )
        assert ei.value.status_code == 400


def test_products_packaging_fields_convert_and_validate_client_base_quantity(engine):
    with Session(engine) as s:
        p = Product(
            code="SKU-G",
            name="Drinks",
            stock=100,
            price=5,
            cost_price=2,
            packaging_qty=24,
            packaging_unit="箱",
        )
        s.add(p)
        s.commit()

        create_pos_order(
            payload=_payload(
                [
                    POSItemPayload(
                        code="SKU-G",
                        name="Drinks",
                        quantity=2,
                        price=Decimal("120"),
                        unit_code="box",
                        base_quantity=48,
                    )
                ]
            ),
            actor=_actor(),
            session=s,
        )

        s.refresh(p)
        assert p.stock == 52
        oi = s.exec(select(OrderItem)).first()
        assert oi.quantity == 2
        assert oi.base_quantity == 48
        assert oi.unit_code == "box"
        assert oi.cost_price_usd == 48
        transaction = s.exec(select(InventoryTransaction)).first()
        assert transaction.quantity == 48
        assert transaction.unit_price == 5
        assert transaction.total_amount == 240
        assert transaction.reason == "POS: 2 箱"

        history = get_pos_orders(
            date=None, q=None, limit=200, session=s, actor=_actor()
        )
        history_item = history[0]["items"][0]
        assert history_item["quantity"] == 2
        assert history_item["base_quantity"] == 48
        assert history_item["unit_code"] == "box"
        assert history_item["unit_label"] == "箱"


def test_fmcg_unit_beats_legacy_packaging_qty(engine):
    """FMCG qty_per_base 必须优先于 Product.packaging_qty（即使 legacy 值 > 1）。"""
    with Session(engine) as s:
        p = Product(
            code="SKU-FMCG-PRIORITY",
            name="Drink",
            stock=100,
            price=10,
            cost_price=2,
            packaging_qty=12,
        )
        s.add(p)
        s.commit()
        s.refresh(p)
        s.add(ProductUnit(product_id=p.id, code="box", name="Caja",
                          is_base=False, qty_per_base=Decimal("24")))
        s.commit()

        create_pos_order(
            payload=_payload([_item(code="SKU-FMCG-PRIORITY", qty=2,
                                    price=Decimal("240"), unit_code="box")]),
            actor=_actor(), session=s,
        )
        s.refresh(p)
        assert p.stock == 52, "应按 FMCG 的 24 扣 48，而不是 packaging_qty=12 扣 24"
        oi = s.exec(select(OrderItem)).first()
        assert oi.base_quantity == 48


def test_client_base_quantity_cannot_override_server_conversion(engine):
    with Session(engine) as s:
        p = Product(
            code="SKU-H",
            name="Drinks",
            stock=100,
            price=5,
            packaging_qty=24,
        )
        s.add(p)
        s.commit()

        with pytest.raises(HTTPException) as ei:
            create_pos_order(
                payload=_payload(
                    [
                        POSItemPayload(
                            code="SKU-H",
                            name="Drinks",
                            quantity=1,
                            price=Decimal("120"),
                            unit_code="box",
                            base_quantity=1,
                        )
                    ]
                ),
                actor=_actor(),
                session=s,
            )
        assert ei.value.status_code == 400
        s.refresh(p)
        assert p.stock == 100



def test_decimal_base_unit_sells_and_deducts_fraction(engine):
    """Litro/Metro 这类 allows_decimal 单位允许 0.5 瓶/米，库存与流水都保留小数。"""
    with Session(engine) as s:
        s.add(Unit(name="Litro", allows_decimal=True))
        p = Product(code="SKU-LITRO", name="Jugo", stock=Decimal("10.5"),
                    price=Decimal("2"), base_unit="Litro")
        s.add(p)
        s.commit()

        create_pos_order(
            payload=_payload([_item(code="SKU-LITRO", qty=Decimal("0.5"),
                                    price=Decimal("2"))]),
            actor=_actor(), session=s,
        )

        s.refresh(p)
        assert p.stock == Decimal("10.0")
        oi = s.exec(select(OrderItem)).first()
        assert oi.quantity == Decimal("0.5")
        assert oi.base_quantity == Decimal("0.5")
        tx = s.exec(select(InventoryTransaction)).first()
        assert tx.quantity == Decimal("0.5")


def test_decimal_refund_restores_fraction_and_keeps_trace(engine):
    """0.5 Litro 的销售退回 0.25 Litro，库存、退款行和订单累计都要保留小数。"""
    with Session(engine) as s:
        s.add(Unit(name="Litro", allows_decimal=True))
        p = Product(code="SKU-LITRO-REF", name="Jugo", stock=Decimal("10.5"),
                    price=Decimal("2"), base_unit="Litro")
        s.add(p)
        s.commit()

        result = create_pos_order(
            payload=_payload([_item(code="SKU-LITRO-REF", qty=Decimal("0.5"),
                                    price=Decimal("2"))]),
            actor=_actor(), session=s,
        )
        s.refresh(p)
        assert p.stock == Decimal("10.0")

        order = s.get(Order, result["order_id"])
        item = s.exec(select(OrderItem).where(OrderItem.order_id == order.id)).one()
        process_refund_transactions(
            s,
            order,
            created_by="tester",
            refund_items=[(item.id, Decimal("0.25"))],
        )
        s.commit()

        s.refresh(p)
        s.refresh(item)
        assert p.stock == Decimal("10.25")
        assert item.refunded_quantity == Decimal("0.25")
        assert item.refunded_base_quantity == Decimal("0.25")
        line = s.exec(select(OrderRefundLine)).one()
        assert line.quantity == Decimal("0.25")
        assert line.base_quantity == Decimal("0.25")
        refund = s.exec(select(OrderRefundRecord)).one()
        assert refund.refund_amount_usd == pytest.approx(0.50, abs=0.01)


def test_integer_base_unit_rejects_fraction(engine):
    with Session(engine) as s:
        s.add(Unit(name="Unidad", allows_decimal=False))
        p = Product(code="SKU-UNIT", name="Tornillo", stock=10,
                    price=1, base_unit="Unidad")
        s.add(p)
        s.commit()

        with pytest.raises(HTTPException) as ei:
            create_pos_order(
                payload=_payload([_item(code="SKU-UNIT", qty=Decimal("1.5"),
                                        price=Decimal("1"))]),
                actor=_actor(), session=s,
            )
        assert ei.value.status_code == 422
        assert ei.value.detail["code"] == "QTY_DECIMAL_NOT_ALLOWED"
        s.refresh(p)
        assert p.stock == 10


def test_packaging_unit_rejects_fraction_even_when_base_decimal(engine):
    with Session(engine) as s:
        s.add(Unit(name="Litro", allows_decimal=True))
        p = Product(code="SKU-PACK-DEC", name="Aceite", stock=100,
                    price=10, base_unit="Litro", packaging_qty=12,
                    packaging_unit="Caja")
        s.add(p)
        s.commit()

        with pytest.raises(HTTPException) as ei:
            create_pos_order(
                payload=_payload([_item(code="SKU-PACK-DEC", qty=Decimal("1.5"),
                                        price=Decimal("180"), unit_code="box")]),
                actor=_actor(), session=s,
            )
        assert ei.value.status_code == 422
        assert ei.value.detail["code"] == "PACKAGING_QTY_INTEGER_REQUIRED"
        s.refresh(p)
        assert p.stock == 100
