"""行业通用化：内部列与 JSON 旧字段改名

Revision ID: c8e4f0a2d3b5
Revises: b7d3e9a1c2f4
Create Date: 2026-12-24

- products.taller_price -> products.mayor2_price
- order_items.oem -> order_items.code
- order_refund_lines.oem -> order_refund_lines.code
- inventorytransaction.part_oem -> inventorytransaction.part_code
- 报价/挂单/采购单/审计快照/打印模板 JSON 中的 oem / show_oem / taller_price 键迁移
- 历史客户类型 Taller -> Especial；FMCG 档位 taller -> mayor2
"""

from __future__ import annotations

import json
from typing import Any

import sqlalchemy as sa
from alembic import op

revision = "c8e4f0a2d3b5"
down_revision = "b7d3e9a1c2f4"
branch_labels = None
depends_on = None


_COLUMN_RENAMES = (
    ("products", "taller_price", "mayor2_price"),
    ("order_items", "oem", "code"),
    ("order_refund_lines", "oem", "code"),
    ("inventorytransaction", "part_oem", "part_code"),
)

_GENERAL_JSON_COLUMNS = (
    ("purchase_orders", "items_json"),
    ("purchase_orders", "received_items_json"),
    ("held_orders", "items_json"),
    ("quotationrecord", "items_json"),
    ("auditlog", "before_json"),
    ("auditlog", "after_json"),
)

_PRINT_JSON_COLUMNS = (("print_template", "body"),)


def _has_table(inspector: sa.Inspector, table: str) -> bool:
    return table in set(inspector.get_table_names())


def _columns(inspector: sa.Inspector, table: str) -> set[str]:
    return {col["name"] for col in inspector.get_columns(table)}


def _rename_column(table: str, old: str, new: str) -> None:
    inspector = sa.inspect(op.get_bind())
    if not _has_table(inspector, table):
        return
    cols = _columns(inspector, table)
    if old in cols and new not in cols:
        op.execute(sa.text(f'ALTER TABLE "{table}" RENAME COLUMN "{old}" TO "{new}"'))


def _rename_index(table: str, old: str, new: str) -> None:
    """把旧列遗留的索引名同步改成新列名（Postgres 直接 RENAME，SQLite 重建）。"""
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        old_exists = bind.execute(
            sa.text("SELECT 1 FROM pg_class WHERE relkind = 'i' AND relname = :name"),
            {"name": old},
        ).first()
        new_exists = bind.execute(
            sa.text("SELECT 1 FROM pg_class WHERE relkind = 'i' AND relname = :name"),
            {"name": new},
        ).first()
        if old_exists and not new_exists:
            op.execute(sa.text(f'ALTER INDEX "{old}" RENAME TO "{new}"'))
    elif bind.dialect.name == "sqlite":
        row = bind.execute(
            sa.text(
                "SELECT 1 FROM sqlite_master WHERE type = 'index' AND name = :name"
            ),
            {"name": old},
        ).first()
        if row:
            op.execute(sa.text(f'DROP INDEX "{old}"'))
            op.execute(sa.text(f'CREATE INDEX "{new}" ON "{table}" ("part_code")'))


def _map_general(node: Any) -> Any:
    if isinstance(node, dict):
        out: dict[str, Any] = {}
        for key, value in node.items():
            new_key = {
                "oem": "code",
                "part_oem": "part_code",
                "taller_price": "mayor2_price",
            }.get(key, key)
            new_value = _map_general(value)
            if key == "price_tier" and isinstance(new_value, str) and new_value.lower() == "taller":
                new_value = "mayor2"
            if key == "client_type" and isinstance(new_value, str) and new_value.lower() == "taller":
                new_value = "Especial"
            out[new_key] = new_value
        return out
    if isinstance(node, list):
        return [_map_general(item) for item in node]
    return node


def _map_print_template(node: Any) -> Any:
    if isinstance(node, dict):
        out: dict[str, Any] = {}
        for key, value in node.items():
            new_key = {
                "oem": "product_code",
                "show_oem": "show_product_code",
                "taller_price": "mayor2_price",
            }.get(key, key)
            new_value = _map_print_template(value)
            if key == "type" and new_value == "oem":
                new_value = "product_code"
            out[new_key] = new_value
        return out
    if isinstance(node, list):
        return [_map_print_template(item) for item in node]
    return node


def _rewrite_json_column(table: str, column: str, mapper) -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if not _has_table(inspector, table) or column not in _columns(inspector, table):
        return
    rows = bind.execute(
        sa.text(f'SELECT id, "{column}" FROM "{table}"')
    ).fetchall()
    for row_id, raw in rows:
        if not raw or not isinstance(raw, str):
            continue
        try:
            data = json.loads(raw)
        except (TypeError, ValueError):
            continue
        migrated = mapper(data)
        if migrated != data:
            bind.execute(
                sa.text(f'UPDATE "{table}" SET "{column}" = :value WHERE id = :id'),
                {"value": json.dumps(migrated, ensure_ascii=False), "id": row_id},
            )


