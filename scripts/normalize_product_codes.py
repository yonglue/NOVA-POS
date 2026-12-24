#!/usr/bin/env python3
"""一次性归一历史商品编码/品牌。

默认 dry-run，只统计不写库；--apply 才执行。执行前默认先备份数据库。

用法：
    .venv/bin/python scripts/normalize_product_codes.py
    .venv/bin/python scripts/normalize_product_codes.py --apply --yes
    .venv/bin/python scripts/normalize_product_codes.py --apply --yes --no-backup

安全规则：
  * 只归一编码/品牌标识符，不动商品名、客户名、地址、备注；
  * 若归一后出现 (code, brand) 冲突，直接中止，不自动合并商品；
  * 所有写入在一个事务里提交，失败整体回滚；
  * 完成后写一条系统审计日志。
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from sqlalchemy import func, update
from sqlmodel import Session, select

from app.database import engine
from app.models import (
    AuditLog,
    HeldOrder,
    InventoryTransaction,
    OrderItem,
    Product,
    PurchaseOrder,
    QuotationRecord,
)
from app.services.backup import perform_backup
from app.services.code_normalize import normalize_brand, normalize_product_code


JSON_TABLES = [
    (PurchaseOrder, "items_json"),
    (PurchaseOrder, "received_items_json"),
    (QuotationRecord, "items_json"),
    (HeldOrder, "items_json"),
]

CODE_JSON_KEYS = {"code", "part_code", "brand", "codigo", "code"}


def _normalize_json_value(value):
    """只改 JSON 里的编码/品牌键，返回 (新值, 是否变化)。"""
    if isinstance(value, list):
        changed = False
        out = []
        for item in value:
            new_item, item_changed = _normalize_json_value(item)
            out.append(new_item)
            changed = changed or item_changed
        return out, changed
    if isinstance(value, dict):
        changed = False
        out = {}
        for key, item in value.items():
            new_item, item_changed = _normalize_json_value(item)
            if isinstance(key, str) and key.casefold() in CODE_JSON_KEYS:
                if isinstance(new_item, str) and new_item.strip():
                    normalized = normalize_brand(new_item) if key.casefold() == "brand" else normalize_product_code(new_item)
                    if normalized != new_item:
                        changed = True
                        new_item = normalized
            out[key] = new_item
            changed = changed or item_changed
        return out, changed
    return value, False


def _product_plan(session: Session):
    products = session.exec(select(Product)).all()
    groups = {}
    for product in products:
        key = (normalize_product_code(product.code), normalize_brand(product.brand))
        groups.setdefault(key, []).append(product)
    conflicts = [(key, items) for key, items in groups.items() if len(items) > 1]
    changes = []
    for product in products:
        new_code = normalize_product_code(product.code)
        new_brand = normalize_brand(product.brand)
        if (new_code, new_brand) != (product.code, product.brand):
            changes.append((product.id, product.code, product.brand, new_code, new_brand))
    return products, conflicts, changes


def _row_count_for_simple_normalization(session: Session, model, column, *, apply: bool = False):
    condition = column != func.upper(func.trim(column))
    if not apply:
        return int(session.scalar(select(func.count()).select_from(model).where(condition)) or 0)
    result = session.execute(
        update(model).where(condition).values(**{column.key: func.upper(func.trim(column))})
    )
    return int(result.rowcount or 0)


def _json_plan(session: Session):
    changes = []
    for model, field in JSON_TABLES:
        for row in session.exec(select(model)).all():
            raw = getattr(row, field)
            if not raw:
                continue
            try:
                parsed = json.loads(raw)
            except Exception:
                continue
            normalized, changed = _normalize_json_value(parsed)
            if changed:
                changes.append((model.__name__, row.id, field, json.dumps(normalized, ensure_ascii=False)))
    return changes


def _print_plan(product_changes, conflict_count, inventory_rows, order_item_rows, json_changes, *, apply=False):
    print(f"\n=== 归一计划{'（apply）' if apply else '（dry-run）'} ===")
    print(f"Product 主数据：{len(product_changes)} 条需要改")
    print(f"Product 归一后冲突：{conflict_count} 组")
    print(f"InventoryTransaction.part_code：{inventory_rows} 条需要改")
    print(f"OrderItem.code：{order_item_rows} 条需要改")
    print(f"JSON 历史快照：{len(json_changes)} 条需要改")
    for item in product_changes[:8]:
        pid, old_code, old_brand, new_code, new_brand = item
        print(f"  #{pid}: {old_code!r}/{old_brand!r} -> {new_code!r}/{new_brand!r}")
    for item in json_changes[:8]:
        print(f"  {item[0]} #{item[1]} {item[2]}")
    if len(product_changes) > 8:
        print(f"  ... 其余 {len(product_changes) - 8} 条商品变更已省略")


def _backup_before_apply():
    if engine.dialect.name == "postgresql":
        print("\n正在备份数据库...")
        ok = perform_backup()
        if not ok:
            raise RuntimeError("数据库备份失败，已中止归一")
        print("备份完成。")
        return
    db_path = engine.url.database
    if not db_path or not Path(db_path).exists():
        raise RuntimeError("无法定位 SQLite 数据库文件，已中止归一")
    backup_path = Path(str(db_path) + ".before_code_normalize")
    shutil.copy2(db_path, backup_path)
    print(f"\nSQLite 备份完成：{backup_path}")


def main() -> int:
    parser = argparse.ArgumentParser(description="归一历史商品编码/品牌；默认 dry-run。")
    parser.add_argument("--apply", action="store_true", help="实际写库；不加则只统计。")
    parser.add_argument("--yes", action="store_true", help="跳过交互确认。")
    parser.add_argument("--no-backup", action="store_true", help="执行前不备份（不推荐）。")
    args = parser.parse_args()

    with Session(engine) as session:
        _products, conflicts, product_changes = _product_plan(session)

        # 先算简单列变更，但不提交；dry-run 结束后 rollback。
        inventory_rows = _row_count_for_simple_normalization(session, InventoryTransaction, InventoryTransaction.part_code)
        order_item_rows = _row_count_for_simple_normalization(session, OrderItem, OrderItem.code)
        json_changes = _json_plan(session)
        session.rollback()

        _print_plan(product_changes, len(conflicts), inventory_rows, order_item_rows, json_changes, apply=args.apply)

        if conflicts:
            print("\n❌ 归一后存在 (code, brand) 冲突，脚本已中止，未写任何数据。")
            print("冲突示例：")
            for key, items in conflicts[:5]:
                print(f"  {key}: ids={[p.id for p in items]} names={[p.name for p in items]}")
            print("请先手工合并这些商品，再重新运行。")
            return 2

        total = len(product_changes) + inventory_rows + order_item_rows + len(json_changes)
        if total == 0:
            print("\n✅ 没有需要归一的数据。")
            return 0

        if not args.apply:
            print("\n这是 dry-run，未写库。确认后执行：--apply --yes")
            return 0

        if not args.yes:
            confirm = input("\n即将写库。确认请输入大写 'NORMALIZE': ")
            if confirm != "NORMALIZE":
                print("已取消。")
                return 0

        if not args.no_backup:
            try:
                _backup_before_apply()
            except Exception as exc:
                print(f"❌ 备份失败，已中止归一：{exc}")
                return 1

        # 重新读取，避免 dry-run 后数据已变化。
        with Session(engine) as session:
            _products, conflicts, product_changes = _product_plan(session)
            if conflicts:
                print("❌ 归一前发现新的冲突，已中止。")
                return 2

            inventory_rows = _row_count_for_simple_normalization(
                session, InventoryTransaction, InventoryTransaction.part_code, apply=True
            )
            order_item_rows = _row_count_for_simple_normalization(
                session, OrderItem, OrderItem.code, apply=True
            )

            # Product 逐条更新，保留兼容字段/审计可追溯。
            for pid, old_code, old_brand, new_code, new_brand in product_changes:
                product = session.get(Product, pid)
                if product:
                    product.code = new_code
                    product.brand = new_brand
                    session.add(product)

            json_rows = 0
            for model, field in JSON_TABLES:
                for row in session.exec(select(model)).all():
                    raw = getattr(row, field)
                    if not raw:
                        continue
                    try:
                        parsed = json.loads(raw)
                    except Exception:
                        continue
                    normalized, changed = _normalize_json_value(parsed)
                    if changed:
                        setattr(row, field, json.dumps(normalized, ensure_ascii=False))
                        session.add(row)
                        json_rows += 1

            session.add(AuditLog(
                username="system",
                role="system",
                action="NORMALIZE_PRODUCT_CODES",
                details=(
                    f"商品编码归一：products={len(product_changes)}, "
                    f"inventory={inventory_rows}, order_items={order_item_rows}, "
                    f"json={json_rows}"
                ),
            ))
            try:
                session.commit()
            except Exception as exc:
                session.rollback()
                print(f"❌ 写库失败，已回滚：{exc}")
                return 1

        print("\n✅ 归一完成并已提交。")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
