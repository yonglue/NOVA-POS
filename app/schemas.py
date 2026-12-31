"""HTTP 请求体模型（Pydantic / SQLModel 校验层）。

只放"入参"，出参结构化由各路由内联字典负责，与重构前保持一致。
"""

from typing import List, Literal, Optional, Union
from datetime import date
from pydantic import BaseModel, Field, condecimal
from decimal import Decimal

# 🌟 定义通用金额与汇率精度类型
# 金额最大 12 位，保留 2 位小数（例如：9999999999.99）
MoneyType = condecimal(max_digits=12, decimal_places=2)
# 汇率最大 10 位，保留 4 位小数（例如：36.5432）
RateType = condecimal(max_digits=10, decimal_places=4)

# POS / 班结入参的防呆约束：
# 单价必须 > 0；金额不得为负；汇率必须 > 0。
PositiveMoney = condecimal(max_digits=20, decimal_places=10, gt=0)
NonNegativeMoney = condecimal(max_digits=20, decimal_places=10, ge=0)
PositiveRate = condecimal(max_digits=20, decimal_places=10, gt=0)

# 库存/销售/采购数量：最多 4 位小数；具体单位是否允许小数由服务层
# 按 Unit.allows_decimal 再校验，Unidad / Caja 仍必须是整数。
QuantityType = condecimal(max_digits=14, decimal_places=4, ge=0)
PositiveQuantity = condecimal(max_digits=14, decimal_places=4, gt=0)
# 报价数量允许解析负数，由路由返回历史契约的 400（而不是框架 422）。
QuotationQuantity = condecimal(max_digits=14, decimal_places=4)
# 报价单价必须非负，防止生成负金额报价单。
QuotationPrice = condecimal(max_digits=12, decimal_places=2, ge=0)


# ──────────────────────────── 鉴权 / 员工 ────────────────────────────
class LoginPayload(BaseModel):
    username: str
    password: str


class ResetPasswordPayload(BaseModel):
    security_pin: str
    username: Optional[str] = None
    new_password: Optional[str] = None


class CreateStaffPayload(BaseModel):
    username: str
    password: str
    role: str = "staff"
    # 🌟 补全字段：允许前端传入权限数组
    permissions: List[str] = [] 


# ──────────────────────────── 报价 / 开单 ────────────────────────────
class QuotationItemPayload(BaseModel):
    code: str
    name: str
    brand: str
    # 负数/零由路由返回 400（历史契约），这里只限制精度与上限。
    quantity: QuotationQuantity
    price: QuotationPrice
    # 报价快照保留销售单位/档位，转回 Mayor 时才能按原单位还原，
    # 不会把一箱按一个主单位重新结算。
    unit_code: Optional[str] = None
    base_quantity: Optional[QuotationQuantity] = None
    base_price: Optional[float] = None
    packaging_price: Optional[float] = None
    packaging_qty: Optional[int] = None
    price_tier: Optional[str] = None
    tier_manual: bool = False


class MarkQuotationConvertedPayload(BaseModel):
    order_id: int = Field(gt=0)


class CreateQuotationRequest(BaseModel):
    client_id: Optional[int] = None
    client_name: Optional[str] = "Cliente General"
    lang: Optional[str] = "es"
    payment_method: Optional[str] = "Cash_USD"
    payment_reference: Optional[str] = ""
    # 报价只允许从 Mayor 生成；Detal 入口已下线，旧客户端传 detal 会 422。
    sale_mode: Literal["mayor"] = "mayor"
    items: List[QuotationItemPayload]


# ──────────────────────────── 客户还款 ────────────────────────────
class PaymentSplitItem(BaseModel):
    method: str
    amount: MoneyType
    # 这一行收到的币种：Bs 行传 BS、美元行传 USD。
    # 不传时按 method 名字猜（兼容旧客户端）。
    currency: Optional[str] = None
    reference_no: Optional[str] = ""

class PaymentAllocationItem(BaseModel):
    """手改的核销行：这笔钱具体冲哪张单、冲多少美元。"""
    order_id: int
    amount_usd: MoneyType


