"""全部数据表定义（统一 SQLModel）。"""

from datetime import date, datetime, timezone, timedelta
from decimal import Decimal
from app.utils.timezone import VENEZUELA_TZ
from typing import List, Optional
import json

from pydantic import NaiveDatetime, field_serializer
from sqlalchemy import Column, DateTime, Index, Numeric, String, UniqueConstraint, event, text
from sqlalchemy.orm import Session as SASession
from sqlmodel import Field, Relationship, SQLModel, Column, Text

from app.services.inventory_kind import classify_inventory_kind

# 细粒度权限定义
# procurement:manage / parts:manage 保留为兼容旧账号的总括权限；
# 新界面按动作授权，总括权限仅作为历史兼容，不再作为岗位模板。
ALL_PERMISSIONS = [
    "pos:access", "pos:checkout", "pos:refund", "pos:hold", "pos:discount",
    "pos:price_override",
    "parts:view", "parts:manage", "parts:stock_adjust", "parts:import",
    "clients:view", "clients:manage", "clients:edit", "fiado:pay",
    "quotations:export", "procurement:view",
    "procurement:create", "procurement:receive", "procurement:cancel",
    "procurement:pay", "procurement:suppliers", "procurement:manage",
    "financial:view", "financial:manage", "shift:report", "shift:manage", "transactions:history",
    "data:cost_view", "data:profit_view", "sales:history_all", "clients:pii",
    "settings:manage", "settings:rate_manage", "db:maintenance", "users:manage",
    "audit:view",  # 历史保留码；审计入口只认 super_admin，见 RESERVED_PERMISSIONS
    # fiscal:internal_sale 仅历史兼容：口径 v5 起结账不再拦截内部单，该权限已无判定点。
    # 保留在权限表里，避免既有员工档案与已签发角色丢权限。
    "fiscal:manage", "fiscal:manual", "fiscal:internal_sale",
    "accounting:view", "accounting:manage", "accounting:reissue", "accounting:export",
    "payroll:view", "payroll:manage", "payroll:approve", "payroll:pay"
]

# 审计只认 super_admin 角色，不参与员工授权。audit:view 仅保留给历史
# 员工档案兼容；新授权拒绝，旧账号再次保存时由 API 自动清除。
RESERVED_PERMISSIONS = frozenset({"audit:view"})
GRANTABLE_PERMISSIONS = [
    permission for permission in ALL_PERMISSIONS if permission not in RESERVED_PERMISSIONS
]


# ══════════════════════════ 库存与商品 ══════════════════════════


class Unit(SQLModel, table=True):
    __tablename__ = "units"
    
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(index=True, unique=True, max_length=50)
    # 只对 Litro / Metro 等连续量单位打开；Unidad / Caja 仍强制整数。
    allows_decimal: bool = Field(default=False, sa_column_kwargs={"server_default": "0"})

class Category(SQLModel, table=True):
    __tablename__ = "categories"
    
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(index=True, unique=True, max_length=100)
    # 分类级 Bs 汇率覆盖（Bs/USD）：0 = 用当日全局 BCV 汇率；>0 = 该分类商品按此汇率折 Bs。
    exchange_rate: float = Field(default=0.0, sa_column_kwargs={"server_default": "0"})
    # 分类级 Bs 取整步长：0 = 四舍五入到分；0.1/0.5/1/5/10/50/100 = 取整到该步长。
    bs_rounding_step: float = Field(default=0.0, sa_column_kwargs={"server_default": "0"})


class Ledger(SQLModel, table=True):
    """账套：门店一店一账套，总部独立账套。"""

    __tablename__ = "ledgers"
    __table_args__ = {"extend_existing": True}

    id: Optional[int] = Field(default=None, primary_key=True)
    code: str = Field(index=True, unique=True, max_length=40)
    name: str = Field(default="", max_length=120)
    # STORE / HQ
    kind: str = Field(default="STORE", max_length=16)
    is_active: bool = Field(default=True)
    created_at: str = Field(default="", max_length=40)


class Store(SQLModel, table=True):
    """门店 / 销售点：交易与税务主体。"""

    __tablename__ = "stores"
    __table_args__ = {"extend_existing": True}

    id: Optional[int] = Field(default=None, primary_key=True)
    code: str = Field(index=True, unique=True, max_length=40)
    name: str = Field(default="", max_length=160)
    rif: str = Field(default="", max_length=40)
    address: str = Field(default="", max_length=300)
    phone: str = Field(default="", max_length=40)
    logo: str = Field(default="", max_length=500)
    default_warehouse_id: Optional[int] = Field(default=None, index=True)
    ledger_id: Optional[int] = Field(default=None, index=True)
    is_active: bool = Field(default=True)
    created_at: str = Field(default="", max_length=40)


class Warehouse(SQLModel, table=True):
    """仓库：归公司所有，门店通过 default_warehouse_id 绑定；无 store_id。"""

    __tablename__ = "warehouses"
    __table_args__ = {"extend_existing": True}

    id: Optional[int] = Field(default=None, primary_key=True)
    code: str = Field(index=True, unique=True, max_length=40)
    name: str = Field(default="", max_length=160)
    # STORE / HQ / REGION / TRANSIT
    kind: str = Field(default="STORE", max_length=16)
    ledger_id: Optional[int] = Field(default=None, index=True)
    transit_target_warehouse_id: Optional[int] = Field(default=None, index=True)
    is_active: bool = Field(default=True)
    created_at: str = Field(default="", max_length=40)


