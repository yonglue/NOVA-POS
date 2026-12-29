"""multi-store P1 底座：ledgers / stores / warehouses / inventory_balances

Revision ID: c5e6f7a8b9c0
Revises: b4d5e6f7a8b9
Create Date: 2026-12-29

- 新增账套、门店、仓库、按仓库存余额表；
- inventorytransaction 增加 warehouse_id 并回填默认仓；
- 迁移回填默认店 S01 / 默认仓 W-S01 / 默认门店账套 L-S01 / 总部账套 L-HQ；
- 存量库存全部回填到默认仓的 inventory_balances（qty = products.stock）。
"""

import sqlalchemy as sa
from alembic import op

revision = "c5e6f7a8b9c0"
down_revision = "b4d5e6f7a8b9"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "ledgers",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("code", sa.String(length=40), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False, server_default=""),
        sa.Column("kind", sa.String(length=16), nullable=False, server_default="STORE"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.String(length=40), nullable=False, server_default=""),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
    )
    op.create_index("ix_ledgers_code", "ledgers", ["code"], unique=True)

    op.create_table(
        "warehouses",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("code", sa.String(length=40), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False, server_default=""),
        sa.Column("kind", sa.String(length=16), nullable=False, server_default="STORE"),
        sa.Column("ledger_id", sa.Integer(), nullable=True),
        sa.Column("transit_target_warehouse_id", sa.Integer(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.String(length=40), nullable=False, server_default=""),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
    )
    op.create_index("ix_warehouses_code", "warehouses", ["code"], unique=True)
    op.create_index("ix_warehouses_ledger_id", "warehouses", ["ledger_id"])
    op.create_index(
        "ix_warehouses_transit_target_warehouse_id",
        "warehouses",
        ["transit_target_warehouse_id"],
    )

    op.create_table(
        "stores",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("code", sa.String(length=40), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False, server_default=""),
        sa.Column("rif", sa.String(length=40), nullable=False, server_default=""),
        sa.Column("address", sa.String(length=300), nullable=False, server_default=""),
        sa.Column("phone", sa.String(length=40), nullable=False, server_default=""),
        sa.Column("logo", sa.String(length=500), nullable=False, server_default=""),
        sa.Column("default_warehouse_id", sa.Integer(), nullable=True),
        sa.Column("ledger_id", sa.Integer(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.String(length=40), nullable=False, server_default=""),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
    )
    op.create_index("ix_stores_code", "stores", ["code"], unique=True)
    op.create_index("ix_stores_default_warehouse_id", "stores", ["default_warehouse_id"])
    op.create_index("ix_stores_ledger_id", "stores", ["ledger_id"])

    op.create_table(
        "inventory_balances",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("product_id", sa.Integer(), nullable=False),
        sa.Column("warehouse_id", sa.Integer(), nullable=False),
        sa.Column("qty", sa.Numeric(14, 4), nullable=False, server_default="0"),
        sa.Column("reserved_qty", sa.Numeric(14, 4), nullable=False, server_default="0"),
        sa.Column("avg_cost", sa.Numeric(14, 4), nullable=False, server_default="0"),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "product_id", "warehouse_id", name="uq_inventory_balance_product_warehouse"
        ),
    )
    op.create_index("ix_inventory_balances_product_id", "inventory_balances", ["product_id"])
    op.create_index("ix_inventory_balances_warehouse_id", "inventory_balances", ["warehouse_id"])

    with op.batch_alter_table("inventorytransaction") as batch:
        batch.add_column(sa.Column("warehouse_id", sa.Integer(), nullable=True))
        batch.create_index("ix_inventorytransaction_warehouse_id", ["warehouse_id"])

    conn = op.get_bind()
    conn.execute(
        sa.text(
            "INSERT INTO ledgers (code, name, kind, is_active, created_at) "
            "VALUES ('L-HQ', 'Cuenta Casa Matriz', 'HQ', true, '')"
        )
    )
    conn.execute(
        sa.text(
            "INSERT INTO ledgers (code, name, kind, is_active, created_at) "
            "VALUES ('L-S01', 'Cuenta Tienda Principal', 'STORE', true, '')"
        )
    )
    store_ledger_id = conn.execute(
        sa.text("SELECT id FROM ledgers WHERE code = 'L-S01'")
    ).scalar_one()
    conn.execute(
        sa.text(
            "INSERT INTO warehouses (code, name, kind, ledger_id, is_active, created_at) "
            "VALUES ('W-S01', 'Almacén Principal', 'STORE', :ledger, true, '')"
        ),
        {"ledger": store_ledger_id},
    )
    warehouse_id = conn.execute(
        sa.text("SELECT id FROM warehouses WHERE code = 'W-S01'")
    ).scalar_one()
    conn.execute(
        sa.text(
            "INSERT INTO stores (code, name, default_warehouse_id, ledger_id, is_active, created_at) "
            "VALUES ('S01', 'Tienda Principal', :warehouse, :ledger, true, '')"
        ),
        {"warehouse": warehouse_id, "ledger": store_ledger_id},
    )

    # 存量流水和库存全部归默认仓
    conn.execute(
        sa.text(
            "UPDATE inventorytransaction SET warehouse_id = :warehouse "
            "WHERE warehouse_id IS NULL"
        ),
        {"warehouse": warehouse_id},
    )
    conn.execute(
        sa.text(
            "INSERT INTO inventory_balances (product_id, warehouse_id, qty, reserved_qty, avg_cost) "
            "SELECT id, :warehouse, COALESCE(stock, 0), 0, COALESCE(cost_price, 0) FROM products"
        ),
        {"warehouse": warehouse_id},
    )


def downgrade() -> None:
    op.drop_table("inventory_balances")
    op.drop_table("stores")
    op.drop_table("warehouses")
    op.drop_table("ledgers")
    with op.batch_alter_table("inventorytransaction") as batch:
        batch.drop_index("ix_inventorytransaction_warehouse_id")
        batch.drop_column("warehouse_id")