class ClientPaymentPayload(BaseModel):
    client_id: Optional[int] = None
    client_name: str
    amount_paid: Optional[MoneyType] = None  # 🌟 必须可选
    currency: Optional[str] = "USD"
    payment_method: Optional[str] = "Cash_USD"
    reference_no: Optional[str] = ""
    notes: Optional[str] = ""
    target_order_id: Optional[int] = None
    splits: Optional[List[PaymentSplitItem]] = None  # 🌟 接收混合支付明细
    # 还款汇率（手输）：收银员按这笔业务的实际成交价填（BCV 或黑市价）。
    # 填了就以它把收到的 Bs 折成美元冲欠款；不填才回落当日 BCV 并做新鲜度校验。
    bcv_rate: Optional[float] = None
    # 手改核销：不传就按 FIFO 自动分配；传了就严格按这张表冲，剩下的是找零。
    allocations: Optional[List[PaymentAllocationItem]] = None
    # 多收部分当场退现的币种（CASH_USD / CASH_BS）。有找零就必须指定，
    # 否则这笔现金在抽屉里无主，日结对不上。
    change_method: Optional[str] = None
    # 幂等键：前端打开一次还款表单生成一次，重试复用
    request_id: Optional[str] = Field(default=None, max_length=64)

# ──────────────────────────── 采购收货 ────────────────────────────
class PurchaseItemPayload(BaseModel):
    code: str = Field(min_length=1, max_length=100)
    name: str = Field(min_length=1, max_length=150)
    brand: Optional[str] = Field(default=None, max_length=50)
    # 数量必须为正数；是否允许小数由商品基础单位决定。
    quantity: PositiveQuantity = Field(le=1_000_000)
    # 进价必须 > 0：防止 0 元或负数入库污染加权成本
    unit_price: PositiveMoney


class CreatePurchaseOrderRequest(BaseModel):
    supplier_name: str = Field(max_length=150)
    po_no: Optional[str] = Field(default=None, max_length=50)
    items: List[PurchaseItemPayload] = Field(min_length=1)
    expected_date: Optional[date] = None
    payment_terms_days: Optional[int] = Field(default=None, ge=0, le=365)
    supplier_invoice_no: Optional[str] = Field(default=None, max_length=100)
    iva_amount_usd: float = Field(default=0.0, ge=0, le=1_000_000_000)
    igtf_amount_usd: float = Field(default=0.0, ge=0, le=1_000_000_000)
    notes: Optional[str] = Field(default=None, max_length=1000)


class ReceivePurchaseOrderItem(BaseModel):
    code: str = Field(min_length=1, max_length=100)
    brand: Optional[str] = Field(default=None, max_length=50)
    quantity: PositiveQuantity = Field(le=1_000_000)


class ReceivePurchaseOrderRequest(BaseModel):
    # 兼容旧调用：POST body 为 {} 或缺省 items 时按“收剩余全部”处理。
    items: List[ReceivePurchaseOrderItem] = Field(default_factory=list)
    # 入库仓：门店仓 / 总部仓 / 区域仓；不传时用采购单默认仓（再退默认 W-S01）。
    warehouse_id: Optional[int] = None
    notes: Optional[str] = Field(default=None, max_length=1000)
    # 采购价异常：前端确认后传 true；超过管理员红线时还需 approval_pin。
    confirm_price_anomaly: bool = False
    approval_pin: Optional[str] = Field(default=None, max_length=100)
    # 幂等键：一次收货表单生成一次，网络重试复用
    request_id: Optional[str] = Field(default=None, max_length=64)


# ──────────────────────────── 供应商付款 ────────────────────────────
class SupplierPaymentAllocationInput(BaseModel):
    purchase_order_id: int = Field(gt=0)
    amount_usd: NonNegativeMoney