class StorePrice(SQLModel, table=True):
    """分店独立价目：每店一套四档价；无记录时回退商品总部基准价。"""

    __tablename__ = "store_prices"
    __table_args__ = (
        UniqueConstraint("store_id", "product_id", name="uq_store_price_store_product"),
        {"extend_existing": True},
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    store_id: int = Field(index=True, foreign_key="stores.id")
    product_id: int = Field(index=True, foreign_key="products.id")
    price: float = Field(default=0.0)
    mayorista_price: float = Field(default=0.0)
    mayor2_price: float = Field(default=0.0)
    mayor3_price: float = Field(default=0.0)
    updated_at: str = Field(default="", max_length=40)


class InventoryBalance(SQLModel, table=True):
    """库存真源：按仓余额（qty / reserved_qty / avg_cost），商品合计写回 Product.stock 缓存。"""

    __tablename__ = "inventory_balances"
    __table_args__ = (
        UniqueConstraint("product_id", "warehouse_id", name="uq_inventory_balance_product_warehouse"),
        {"extend_existing": True},
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    product_id: int = Field(index=True, foreign_key="products.id")
    warehouse_id: int = Field(index=True)
    qty: Decimal = Field(default=Decimal("0"), max_digits=14, decimal_places=4)
    reserved_qty: Decimal = Field(default=Decimal("0"), max_digits=14, decimal_places=4)
    avg_cost: Decimal = Field(default=Decimal("0"), max_digits=14, decimal_places=4)


class StockTransfer(SQLModel, table=True):
    """仓间调拨单（多店多仓 P3）：请求/待发锁库/在途/接收/拒收/取消。"""

    __tablename__ = "stock_transfers"
    __table_args__ = {"extend_existing": True}

    id: Optional[int] = Field(default=None, primary_key=True)
    transfer_no: str = Field(index=True, unique=True, max_length=60)
    from_warehouse_id: int = Field(index=True)
    to_warehouse_id: int = Field(index=True)
    status: str = Field(default="REQUESTED", index=True, max_length=20)
    items_json: str = Field(default="[]", sa_column=Column(Text, nullable=False, server_default="[]"))
    notes: Optional[str] = Field(default=None, sa_column=Column(Text))
    total_cost_usd: float = Field(default=0.0)
    requested_by: str = Field(default="", max_length=100)
    requested_at: str = Field(default="", max_length=40)
    approved_by: str = Field(default="", max_length=100)
    approved_at: str = Field(default="", max_length=40)
    dispatched_by: str = Field(default="", max_length=100)
    dispatched_at: str = Field(default="", max_length=40)
    received_by: str = Field(default="", max_length=100)
    received_at: str = Field(default="", max_length=40)
    rejected_by: str = Field(default="", max_length=100)
    rejected_at: str = Field(default="", max_length=40)
    rejected_reason: str = Field(default="", max_length=500)
    cancelled_by: str = Field(default="", max_length=100)
    cancelled_at: str = Field(default="", max_length=40)
    created_at: str = Field(default="", max_length=40)


class PaymentMethodConfig(SQLModel, table=True):
    """支付方式级配置：名称、币种、是否收 IGTF、启用与排序。

    终端收银的收款渠道（CASH_USD / CASH_BS / CARD_POS / BIOPAGO / PAGO_MOVIL /
    TRANSFER_BS / ZELLE / USDT）由本表统一管理；默认种子行为与历史硬编码一致。
    """

    __tablename__ = "payment_method_configs"
    __table_args__ = {"extend_existing": True}

    id: Optional[int] = Field(default=None, primary_key=True)
    code: str = Field(index=True, unique=True, max_length=40)
    name: str = Field(default="", max_length=100)
    # USD / BS
    currency: str = Field(default="BS", max_length=8)
    igtf_enabled: bool = Field(default=False)
    enabled: bool = Field(default=True)
    sort_order: int = Field(default=0)
    updated_at: str = Field(default="", max_length=40)


class PriceAdjustmentLog(SQLModel, table=True):
    __tablename__ = "price_adjustment_logs"

    id: Optional[int] = Field(default=None, primary_key=True)
    operator: str = Field(max_length=100)
    timestamp: str = Field(default_factory=lambda: datetime.now(_VENEZUELA_TZ).strftime("%Y-%m-%d %H:%M:%S"))
    adjustment_type: str = Field(max_length=20) # "percent" or "fixed"
    adjustment_value: float
    affected_count: int
    filter_summary: str = Field(max_length=255)
    details: Optional[str] = Field(default=None) # JSON 字符串，记录具体商品

class InternalCodeCounter(SQLModel, table=True):
    """公司级内部编码计数器；只有 id=1 一行，递增不回收。"""

    __tablename__ = "internal_code_counter"

    id: int = Field(default=1, primary_key=True)
    next_value: int = Field(default=1, ge=0)


class OrderNumberCounter(SQLModel, table=True):
    """订单号分前缀计数器（D=Detal / M=Mayor），递增不回收。"""

    __tablename__ = "order_number_counter"

    prefix: str = Field(primary_key=True, max_length=40)
    next_value: int = Field(default=1, ge=0)


class Product(SQLModel, table=True):
    __tablename__ = "products"
    # 同一商品编码允许存在多个品牌，但 (code, brand) 必须唯一。
    # 商品业务编码：主业务键与外部对接字段。
    __table_args__ = (
        Index("uq_product_code_brand", "code", "brand", unique=True),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    code: str = Field(sa_column=Column("code", String, index=True, nullable=False))
    # P2：内部编码与商品编码分离；商品编码作为主业务键和外部对接。
    internal_code: Optional[str] = Field(
        default=None, max_length=64, index=True, unique=True
    )
    name: str
    brand: str = Field(default="GENERAL")
    category: str = Field(default="General")
    stock: Decimal = Field(default=Decimal("0"), max_digits=14, decimal_places=4)
    base_unit: str = Field(default="Unidad")
    packaging_unit: str = Field(default="Unidad")
    packaging_qty: int = Field(default=1)

    price: float = Field(default=0.0)
    cost_price: float = Field(default=0.0)
    bin_location: str = Field(default="")
    image_url: str = Field(default="")
    cross_references: str = Field(default="")
    tax_rate: float = Field(default=0.16)
    
    # 🌟 补全这些字段，否则数据库会报错
    min_stock: Decimal = Field(default=Decimal("0"), max_digits=14, decimal_places=4)
    max_stock: Decimal = Field(default=Decimal("9999"), max_digits=14, decimal_places=4)
    # 四档价格：normal=price；mayor 1=mayorista_price；mayor 2=mayor2_price；mayor 3=mayor3_price
    mayor2_price: float = Field(default=0.0)
    mayorista_price: float = Field(default=0.0)
    mayor3_price: float = Field(default=0.0)
    # 搜索索引词串：小写/去重音/数字字母切分后拼接，由 before_flush 自动维护
    search_words: Optional[str] = Field(default=None, sa_column=Column(Text))
    # 软删除/归档：有历史流水的商品不能物理删除，只能隐藏
    is_active: bool = Field(default=True, index=True)

    @field_serializer("stock", "min_stock", "max_stock", when_used="json")
    def _serialize_product_qty(self, value: Decimal | None):
        return float(value) if value is not None else None


@event.listens_for(SASession, "before_flush")
def _refresh_product_search_words(session, flush_context, instances):
    """任何创建/更新路径都自动重算 search_words，避免派生字段漏更。"""
    from app.utils.search_text import client_search_words, product_search_words, supplier_search_words

    for obj in list(session.new) + list(session.dirty):
        if isinstance(obj, Product):
            obj.search_words = product_search_words(
                obj.code,
                obj.name,
                obj.brand,
                obj.category,
                obj.cross_references,
                obj.internal_code,
            )
        elif isinstance(obj, Client):
            obj.search_words = client_search_words(
                obj.name, obj.store_name, obj.phone, obj.rif_or_cedula, obj.client_code
            )
        elif isinstance(obj, Supplier):
            obj.search_words = supplier_search_words(
                obj.name, obj.contact_person, obj.phone, obj.address, obj.rif_or_cedula
            )


class InventoryTransaction(SQLModel, table=True):
    __tablename__ = "inventorytransaction"
    __table_args__ = (
        Index("ix_inventorytransaction_kind_timestamp", "kind", "timestamp", "id"),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    part_id: Optional[int] = Field(default=None, foreign_key="products.id", index=True) # 🌟 新增：精确关联商品ID
    part_code: str = Field(index=True)
    part_name: str
    type: str
    kind: Optional[str] = Field(default=None, max_length=24)  # 归一后的业务类型，供 SQL 筛选
    quantity: Decimal = Field(max_digits=14, decimal_places=4)
    balance_after: Optional[Decimal] = Field(default=None, max_digits=14, decimal_places=4) # 🌟 新增：操作后的库存结余
    unit_price: float
    total_amount: float
    customer_or_supplier: str
    operator: Optional[str] = Field(default=None, max_length=100)
    batch_no: Optional[str] = Field(default=None, max_length=64)
    reason: Optional[str] = Field(default=None, max_length=100)
    authorized_by: Optional[str] = Field(default=None, max_length=100)
    warehouse_id: Optional[int] = Field(default=None, index=True)
    timestamp: NaiveDatetime = Field(
        default_factory=lambda: datetime.now(timezone.utc).replace(tzinfo=None),
        index=True,
    )

    @field_serializer("quantity", "balance_after", when_used="json")
    def _serialize_transaction_qty(self, value: Decimal | None):
        return float(value) if value is not None else None


@event.listens_for(InventoryTransaction, "before_insert")
def _fill_inventory_transaction_kind(mapper, connection, target):
    """所有流水写入点都必须带 kind，避免 POS/采购等旁路漏填。"""
    if not target.kind:
        target.kind = classify_inventory_kind(
            target.type,
            target.customer_or_supplier,
            target.batch_no,
            target.reason,
        )


class InitialStockCorrection(SQLModel, table=True):
    """期初修正单。

    不改原始 INIT-000xxx 流水，也不让库存先归零再重加；账本只记
    “新期初 - 原期初”的净差额，修正单保留原值、新值、原因和操作人，
    便于对账时解释库存为什么变了。
    """

    __tablename__ = "initial_stock_correction"
    __table_args__ = (
        Index("ux_initial_stock_correction_batch_no", "batch_no", unique=True),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    part_id: int = Field(foreign_key="products.id", index=True)
    original_transaction_id: Optional[int] = Field(
        default=None, foreign_key="inventorytransaction.id", index=True
    )
    original_quantity: Decimal = Field(max_digits=14, decimal_places=4)
    new_quantity: Decimal = Field(max_digits=14, decimal_places=4)
    delta: Decimal = Field(max_digits=14, decimal_places=4)
    new_stock_after: Decimal = Field(max_digits=14, decimal_places=4)
    batch_no: str = Field(max_length=64)
    reason: str = Field(max_length=200)
    operator: str = Field(max_length=100)
    created_at: str = Field(
        default_factory=lambda: datetime.now(_VENEZUELA_TZ).strftime("%Y-%m-%d %H:%M:%S")
    )

    @field_serializer(
        "original_quantity", "new_quantity", "delta", "new_stock_after",
        when_used="json",
    )
    def _serialize_initial_qty(self, value: Decimal | None):
        return float(value) if value is not None else None


# ══════════════════════════ 客户与挂账 ══════════════════════════
class Client(SQLModel, table=True):
    __tablename__ = "client"

    id: Optional[int] = Field(default=None, primary_key=True)
    client_code: Optional[str] = Field(default=None, index=True) # 手动输入客户编号
    name: str = Field(index=True)
    store_name: Optional[str] = Field(default=None)
    phone: Optional[str] = Field(default="")
    address: Optional[str] = Field(default="")
    rif_or_cedula: Optional[str] = Field(default="")
    client_type: Optional[str] = Field(default="Normal")
    # 客户默认折扣率（0-100），在四档价（Normal / Mayor 1 / Mayor 2 / Mayor 3）之后再减。
    discount_percent: float = Field(
        default=0.0,
        ge=0.0,
        le=100.0,
        sa_column_kwargs={"server_default": "0"},
    )
    debt: float = Field(default=0.0)
    credit_limit: float = Field(default=500.0)
    notes: Optional[str] = Field(default="")
    
    # 兼容镜像：真正来源是 tax_agent_type；旧导入/旧查询仍可读这个布尔值。
    # 写入口统一由 app.services.client_tax.normalize_client_tax_identity() 同步。
    is_special_taxpayer: bool = Field(default=False)
    # NONE / SPE / STATE / PRECIOUS_METALS；销售侧代扣看客户身份，不再只看布尔值。
    tax_agent_type: str = Field(
        default="NONE",
        max_length=30,
        sa_column_kwargs={"server_default": "NONE"},
    )
    spe_valid_until: Optional[date] = Field(default=None)
    payment_terms: int = Field(default=30, sa_column_kwargs={"server_default": "30"}) # 账期天数

    # 搜索索引词串（姓名/店名/电话/税号/编号），由 before_flush 自动维护
    search_words: Optional[str] = Field(default=None, sa_column=Column(Text))

    timestamp: NaiveDatetime = Field(default_factory=lambda: datetime.now(timezone.utc).replace(tzinfo=None))


class ClientPaymentRecord(SQLModel, table=True):
    __tablename__ = "clientpaymentrecord"

    id: Optional[int] = Field(default=None, primary_key=True)
    client_id: Optional[int] = Field(default=None, foreign_key="client.id", index=True)  # 🌟 修复：补上缺失的外键关联
    client_name: str = Field(index=True)
    amount_usd: float
    payment_method: str
    reference_no: Optional[str] = Field(default="")
    request_id: Optional[str] = Field(default=None, unique=True, index=True, max_length=64)
    notes: Optional[str] = Field(default="")
    # 回款归属班次 + 原币/汇率快照：日结按原币入箱，不能拿今天汇率回算历史。
    shift_id: Optional[int] = Field(default=None, foreign_key="cashregistersession.id", index=True)
    # 收款经手人：日结只把这笔算给本人，避免同门店两人同时开班时重复计入。
    operator: str = Field(default="", max_length=100, index=True)
    bcv_rate: float = Field(default=0.0)
    original_currency: str = Field(default="USD", max_length=10)
    original_amount: float = Field(default=0.0)
    payment_splits: Optional[str] = Field(default=None, sa_column=Column(Text))
    # 多收当场退现：实收金额里没有冲抵任何单据的那部分，按指定币种从钱箱退给客户。
    # 约束 amount_usd = Σ核销 + change_usd，否则抽屉和欠款两头都对不上。
    change_usd: float = Field(default=0.0, sa_column_kwargs={"server_default": "0"})
    change_method: str = Field(default="", max_length=20)
    timestamp: NaiveDatetime = Field(
        default_factory=lambda: datetime.now(timezone.utc).replace(tzinfo=None),
        index=True,
    )
    # 作废/红冲：保留原记录不物理删除，汇总与余额统一按 voided_at IS NULL 过滤。
    # 作废时同一事务内恢复客户欠款并冲回订单核销；已关班的历史快照不篡改。
    voided_at: Optional[NaiveDatetime] = Field(default=None, index=True)
    voided_by: Optional[str] = Field(default=None, max_length=50)
    void_reason: Optional[str] = Field(default=None, max_length=255)


class ClientPaymentAllocation(SQLModel, table=True):
    """客户回款核销明细：每笔回款实际冲抵到哪张销售订单。

    effective_date 一律使用委内瑞拉业务日，避免 payment.timestamp(UTC)
    与 Order.created_at(VE) 混用造成跨日错账。
    """
    __tablename__ = "client_payment_allocations"
    __table_args__ = (
        Index("ix_cpa_order_effective", "order_id", "effective_date"),
        Index("ix_cpa_payment", "payment_id"),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    payment_id: int = Field(foreign_key="clientpaymentrecord.id", index=True)
    order_id: int = Field(foreign_key="orders.id", index=True)
    amount_usd: float
    effective_date: date = Field(index=True)
    allocation_type: str = Field(default="FIFO", max_length=20)
    reconstructed: bool = Field(default=False)
    created_at: NaiveDatetime = Field(
        default_factory=lambda: datetime.now(timezone.utc).replace(tzinfo=None)
    )


class SupplierPaymentAllocation(SQLModel, table=True):
    """供应商付款核销明细：每笔付款实际冲抵到哪张采购单。"""
    __tablename__ = "supplier_payment_allocations"
    __table_args__ = (
        Index("ix_spa_po_effective", "purchase_order_id", "effective_date"),
        Index("ix_spa_payment", "payment_id"),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    payment_id: int = Field(foreign_key="supplierpaymentrecord.id", index=True)
    purchase_order_id: int = Field(foreign_key="purchase_orders.id", index=True)
    amount_usd: float
    effective_date: date = Field(index=True)
    allocation_type: str = Field(default="FIFO", max_length=20)
    reconstructed: bool = Field(default=False)
    created_at: NaiveDatetime = Field(
        default_factory=lambda: datetime.now(timezone.utc).replace(tzinfo=None)
    )


# ══════════════════════════ 采购与供应商 ══════════════════════════
class Supplier(SQLModel, table=True):
    __tablename__ = "suppliers"

    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(index=True, unique=True, max_length=150)
    contact_person: Optional[str] = Field(default=None, max_length=100)
    phone: Optional[str] = Field(default=None, max_length=50)
    rif_or_cedula: Optional[str] = Field(default=None, max_length=50)
    address: Optional[str] = Field(default=None)
    debt_usd: float = Field(default=0.0)
    payment_terms: int = Field(default=30)          # 账期天数（0=即付）
    credit_limit: float = Field(default=5000.0)       # 信用额度（0=不限）
    updated_at: Optional[NaiveDatetime] = Field(
        default_factory=lambda: datetime.now(timezone.utc).replace(tzinfo=None)
    )
    # 搜索索引词串（名称/联系人/电话/地址），由 before_flush 自动维护
    search_words: Optional[str] = Field(default=None, sa_column=Column(Text))

    purchase_orders: List["PurchaseOrder"] = Relationship(back_populates="supplier")


class PurchaseOrder(SQLModel, table=True):
    __tablename__ = "purchase_orders"
    __table_args__ = (
        Index("ix_po_supplier_status", "supplier_id", "status"),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    store_id: Optional[int] = Field(default=None, index=True)
    ledger_id: Optional[int] = Field(default=None, index=True)
    warehouse_id: Optional[int] = Field(default=None, index=True)
    po_no: str = Field(index=True, unique=True, max_length=50)
    supplier_id: int = Field(foreign_key="suppliers.id")
    status: str = Field(default="PENDING", max_length=30)
    base_amount_usd: float = Field(default=0.0)       # 不含税货物底额
    iva_amount_usd: float = Field(default=0.0)        # 供应商发票 IVA；不可抵扣，计入成本
    igtf_amount_usd: float = Field(default=0.0)       # 供应商发票 IGTF；手工录入，计入成本
    total_amount_usd: float = Field(default=0.0)      # base + IVA + IGTF
    # 下单时的 BCV 汇率快照：A4 单据重打必须用这个，不能按打印日实时汇率重算
    bcv_rate: Optional[float] = Field(default=None)
    received_amount_usd: float = Field(default=0.0)   # 已收货金额（部分收货时小于订单总额）
    paid_amount_usd: float = Field(default=0.0)       # 已付金额
    payment_status: str = Field(default="UNPAID", max_length=30) # UNPAID / PARTIAL / PAID
    due_date: Optional[NaiveDatetime] = Field(default=None, index=True)  # 到期日
    expected_date: Optional[date] = Field(default=None)          # 预计到货日
    payment_terms_days: int = Field(default=30)                  # 下单时账期快照
    supplier_invoice_no: Optional[str] = Field(default=None, max_length=100)
    # 税务账本快照：供应商名称/RIF 在收货时锁定，避免改名后历史 Libro 变样。
    supplier_name_snapshot: Optional[str] = Field(default=None, max_length=200)
    supplier_rif_snapshot: Optional[str] = Field(default=None, max_length=50)
    supplier_rif_source: Optional[str] = Field(default=None, max_length=20)
    # 采购侧代扣（本店是代扣主体时由本店开给供应商）。
    retencion_pct: Decimal = Field(
        default=Decimal("0.0000"),
        sa_column=Column(Numeric(8, 4), nullable=False, server_default="0"),
    )
    retencion_iva_bs: Decimal = Field(
        default=Decimal("0.00"),
        sa_column=Column(Numeric(18, 2), nullable=False, server_default="0"),
    )
    retencion_certificate_no: Optional[str] = Field(default=None, max_length=60)
    notes: Optional[str] = Field(default=None, sa_column=Column(Text))
    items_json: str
    received_items_json: Optional[str] = Field(default=None, sa_column=Column(Text))
    created_at: NaiveDatetime = Field(
        default_factory=lambda: datetime.now(timezone.utc).replace(tzinfo=None),
        index=True,
    )
    received_at: Optional[NaiveDatetime] = Field(default=None)

    supplier: Optional[Supplier] = Relationship(back_populates="purchase_orders")

    @property
    def payable_amount_usd(self) -> float:
        """已收货形成的应付金额；老数据按已收货订单回退到订单总额。"""
        received = float(self.received_amount_usd or 0.0)
        if received > 0:
            return received
        if self.status == "RECEIVED":
            return float(self.total_amount_usd or 0.0)
        return 0.0


# ══════════════════════════ POS 销售订单 ══════════════════════════
_VENEZUELA_TZ = VENEZUELA_TZ  # 向后兼容别名，新代码请用 VENEZUELA_TZ


class Order(SQLModel, table=True):
    __tablename__ = "orders"
    __table_args__ = (
        Index("ix_orders_status_created", "status", "created_at"),
        Index("ix_orders_due_date", "due_date"),
        Index("ix_orders_client_payment", "client_id", "payment_status"),
        Index("ix_orders_bizdate_terminal", "business_date", "terminal_id"),
        # Pago Móvil 参考号标准化后全库唯一（NULL 不参与唯一约束）。
        # 应用层先查重给出友好错误，唯一索引兜住并发结账的竞态。
        Index(
            "ux_orders_pago_movil_reference_norm",
            "pago_movil_reference_norm",
            unique=True,
            postgresql_where=text("pago_movil_reference_norm IS NOT NULL"),
            sqlite_where=text("pago_movil_reference_norm IS NOT NULL"),
        ),
        {"extend_existing": True}
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    order_no: str = Field(index=True, unique=True, max_length=50)
    client_name: str = Field(max_length=150)
    # 精确指向挂账客户；老订单可能为空，退款时才回退到按姓名匹配
    client_id: Optional[int] = Field(default=None, foreign_key="client.id", index=True)
    # 幂等键：同一 request_id 只会创建一张订单（SQLite 允许多个 NULL）
    request_id: Optional[str] = Field(default=None, unique=True, index=True, max_length=64)
    # 首次请求的 payload 指纹；同键不同 payload 不再回放旧单
    request_fingerprint: Optional[str] = Field(default=None, max_length=64)
    operator: str = Field(max_length=100)
    # 业绩归属：协作挂单出单时记录原录单人（HeldOrder.created_by），钱箱/日结仍看 operator + shift_id。
    salesperson: Optional[str] = Field(default=None, max_length=100, index=True)
    
    # base/tax 均为折后净额；gross/discount 保留折扣前的对照口径。
    gross_amount_usd: float = Field(default=0.0, sa_column_kwargs={"server_default": "0"})
    discount_amount_usd: float = Field(default=0.0, sa_column_kwargs={"server_default": "0"})
    client_discount_percent: float = Field(default=0.0, sa_column_kwargs={"server_default": "0"})
    base_amount_usd: float = Field(default=0.0)
    tax_amount_usd: float = Field(default=0.0)
    igtf_amount_usd: float = Field(default=0.0)
    
    total_usd: float
    total_bs: float
    bcv_rate: float
    payment_method: str = Field(max_length=50)
    # 销售模式：detal=零售现结；mayor=批发（可赊账/账期）。
    sale_mode: str = Field(
        default="detal", max_length=20, index=True,
        sa_column_kwargs={"server_default": "detal"},
    )
    # 操作台/台账归属：detal=Detal，mayor=Mayor，fiscal=Facturación。
    # 与 sale_mode 分开，保证税控单仍按零售价格/库存口径计算，但历史与 Cierre 可独立。
    sales_channel: str = Field(
        default="detal", max_length=20, index=True,
        sa_column_kwargs={"server_default": "detal"},
    )
    # 单据性质：INTERNAL_SALE=内部销售单（默认）；FISCAL_INVOICE=税控正单。
    # 内部单后补正单时，这里不改写，避免历史销售被重新归类。
    document_kind: str = Field(
        default="INTERNAL_SALE", max_length=20, index=True,
        sa_column_kwargs={"server_default": "INTERNAL_SALE"},
    )
    # 开票状态：NOT_REQUIRED / PENDING / INVOICED / INVOICED_LATER
    billing_status: str = Field(
        default="NOT_REQUIRED", max_length=20, index=True,
        sa_column_kwargs={"server_default": "NOT_REQUIRED"},
    )
    payment_reference: Optional[str] = Field(default=None, max_length=150)
    # Pago Móvil 专用：标准化参考号（去空格/连字符并大写）用于防重；原始参考号仍存 payment_reference。
    pago_movil_reference_norm: Optional[str] = Field(default=None, max_length=64)
    pago_movil_amount_bs: float = Field(default=0.0, sa_column_kwargs={"server_default": "0.0"})
    # 人工核验（非银行接口）：收银员确认后记录核验人/时间。
    pago_movil_verified: bool = Field(default=False, sa_column_kwargs={"server_default": "false"})
    pago_movil_verified_by: Optional[str] = Field(default=None, max_length=100)
    pago_movil_verified_at: Optional[NaiveDatetime] = Field(default=None)
    # 自定义支付渠道（Cashea 等）在结账时的名称快照：{"custom_3": "Cashea"}，
    # 渠道停用/改名后历史单据和小票仍显示成交时的名称。
    custom_payment_labels: Optional[str] = Field(default=None, sa_column=Column(Text))
    payment_splits: Optional[str] = Field(default=None) # 🌟 新增：存 JSON 格式的混合支付明细
    status: str = Field(default="COMPLETED", max_length=30)
    paid_at_sale_usd: float = Field(default=0.0)
    paid_amount_usd: float = Field(default=0.0, sa_column_kwargs={"server_default": "0.0"})
    # 现金找零（客户实付 - 应收），入账仍按 Order.total_usd
    change_usd: float = Field(default=0.0, sa_column_kwargs={"server_default": "0.0"})
    payment_status: str = Field(default="PAID", max_length=30, sa_column_kwargs={"server_default": "PAID"})
    due_date: Optional[NaiveDatetime] = Field(default=None)
    # ── 批发单据（POS 现结单为 None）──────────────────────────────
    payment_terms_days: Optional[int] = Field(default=None)   # 本单账期，覆盖客户档案
    delivery_date: Optional[date] = Field(default=None)       # 约定送货日
    delivery_address: Optional[str] = Field(default=None, sa_column=Column(Text))     # 送货地址
    client_ref: Optional[str] = Field(default=None, max_length=100)  # 客户订单号/PO
    client_rif: Optional[str] = Field(default=None, max_length=50)  # 税控发票客户 RIF
    # 手工改价审批：整单所有手工价由同一位管理员一次性确认。
    has_manual_price: bool = Field(default=False, sa_column_kwargs={"server_default": "false"})
    manual_price_approved_by: Optional[str] = Field(default=None, max_length=100)
    manual_price_reason: Optional[str] = Field(default=None, max_length=300)
    created_at: NaiveDatetime = Field(
        default_factory=lambda: datetime.now(_VENEZUELA_TZ).replace(tzinfo=None)
    )
    # 班次归属。旧单/导入单为空，班次汇总仍按时间窗口兜底。
    # 班次只管现金：不涉现金的单不挂 shift_id，但一定有 terminal_id 与 business_date。
    shift_id: Optional[int] = Field(default=None, foreign_key="cashregistersession.id", index=True)
    # 交易归属三件套之二：终端 + 营业日。
    # 终端号来自请求头 X-Terminal-Id（旧客户端为空串，等同单终端）；
    # business_date 是委内瑞拉时区的营业日，历史数据由迁移按 created_at 回填。
    terminal_id: str = Field(default="", max_length=64, index=True)
    business_date: str = Field(default="", max_length=10, index=True)
    # 多店归属：交易门店、核算账套、扣库仓（开单时落库，退货回原仓）。
    store_id: Optional[int] = Field(default=None, index=True)
    ledger_id: Optional[int] = Field(default=None, index=True)
    warehouse_id: Optional[int] = Field(default=None, index=True)

    items: List["OrderItem"] = Relationship(
        back_populates="order",
        sa_relationship_kwargs={"cascade": "all, delete-orphan"},
    )


class OrderRefundRecord(SQLModel, table=True):
    __tablename__ = "order_refund_records"
    __table_args__ = (
        Index("ix_order_refund_records_order_id", "order_id"),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    order_id: int = Field(foreign_key="orders.id")
    client_id: Optional[int] = Field(default=None, foreign_key="client.id", index=True)
    refund_amount_usd: float
    returned_paid_usd: float
    reversed_debt_usd: float
    # 实际退款渠道快照；为空时按原订单支付渠道兜底（兼容旧数据）
    refund_method: Optional[str] = Field(default=None, max_length=50)
    refund_reference: Optional[str] = Field(default=None, max_length=100)
    refund_bcv_rate: Optional[float] = Field(default=None)
    created_at: NaiveDatetime = Field(
        default_factory=lambda: datetime.now(_VENEZUELA_TZ).replace(tzinfo=None),
        index=True,
    )
    created_by: str = Field(max_length=100)
    shift_id: Optional[int] = Field(default=None, foreign_key="cashregistersession.id", index=True)


class OrderRefundLine(SQLModel, table=True):
    """一次退款里按订单行拆出的明细，用于部分退货的库存和金额追踪。"""

    __tablename__ = "order_refund_lines"
    __table_args__ = {"extend_existing": True}

    id: Optional[int] = Field(default=None, primary_key=True)
    refund_id: int = Field(foreign_key="order_refund_records.id", index=True)
    order_item_id: int = Field(foreign_key="order_items.id", index=True)
    code: str = Field(max_length=100)
    name: str = Field(max_length=150)
    quantity: Decimal = Field(max_digits=14, decimal_places=4)
    base_quantity: Decimal = Field(max_digits=14, decimal_places=4)
    amount_usd: float

    @field_serializer("quantity", "base_quantity", when_used="json")
    def _serialize_refund_qty(self, value: Decimal | None):
        return float(value) if value is not None else None


class OrderItem(SQLModel, table=True):
    __tablename__ = "order_items"
    __table_args__ = (
        Index("ix_order_items_order_id", "order_id"),
        {"extend_existing": True}
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    order_id: int = Field(foreign_key="orders.id")
    part_id: Optional[int] = Field(default=None, foreign_key="products.id", index=True)
    code: str = Field(max_length=100)
    name: str = Field(max_length=150)
    quantity: Decimal = Field(max_digits=14, decimal_places=4)
    # price_usd/subtotal_usd 为折后净额；list_price/gross/discount 为折扣前快照。
    price_usd: float
    subtotal_usd: float
    # 目录价快照：手工改价时 list_price 已不等于目录价，必须单独记录。
    catalog_price_usd: float = Field(default=0.0, sa_column_kwargs={"server_default": "0"})
    is_price_override: bool = Field(default=False, sa_column_kwargs={"server_default": "false"})
    list_price_usd: float = Field(default=0.0, sa_column_kwargs={"server_default": "0"})
    gross_subtotal_usd: float = Field(default=0.0, sa_column_kwargs={"server_default": "0"})
    discount_percent: float = Field(default=0.0, sa_column_kwargs={"server_default": "0"})
    discount_amount_usd: float = Field(default=0.0, sa_column_kwargs={"server_default": "0"})
    
    # 🌟 新增：卖出那一刻的商品真实成本快照
    cost_price_usd: float = Field(default=0.0) 

    tax_rate: float = Field(default=0.16)
    base_subtotal_usd: float = Field(default=0.0)
    tax_subtotal_usd: float = Field(default=0.0)

    # 🌟 大段3.A：多单位支持
    # unit_code: 销售单位；None = 主单位，见 fmcg_product_unit
    # base_quantity: 实际扣库存的 base 单位数量；老订单恒等于 quantity
    unit_code: Optional[str] = Field(default=None, max_length=32)
    base_quantity: Decimal = Field(default=Decimal("0"), max_digits=14, decimal_places=4)
    # 部分退货累计快照；按行数量与 base 数量双重扣减，避免重复退。
    refunded_quantity: Decimal = Field(default=Decimal("0"), max_digits=14, decimal_places=4, sa_column_kwargs={"server_default": "0"})
    refunded_base_quantity: Decimal = Field(default=Decimal("0"), max_digits=14, decimal_places=4, sa_column_kwargs={"server_default": "0"})
    refunded_amount_usd: float = Field(default=0.0, sa_column_kwargs={"server_default": "0"})

    # 成交时实际使用的价格档：Normal / Mayor 1 / Mayor 2 / Mayor 3
    price_tier: Optional[str] = Field(default=None, max_length=32)

    @field_serializer(
        "quantity", "base_quantity", "refunded_quantity",
        "refunded_base_quantity", when_used="json",
    )
    def _serialize_order_item_qty(self, value: Decimal | None):
        return float(value) if value is not None else None

    order: Optional[Order] = Relationship(back_populates="items")


# ══════════════════════════ 报价单 ══════════════════════════
class QuotationRecord(SQLModel, table=True):
    __tablename__ = "quotationrecord"

    id: Optional[int] = Field(default=None, primary_key=True)
    quotation_no: str = Field(index=True)
    client_id: Optional[int] = Field(default=None) # 🌟 恢复客户ID
    client_name: str
    operator: Optional[str] = Field(default=None, max_length=100)
    total_usd: float
    total_bs: float
    bcv_rate: float
    gross_total_usd: float = Field(default=0.0, sa_column_kwargs={"server_default": "0"})
    discount_amount_usd: float = Field(default=0.0, sa_column_kwargs={"server_default": "0"})
    client_discount_percent: float = Field(default=0.0, sa_column_kwargs={"server_default": "0"})
    lang: str
    items_json: str
    timestamp: NaiveDatetime = Field(default_factory=lambda: datetime.now(timezone.utc).replace(tzinfo=None))
    converted_order_id: Optional[int] = Field(default=None)
    converted_at: Optional[NaiveDatetime] = Field(default=None)


# ══════════════════════════ 收银班结 ══════════════════════════
class CashRegisterSession(SQLModel, table=True):
    """收银班次 / Cierre Z。

    status=OPEN 时 closed_at 为空；关班后写入实盘并锁定，不允许再改。
    期初备用金属于钱箱余额的一部分，不应当作“当天净流水”。
    """

    __tablename__ = "cashregistersession"
    __table_args__ = (
        # 一抽屉一人：同一终端上同一收银员只能有一个 OPEN 班次；
        # 不同终端（terminal_id 不同）允许各自独立开班，互不共享钱箱。
        Index(
            "ux_cashregistersession_open",
            "terminal_id",
            "operator",
            "status",
            unique=True,
            postgresql_where=text("status = 'OPEN'"),
            sqlite_where=text("status = 'OPEN'"),
        ),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    store_id: Optional[int] = Field(default=None, index=True)
    ledger_id: Optional[int] = Field(default=None, index=True)
    opened_at: Optional[str] = Field(default=None)
    # 不能用 default_factory：SQLAlchemy 在 INSERT 时把显式 None 当成未赋值，
    # 会回填默认时间，导致 OPEN 班次一出生就带 closed_at（汇总窗口被截断）。
    closed_at: Optional[str] = Field(default=None)
    status: str = Field(default="CLOSED", max_length=20, index=True)
    opened_by: str = Field(default="", max_length=100)
    closed_by: str = Field(default="", max_length=100)
    operator: str = Field(default="Elias")
    terminal_id: str = Field(default="", max_length=64, index=True)
    terminal_label: str = Field(default="", max_length=100)
    bcv_rate_snapshot: float = Field(default=0.0)
    opening_float_usd: float = Field(default=0.0, sa_column_kwargs={"server_default": "0.0"})
    opening_float_bs: float = Field(default=0.0, sa_column_kwargs={"server_default": "0.0"})
    opened_automatically: bool = Field(default=False, sa_column_kwargs={"server_default": "false"})
    opening_float_pending: bool = Field(default=False, sa_column_kwargs={"server_default": "false"})
    # 期初是否由收银员当场点钞确认（False 表示历史自动开班 / 未点钞）
    opening_counted: bool = Field(default=False, sa_column_kwargs={"server_default": "false"})
    # 交班/坏机接管：本班次的期初现金与业务段落来自上一班次（segment_of）
    handover_from_id: Optional[int] = Field(default=None, foreign_key="cashregistersession.id")
    # 关班原因：空=正常关班；TRASPASO=坏机接管/后台强制关班（无 arqueo 的截账段落）
    close_reason: str = Field(default="", max_length=30, sa_column_kwargs={"server_default": ""})
    authorized_by: str = Field(default="", max_length=150)
    difference_reason: str = Field(default="", max_length=500)
    
    total_base_amount_usd: float = Field(default=0.0)
    total_iva_amount_usd: float = Field(default=0.0)
    total_igtf_amount_usd: float = Field(default=0.0)

    system_cash_usd: float = Field(default=0.0)
    system_zelle: float = Field(default=0.0)
    system_pago_movil: float = Field(default=0.0)   # Bs
    system_transfer_bs: float = Field(default=0.0)  # Bs
    system_usdt: float = Field(default=0.0)
    system_card_pos: float = Field(default=0.0)     # Bs
    system_cash_bs: float = Field(default=0.0)      # Bs
    system_biopago: float = Field(default=0.0)      # Bs
    actual_cash_usd: float = Field(default=0.0)
    actual_zelle: float = Field(default=0.0)
    actual_pago_movil: float = Field(default=0.0)   # Bs
    actual_transfer_bs: float = Field(default=0.0)  # Bs
    actual_usdt: float = Field(default=0.0)
    actual_card_pos: float = Field(default=0.0)     # Bs
    actual_cash_bs: float = Field(default=0.0)      # Bs
    actual_biopago: float = Field(default=0.0)      # Bs
    total_revenue_usd: float = Field(default=0.0)
    # 关班时冻结的展示快照（JSON）：summary / scope_summary / receivable_usd / difference_usd。
    # 已关班次的详情、日结、打印全部回读这份快照，关班后单据变动不再让“签过的数字”漂移。
    close_snapshot_json: Optional[str] = Field(default=None, sa_column=Column(Text))
    notes: Optional[str] = Field(default="")


class CashMovement(SQLModel, table=True):
    """班次内现金流动：补充备用金、取现、存安全箱、调整等。

    CASH_IN 增加钱箱，CASH_OUT 减少钱箱；方向不靠金额正负号表达。
    """

    __tablename__ = "cash_movements"

    id: Optional[int] = Field(default=None, primary_key=True)
    shift_id: int = Field(foreign_key="cashregistersession.id", index=True)
    movement_type: str = Field(default="CASH_IN", max_length=20)
    # 现金动作分类：OPENING_FLOAT / WITHDRAWAL / DEPOSIT / CHANGE / ADJUSTMENT / EXPENSE / OTHER
    category: str = Field(default="", max_length=30)
    terminal_id: str = Field(default="", max_length=64)
    authorized_by: str = Field(default="", max_length=150)
    amount: float = Field(default=0.0)
    currency: str = Field(default="USD", max_length=10)
    exchange_rate: float = Field(default=0.0)
    reference: str = Field(default="", max_length=150)
    notes: str = Field(default="", max_length=500)
    created_by: str = Field(default="", max_length=100)
    created_at: NaiveDatetime = Field(default_factory=lambda: datetime.now(timezone.utc).replace(tzinfo=None))


class CashDailySettlement(SQLModel, table=True):
    """日终对账：每终端每个营业日一行（build.5 启用界面，表先落库）。

    多个钱箱（多终端/多次交班）汇总到同一行，用于“终端日结 vs 系统账”核对。
    """

    __tablename__ = "cash_daily_settlements"
    __table_args__ = (
        UniqueConstraint("business_date", "terminal_id", name="uq_cash_daily_settlement_day"),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    store_id: Optional[int] = Field(default=None, index=True)
    ledger_id: Optional[int] = Field(default=None, index=True)
    business_date: str = Field(default="", max_length=10, index=True)
    terminal_id: str = Field(default="", max_length=64)
    terminal_label: str = Field(default="", max_length=100)
    expected_usd: float = Field(default=0.0)
    expected_bs: float = Field(default=0.0)
    counted_usd: float = Field(default=0.0)
    counted_bs: float = Field(default=0.0)
    difference_usd: float = Field(default=0.0)
    difference_bs: float = Field(default=0.0)
    shift_count: int = Field(default=0)
    first_shift_id: Optional[int] = Field(default=None)
    last_shift_id: Optional[int] = Field(default=None)
    status: str = Field(default="DRAFT", max_length=20)
    confirmed_by: str = Field(default="", max_length=150)
    confirmed_at: Optional[str] = Field(default=None)
    notes: str = Field(default="", max_length=500)
    created_at: NaiveDatetime = Field(default_factory=lambda: datetime.now(timezone.utc).replace(tzinfo=None))


# ══════════════════════════ 收银设备身份 ══════════════════════════
class PosDevice(SQLModel, table=True):
    """一台收银机在服务端的身份。

    浏览器 localStorage 里的终端号会因清缓存/换源而漂移；这里把“设备”
    做成服务端实体：安装实例用稳定 install_id 注册一次，管理员再把它绑定到
    cajaN。请求带 X-Device-Id + X-Install-Id，服务端按指纹校验，避免只改
    URL 参数就冒充别人的终端。
    """

    __tablename__ = "pos_device"
    __table_args__ = (
        Index("ux_pos_device_fingerprint", "fingerprint", unique=True),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    # 服务端签发的设备号（DEV-XXXXXXXXXXXX），不是终端号
    device_id: str = Field(index=True, unique=True, max_length=64)
    # sha256(install_id)，不存原始安装实例值
    fingerprint: str = Field(max_length=128)
    hostname: str = Field(default="", max_length=120)
    # 现场可读名（如“Mostrador 1”）。为空时前端退回 hostname。
    alias: str = Field(default="", max_length=80)
    os_name: str = Field(default="", max_length=80)
    app_version: str = Field(default="", max_length=40)
    store_id: Optional[int] = Field(default=None, index=True)
    # 绑定后的收银终端号（caja1/caja2…）；PENDING 时为空
    register_code: Optional[str] = Field(default=None, index=True, max_length=64)
    status: str = Field(default="PENDING", max_length=20, index=True)
    first_seen_at: str = Field(
        default_factory=lambda: datetime.now(_VENEZUELA_TZ).strftime("%Y-%m-%d %H:%M:%S")
    )
    last_seen_at: str = Field(
        default_factory=lambda: datetime.now(_VENEZUELA_TZ).strftime("%Y-%m-%d %H:%M:%S")
    )
    bound_by: str = Field(default="", max_length=100)
    bound_at: Optional[str] = Field(default=None)
    disabled_at: Optional[str] = Field(default=None)
    # 清缓存/重装后，新设备可申请接管旧设备占用的 caja；管理员批准前
    # 旧设备保持 BOUND，避免任何人都能直接抢走正在使用的收银台。
    recovery_code: Optional[str] = Field(default=None, max_length=64)
    recovery_requested_at: Optional[str] = Field(default=None)
    recovery_requested_by: str = Field(default="", max_length=100)
    notes: str = Field(default="", max_length=500)


# ══════════════════════════ 日常开支 (Gastos) ══════════════════════════
class Expense(SQLModel, table=True):
    __tablename__ = "expenses"
    id: Optional[int] = Field(default=None, primary_key=True)
    store_id: Optional[int] = Field(default=None, index=True)
    ledger_id: Optional[int] = Field(default=None, index=True)
    category: str = Field(index=True, max_length=50)
    description: str = Field(default="", max_length=255)
    amount: float = Field(default=0.0)
    currency: str = Field(default="USD", max_length=10)
    exchange_rate: float = Field(default=1.0)
    payment_method: str = Field(default="Cash_USD", max_length=50)
    receipt_url: str = Field(default="")
    created_by: str = Field(default="Admin", max_length=50)
    # 旧版 Gastos 里按“Nómina / Salarios”等工资分类录入的历史现金支出。
    # 这些记录不是日常费用，财务上归入工资成本，但仍保留原班次现金流水。
    is_payroll_legacy: bool = Field(default=False, index=True)
    shift_id: Optional[int] = Field(default=None, foreign_key="cashregistersession.id", index=True)
    # 业务日期必须用委内瑞拉时区，与 Order.created_at 同源。
    # datetime.now() 是服务器本地时间（CI = UTC），当地 20:00 后会被记成"明天"，
    # 导致前端按"今天"过滤财务报表时查不到刚录入的开支。
    expense_date: str = Field(
        default_factory=lambda: datetime.now(_VENEZUELA_TZ).strftime("%Y-%m-%d"),
        index=True,
    )
    # created_at 用 UTC：这是「录入系统」的时间，用于日结（现金流视角）。
    # 和 expense_date（业务归属日）语义不同，见 docs/ARCHITECTURE.md「时区三口径」（Expense 双字段）。
    created_at: NaiveDatetime = Field(default_factory=lambda: datetime.now(timezone.utc).replace(tzinfo=None))

    # 作废：财务上「这笔不算数」，但记录必须留着。
    # 不用 DELETE —— 删掉之后没法回答「上周那笔 300 刀去哪了」。
    # 所有汇总（班次抽屉、利润、报表）都按 voided_at IS NULL 过滤，
    # 因此作废即回滚；已关班的现金差异不重写，历史签字不篡改。
    voided_at: Optional[NaiveDatetime] = Field(default=None, index=True)
    voided_by: Optional[str] = Field(default=None, max_length=50)
    void_reason: Optional[str] = Field(default=None, max_length=255)


class HeldOrder(SQLModel, table=True):
    __tablename__ = "held_orders"
    __table_args__ = {"extend_existing": True}

    id: Optional[int] = Field(default=None, primary_key=True)
    hold_no: str = Field(index=True)
    client_name: str
    payment_method: str
    sale_mode: str = Field(
        default="detal", max_length=20,
        sa_column_kwargs={"server_default": "detal"},
    )
    # 挂单来源：detal / mayor / fiscal。sale_mode 只保留历史兼容，
    # 新挂单池不再按它隔离；这个字段用于在列表里标明“这单从哪来”。
    sales_channel: str = Field(
        default="detal", max_length=20,
        sa_column_kwargs={"server_default": "detal"},
    )
    # 谁挂的单。全店共享一个池后，至少能追溯来源操作员。
    created_by: str = Field(
        default="", max_length=50,
        sa_column_kwargs={"server_default": ""},
    )
    # 跨终端同单互斥：取回挂单时写入占用者与终端，防止两台收银机同时处理同一张挂单。
    # 锁超过 TTL 自动失效；locked_by 为空表示空闲。
    locked_by: str = Field(
        default="", max_length=50,
        sa_column_kwargs={"server_default": ""},
    )
    locked_terminal: str = Field(
        default="", max_length=64,
        sa_column_kwargs={"server_default": ""},
    )
    locked_at: str = Field(
        default="", max_length=40,
        sa_column_kwargs={"server_default": ""},
    )
    items_json: str
    total_amount: float
    timestamp: str

class SupplierPaymentRecord(SQLModel, table=True):
    __tablename__ = "supplierpaymentrecord"

    id: Optional[int] = Field(default=None, primary_key=True)
    supplier_id: int = Field(foreign_key="suppliers.id", index=True)
    supplier_name: str
    amount_usd: float
    currency: str = Field(default="USD")  # 记录原币种
    original_amount: float = Field(default=0.0)  # 原币金额
    exchange_rate: float = Field(default=1.0)  # 当时的汇率
    payment_method: str
    reference_no: Optional[str] = Field(default="")
    notes: Optional[str] = Field(default="")
    attachment_url: Optional[str] = Field(default=None, max_length=500)
    attachment_name: Optional[str] = Field(default=None, max_length=255)
    allocation_mode: str = Field(default="AUTO", max_length=10)
    exchange_rate_note: Optional[str] = Field(default=None, max_length=255)
    request_id: Optional[str] = Field(default=None, unique=True, index=True, max_length=64)
    created_at: NaiveDatetime = Field(
        default_factory=lambda: datetime.now(timezone.utc).replace(tzinfo=None)
    )
    # 作废/红冲：保留原记录不物理删除，汇总与应付账龄统一按 voided_at IS NULL 过滤。
    # 作废时同一事务内恢复供应商欠款并冲回采购单核销。
    voided_at: Optional[NaiveDatetime] = Field(default=None, index=True)
    voided_by: Optional[str] = Field(default=None, max_length=50)
    void_reason: Optional[str] = Field(default=None, max_length=255)

class OperationRequest(SQLModel, table=True):
    """写操作的幂等记录。

    以 operation + 客户端 request_id 作为主键；同键同请求体直接回放上次结果，
    同键不同请求体则拒绝，避免“重试一次变成做两次”。
    """
    __tablename__ = "operation_requests"
    key: str = Field(primary_key=True, max_length=96)
    operation: str = Field(index=True, max_length=48)
    payload_hash: str = Field(max_length=64)
    result_json: str = Field(default="{}", sa_column=Column(Text, nullable=False))
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc).replace(tzinfo=None),
        sa_column=Column(DateTime, nullable=False),
    )


class PaymentChannel(SQLModel, table=True):
    """自定义支付渠道（Cashea、Zinli、其他本地电子支付）。

    五个内置渠道（Punto de venta / Biopago / Pago Móvil / Efectivo Bs / Efectivo USD）
    保持代码内固定；这里只维护额外的非现金 Bs 渠道。停用后收银台不再展示，
    但历史订单通过 custom_payment_labels 快照保留成交时名称。
    """

    __tablename__ = "payment_channels"
    __table_args__ = (
        Index("uq_payment_channels_builtin_key", "builtin_key", unique=True),
        {"extend_existing": True},
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(max_length=60)
    builtin_key: Optional[str] = Field(default=None, max_length=20)
    currency: str = Field(default="Bs", max_length=8)
    requires_reference: bool = Field(default=False, sa_column_kwargs={"server_default": "false"})
    is_active: bool = Field(default=True, sa_column_kwargs={"server_default": "true"})
    sort_order: int = Field(default=0, sa_column_kwargs={"server_default": "0"})
    created_at: NaiveDatetime = Field(
        default_factory=lambda: datetime.now(_VENEZUELA_TZ).replace(tzinfo=None)
    )
    updated_at: NaiveDatetime = Field(
        default_factory=lambda: datetime.now(_VENEZUELA_TZ).replace(tzinfo=None)
    )


class SystemSettings(SQLModel, table=True):
    __tablename__ = "system_settings"
    
    id: int = Field(default=1, primary_key=True) # 强制单行表
    company_name: str = Field(default="")
    rif: str = Field(default="")
    address: str = Field(default="")
    phone: str = Field(default="")
    issuer_phone: str = Field(default="")
    email: str = Field(default="")
    # 店铺 logo：仅存站内 /uploads/ 路径；为空时 POS 空态回退到店铺名 + RIF。
    logo_url: str = Field(default="", max_length=500)
    bcv_rate: float = Field(default=0.0)
    # 汇率模式：auto = 自动抓官方；manual = 管理员应急覆盖。
    bcv_rate_mode: str = Field(default="auto", max_length=16)
    bcv_rate_source: str = Field(default="seed", max_length=64)
    # 数据库列是 timestamp without time zone；显式用 DateTime，避免 SQLModel
    # 默认 UTCDateTime 要求带时区、写入 naive 业务时间时报 500。
    bcv_rate_updated_at: Optional[datetime] = Field(
        default=None, sa_column=Column(DateTime, nullable=True)
    )
    # 安全阈值（可在“Respaldos > Empresa”中调整，不能写死在前端）
    # refund_approval_* 是历史列：退款实际走管理员密码红线，不再读这两个值。
    # 保留列是为了旧备份可恢复；新前端和 API 已不再暴露。
    refund_approval_amount_usd: float = Field(default=100.0)
    refund_approval_ratio_pct: float = Field(default=30.0)
    purchase_price_alert_pct: float = Field(default=30.0)
    purchase_price_admin_pct: float = Field(default=50.0)
    # 税控功能总开关。关闭时保持旧菜单/旧行为，开启后才出现 Presupuestos / Facturación。
    fiscal_mode_enabled: bool = Field(
        default=True, sa_column_kwargs={"server_default": "true"}
    )
    # 收银管控模式：
    #   strict = 内控（默认）：强开班、强设备绑定、旧日未关班次禁售；
    #   simple = 极简：不强制开班/绑定设备，单据 shift_id 可为空。
    cash_control_mode: str = Field(
        default="strict", max_length=16, sa_column_kwargs={"server_default": "strict"}
    )
    # 客户账期与信用额度总开关：
    #   True（默认）= 按客户档案控制账期与额度（0 = 不限额 / 不强制账期）；
    #   False = 全局放宽，允许挂账且跳过额度与账期限制。
    client_credit_control_enabled: bool = Field(
        default=True, sa_column_kwargs={"server_default": "true"}
    )


class DailyExchangeRate(SQLModel, table=True):
    """每日汇率（BCV 官方锁定 / 管理员手工覆盖）。

    一天一条，记录是谁填的：当天第一次取到官方值后锁定到日切，之后自动刷新
    只作参考、不改这条。收款时默认带出当天价，事后能回答「这笔为什么按这个价成交」。
    """

    __tablename__ = "daily_exchange_rate"
    __table_args__ = (
        UniqueConstraint("rate_date", "kind", name="uq_daily_exchange_rate_date_kind"),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    rate_date: str = Field(index=True, max_length=10)  # 委内瑞拉业务日 YYYY-MM-DD
    kind: str = Field(default="bcv", max_length=16)
    rate: float
    source: str = Field(default="official", max_length=16)
    operator: str = Field(default="", max_length=64)
    created_at: NaiveDatetime = Field(
        default_factory=lambda: datetime.now(timezone.utc).replace(tzinfo=None)
    )
    updated_at: NaiveDatetime = Field(
        default_factory=lambda: datetime.now(timezone.utc).replace(tzinfo=None)
    )


# ══════════════════════════ 工资（Nómina）══════════════════════════
# 一期只做台账：记录期间、员工明细、审批状态与 A4 工资单，不接入付款/关账现金箱。


class Employee(SQLModel, table=True):
    """HR 员工主数据；与登录账号解耦，user_id 仅表示该员工可登录系统。"""

    __tablename__ = "employee"

    id: Optional[int] = Field(default=None, primary_key=True)
    employee_code: str = Field(unique=True, index=True, max_length=40)
    full_name: str = Field(max_length=120)
    id_number: Optional[str] = Field(default=None, index=True, max_length=40)   # Cédula / RIF
    phone: Optional[str] = Field(default=None, max_length=40)
    email: Optional[str] = Field(default=None, max_length=120)
    position: Optional[str] = Field(default=None, max_length=80)
    department: Optional[str] = Field(default=None, max_length=80)
    hire_date: Optional[str] = Field(default=None, max_length=10)               # YYYY-MM-DD（VE 日历日）
    termination_date: Optional[str] = Field(default=None, max_length=10)       # YYYY-MM-DD；离职/结算基准日
    contract_type: Optional[str] = Field(default=None, max_length=20)        # INDEFINITE / FIXED / OTHER
    ivss_registered: bool = Field(default=False)                              # 是否已在 IVSS 登记
    address: Optional[str] = Field(default=None, sa_column=Column(Text))
    emergency_contact_name: Optional[str] = Field(default=None, max_length=120)
    emergency_contact_phone: Optional[str] = Field(default=None, max_length=40)
    status: str = Field(default="ACTIVE", max_length=16)   # ACTIVE / INACTIVE / ON_LEAVE / TERMINATED
    user_id: Optional[int] = Field(default=None, foreign_key="staffuser.id", unique=True, index=True)
    notes: Optional[str] = Field(default=None, sa_column=Column(Text))
    created_at: str = Field(
        default_factory=lambda: datetime.now(_VENEZUELA_TZ).strftime("%Y-%m-%d %H:%M")
    )
    updated_at: str = Field(
        default_factory=lambda: datetime.now(_VENEZUELA_TZ).strftime("%Y-%m-%d %H:%M")
    )
    created_by: Optional[str] = Field(default=None, max_length=120)
    updated_by: Optional[str] = Field(default=None, max_length=120)


class PayrollProfile(SQLModel, table=True):
    """员工薪资档案：新周期只从启用且在有效期内的档案生成快照。"""

    __tablename__ = "payroll_profile"

    id: Optional[int] = Field(default=None, primary_key=True)
    # 兼容旧数据：历史档案仍保留账号指针；新档案以 employee_id 为准。
    staff_id: Optional[int] = Field(default=None, foreign_key="staffuser.id", unique=True, index=True)
    employee_id: Optional[int] = Field(default=None, foreign_key="employee.id", unique=True, index=True)
    salary_type: str = Field(default="MONTHLY", max_length=20)   # MONTHLY / BIWEEKLY / WEEKLY / DAILY / HOURLY
    base_salary: float = Field(default=0.0)                      # 兼容旧口径：按 salary_type 计量的默认金额
    salary_mode: str = Field(default="PERIOD", max_length=16)    # LEGACY_PERIOD / MONTHLY
    monthly_base_ves: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    monthly_base_usd: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    cestaticket_usd: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    foreign_bonus_usd: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    bonus_is_salarial: bool = Field(default=False)
    utilidades_days: int = Field(default=30)
    vacation_days: int = Field(default=15)
    vacation_bonus_days: int = Field(default=15)
    currency: str = Field(default="USD", max_length=8)           # USD / VES
    pay_frequency: str = Field(default="MONTHLY", max_length=20) # MONTHLY / BIWEEKLY / WEEKLY
    payment_method: Optional[str] = Field(default=None, max_length=40)
    bank_name: Optional[str] = Field(default=None, max_length=120)
    bank_account: Optional[str] = Field(default=None, max_length=80)
    account_holder: Optional[str] = Field(default=None, max_length=120)
    is_active: bool = Field(default=True)
    effective_from: Optional[str] = Field(default=None, max_length=10)
    effective_to: Optional[str] = Field(default=None, max_length=10)
    notes: Optional[str] = Field(default=None, sa_column=Column(Text))
    updated_by: Optional[str] = Field(default=None, max_length=120)
    created_at: str = Field(
        default_factory=lambda: datetime.now(_VENEZUELA_TZ).strftime("%Y-%m-%d %H:%M")
    )
    updated_at: str = Field(
        default_factory=lambda: datetime.now(_VENEZUELA_TZ).strftime("%Y-%m-%d %H:%M")
    )


class PayrollProfileVersion(SQLModel, table=True):
    """薪资档案的不可变版本；PayrollProfile 只保留当前默认值。"""

    __tablename__ = "payroll_profile_version"
    __table_args__ = (
        UniqueConstraint("employee_id", "effective_from", name="uq_payroll_profile_version_employee_from"),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    profile_id: Optional[int] = Field(default=None, foreign_key="payroll_profile.id", index=True)
    employee_id: int = Field(foreign_key="employee.id", index=True)
    effective_from: str = Field(index=True, max_length=10)
    effective_to: Optional[str] = Field(default=None, max_length=10)
    salary_mode: str = Field(default="MONTHLY", max_length=16)
    monthly_base_ves: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    monthly_base_usd: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    cestaticket_usd: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    foreign_bonus_usd: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    bonus_is_salarial: bool = Field(default=False)
    utilidades_days: int = Field(default=30)
    vacation_days: int = Field(default=15)
    vacation_bonus_days: int = Field(default=15)
    notes: Optional[str] = Field(default=None, sa_column=Column(Text))
    created_by: Optional[str] = Field(default=None, max_length=120)
    created_at: str = Field(
        default_factory=lambda: datetime.now(_VENEZUELA_TZ).strftime("%Y-%m-%d %H:%M")
    )


class PayrollPeriod(SQLModel, table=True):
    __tablename__ = "payroll_period"
    __table_args__ = (
        UniqueConstraint(
            "period_start",
            "period_end",
            "period_type",
            name="uq_payroll_period_range_type",
        ),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    period_start: str = Field(index=True, max_length=10)   # YYYY-MM-DD（VE 业务日）
    period_end: str = Field(max_length=10)
    period_type: str = Field(default="REGULAR", max_length=16)  # REGULAR / UTILIDADES / VACACIONES / LIQUIDACION
    calculation_mode: str = Field(default="LEGACY", max_length=16)  # LEGACY / VE_LEGAL
    status: str = Field(default="DRAFT")                   # DRAFT / APPROVED / PAID
    note: Optional[str] = Field(default=None, sa_column=Column(Text))
    bcv_rate: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    internal_rate: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    minimum_wage_ves: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    rule_snapshot_json: Optional[str] = Field(default=None, sa_column=Column(Text))
    created_at: str = Field(
        default_factory=lambda: datetime.now(_VENEZUELA_TZ).strftime("%Y-%m-%d %H:%M")
    )
    created_by: Optional[str] = Field(default=None, max_length=120)
    approved_by: Optional[str] = Field(default=None, max_length=120)
    approved_at: Optional[str] = Field(default=None, max_length=20)
    paid_at: Optional[str] = Field(default=None, max_length=20)
    reopen_count: int = Field(default=0)
    reopen_reason: Optional[str] = Field(default=None, sa_column=Column(Text))
    reopened_by: Optional[str] = Field(default=None, max_length=120)
    reopened_at: Optional[str] = Field(default=None, max_length=20)
    # 建期时锁定本期的法定概念快照；之后改概念不影响已建周期。
    concept_snapshot_json: Optional[str] = Field(default=None, sa_column=Column(Text))
    # 审批即按权责发生制过账工资成本，付款只做结算。
    cost_status: str = Field(default="NONE", max_length=12)  # NONE / POSTED / REVERSED
    cost_total_usd: float = Field(default=0.0)
    cost_total_ves: float = Field(default=0.0)
    cost_posted_at: Optional[str] = Field(default=None, max_length=20)
    cost_posted_by: Optional[str] = Field(default=None, max_length=120)


class PayrollItem(SQLModel, table=True):
    __tablename__ = "payroll_item"

    id: Optional[int] = Field(default=None, primary_key=True)
    period_id: int = Field(foreign_key="payroll_period.id", index=True)
    employee_id: Optional[int] = Field(default=None, foreign_key="employee.id", index=True)
    employee_code: Optional[str] = Field(default=None, index=True, max_length=40)
    employee_name: Optional[str] = Field(default=None, max_length=120)
    # 兼容旧快照：staff_* 继续保存历史展示值，新周期由 employee_* 生成。
    staff_id: Optional[int] = Field(default=None, index=True)
    staff_username: str = Field(index=True, max_length=120)
    staff_full_name: Optional[str] = Field(default=None, max_length=120)
    salary_profile_id: Optional[int] = Field(default=None, index=True)
    salary_type: str = Field(default="MONTHLY", max_length=20)
    pay_frequency: str = Field(default="MONTHLY", max_length=20)
    profile_base_salary: float = Field(default=0.0)
    snapshot_at: Optional[str] = Field(default=None, max_length=20)
    base_salary: float = Field(default=0.0)
    bonus: float = Field(default=0.0)
    # deductions 是员工扣款合计（法定概念 + 手工其他扣款）。
    deductions: float = Field(default=0.0)
    manual_deductions: float = Field(default=0.0)
    gross_salary: float = Field(default=0.0)
    employer_contributions: float = Field(default=0.0)
    total_cost: float = Field(default=0.0)
    net_salary: float = Field(default=0.0)
    currency: str = Field(default="USD", max_length=8)      # USD / VES（旧口径）
    normal_base_ves: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    integral_base_ves: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    ivss_weeks: int = Field(default=0)
    net_ves: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    net_usd: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    # VE 双币付款分别累计；paid_amount 继续保留给旧单币种/旧数据。
    paid_ves: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    paid_usd: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    # 预支抵扣单独列示，不进法定扣款 deductions，避免被误认为 IVSS/RPE/FAOV。
    advance_deduction_ves: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    advance_deduction_usd: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    employer_cost_ves: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    internal_cost_ves: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    calculation_snapshot_json: Optional[str] = Field(default=None, sa_column=Column(Text))
    bcv_rate: float = Field(default=0.0)                    # 发放日 BCV 快照
    payment_method: Optional[str] = Field(default=None, max_length=40)
    payment_status: str = Field(default="UNPAID", max_length=12)  # UNPAID / PARTIAL / PAID
    paid_amount: float = Field(default=0.0)
    paid_at: Optional[str] = Field(default=None, max_length=20)
    paid_by: Optional[str] = Field(default=None, max_length=120)
    payment_reference: Optional[str] = Field(default=None, max_length=120)
    notes: Optional[str] = Field(default=None, sa_column=Column(Text))


class PayrollParameter(SQLModel, table=True):
    """生效日版本化的法定参数；工资期只引用快照，不引用可变现值。"""

    __tablename__ = "payroll_parameter"
    __table_args__ = (
        UniqueConstraint("code", "effective_from", "version", name="uq_payroll_parameter_code_from_version"),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    code: str = Field(index=True, max_length=40)
    name: str = Field(max_length=120)
    category: str = Field(default="LEGAL", max_length=24)  # MIN_WAGE / IVSS / RPE / FAOV / INCES / PENSION / CESTATICKET / LOPCYMAT / ISLR
    value: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    unit: str = Field(default="PERCENT", max_length=16)     # PERCENT / VES / USD / MULTIPLIER / DAYS
    currency: str = Field(default="VES", max_length=8)
    effective_from: str = Field(index=True, max_length=10)
    effective_to: Optional[str] = Field(default=None, max_length=10)
    version: str = Field(default="1", max_length=40)
    status: str = Field(default="DRAFT", max_length=12)      # DRAFT / ACTIVE / SUPERSEDED
    legal_ref: Optional[str] = Field(default=None, max_length=200)
    source_url: Optional[str] = Field(default=None, max_length=300)
    notes: Optional[str] = Field(default=None, sa_column=Column(Text))
    created_by: Optional[str] = Field(default=None, max_length=120)
    approved_by: Optional[str] = Field(default=None, max_length=120)
    created_at: str = Field(
        default_factory=lambda: datetime.now(_VENEZUELA_TZ).strftime("%Y-%m-%d %H:%M")
    )
    updated_at: str = Field(
        default_factory=lambda: datetime.now(_VENEZUELA_TZ).strftime("%Y-%m-%d %H:%M")
    )


class PayrollConcept(SQLModel, table=True):
    """可配置的工资法定概念：员工扣款或雇主成本。"""

    __tablename__ = "payroll_concept"

    id: Optional[int] = Field(default=None, primary_key=True)
    code: str = Field(unique=True, index=True, max_length=40)
    name: str = Field(max_length=120)
    kind: str = Field(default="EMPLOYEE_DEDUCTION", max_length=24)  # EMPLOYEE_DEDUCTION / EMPLOYER_CONTRIBUTION
    calculation: str = Field(default="PERCENT", max_length=12)      # PERCENT / FIXED
    base_type: str = Field(default="GROSS", max_length=20)          # 旧口径：GROSS / BASE_SALARY
    calc_base: str = Field(default="GROSS", max_length=24)          # NORMAL / INTEGRAL / UTILIDADES / TOTAL_REMUNERATION / NON_SALARY
    periodicity: str = Field(default="PER_PAYROLL", max_length=16)  # WEEKLY / MONTHLY / QUARTERLY / ANNUAL / PER_PAYROLL
    value: float = Field(default=0.0)                                # 百分比或固定金额
    cap_amount: float = Field(default=0.0)                          # 计费上限，0 = 不封顶
    cap_min_wages: float = Field(default=0.0, sa_column=Column(Numeric(18, 4), nullable=False, server_default="0"))
    currency: Optional[str] = Field(default=None, max_length=8)
    legal_ref: Optional[str] = Field(default=None, max_length=200)
    is_active: bool = Field(default=True)
    effective_from: Optional[str] = Field(default=None, max_length=10)
    effective_to: Optional[str] = Field(default=None, max_length=10)
    notes: Optional[str] = Field(default=None, sa_column=Column(Text))
    updated_by: Optional[str] = Field(default=None, max_length=120)
    created_at: str = Field(
        default_factory=lambda: datetime.now(_VENEZUELA_TZ).strftime("%Y-%m-%d %H:%M")
    )
    updated_at: str = Field(
        default_factory=lambda: datetime.now(_VENEZUELA_TZ).strftime("%Y-%m-%d %H:%M")
    )


class PayrollItemDetail(SQLModel, table=True):
    """员工明细上的概念计算快照，保留费率、基数与金额，便于审计。"""

    __tablename__ = "payroll_item_detail"

    id: Optional[int] = Field(default=None, primary_key=True)
    item_id: int = Field(foreign_key="payroll_item.id", index=True)
    concept_id: Optional[int] = Field(default=None, foreign_key="payroll_concept.id", index=True)
    concept_code: str = Field(max_length=40)
    concept_name: str = Field(max_length=120)
    kind: str = Field(max_length=24)
    calculation: str = Field(default="PERCENT", max_length=12)
    base_type: str = Field(default="GROSS", max_length=20)
    calc_base: str = Field(default="GROSS", max_length=24)
    rule_version: Optional[str] = Field(default=None, max_length=80)
    legal_ref: Optional[str] = Field(default=None, max_length=200)
    weeks: int = Field(default=0)
    rate: float = Field(default=0.0)
    base_normal_ves: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    base_integral_ves: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    base_amount: float = Field(default=0.0)
    amount: float = Field(default=0.0)
    amount_ves: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    amount_usd: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    currency: str = Field(default="USD", max_length=8)
    created_at: str = Field(
        default_factory=lambda: datetime.now(_VENEZUELA_TZ).strftime("%Y-%m-%d %H:%M")
    )


class PayrollItemComponent(SQLModel, table=True):
    """工资单收入/扣款/雇主成本的原始组件；非工资奖金与工资在源头分开。"""

    __tablename__ = "payroll_item_component"
    __table_args__ = (
        UniqueConstraint("item_id", "code", "kind", name="uq_payroll_item_component_item_code_kind"),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    item_id: int = Field(foreign_key="payroll_item.id", index=True)
    code: str = Field(max_length=40)
    name: str = Field(max_length=120)
    kind: str = Field(default="EARNING", max_length=24)  # EARNING / DEDUCTION / EMPLOYER_CONTRIBUTION
    amount_original: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    currency: str = Field(default="VES", max_length=8)
    bcv_rate: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    amount_ves: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    amount_usd: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    is_salary: bool = Field(default=True)
    affects_normal: bool = Field(default=False)
    affects_integral: bool = Field(default=False)
    affects_ivss: bool = Field(default=False)
    affects_rpe: bool = Field(default=False)
    affects_faov: bool = Field(default=False)
    affects_inces: bool = Field(default=False)
    affects_prestaciones: bool = Field(default=False)
    affects_pension: bool = Field(default=False)
    legal_ref: Optional[str] = Field(default=None, max_length=200)
    source: Optional[str] = Field(default=None, max_length=120)
    created_at: str = Field(
        default_factory=lambda: datetime.now(_VENEZUELA_TZ).strftime("%Y-%m-%d %H:%M")
    )


class PayrollCost(SQLModel, table=True):
    """权责发生制工资成本过账；重开时旧记录 REVERSED，再审批生成新版本。"""

    __tablename__ = "payroll_cost"

    id: Optional[int] = Field(default=None, primary_key=True)
    period_id: int = Field(foreign_key="payroll_period.id", index=True)
    version: int = Field(default=1)
    status: str = Field(default="POSTED", max_length=12)  # POSTED / REVERSED
    gross_salary_usd: float = Field(default=0.0)
    bonus_usd: float = Field(default=0.0)
    employee_deductions_usd: float = Field(default=0.0)
    employer_contributions_usd: float = Field(default=0.0)
    net_payable_usd: float = Field(default=0.0)
    total_cost_usd: float = Field(default=0.0)
    total_cost_ves: float = Field(default=0.0)
    bcv_rate: float = Field(default=0.0)
    posted_at: str = Field(default_factory=lambda: datetime.now(_VENEZUELA_TZ).strftime("%Y-%m-%d %H:%M"))
    posted_by: Optional[str] = Field(default=None, max_length=120)
    reversed_at: Optional[str] = Field(default=None, max_length=20)
    reversed_by: Optional[str] = Field(default=None, max_length=120)
    reversal_reason: Optional[str] = Field(default=None, sa_column=Column(Text))


class PayrollAdvance(SQLModel, table=True):
    """员工预支/借支台账；付款时从 POS 现金箱出款，工资期按币种抵扣。"""

    __tablename__ = "payroll_advance"

    id: Optional[int] = Field(default=None, primary_key=True)
    employee_id: int = Field(foreign_key="employee.id", index=True)
    employee_code: Optional[str] = Field(default=None, max_length=40)
    employee_name: Optional[str] = Field(default=None, max_length=120)
    advance_date: str = Field(index=True, max_length=10)
    currency: str = Field(default="VES", max_length=8)
    amount: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    bcv_rate: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    amount_ves: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    amount_usd: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    deducted_amount: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    status: str = Field(default="OPEN", max_length=12)  # OPEN / PARTIAL / APPLIED / VOID
    source: str = Field(default="MANUAL", max_length=20)  # MANUAL / POS_CASH
    payment_method: Optional[str] = Field(default=None, max_length=40)
    shift_id: Optional[int] = Field(default=None, foreign_key="cashregistersession.id", index=True)
    affects_cash: bool = Field(default=False)
    reference: Optional[str] = Field(default=None, max_length=120)
    notes: Optional[str] = Field(default=None, sa_column=Column(Text))
    created_by: Optional[str] = Field(default=None, max_length=120)
    voided_at: Optional[str] = Field(default=None, max_length=20)
    voided_by: Optional[str] = Field(default=None, max_length=120)
    void_reason: Optional[str] = Field(default=None, max_length=2000)
    created_at: str = Field(
        default_factory=lambda: datetime.now(_VENEZUELA_TZ).strftime("%Y-%m-%d %H:%M")
    )
    updated_at: str = Field(
        default_factory=lambda: datetime.now(_VENEZUELA_TZ).strftime("%Y-%m-%d %H:%M")
    )


class PayrollAdvanceApplication(SQLModel, table=True):
    """预支在某个工资单上的抵扣流水；保留原币金额和双币折算。"""

    __tablename__ = "payroll_advance_application"
    __table_args__ = (
        UniqueConstraint("advance_id", "payroll_item_id", name="uq_payroll_advance_application_advance_item"),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    advance_id: int = Field(foreign_key="payroll_advance.id", index=True)
    payroll_item_id: int = Field(foreign_key="payroll_item.id", index=True)
    period_id: int = Field(foreign_key="payroll_period.id", index=True)
    employee_id: int = Field(foreign_key="employee.id", index=True)
    currency: str = Field(default="VES", max_length=8)
    amount: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    amount_ves: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    amount_usd: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    bcv_rate: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    applied_at: str = Field(
        default_factory=lambda: datetime.now(_VENEZUELA_TZ).strftime("%Y-%m-%d %H:%M")
    )
    applied_by: Optional[str] = Field(default=None, max_length=120)


class PayrollBenefitLedger(SQLModel, table=True):
    """法定福利台账：目前只登记 prestaciones 的季度计提，不做银行打款。"""

    __tablename__ = "payroll_benefit_ledger"
    __table_args__ = (
        UniqueConstraint(
            "employee_id", "benefit_type", "period_start", "period_end",
            name="uq_payroll_benefit_employee_type_period",
        ),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    employee_id: int = Field(foreign_key="employee.id", index=True)
    employee_code: Optional[str] = Field(default=None, max_length=40)
    employee_name: Optional[str] = Field(default=None, max_length=120)
    benefit_type: str = Field(default="PRESTACIONES", max_length=24)
    period_start: str = Field(index=True, max_length=10)
    period_end: str = Field(max_length=10)
    deposit_date: Optional[str] = Field(default=None, max_length=10)
    days: int = Field(default=15)
    monthly_normal_ves: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    integral_daily_ves: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    amount_ves: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    status: str = Field(default="ACCRUED", max_length=12)  # ACCRUED / PAID / CANCELLED
    reference: Optional[str] = Field(default=None, max_length=120)
    notes: Optional[str] = Field(default=None, sa_column=Column(Text))
    created_by: Optional[str] = Field(default=None, max_length=120)
    created_at: str = Field(
        default_factory=lambda: datetime.now(_VENEZUELA_TZ).strftime("%Y-%m-%d %H:%M")
    )


class PayrollSettlement(SQLModel, table=True):
    """离职结算单：只保存计算结果与审批状态，不直接生成付款流水。"""

    __tablename__ = "payroll_settlement"

    id: Optional[int] = Field(default=None, primary_key=True)
    employee_id: int = Field(foreign_key="employee.id", index=True)
    employee_code: Optional[str] = Field(default=None, max_length=40)
    employee_name: Optional[str] = Field(default=None, max_length=120)
    termination_date: str = Field(index=True, max_length=10)
    reason: str = Field(default="RENUNCIA", max_length=32)
    years_of_service: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    monthly_normal_ves: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    bcv_rate: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    vacation_days: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    vacation_amount_ves: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    vacation_bonus_days: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    vacation_bonus_amount_ves: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    utilidades_days: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    utilidades_amount_ves: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    pending_salary_ves: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    other_income_ves: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    prestaciones_ledger_ves: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    prestaciones_statutory_ves: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    prestaciones_payable_ves: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    advances_ves: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    other_deductions_ves: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    total_ves: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    paid_ves: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    paid_usd: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    paid_equiv_ves: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    status: str = Field(default="DRAFT", max_length=12)  # DRAFT / CONFIRMED / PAID / VOID
    calculation_snapshot_json: Optional[str] = Field(default=None, sa_column=Column(Text))
    notes: Optional[str] = Field(default=None, sa_column=Column(Text))
    created_by: Optional[str] = Field(default=None, max_length=120)
    approved_by: Optional[str] = Field(default=None, max_length=120)
    approved_at: Optional[str] = Field(default=None, max_length=20)
    paid_at: Optional[str] = Field(default=None, max_length=20)
    paid_by: Optional[str] = Field(default=None, max_length=120)
    void_reason: Optional[str] = Field(default=None, sa_column=Column(Text))
    voided_by: Optional[str] = Field(default=None, max_length=120)
    voided_at: Optional[str] = Field(default=None, max_length=20)
    created_at: str = Field(
        default_factory=lambda: datetime.now(_VENEZUELA_TZ).strftime("%Y-%m-%d %H:%M")
    )
    updated_at: str = Field(
        default_factory=lambda: datetime.now(_VENEZUELA_TZ).strftime("%Y-%m-%d %H:%M")
    )


class PayrollSettlementPayment(SQLModel, table=True):
    """离职结算的实际付款流水；支持 VES/USD 分次付款，现金付款关联班次。"""

    __tablename__ = "payroll_settlement_payment"

    id: Optional[int] = Field(default=None, primary_key=True)
    settlement_id: int = Field(foreign_key="payroll_settlement.id", index=True)
    employee_id: int = Field(foreign_key="employee.id", index=True)
    amount: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    currency: str = Field(default="VES", max_length=8)
    amount_ves: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    amount_usd: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    bcv_rate: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    payment_method: str = Field(max_length=40)
    reference: Optional[str] = Field(default=None, max_length=120)
    shift_id: Optional[int] = Field(default=None, foreign_key="cashregistersession.id", index=True)
    affects_cash: bool = Field(default=False)
    status: str = Field(default="ACTIVE", max_length=12)  # ACTIVE / REVERSED
    paid_at: str = Field(max_length=20)
    paid_by: Optional[str] = Field(default=None, max_length=120)
    reversed_at: Optional[str] = Field(default=None, max_length=20)
    reversed_by: Optional[str] = Field(default=None, max_length=120)
    reversal_reason: Optional[str] = Field(default=None, max_length=2000)


class PayrollPayslipIssue(SQLModel, table=True):
    """工资条发放/补打审计：每次下载生成一条，记录份数、操作人和 PDF 指纹。"""

    __tablename__ = "payroll_payslip_issue"

    id: Optional[int] = Field(default=None, primary_key=True)
    period_id: int = Field(foreign_key="payroll_period.id", index=True)
    item_id: int = Field(foreign_key="payroll_item.id", index=True)
    employee_id: Optional[int] = Field(default=None, foreign_key="employee.id", index=True)
    employee_code: str = Field(default="", max_length=40)
    doc_no: str = Field(max_length=80)
    copy_no: int = Field(default=1)
    issued_at: str = Field(max_length=20)
    issued_by: Optional[str] = Field(default=None, max_length=120)
    pdf_sha256: str = Field(default="", max_length=64)
    template_version: str = Field(default="A4_2UP_V1", max_length=24)


class PayrollBankExport(SQLModel, table=True):
    """银行付款 TXT 导出审计：记录每次导出的币种、笔数、合计和文件指纹。"""

    __tablename__ = "payroll_bank_export"

    id: Optional[int] = Field(default=None, primary_key=True)
    period_id: int = Field(foreign_key="payroll_period.id", index=True)
    currency: str = Field(default="VES", max_length=8)
    filename: str = Field(max_length=160)
    sha256: str = Field(default="", max_length=64)
    row_count: int = Field(default=0)
    total_amount: float = Field(default=0.0, sa_column=Column(Numeric(24, 6), nullable=False, server_default="0"))
    exported_at: str = Field(max_length=20)
    exported_by: Optional[str] = Field(default=None, max_length=120)


class PayrollPayment(SQLModel, table=True):
    """实际付款流水：现金付款关联班次并进入现金箱，银行付款只进银行渠道。"""

    __tablename__ = "payroll_payment"

    id: Optional[int] = Field(default=None, primary_key=True)
    period_id: int = Field(foreign_key="payroll_period.id", index=True)
    item_id: int = Field(foreign_key="payroll_item.id", index=True)
    employee_id: Optional[int] = Field(default=None, foreign_key="employee.id", index=True)
    staff_id: Optional[int] = Field(default=None, index=True)
    staff_username: str = Field(max_length=120)
    amount: float = Field(default=0.0)
    currency: str = Field(default="USD", max_length=8)
    amount_usd: float = Field(default=0.0)
    bcv_rate: float = Field(default=0.0)
    payment_method: str = Field(max_length=40)
    reference: Optional[str] = Field(default=None, max_length=120)
    shift_id: Optional[int] = Field(default=None, foreign_key="cashregistersession.id", index=True)
    affects_cash: bool = Field(default=False)
    status: str = Field(default="ACTIVE", max_length=12)  # ACTIVE / REVERSED
    paid_at: str = Field(default_factory=lambda: datetime.now(_VENEZUELA_TZ).strftime("%Y-%m-%d %H:%M"))
    paid_by: Optional[str] = Field(default=None, max_length=120)
    reversed_at: Optional[str] = Field(default=None, max_length=20)
    reversed_by: Optional[str] = Field(default=None, max_length=120)
    reversal_reason: Optional[str] = Field(default=None, max_length=2000)
    # UTC naive，用于日结/班次的时间窗口。
    created_at: NaiveDatetime = Field(default_factory=lambda: datetime.now(timezone.utc).replace(tzinfo=None))


__all__ = [
    "ALL_PERMISSIONS",
    "RESERVED_PERMISSIONS",
    "GRANTABLE_PERMISSIONS",
    "Product",
    "InventoryTransaction",
    "Client",
    "ClientPaymentRecord",
    "Supplier",
    "PurchaseOrder",
    "Order",
    "OrderItem",
    "QuotationRecord",
    "CashRegisterSession",
    "AdminUser",
    "StaffUser",
    "Employee",
    "AuditLog",
    "HeldOrder",
    "Expense",
    "SystemSettings",
    "PayrollProfile",
    "PayrollProfileVersion",
    "PayrollParameter",
    "PayrollPeriod",
    "PayrollItem",
    "PayrollItemComponent",
    "PayrollConcept",
    "PayrollItemDetail",
    "PayrollCost",
    "PayrollPayment",
]





# ══════════════════════════ 账号与审计 ══════════════════════════
class AdminUser(SQLModel, table=True):
    __tablename__ = "adminuser"

    id: Optional[int] = Field(default=None, primary_key=True)
    username: str = Field(index=True, unique=True)
    password_hash: str
    role: str = Field(default="super_admin")
    token_version: int = Field(default=0, sa_column_kwargs={"server_default": "0"})
    timestamp: NaiveDatetime = Field(default_factory=lambda: datetime.now(timezone.utc).replace(tzinfo=None))


class StaffStoreAccess(SQLModel, table=True):
    """员工多店授权：一个员工可被授权多家门店，权限按门店分别授予。"""

    __tablename__ = "staff_store_access"
    __table_args__ = (
        UniqueConstraint("staff_id", "store_id", name="uq_staff_store_access_staff_store"),
        {"extend_existing": True},
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    staff_id: int = Field(index=True, foreign_key="staffuser.id")
    store_id: int = Field(index=True, foreign_key="stores.id")
    role: str = Field(default="cashier", max_length=40)
    permissions_json: str = Field(default="[]", sa_column=Column(Text, nullable=False, server_default="[]"))
    is_default: bool = Field(default=False)
    is_active: bool = Field(default=True)


class StaffUser(SQLModel, table=True):
    __tablename__ = "staffuser"

    id: Optional[int] = Field(default=None, primary_key=True)
    username: str = Field(index=True, unique=True)
    password_hash: str
    role: str = Field(default="staff")
    permissions_json: str = Field(default="[]", sa_column=Column(Text))
    token_version: int = Field(default=0, sa_column_kwargs={"server_default": "0"})
    created_at: str = Field(
        default_factory=lambda: datetime.now(_VENEZUELA_TZ).strftime("%Y-%m-%d %H:%M")
    )

    # ── 员工档案（选填；旧账号全部为空）────────────────────────────
    full_name: Optional[str] = Field(default=None, max_length=120)
    id_number: Optional[str] = Field(default=None, max_length=40)      # Cédula / RIF
    phone: Optional[str] = Field(default=None, max_length=40)
    email: Optional[str] = Field(default=None, max_length=120)
    position: Optional[str] = Field(default=None, max_length=80)       # 职位 / 岗位
    department: Optional[str] = Field(default=None, max_length=80)
    hire_date: Optional[str] = Field(default=None, max_length=10)      # YYYY-MM-DD（VE 日历日）
    address: Optional[str] = Field(default=None, sa_column=Column(Text))
    emergency_contact_name: Optional[str] = Field(default=None, max_length=120)
    emergency_contact_phone: Optional[str] = Field(default=None, max_length=40)
    notes: Optional[str] = Field(default=None, sa_column=Column(Text))

    @property
    def permissions(self) -> list[str]:
        try:
            return json.loads(self.permissions_json)
        except Exception:
            return []

    @permissions.setter
    def permissions(self, perm_list: list[str]):
        self.permissions_json = json.dumps(perm_list)


class AuditLog(SQLModel, table=True):
    __tablename__ = "auditlog"

    id: Optional[int] = Field(default=None, primary_key=True)
    username: str = Field(index=True)
    role: str = Field(default="staff")
    action: str = Field(index=True)
    details: str
    # 结构化审计详情：detail_template 为西语源模板（{name} 占位），detail_params_json
    # 为 JSON 参数；前端按界面语言用词库渲染，details 保留西语渲染文本（搜索/导出兜底）。
    detail_template: Optional[str] = Field(default=None, sa_column=Column(Text))
    detail_params_json: Optional[str] = Field(default=None, sa_column=Column(Text))
    # 编辑类操作的结构化快照（JSON 文本）。只存被改动的字段，不存整行：
    # 审计要回答「改了什么」，不是「原来整行长什么样」，也避免把密码哈希、
    # 成本价这类敏感字段顺带写进审计表。
    before_json: Optional[str] = Field(default=None, sa_column=Column(Text))
    after_json: Optional[str] = Field(default=None, sa_column=Column(Text))
    ip_address: Optional[str] = Field(default=None)
    created_at: str = Field(
        default_factory=lambda: datetime.now(_VENEZUELA_TZ).strftime("%Y-%m-%d %H:%M:%S"),
        index=True,
    )


class AuditSpotCheck(SQLModel, table=True):
    """审计随机抽查记录：管理员随机抽取订单/班次复核后留痕。"""

    __tablename__ = "audit_spot_checks"

    id: Optional[int] = Field(default=None, primary_key=True)
    created_by: str = Field(default="", max_length=100, index=True)
    target_type: str = Field(default="ORDER", max_length=20, index=True)
    target_id: int = Field(default=0, index=True)
    target_no: str = Field(default="", max_length=80)
    result: str = Field(default="OK", max_length=20)
    notes: str = Field(default="", max_length=500)
    snapshot_json: Optional[str] = Field(default=None, sa_column=Column(Text))
    created_at: NaiveDatetime = Field(
        default_factory=lambda: datetime.now(_VENEZUELA_TZ).replace(tzinfo=None),
        index=True,
    )


class PrintTemplate(SQLModel, table=True):
    """打印格式模板（除税控发票外）：单据 × 纸张 × 渲染器，按版本保存。

    - active：当前生效的自定义版本；同 key 任一时刻最多一条
    - draft：已保存未发布，可预览；archived：被替代的历史版本
    - 没有 active 记录时，渲染器回落到代码里的内置默认模板（= 今天的版式）
    """

    __tablename__ = "print_template"
    __table_args__ = (
        Index("ix_print_template_key", "doc_type", "paper", "renderer", "store_id", "version"),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    doc_type: str = Field(max_length=64)
    paper: str = Field(max_length=64)
    renderer: str = Field(max_length=16)
    # NULL = 全店通用；P2 按门店覆盖时填门店 id
    store_id: Optional[int] = Field(default=None)
    version: int = Field(default=1)
    status: str = Field(default="draft", max_length=16)
    name: str = Field(default="", max_length=120)
    body: str = Field(default="{}", sa_column=Column(Text, nullable=False))
    note: str = Field(default="", max_length=255)
    updated_by: str = Field(default="", max_length=64)
    created_at: NaiveDatetime = Field(
        default_factory=lambda: datetime.now(timezone.utc).replace(tzinfo=None)
    )
    updated_at: NaiveDatetime = Field(
        default_factory=lambda: datetime.now(timezone.utc).replace(tzinfo=None)
    )
