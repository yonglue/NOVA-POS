import pytest
from sqlalchemy import text
from sqlmodel import Session

from app.fiscal.models import FiscalDocument, FiscalDocumentLine, FiscalTerminal
from app.models import CashRegisterSession, Client, Order, OrderItem, Product
from scripts.db_table_scope import (
    BUSINESS_TABLES,
    CLEARABLE_TABLES,
    CONFIG_TABLES,
    FISCAL_TABLES,
    MODEL_TABLES,
    assert_seed_safe,
    clear_model_rows,
    fiscal_retention_rows,
)


def test_fiscal_tables_are_counted_but_protected_from_data_resets():
    expected_fiscal_tables = {
        "fiscal_document",
        "fiscal_document_line",
        "fiscal_event",
        "fiscal_terminal",
        "fiscal_z_report",
    }

    assert FISCAL_TABLES == expected_fiscal_tables
    assert expected_fiscal_tables <= set(MODEL_TABLES)
    assert expected_fiscal_tables.isdisjoint(CLEARABLE_TABLES)
    assert set(CLEARABLE_TABLES) == set(BUSINESS_TABLES) | CONFIG_TABLES


def test_reset_preserves_fiscal_records_and_fk_connected_rows(session: Session):
    # 外键在 SQLite 里默认关闭，这里显式打开再断言；PostgreSQL 一直强制外键，
    # 而且不认 PRAGMA 语法，所以只在 SQLite 上做这一步。
    if session.get_bind().dialect.name == "sqlite":
        session.connection().exec_driver_sql("PRAGMA foreign_keys=ON")
        assert session.execute(text("PRAGMA foreign_keys")).scalar_one() == 1

    session.execute(
        text('CREATE TABLE "_db_data_fiscal_retained_keys" (sentinel TEXT NOT NULL)')
    )
    session.execute(
        text('INSERT INTO "_db_data_fiscal_retained_keys" VALUES (:sentinel)'),
        {"sentinel": "preserve-me"},
    )

    linked_client = Client(name="Fiscal linked client")
    linked_product = Product(code="FISCAL-LINKED", name="Fiscal linked product")
    unrelated_product = Product(code="UNLINKED", name="Unlinked product")
    linked_shift = CashRegisterSession(operator="fiscal_operator")
    terminal = FiscalTerminal(code="TEST-TERMINAL", name="Test terminal")
    session.add_all(
        [linked_client, linked_product, unrelated_product, linked_shift, terminal]
    )
    session.commit()

    linked_order = Order(
        order_no="FISCAL-LINKED-ORDER",
        client_name=linked_client.name,
        client_id=linked_client.id,
        operator="fiscal_operator",
        total_usd=1,
        total_bs=1,
        bcv_rate=1,
        payment_method="cash",
        shift_id=linked_shift.id,
    )
    session.add(linked_order)
    session.commit()

    linked_item = OrderItem(
        order_id=linked_order.id,
        part_id=linked_product.id,
        code=linked_product.code,
        name=linked_product.name,
        quantity=1,
        price_usd=1,
        subtotal_usd=1,
    )
    session.add(linked_item)
    session.commit()

    fiscal_document = FiscalDocument(
        terminal_id=terminal.id,
        order_id=linked_order.id,
        idempotency_key="fiscal-linked-test",
    )
    session.add(fiscal_document)
    session.commit()
    fiscal_line = FiscalDocumentLine(
        document_id=fiscal_document.id,
        line_no=1,
        order_item_id=linked_item.id,
        part_id=linked_product.id,
        description="Fiscal linked line",
    )
    session.add(fiscal_line)
    session.commit()

    fiscal_document_id = fiscal_document.id
    fiscal_line_id = fiscal_line.id
    linked_order_id = linked_order.id
    linked_item_id = linked_item.id
    linked_product_id = linked_product.id
    linked_client_id = linked_client.id
    linked_shift_id = linked_shift.id
    unrelated_product_id = unrelated_product.id
    retained_rows = fiscal_retention_rows(session)

    assert linked_order.id in retained_rows["orders"]
    assert linked_item.id in retained_rows["order_items"]
    assert linked_product.id in retained_rows["products"]
    assert linked_client.id in retained_rows["client"]
    assert linked_shift.id in retained_rows["cashregistersession"]
    assert unrelated_product.id not in retained_rows.get("products", set())
    with pytest.raises(RuntimeError, match="Seed refused"):
        assert_seed_safe(retained_rows)

    try:
        retained_counts = clear_model_rows(session, BUSINESS_TABLES, retained_rows)
        session.commit()
        session.expire_all()

        assert retained_counts["orders"] == 1
        assert session.get(FiscalDocument, fiscal_document_id) is not None
        assert session.get(FiscalDocumentLine, fiscal_line_id) is not None
        assert session.get(Order, linked_order_id) is not None
        assert session.get(OrderItem, linked_item_id) is not None
        assert session.get(Product, linked_product_id) is not None
        assert session.get(Client, linked_client_id) is not None
        assert session.get(CashRegisterSession, linked_shift_id) is not None
        assert session.get(Product, unrelated_product_id) is None
        assert (
            session.execute(
                text('SELECT sentinel FROM "_db_data_fiscal_retained_keys"')
            ).scalar_one()
            == "preserve-me"
        )
    finally:
        session.rollback()
        session.execute(text('DROP TABLE IF EXISTS "_db_data_fiscal_retained_keys"'))
        session.commit()
