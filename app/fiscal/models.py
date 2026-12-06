"""税控领域模型。

第一刀只落“与协议无关”的数据结构，真实厂商驱动后续以 adapter 方式接入。
所有金额以 Bs 为税控口径，USD 只作参考。
"""

from datetime import datetime
from decimal import Decimal
from typing import Optional

from pydantic import NaiveDatetime
from sqlalchemy import Column, Index, Numeric, Text, UniqueConstraint
from sqlmodel import Field, SQLModel

from app.utils.timezone import VENEZUELA_TZ


def _now_ve() -> datetime:
    return datetime.now(VENEZUELA_TZ).replace(tzinfo=None)


class FiscalTerminal(SQLModel, table=True):
    """税控终端（一台机器一行；Mock 也占一行）。"""

    __tablename__ = "fiscal_terminal"
    __table_args__ = (
        UniqueConstraint("code", name="uq_fiscal_terminal_code"),
        Index("ix_fiscal_terminal_enabled_default", "enabled", "is_default"),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    code: str = Field(max_length=40)
    name: str = Field(max_length=120)
    driver_key: str = Field(default="mock", max_length=40)
    brand: Optional[str] = Field(default=None, max_length=80)
    model: Optional[str] = Field(default=None, max_length=80)
    fiscal_serial: Optional[str] = Field(default=None, max_length=80, index=True)
    connection_type: str = Field(default="mock", max_length=30)
    connection_config: Optional[str] = Field(default=None, sa_column=Column(Text))
    capabilities: Optional[str] = Field(default="{}", sa_column=Column(Text))
    status: str = Field(default="READY", max_length=30, index=True)
    last_status_at: Optional[NaiveDatetime] = Field(default=None)
    last_invoice_no: Optional[str] = Field(default=None, max_length=40)
    last_z_no: Optional[str] = Field(default=None, max_length=40)
    last_z_at: Optional[NaiveDatetime] = Field(default=None)
    enabled: bool = Field(default=True)
    is_default: bool = Field(default=False)
    created_at: NaiveDatetime = Field(default_factory=_now_ve)
    updated_at: NaiveDatetime = Field(default_factory=_now_ve)


class FiscalTerminalBinding(SQLModel, table=True):
    """工位绑定：哪台收银机（terminal_id）用哪台税控机。

    terminal_id 是前端 localStorage 生成、随 X-Terminal-Id 头带上来的机器码，
    和 FiscalTerminal.id 不是一回事：一台收银机可以换绑到另一台税控机，
    一台税控机也可以被多台收银机共用（但开票流水仍按各自工位落库）。

    一个工位可以绑两台：priority=1 主机、priority=2 备机。主机被停用或
    连不上时才用备机，正常情况永远打主机。

    没有绑定的工位回落到全店默认终端，保证单终端门店升级后行为不变。
    """

    __tablename__ = "fiscal_terminal_binding"
    __table_args__ = (
        UniqueConstraint("terminal_id", "priority", name="uq_fiscal_binding_terminal_priority"),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    terminal_id: str = Field(max_length=64, index=True)
    # 1 = 主机，2 = 备机；同一工位最多各一台，主挂了才用备
    priority: int = Field(default=1)
    label: str = Field(default="", max_length=100)
    fiscal_terminal_id: int = Field(foreign_key="fiscal_terminal.id", index=True)
    bound_by: Optional[str] = Field(default=None, max_length=100)
    bound_at: NaiveDatetime = Field(default_factory=_now_ve)
    updated_at: NaiveDatetime = Field(default_factory=_now_ve)


class FiscalAgent(SQLModel, table=True):
    """税控打印代理（每台收银机跑一个，负责把单据送到那台机器接的打印机）。

    后端跑在门店服务器上，串口在收银机本地；多机时后端够不到别人机器上的
    COM 口，必须由本地 Agent 代打。一台工位最多一个 Agent，重复注册就是覆盖。
    """

    __tablename__ = "fiscal_agent"
    __table_args__ = (UniqueConstraint("terminal_id", name="uq_fiscal_agent_terminal"),)

    id: Optional[int] = Field(default=None, primary_key=True)
    terminal_id: str = Field(max_length=64, index=True)
    name: str = Field(default="", max_length=120)
    base_url: str = Field(default="", max_length=200)
    version: str = Field(default="", max_length=40)
    upstream_driver_key: str = Field(default="", max_length=40)
    printer_serial: Optional[str] = Field(default=None, max_length=80)
    serial_ports: Optional[str] = Field(default=None, sa_column=Column(Text))
    status: str = Field(default="ONLINE", max_length=30, index=True)
    last_seen: Optional[NaiveDatetime] = Field(default=None, index=True)
    last_error: Optional[str] = Field(default=None, max_length=300)
    created_at: NaiveDatetime = Field(default_factory=_now_ve)
    updated_at: NaiveDatetime = Field(default_factory=_now_ve)


class FiscalDocument(SQLModel, table=True):
    """一次税控开票/贷项单的完整审计记录。

    发票号、控制号必须以机器回传为准；Mock 驱动也遵守同一条约束，
    这样以后切换真机时上层状态机不用改。
    """

    __tablename__ = "fiscal_document"
    __table_args__ = (
        UniqueConstraint("idempotency_key", name="uq_fiscal_document_idempotency"),
        Index("ix_fiscal_document_order_type", "order_id", "document_type"),
        Index("ix_fiscal_document_terminal_status", "terminal_id", "status"),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    terminal_id: int = Field(foreign_key="fiscal_terminal.id", index=True)
    order_id: Optional[int] = Field(default=None, foreign_key="orders.id", index=True)
    refund_id: Optional[int] = Field(default=None, index=True)
    parent_document_id: Optional[int] = Field(default=None, index=True)

    document_type: str = Field(default="INVOICE", max_length=30, index=True)
    status: str = Field(default="DRAFT", max_length=30, index=True)
    idempotency_key: str = Field(max_length=120)
    fiscal_invoice_no: Optional[str] = Field(default=None, max_length=40, index=True)
    fiscal_control_no: Optional[str] = Field(default=None, max_length=60)
    fiscal_serial: Optional[str] = Field(default=None, max_length=80)
    fiscal_issued_at: Optional[NaiveDatetime] = Field(default=None, index=True)
    client_name: Optional[str] = Field(default=None, max_length=150)
    client_rif: Optional[str] = Field(default=None, max_length=50)

    currency: str = Field(default="VES", max_length=10)
    bcv_rate: Decimal = Field(
        default=Decimal("0.0000"),
        sa_column=Column(Numeric(18, 4), nullable=False, server_default="0"),
    )
    base_total_bs: Decimal = Field(
        default=Decimal("0.00"),
        sa_column=Column(Numeric(18, 2), nullable=False, server_default="0"),
    )
    tax_total_bs: Decimal = Field(
        default=Decimal("0.00"),
        sa_column=Column(Numeric(18, 2), nullable=False, server_default="0"),
    )
    igtf_total_bs: Decimal = Field(
        default=Decimal("0.00"),
        sa_column=Column(Numeric(18, 2), nullable=False, server_default="0"),
    )
    exempt_total_bs: Decimal = Field(
        default=Decimal("0.00"),
        sa_column=Column(Numeric(18, 2), nullable=False, server_default="0"),
    )
    discount_total_bs: Decimal = Field(
        default=Decimal("0.00"),
        sa_column=Column(Numeric(18, 2), nullable=False, server_default="0"),
    )
    total_bs: Decimal = Field(
        default=Decimal("0.00"),
        sa_column=Column(Numeric(18, 2), nullable=False, server_default="0"),
    )
    total_usd_reference: Decimal = Field(
        default=Decimal("0.00"),
        sa_column=Column(Numeric(18, 2), nullable=False, server_default="0"),
    )

    request_payload: Optional[str] = Field(default=None, sa_column=Column(Text))
    response_payload: Optional[str] = Field(default=None, sa_column=Column(Text))
    error_code: Optional[str] = Field(default=None, max_length=60)
    error_message: Optional[str] = Field(default=None, sa_column=Column(Text))
    retryable: bool = Field(default=False)
    attempt_count: int = Field(default=0)
    manual_entered_by: Optional[str] = Field(default=None, max_length=100)
    manual_reason: Optional[str] = Field(default=None, max_length=300)

    print_count: int = Field(default=0)
    last_printed_at: Optional[NaiveDatetime] = Field(default=None)
    created_at: NaiveDatetime = Field(default_factory=_now_ve)
    updated_at: NaiveDatetime = Field(default_factory=_now_ve)


class FiscalDocumentLine(SQLModel, table=True):
    """税控单据行；金额全部按 Bs 落库，便于 Libro Fiscal / Z 对账。"""

    __tablename__ = "fiscal_document_line"
    __table_args__ = (
        UniqueConstraint("document_id", "line_no", name="uq_fiscal_line_doc_no"),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    document_id: int = Field(foreign_key="fiscal_document.id", index=True)
    line_no: int
    order_item_id: Optional[int] = Field(default=None, foreign_key="order_items.id")
    part_id: Optional[int] = Field(default=None, foreign_key="products.id", index=True)

    description: str = Field(max_length=300)
    quantity: Decimal = Field(
        default=Decimal("0.0000"),
        sa_column=Column(Numeric(18, 4), nullable=False, server_default="0"),
    )
    unit_price_bs: Decimal = Field(
        default=Decimal("0.00"),
        sa_column=Column(Numeric(18, 2), nullable=False, server_default="0"),
    )
    discount_bs: Decimal = Field(
        default=Decimal("0.00"),
        sa_column=Column(Numeric(18, 2), nullable=False, server_default="0"),
    )
    tax_code: Optional[str] = Field(default=None, max_length=30)
    tax_rate: Decimal = Field(
        default=Decimal("0.0000"),
        sa_column=Column(Numeric(8, 4), nullable=False, server_default="0"),
    )
    base_bs: Decimal = Field(
        default=Decimal("0.00"),
        sa_column=Column(Numeric(18, 2), nullable=False, server_default="0"),
    )
    tax_bs: Decimal = Field(
        default=Decimal("0.00"),
        sa_column=Column(Numeric(18, 2), nullable=False, server_default="0"),
    )
    igtf_bs: Decimal = Field(
        default=Decimal("0.00"),
        sa_column=Column(Numeric(18, 2), nullable=False, server_default="0"),
    )
    total_bs: Decimal = Field(
        default=Decimal("0.00"),
        sa_column=Column(Numeric(18, 2), nullable=False, server_default="0"),
    )
    is_exempt: bool = Field(default=False)
    source_line_id: Optional[int] = Field(default=None)


class FiscalZReport(SQLModel, table=True):
    """Reporte Z：只做税控累计与 ERP 汇总对账，不作为第二套销售数据源。"""

    __tablename__ = "fiscal_z_report"
    __table_args__ = (
        UniqueConstraint("terminal_id", "z_no", name="uq_fiscal_z_terminal_no"),
        Index("ix_fiscal_z_business_date", "business_date"),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    terminal_id: int = Field(foreign_key="fiscal_terminal.id", index=True)
    z_no: str = Field(max_length=40)
    business_date: NaiveDatetime
    shift_id: Optional[int] = Field(default=None, foreign_key="cashregistersession.id")
    invoice_from: Optional[str] = Field(default=None, max_length=40)
    invoice_to: Optional[str] = Field(default=None, max_length=40)
    invoice_count: int = Field(default=0)
    gross_bs: Decimal = Field(
        default=Decimal("0.00"),
        sa_column=Column(Numeric(18, 2), nullable=False, server_default="0"),
    )
    exempt_bs: Decimal = Field(
        default=Decimal("0.00"),
        sa_column=Column(Numeric(18, 2), nullable=False, server_default="0"),
    )
    base_bs: Decimal = Field(
        default=Decimal("0.00"),
        sa_column=Column(Numeric(18, 2), nullable=False, server_default="0"),
    )
    tax_bs: Decimal = Field(
        default=Decimal("0.00"),
        sa_column=Column(Numeric(18, 2), nullable=False, server_default="0"),
    )
    igtf_bs: Decimal = Field(
        default=Decimal("0.00"),
        sa_column=Column(Numeric(18, 2), nullable=False, server_default="0"),
    )
    total_bs: Decimal = Field(
        default=Decimal("0.00"),
        sa_column=Column(Numeric(18, 2), nullable=False, server_default="0"),
    )
    erp_total_bs: Decimal = Field(
        default=Decimal("0.00"),
        sa_column=Column(Numeric(18, 2), nullable=False, server_default="0"),
    )
    diff_bs: Decimal = Field(
        default=Decimal("0.00"),
        sa_column=Column(Numeric(18, 2), nullable=False, server_default="0"),
    )
    diff_detail: Optional[str] = Field(default=None, sa_column=Column(Text))
    status: str = Field(default="CLOSED", max_length=30, index=True)
    raw_response: Optional[str] = Field(default=None, sa_column=Column(Text))
    closed_by: Optional[str] = Field(default=None, max_length=100)
    created_at: NaiveDatetime = Field(default_factory=_now_ve)


class FiscalEvent(SQLModel, table=True):
    """税控全链路事件：连接、状态、请求、响应、失败、重试、重打、人工回填。"""

    __tablename__ = "fiscal_event"
    __table_args__ = (
        Index("ix_fiscal_event_document_created", "document_id", "created_at"),
        Index("ix_fiscal_event_terminal_created", "terminal_id", "created_at"),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    terminal_id: Optional[int] = Field(
        default=None, foreign_key="fiscal_terminal.id", index=True
    )
    document_id: Optional[int] = Field(
        default=None, foreign_key="fiscal_document.id", index=True
    )
    order_id: Optional[int] = Field(default=None, foreign_key="orders.id", index=True)
    event_type: str = Field(max_length=40, index=True)
    payload: Optional[str] = Field(default=None, sa_column=Column(Text))
    actor: Optional[str] = Field(default=None, max_length=100)
    created_at: NaiveDatetime = Field(default_factory=_now_ve)
