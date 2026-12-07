import random
import string
import datetime
from app.utils.timezone import VENEZUELA_TZ as _VENEZUELA_TZ
import uuid

def _random_digits(k=4) -> str:
    return ''.join(random.choices(string.digits, k=k))

def make_order_no(
    sale_mode: str | None = None,
    sales_channel: str | None = None,
    is_fiscal: bool = False,
) -> str:
    """生成 POS 订单号。

    三套序列互不重叠，合并 cierre 时不会重号：
    - FAC: Facturación / 税控正单
    - MY:  Mayor / 批发
    - TK:  Detal / Presupuestos 内部单
    """
    channel = (sales_channel or "").strip().lower()
    if is_fiscal or channel == "fiscal":
        prefix = "FAC"
    elif (sale_mode or "").strip().lower() == "mayor" or channel == "mayor":
        prefix = "MY"
    else:
        prefix = "TK"
    return f"{prefix}-{_random_digits(4)}-{_random_digits(4)}"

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