class SupplierPaymentPayload(BaseModel):
    amount_paid: MoneyType
    currency: str = "USD"
    exchange_rate: Optional[PositiveRate] = None
    exchange_rate_note: Optional[str] = ""
    payment_method: str = "Cash_USD"
    reference_no: Optional[str] = ""
    notes: Optional[str] = ""
    allocation_mode: str = "AUTO"  # AUTO / MANUAL
    allocations: List[SupplierPaymentAllocationInput] = Field(default_factory=list)
    attachment_url: str
    attachment_name: Optional[str] = ""
    request_id: Optional[str] = None


# ──────────────────────────── POS 收银 ────────────────────────────
class POSItemPayload(BaseModel):
    code: str
    name: str
    brand: Optional[str] = "GENERAL"
    quantity: PositiveQuantity  # 0 / 负数直接 422
    price: PositiveMoney  # 放宽到 10 位小数，拦截交由服务层 ROUND(..., 2) 处理
    unit_code: Optional[str] = None  # None = 主单位；非主单位时按 unit 折算库存
    base_quantity: Optional[PositiveQuantity] = None
    # 收银时手选价格档：Normal / Mayor 1 / Mayor 2 / Mayor 3；不传则按客户类型
    price_tier: Optional[str] = Field(default=None, max_length=32)


class POSOrderCreatePayload(BaseModel):
    client_name: str = "Cliente General"
    client_id: Optional[int] = None # 🌟 新增：如果前端选了客户，传ID过来，防同名挂错账
    payment_method: str = "Cash_USD"
    # Detal = 零售现结；Mayor = 批发，可赊账/账期。默认 Detal，防止老客户端绕过门禁。
    sale_mode: Literal["detal", "mayor"] = "detal"
    # 归属台账：不传时按 document_kind/sale_mode 推导；税控正单强制 fiscal。
    sales_channel: Optional[Literal["detal", "mayor", "fiscal"]] = None
    # 单据性质：内部销售单（默认）或税控正单。第一刀只落语义，不接真机协议。
    document_kind: Literal["INTERNAL_SALE", "FISCAL_INVOICE"] = "INTERNAL_SALE"
    # 已废弃（口径 v5 §0.2）：不再影响 billing_status，结账不会产生待开票；
    # 需要开票请调用 POST /api/fiscal/orders/{id}/request 人工打标。保留字段仅为兼容旧客户端。
    invoice_requested: bool = False
    # 已废弃：税控正单必须选建档客户，散客不再允许开票；字段仅为兼容旧客户端保留。
    consumidor_final: bool = False
    payment_reference: Optional[str] = ""
    # Pago Móvil 参考号必须由收银员人工核验（对照银行 App）后勾选确认；
    # 后端只记录确认结果与核验人，不接银行接口。
    pago_movil_verified: bool = False
    payment_splits: Optional[dict] = None  # 各渠道实收金额；未提供时兼容旧客户端的全额实收
    # 前端算好 IGTF 传过来，后端只做上限校验，不再写死 3%
    igtf_amount: NonNegativeMoney = Decimal("0.00")
    # 客户档案折扣为默认；临时覆盖必须拥有 pos:discount 权限。
    discount_override_percent: Optional[float] = Field(default=None, ge=0, le=100)
    # 幂等键：前端一次结算生成一个 UUID，重试时复用
    request_id: Optional[str] = Field(default=None, max_length=64)
    # 低于成本价销售时，非授权岗位需要输入店长/管理员密码；授权岗位可留空。
    force_override_pin: Optional[str] = Field(default=None, max_length=100)
    # 手工改价必须由拥有 pos:price_override 的管理员确认；密码同时用于本次整单。
    price_override_pin: Optional[str] = Field(default=None, max_length=100)
    price_override_reason: Optional[str] = Field(default=None, max_length=300)
    # ── 批发单据字段（POS 不传时全部为 None，行为不变）──────────────
    # 单据级账期：覆盖客户档案账期，只影响这一单的到期日
    payment_terms_days: Optional[int] = Field(default=None, ge=0, le=3650)
    delivery_date: Optional[str] = Field(default=None, max_length=20)   # YYYY-MM-DD
    delivery_address: Optional[str] = Field(default=None, max_length=300)
    client_ref: Optional[str] = Field(default=None, max_length=100)     # 客户订单号/PO
    client_rif: Optional[str] = Field(default=None, max_length=50)      # 税控正单客户 RIF
    # 由挂单取回结账时传入：服务端原子锁定并删除挂单，并将原 created_by 记入 Order.salesperson
    held_order_id: Optional[int] = Field(default=None, gt=0)
    items: List[POSItemPayload]


