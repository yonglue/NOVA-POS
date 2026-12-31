import random
import string
import datetime
from app.utils.timezone import VENEZUELA_TZ as _VENEZUELA_TZ
import uuid

from sqlmodel import Session, select

from app.models import OrderNumberCounter


def _random_digits(k=4) -> str:
    return ''.join(random.choices(string.digits, k=k))

def _allocate_order_seq(session: Session, prefix: str) -> int:
    """取下一个订单流水号：行锁递增，删除不回收。"""
    counter = session.exec(
        select(OrderNumberCounter)
        .where(OrderNumberCounter.prefix == prefix)
        .with_for_update()
    ).first()
    if counter is None:
        # 迁移会 seed D/M 两行；这里兜底给未跑迁移的测试库。
        counter = OrderNumberCounter(prefix=prefix, next_value=1)
        session.add(counter)
        session.flush()
    value = max(1, int(counter.next_value or 1))
    counter.next_value = value + 1
    session.add(counter)
    session.flush()
    return value


def make_order_no(
    session: Session | None = None,
    sale_mode: str | None = None,
    sales_channel: str | None = None,
    is_fiscal: bool = False,
    store_code: str | None = None,
) -> str:
    """生成 POS 订单号（均使用数据库行锁自增序列，避免随机撞号）。

    - 税控正单：FAC-00001
    - Detal：D-00001（5 位起，按公司递增）
    - Mayor：M-00001（同上）
    - 分店：非默认店 S01 在单号段加入门店码，如 D-S02-00001 / FAC-S02-00001，
      默认店保持原格式，兼容存量数据和旧测试。
    """
    channel = (sales_channel or "").strip().lower()
    code = (store_code or "").strip().upper()
    suffix = f"-{code}" if code and code != "S01" else ""
    if is_fiscal or channel == "fiscal":
        if session is None:
            raise ValueError("make_order_no 需要数据库会话以分配流水号")
        counter_prefix = f"FAC{suffix}"
        value = _allocate_order_seq(session, counter_prefix)
        return f"{counter_prefix}-{value:05d}"
    is_mayor = (sale_mode or "").strip().lower() == "mayor" or channel == "mayor"
    prefix = "M" if is_mayor else "D"
    if session is None:
        raise ValueError("make_order_no 需要数据库会话以分配流水号")
    counter_prefix = f"{prefix}{suffix}"
    value = _allocate_order_seq(session, counter_prefix)
    return f"{counter_prefix}-{value:05d}"

def make_po_no(session: Session | None = None) -> str:
    """生成采购订单号 (PO-YYYYMMDD-00001)"""
    date_str = datetime.datetime.now(_VENEZUELA_TZ).strftime("%Y%m%d")
    if session is not None:
        value = _allocate_order_seq(session, "PO")
        return f"PO-{date_str}-{value:05d}"
    return f"PO-{date_str}-{_random_digits(4)}"

def make_quotation_no(session: Session | None = None) -> str:
    """生成报价单号 (QT-YYYYMMDD-00001)"""
    date_str = datetime.datetime.now(_VENEZUELA_TZ).strftime("%Y%m%d")
    if session is not None:
        value = _allocate_order_seq(session, "QT")
        return f"QT-{date_str}-{value:05d}"
    return f"QT-{date_str}-{_random_digits(4)}"

def make_transaction_no(session: Session | None = None) -> str:
    """生成交易流水号 (TX-YYYYMMDD-00001)"""
    date_str = datetime.datetime.now(_VENEZUELA_TZ).strftime("%Y%m%d")
    if session is not None:
        value = _allocate_order_seq(session, "TX")
        return f"TX-{date_str}-{value:05d}"
    return f"TX-{date_str}-{_random_digits(4)}"

def make_transfer_no(session: Session | None = None, from_warehouse_code: str | None = None) -> str:
    """生成调拨单号 TR-<源仓code>-00001（按源仓分段递增）。"""
    code = (from_warehouse_code or "WH").strip().upper() or "WH"
    counter_prefix = f"TR-{code}"[:40]
    if session is None:
        return f"TR-{code}-{_random_digits(4)}"
    value = _allocate_order_seq(session, counter_prefix)
    return f"{counter_prefix}-{value:05d}"


def make_request_id() -> str:
    """生成唯一请求 ID，防止重复提交"""
    return str(uuid.uuid4())
