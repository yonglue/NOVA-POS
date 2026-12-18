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
) -> str:
    """生成 POS 订单号。

    - 税控正单：FAC-XXXX-XXXX（沿用旧随机段，税控另有票据序列）
    - Detal：D-00001（5 位起，按公司递增）
    - Mayor：M-00001（同上）
    """
    channel = (sales_channel or "").strip().lower()
    if is_fiscal or channel == "fiscal":
        return f"FAC-{_random_digits(4)}-{_random_digits(4)}"
    is_mayor = (sale_mode or "").strip().lower() == "mayor" or channel == "mayor"
    prefix = "M" if is_mayor else "D"
    if session is None:
        raise ValueError("make_order_no 需要数据库会话以分配流水号")
    value = _allocate_order_seq(session, prefix)
    return f"{prefix}-{value:05d}"

def make_po_no() -> str:
    """生成采购订单号 (PO-YYYYMMDD-XXXX)"""
    date_str = datetime.datetime.now(_VENEZUELA_TZ).strftime("%Y%m%d")
    return f"PO-{date_str}-{_random_digits(4)}"

def make_quotation_no() -> str:
    """生成报价单号 (QT-YYYYMMDD-XXXX)"""
    date_str = datetime.datetime.now(_VENEZUELA_TZ).strftime("%Y%m%d")
    return f"QT-{date_str}-{_random_digits(4)}"

def make_transaction_no() -> str:
    """生成交易流水号 (TX-YYYYMMDD-XXXX)"""
    date_str = datetime.datetime.now(_VENEZUELA_TZ).strftime("%Y%m%d")
    return f"TX-{date_str}-{_random_digits(4)}"

def make_request_id() -> str:
    """生成唯一请求 ID，防止重复提交"""
    return str(uuid.uuid4())