class RefundItemSelection(BaseModel):
    order_item_id: int
    quantity: PositiveQuantity


class RefundPayload(BaseModel):
    # 非管理员退款必须输入管理员密码；管理员本人操作可留空。
    approval_pin: Optional[str] = Field(default=None, max_length=100)
    refund_method: Optional[str] = Field(default=None, max_length=50)
    refund_reference: Optional[str] = Field(default=None, max_length=100)
    # 整单作废原因；只进审计，不改变退款金额口径。
    reason: Optional[str] = Field(default=None, max_length=300)
    # 幂等键：一次退款确认生成一次，网络重试复用
    request_id: Optional[str] = Field(default=None, max_length=64)
    # 不传 = 整单剩余全退；传入则按订单行数量部分退。
    items: Optional[List[RefundItemSelection]] = None


class HeldOrderCreatePayload(BaseModel):
    """云端挂单入参。items 不能为空，金额由后端按明细计算。"""

    client_name: str = "Cliente General"
    payment_method: str = "Cash_USD"
    sale_mode: Literal["detal", "mayor"] = "detal"
    sales_channel: Optional[Literal["detal", "mayor", "fiscal"]] = None
    items: List[POSItemPayload] = Field(min_length=1)


# ──────────────────────────── 收银班结 ────────────────────────────
class ShiftHandoverPayload(BaseModel):
    """交接班归档入参。

    币种后缀是强制约定，避免再把 Bs 金额写进 *_usd 字段：
      * `*_usd` / `*_usdt_usd`：美元金额
      * `*_bs`：玻利瓦尔金额
    """

    bcv_rate: PositiveRate

    system_base_amount_usd: NonNegativeMoney
    system_tax_amount_usd: NonNegativeMoney
    system_igtf_amount_usd: NonNegativeMoney

    system_card_pos_bs: NonNegativeMoney
    system_biopago_bs: NonNegativeMoney = Decimal("0.00")
    system_pago_movil_bs: NonNegativeMoney
    system_cash_bs: NonNegativeMoney
    system_cash_usd: NonNegativeMoney
    system_zelle_usd: NonNegativeMoney
    system_transfer_bs: NonNegativeMoney
    system_usdt_usd: NonNegativeMoney
    system_total_usd: NonNegativeMoney

    actual_card_pos_bs: NonNegativeMoney
    actual_biopago_bs: NonNegativeMoney = Decimal("0.00")
    actual_pago_movil_bs: NonNegativeMoney
    actual_cash_bs: NonNegativeMoney
    actual_cash_usd: NonNegativeMoney
    actual_zelle_usd: NonNegativeMoney
    actual_transfer_bs: NonNegativeMoney
    actual_usdt_usd: NonNegativeMoney

    notes: str = ""


class PaymentChannelPayload(BaseModel):
    """自定义支付渠道配置（仅支持玻利瓦尔非现金渠道 v1）。"""

    name: str = Field(min_length=1, max_length=40)
    currency: str = "Bs"
    requires_reference: bool = False
    is_active: bool = True
    sort_order: int = 0


class ShiftOpenPayload(BaseModel):
    opening_float_usd: NonNegativeMoney = Decimal("0.00")
    opening_float_bs: NonNegativeMoney = Decimal("0.00")
    notes: str = ""


class ShiftTakeoverPayload(BaseModel):
    """坏机接管：源班次截账（不做 arqueo），在目标终端为同一收银员续开新班。"""

    opening_float_usd: NonNegativeMoney = Decimal("0.00")
    opening_float_bs: NonNegativeMoney = Decimal("0.00")
    # 现场钱箱确实为空时必须显式勾选，避免默认 0 蒙混
    opening_empty: bool = False
    notes: str = ""