def _rename_pg_constraints(reverse: bool = False) -> None:
    """Postgres 18 会给 NOT NULL 约束保留建表时的旧名字，一并改成当前字段名。"""
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return
    rows = bind.execute(
        sa.text(
            "SELECT conname, conrelid::regclass::text FROM pg_constraint "
            "WHERE conname ~* '(autopart|oem|taller)'"
        )
    ).fetchall()
    for conname, table in rows:
        if not reverse:
            new = (
                conname.replace("autopart_", "products_")
                .replace("_part_oem_", "_part_code_")
                .replace("_oem_", "_code_")
                .replace("_taller_price_", "_mayor2_price_")
            )
        else:
            new = (
                conname.replace("products_", "autopart_")
                .replace("_part_code_", "_part_oem_")
                .replace("_code_", "_oem_")
                .replace("_mayor2_price_", "_taller_price_")
            )
        if not new or new == conname:
            continue
        exists = bind.execute(
            sa.text("SELECT 1 FROM pg_constraint WHERE conname = :name"),
            {"name": new},
        ).first()
        if not exists:
            op.execute(
                sa.text(
                    f'ALTER TABLE "{table}" RENAME CONSTRAINT "{conname}" TO "{new}"'
                )
            )


def upgrade() -> None:
    for table, old, new in _COLUMN_RENAMES:
        _rename_column(table, old, new)
    _rename_index(
        "inventorytransaction",
        "ix_inventorytransaction_part_oem",
        "ix_inventorytransaction_part_code",
    )
    _rename_pg_constraints()

    for table, column in _GENERAL_JSON_COLUMNS:
        _rewrite_json_column(table, column, _map_general)
    for table, column in _PRINT_JSON_COLUMNS:
        _rewrite_json_column(table, column, _map_print_template)

    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if _has_table(inspector, "client") and "client_type" in _columns(inspector, "client"):
        bind.execute(
            sa.text(
                "UPDATE client SET client_type = 'Especial' "
                "WHERE LOWER(client_type) = 'taller'"
            )
        )
    if _has_table(inspector, "fmcg_product_price") and "price_tier" in _columns(
        inspector, "fmcg_product_price"
    ):
        bind.execute(
            sa.text(
                "UPDATE fmcg_product_price SET price_tier = 'mayor2' "
                "WHERE LOWER(price_tier) = 'taller'"
            )
        )


def _map_general_back(node: Any) -> Any:
    if isinstance(node, dict):
        out: dict[str, Any] = {}
        for key, value in node.items():
            new_key = {
                "code": "oem",
                "part_code": "part_oem",
                "mayor2_price": "taller_price",
            }.get(key, key)
            new_value = _map_general_back(value)
            if key == "price_tier" and new_value == "mayor2":
                new_value = "taller"
            out[new_key] = new_value
        return out
    if isinstance(node, list):
        return [_map_general_back(item) for item in node]
    return node


def _map_print_template_back(node: Any) -> Any:
    if isinstance(node, dict):
        out: dict[str, Any] = {}
        for key, value in node.items():
            new_key = {
                "product_code": "oem",
                "show_product_code": "show_oem",
                "mayor2_price": "taller_price",
            }.get(key, key)
            new_value = _map_print_template_back(value)
            if key == "type" and new_value == "product_code":
                new_value = "oem"
            out[new_key] = new_value
        return out
    if isinstance(node, list):
        return [_map_print_template_back(item) for item in node]
    return node


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if _has_table(inspector, "fmcg_product_price") and "price_tier" in _columns(
        inspector, "fmcg_product_price"
    ):
        bind.execute(
            sa.text(
                "UPDATE fmcg_product_price SET price_tier = 'taller' "
                "WHERE LOWER(price_tier) = 'mayor2'"
            )
        )
    if _has_table(inspector, "client") and "client_type" in _columns(inspector, "client"):
        bind.execute(
            sa.text(
                "UPDATE client SET client_type = 'Taller' "
                "WHERE LOWER(client_type) = 'especial'"
            )
        )

    for table, column in _PRINT_JSON_COLUMNS:
        _rewrite_json_column(table, column, _map_print_template_back)
    for table, column in _GENERAL_JSON_COLUMNS:
        _rewrite_json_column(table, column, _map_general_back)

    _rename_index(
        "inventorytransaction",
        "ix_inventorytransaction_part_code",
        "ix_inventorytransaction_part_oem",
    )
    # 反向恢复列名也必须先处理 part_code 索引（SQLite 会重建旧名再改名）
    for table, old, new in reversed(_COLUMN_RENAMES):
        _rename_column(table, new, old)
    _rename_pg_constraints(reverse=True)