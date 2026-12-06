"""期初余额单据构造。

期初余额不是普通销售/采购，而是 `OPENING` 单据：
  * 客户：应收期初单（Order.status=OPENING），进入账龄、对账单与回款核销；
  * 供应商：应付期初单（PurchaseOrder.status=OPENING），进入账龄、对账单与付款核销；
  * 销售/采购/现金报表显式排除 OPENING，避免虚增经营业绩。
"""

from datetime import date, datetime, time, timedelta

from app.models import Client, Order, PurchaseOrder, Supplier


def opening_datetime(opening_date: date) -> datetime:
    """期初业务时间统一落在当地中午，避免时区边界把单据推到前一天。"""
    return datetime.combine(opening_date, time(12, 0))


def _due_datetime(opening_date: date, payment_terms: int) -> datetime:
    return opening_datetime(opening_date) + timedelta(days=max(0, int(payment_terms or 0)))


def build_client_opening_order(
    client: Client,
    amount_usd: float,
    opening_date: date,
    payment_terms: int,
    bcv_rate: float,
    operator: str,
) -> Order:
    amount = round(max(0.0, float(amount_usd)), 2)
    dt = opening_datetime(opening_date)
    return Order(
        order_no=f"SALDO-CLI-{client.id}",
        client_name=client.name,
        client_id=client.id,
        operator=operator,
        base_amount_usd=amount,
        tax_amount_usd=0.0,
        igtf_amount_usd=0.0,
        total_usd=amount,
        total_bs=round(amount * float(bcv_rate or 1.0), 2),
        bcv_rate=float(bcv_rate or 1.0),
        payment_method="Saldo_Inicial",
        payment_reference=None,
        payment_splits=None,
        status="OPENING",
        paid_at_sale_usd=0.0,
        paid_amount_usd=0.0,
        change_usd=0.0,
        payment_status="PAID" if amount <= 0 else "UNPAID",
        due_date=_due_datetime(opening_date, payment_terms),
        created_at=dt,
        # 期初不是收银动作，不挂终端；但营业日必须落，否则按日汇总会漏。
        business_date=opening_date.strftime("%Y-%m-%d"),
    )


def update_client_opening_order(
    order: Order,
    client: Client,
    amount_usd: float,
    opening_date: date,
    payment_terms: int,
    bcv_rate: float,
) -> None:
    amount = round(max(0.0, float(amount_usd)), 2)
    order.order_no = f"SALDO-CLI-{client.id}"
    order.client_name = client.name
    order.client_id = client.id
    order.base_amount_usd = amount
    order.tax_amount_usd = 0.0
    order.igtf_amount_usd = 0.0
    order.total_usd = amount
    order.total_bs = round(amount * float(bcv_rate or 1.0), 2)
    order.bcv_rate = float(bcv_rate or 1.0)
    order.payment_method = "Saldo_Inicial"
    order.status = "OPENING"
    order.paid_at_sale_usd = 0.0
    order.paid_amount_usd = 0.0
    order.change_usd = 0.0
    order.payment_status = "PAID" if amount <= 0 else "UNPAID"
    order.due_date = _due_datetime(opening_date, payment_terms)
    order.created_at = opening_datetime(opening_date)
    order.business_date = opening_date.strftime("%Y-%m-%d")


def build_supplier_opening_po(
    supplier: Supplier,
    amount_usd: float,
    opening_date: date,
    payment_terms: int,
) -> PurchaseOrder:
    amount = round(max(0.0, float(amount_usd)), 2)
    dt = opening_datetime(opening_date)
    return PurchaseOrder(
        po_no=f"SALDO-SUP-{supplier.id}",
        supplier_id=supplier.id,
        status="OPENING",
        total_amount_usd=amount,
        received_amount_usd=amount,
        paid_amount_usd=0.0,
        payment_status="PAID" if amount <= 0 else "UNPAID",
        due_date=_due_datetime(opening_date, payment_terms),
        expected_date=opening_date,
        payment_terms_days=max(0, int(payment_terms or 0)),
        supplier_invoice_no="SALDO INICIAL",
        notes="Saldo inicial importado",
        items_json="[]",
        received_items_json="[]",
        created_at=dt,
        received_at=dt,
    )


def update_supplier_opening_po(
    po: PurchaseOrder,
    supplier: Supplier,
    amount_usd: float,
    opening_date: date,
    payment_terms: int,
) -> None:
    amount = round(max(0.0, float(amount_usd)), 2)
    po.po_no = f"SALDO-SUP-{supplier.id}"
    po.supplier_id = supplier.id
    po.status = "OPENING"
    po.total_amount_usd = amount
    po.received_amount_usd = amount
    po.paid_amount_usd = 0.0
    po.payment_status = "PAID" if amount <= 0 else "UNPAID"
    po.due_date = _due_datetime(opening_date, payment_terms)
    po.expected_date = opening_date
    po.payment_terms_days = max(0, int(payment_terms or 0))
    po.supplier_invoice_no = "SALDO INICIAL"
    po.created_at = opening_datetime(opening_date)
    po.received_at = opening_datetime(opening_date)