class ShiftForceClosePayload(BaseModel):
    """后台远程强制关班（坏机无法开机，不再续开新班）。"""

    reason: str = ""


class ShiftOpeningFloatPayload(BaseModel):
    opening_float_usd: Optional[NonNegativeMoney] = None
    opening_float_bs: Optional[NonNegativeMoney] = None
    notes: Optional[str] = None


class ShiftProxyOpenPayload(BaseModel):
    """管理员代指定收银员开班；期初备用金由执行管理员录入。"""

    operator: str = Field(min_length=1, max_length=100)
    opening_float_usd: NonNegativeMoney = Decimal("0.00")
    opening_float_bs: NonNegativeMoney = Decimal("0.00")
    notes: str = ""
    # 代开班要指定“哪台收银机的抽屉”，管理员本机的终端号不是收银员的
    terminal_id: str = Field(default="", max_length=64)
    terminal_label: str = Field(default="", max_length=100)


class CashMovementPayload(BaseModel):
    movement_type: str = Field(pattern="^(CASH_IN|CASH_OUT)$")
    category: str = Field(default="", max_length=30)
    amount: PositiveMoney
    currency: str = Field(default="USD", pattern="^(USD|BS|VES)$")
    exchange_rate: NonNegativeMoney = Decimal("0.00")
    reference: str = ""
    notes: str = ""


class ShiftClosePayload(BaseModel):
    """关班实盘。

    金额字段为 None 表示“这个渠道没数”，服务端会拒绝有理论余额但未盘点的渠道。
    """

    actual_cash_usd: Optional[NonNegativeMoney] = None
    actual_cash_bs: Optional[NonNegativeMoney] = None
    actual_card_pos_bs: Optional[NonNegativeMoney] = None
    actual_biopago_bs: Optional[NonNegativeMoney] = None
    actual_pago_movil_bs: Optional[NonNegativeMoney] = None
    actual_transfer_bs: Optional[NonNegativeMoney] = None
    actual_zelle_usd: Optional[NonNegativeMoney] = None
    actual_usdt_usd: Optional[NonNegativeMoney] = None
    authorized_by: str = ""
    # 审计批次4.12 #4：现金差异 > 0.01 时必须有真实授权——
    # auth_mode=password/barcode + authorization 经服务端验证后落库，
    # authorized_by 自由文本只在无差异时作为备注保留。
    auth_mode: Optional[str] = ""
    authorization: Optional[str] = ""
    difference_reason: str = ""
    notes: str = ""


class DailyCashClosePayload(BaseModel):
    """每日关账：盘点 POS 的四个收款渠道（电子渠道也按实际到账核对）。"""

    actual_cash_usd: NonNegativeMoney = Decimal("0.00")
    actual_cash_bs: NonNegativeMoney = Decimal("0.00")
    actual_card_pos: Optional[NonNegativeMoney] = None
    actual_biopago: Optional[NonNegativeMoney] = None
    actual_pago_movil: Optional[NonNegativeMoney] = None
    difference_reason: str = ""
    notes: str = ""
    # 无 shift:manage 权限时，用管理员密码或员工条码授权关账。
    authorization: str = ""
    auth_mode: str = ""
    # 管理员代关指定收银员的钱箱；为空时关当前登录人自己的。
    shift_id: Optional[int] = None


class CashRegisterCreatePayload(BaseModel):
    operator: str = "Elias"
    bcv_rate_snapshot: RateType = Decimal("0.0000")
    system_cash_usd: MoneyType = Decimal("0.00")
    system_zelle: MoneyType = Decimal("0.00")
    system_pago_movil: MoneyType = Decimal("0.00")
    system_transfer_bs: MoneyType = Decimal("0.00")
    system_usdt: MoneyType = Decimal("0.00")
    actual_cash_usd: MoneyType = Decimal("0.00")
    actual_zelle: MoneyType = Decimal("0.00")
    actual_pago_movil: MoneyType = Decimal("0.00")
    actual_transfer_bs: MoneyType = Decimal("0.00")
    actual_usdt: MoneyType = Decimal("0.00")
    total_revenue_usd: MoneyType = Decimal("0.00")
    notes: Optional[str] = ""


