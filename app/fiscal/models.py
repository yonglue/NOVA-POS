"""税控领域模型。

第一刀只落“与协议无关”的数据结构，真实厂商驱动后续以 adapter 方式接入。
所有金额以 Bs 为税控口径，USD 只作参考。
"""

from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from pydantic import NaiveDatetime
from sqlalchemy import Column, Index, Numeric, Text, UniqueConstraint, text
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
    # 归属门店（多店多仓 P5）；空值按默认门店 S01 处理
    store_id: Optional[int] = Field(default=None, index=True)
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
    # 开票时客户身份快照，避免客户档案后来改类型影响历史 Libro。
    client_tax_agent_type: str = Field(
        default="NONE",
        max_length=30,
        sa_column_kwargs={"server_default": "NONE"},
    )
    retencion_pct: Decimal = Field(
        default=Decimal("0.0000"),
        sa_column=Column(Numeric(8, 4), nullable=False, server_default="0"),
    )
    retencion_iva_bs: Decimal = Field(
        default=Decimal("0.00"),
        sa_column=Column(Numeric(18, 2), nullable=False, server_default="0"),
    )
    retencion_certificate_no: Optional[str] = Field(default=None, max_length=60)
    additional_iva_pct: Decimal = Field(
        default=Decimal("0.0000"),
        sa_column=Column(Numeric(8, 4), nullable=False, server_default="0"),
    )
    additional_iva_bs: Decimal = Field(
        default=Decimal("0.00"),
        sa_column=Column(Numeric(18, 2), nullable=False, server_default="0"),
    )
    invoice_channel: str = Field(
        default="FISCAL_MACHINE",
        max_length=30,
        sa_column_kwargs={"server_default": "FISCAL_MACHINE"},
    )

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