__all__ = [
    "LoginPayload",
    "ResetPasswordPayload",
    "CreateStaffPayload",
    "QuotationItemPayload",
    "CreateQuotationRequest",
    "ClientPaymentPayload",
    "PurchaseItemPayload",
    "CreatePurchaseOrderRequest",
    "SupplierPaymentPayload", # 🌟 新增
    "POSItemPayload",
    "POSOrderCreatePayload",
    "HeldOrderCreatePayload",
    "ShiftHandoverPayload",
    "ShiftOpenPayload",
    "ShiftOpeningFloatPayload",
    "ShiftTakeoverPayload",
    "ShiftForceClosePayload",
    "CashMovementPayload",
    "ShiftClosePayload",
    "CashRegisterCreatePayload",
    "PositiveMoney",
    "NonNegativeMoney",
    "PositiveRate",
]

# ──────────────────────────── 商品：JSON 入参 ────────────────────────────
class PartCreate(BaseModel):
    base_unit: str = "Unidad"
    packaging_unit: str = "Unidad"
    packaging_qty: int = Field(default=1, gt=0)
    min_stock: QuantityType = Field(default=Decimal("0"))
    max_stock: QuantityType = Field(default=Decimal("9999"))

    """POST /api/parts/json 的入参。"""
    code: str
    name: str
    brand: str
    category: str
    stock: QuantityType
    price: str
    cost_price: str = "0.00"
    mayor2_price: str = "0.00"
    mayorista_price: str = "0.00"
    mayor3_price: str = "0.00"
    tax_rate: str
    cross_references: str = ""
    bin_location: str = ""


class BulkPartCreateItem(BaseModel):
    """批量建档单行入参。

    数值字段接受字符串或数字，逐行校验与跳过由端点处理，
    避免单行错误导致整批 422。
    """

    code: Union[str, int, float] = ""
    name: str = ""
    brand: str = "GENERAL"
    category: str = "Sin categoría"
    base_unit: str = "Unidad"
    packaging_unit: str = ""
    packaging_qty: Union[int, float, str] = 1
    price: Union[str, int, float] = "0"
    cost_price: Union[str, int, float] = "0"
    tax_rate: Union[str, int, float] = "0.16"
    mayorista_price: Union[str, int, float] = "0"
    mayor2_price: Union[str, int, float] = "0"
    mayor3_price: Union[str, int, float] = "0"
    min_stock: Union[str, int, float] = "0"
    max_stock: Union[str, int, float] = "9999"


class BulkPartCreateRequest(BaseModel):
    items: List[BulkPartCreateItem] = Field(default_factory=list, max_length=500)


class PartUpdate(BaseModel):
    """PUT /api/parts/{id}/json 的入参。

    与 PartCreate 的语义差异：
    * cost_price：不传 = 保持原值（不是 0）
    * mayor2_price / mayorista_price：不传 = 保持原值
    """
    code: str
    name: str
    brand: str
    category: str
    # 审计批次4.12 #5：目标库存不得为负（CAS 路径原本无守卫，可写成负数）。
    stock: QuantityType
    # 并发防线：表单加载时看到的库存。保存时若库内库存已变化，拒绝整单保存
    # （409），防止「绝对值被当成差值」冲掉并发销售（审计批次2 G1）。
    expected_stock: Optional[QuantityType] = Field(default=None)
    price: str
    cost_price: Optional[str] = None
    mayor2_price: Optional[str] = None
    mayorista_price: Optional[str] = None
    mayor3_price: Optional[str] = None
    tax_rate: str
    bin_location: str = ""
    cross_references: str = ""
    base_unit: Optional[str] = None
    packaging_unit: Optional[str] = None
    packaging_qty: Optional[int] = Field(default=None, gt=0)
    min_stock: Optional[QuantityType] = Field(default=None)
    max_stock: Optional[QuantityType] = Field(default=None)