class TaxProfile(SQLModel, table=True):
    """本店/门店的税务身份；一店一库时固定 store_key=default。"""

    __tablename__ = "tax_profile"
    __table_args__ = (
        UniqueConstraint("store_key", name="uq_tax_profile_store_key"),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    store_key: str = Field(default="default", max_length=64, index=True)
    legal_name: str = Field(max_length=200)
    rif: str = Field(max_length=50)
    # UNKNOWN / ORDINARY / SPE / STATE / PRECIOUS_METALS
    taxpayer_type: str = Field(default="UNKNOWN", max_length=30, index=True)
    # MONTHLY / BIWEEKLY；D1 未确认前允许为空，不默认按月。
    period_frequency: Optional[str] = Field(default=None, max_length=20)
    tax_start_date: Optional[date] = Field(default=None)
    spe_valid_until: Optional[date] = Field(default=None)
    default_aliquot: Decimal = Field(
        default=Decimal("16.0000"),
        sa_column=Column(Numeric(8, 4), nullable=False, server_default="16"),
    )
    status: str = Field(default="ACTIVE", max_length=20, index=True)
    created_at: NaiveDatetime = Field(default_factory=_now_ve)
    updated_at: NaiveDatetime = Field(default_factory=_now_ve)


class TaxBookRun(SQLModel, table=True):
    """账本期间头表：一期一本书一份，锁版后只读，重出产生新版本。"""

    __tablename__ = "tax_book_run"
    __table_args__ = (
        UniqueConstraint(
            "tax_profile_id",
            "book",
            "period_start",
            "period_end",
            "version",
            name="uq_tax_book_run_period_version",
        ),
        Index(
            "ix_tax_book_run_profile_book_period",
            "tax_profile_id",
            "book",
            "period_start",
        ),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    tax_profile_id: int = Field(foreign_key="tax_profile.id", index=True)
    # SALES / PURCHASES / VAT
    book: str = Field(max_length=20, index=True)
    period_start: date = Field(index=True)
    period_end: date = Field(index=True)
    # MONTHLY / BIWEEKLY
    period_kind: str = Field(max_length=20)
    version: int = Field(default=1)
    # DRAFT / LOCKED / REISSUED
    status: str = Field(default="DRAFT", max_length=20, index=True)
    is_empty: bool = Field(default=False, sa_column_kwargs={"server_default": "false"})
    # OK / NO_HUBO_ACTIVIDAD / PERIODO_PREVIO_FALTANTE
    status_flag: Optional[str] = Field(default=None, max_length=40)
    base_bs: Decimal = Field(
        default=Decimal("0.00"),
        sa_column=Column(Numeric(18, 2), nullable=False, server_default="0"),
    )
    exempt_bs: Decimal = Field(
        default=Decimal("0.00"),
        sa_column=Column(Numeric(18, 2), nullable=False, server_default="0"),
    )
    iva_bs: Decimal = Field(
        default=Decimal("0.00"),
        sa_column=Column(Numeric(18, 2), nullable=False, server_default="0"),
    )
    igtf_bs: Decimal = Field(
        default=Decimal("0.00"),
        sa_column=Column(Numeric(18, 2), nullable=False, server_default="0"),
    )
    retencion_bs: Decimal = Field(
        default=Decimal("0.00"),
        sa_column=Column(Numeric(18, 2), nullable=False, server_default="0"),
    )
    total_bs: Decimal = Field(
        default=Decimal("0.00"),
        sa_column=Column(Numeric(18, 2), nullable=False, server_default="0"),
    )
    run_hash: Optional[str] = Field(default=None, max_length=64)
    previous_run_id: Optional[int] = Field(
        default=None, foreign_key="tax_book_run.id", index=True
    )
    generated_at: Optional[NaiveDatetime] = Field(default=None)
    generated_by: Optional[str] = Field(default=None, max_length=100)
    notes: Optional[str] = Field(default=None, sa_column=Column(Text, nullable=True))
    locked_at: Optional[NaiveDatetime] = Field(default=None)
    locked_by: Optional[str] = Field(default=None, max_length=100)
    created_at: NaiveDatetime = Field(default_factory=_now_ve)
    updated_at: NaiveDatetime = Field(default_factory=_now_ve)


class TaxBookEntry(SQLModel, table=True):
    """账本行：快照开票时的身份和金额，不能回读客户当前资料。"""

    __tablename__ = "tax_book_entry"
    __table_args__ = (
        UniqueConstraint(
            "run_id",
            "source_type",
            "source_id",
            name="uq_tax_book_entry_source",
        ),
        Index("ix_tax_book_entry_run", "run_id"),
        Index("ix_tax_book_entry_source", "source_type", "source_id"),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    run_id: int = Field(foreign_key="tax_book_run.id", index=True)
    # FISCAL_DOCUMENT / PURCHASE_ORDER / MANUAL
    source_type: str = Field(max_length=30, index=True)
    # 手工行用 0；服务层必须保证同一 run 内 (source_type, source_id) 唯一。
    source_id: int = Field(default=0)
    source_order_id: Optional[int] = Field(
        default=None, foreign_key="orders.id", index=True
    )
    doc_no: Optional[str] = Field(default=None, max_length=60)
    control_no: Optional[str] = Field(default=None, max_length=60)
    party_name: str = Field(max_length=200)
    party_rif: Optional[str] = Field(default=None, max_length=50)
    party_rif_source: Optional[str] = Field(default=None, max_length=20)
    base_bs: Decimal = Field(
        default=Decimal("0.00"),
        sa_column=Column(Numeric(18, 2), nullable=False, server_default="0"),
    )
    exempt_bs: Decimal = Field(
        default=Decimal("0.00"),
        sa_column=Column(Numeric(18, 2), nullable=False, server_default="0"),
    )
    iva_bs: Decimal = Field(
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
    aliquot: Decimal = Field(
        default=Decimal("0.0000"),
        sa_column=Column(Numeric(8, 4), nullable=False, server_default="0"),
    )
    retencion_pct: Decimal = Field(
        default=Decimal("0.0000"),
        sa_column=Column(Numeric(8, 4), nullable=False, server_default="0"),
    )
    retencion_bs: Decimal = Field(
        default=Decimal("0.00"),
        sa_column=Column(Numeric(18, 2), nullable=False, server_default="0"),
    )
    # NONE / WITHHELD_FROM_US / WITHHELD_BY_US
    retencion_role: str = Field(default="NONE", max_length=30)
    additional_iva_pct: Decimal = Field(
        default=Decimal("0.0000"),
        sa_column=Column(Numeric(8, 4), nullable=False, server_default="0"),
    )
    additional_iva_bs: Decimal = Field(
        default=Decimal("0.00"),
        sa_column=Column(Numeric(18, 2), nullable=False, server_default="0"),
    )
    bcv_rate_audit: Decimal = Field(
        default=Decimal("0.0000"),
        sa_column=Column(Numeric(18, 4), nullable=False, server_default="0"),
    )
    row_flags: Optional[str] = Field(default=None, sa_column=Column(Text))
    created_at: NaiveDatetime = Field(default_factory=_now_ve)


class TaxWithholdingRecord(SQLModel, table=True):
    """代扣凭证链路：手工、导入、外部系统三种来源共用一张表。"""

    __tablename__ = "tax_withholding_record"
    __table_args__ = (
        UniqueConstraint(
            "certificate_no",
            "agent_rif",
            "subject_rif",
            name="uq_tax_withholding_cert",
        ),
        Index("ix_tax_withholding_period", "period_start", "period_end"),
        Index(
            "uq_tax_withholding_channel_external",
            "source_channel",
            "external_id",
            unique=True,
            sqlite_where=text("external_id IS NOT NULL"),
            postgresql_where=text("external_id IS NOT NULL"),
        ),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    # SALES / PURCHASES
    direction: str = Field(max_length=20, index=True)
    source_type: str = Field(max_length=30)
    source_id: int = Field(default=0)
    agent_rif: str = Field(max_length=50)
    agent_name: Optional[str] = Field(default=None, max_length=200)
    subject_rif: str = Field(max_length=50)
    subject_name: Optional[str] = Field(default=None, max_length=200)
    base_bs: Decimal = Field(
        default=Decimal("0.00"),
        sa_column=Column(Numeric(18, 2), nullable=False, server_default="0"),
    )
    iva_bs: Decimal = Field(
        default=Decimal("0.00"),
        sa_column=Column(Numeric(18, 2), nullable=False, server_default="0"),
    )
    retencion_pct: Decimal = Field(
        default=Decimal("0.0000"),
        sa_column=Column(Numeric(8, 4), nullable=False, server_default="0"),
    )
    retencion_bs: Decimal = Field(
        default=Decimal("0.00"),
        sa_column=Column(Numeric(18, 2), nullable=False, server_default="0"),
    )
    certificate_no: Optional[str] = Field(default=None, max_length=60)
    certificate_date: Optional[date] = Field(default=None)
    period_start: date = Field(index=True)
    period_end: date = Field(index=True)
    # MANUAL / IMPORT / INTEGRATION
    source_channel: str = Field(default="MANUAL", max_length=20, index=True)
    external_id: Optional[str] = Field(default=None, max_length=120)
    # PENDING / RECEIVED / ISSUED / VOID
    status: str = Field(default="PENDING", max_length=20, index=True)
    attachment_path: Optional[str] = Field(default=None, sa_column=Column(Text))
    created_by: Optional[str] = Field(default=None, max_length=100)
    created_at: NaiveDatetime = Field(default_factory=_now_ve)
    updated_at: NaiveDatetime = Field(default_factory=_now_ve)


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
