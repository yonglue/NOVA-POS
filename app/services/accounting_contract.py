"""会计税务路由的请求契约。"""

from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, Field


class TaxProfilePayload(BaseModel):
    legal_name: str = Field(min_length=1, max_length=200)
    rif: str = Field(min_length=1, max_length=50)
    taxpayer_type: str = "UNKNOWN"
    period_frequency: Optional[str] = None
    tax_start_date: Optional[date] = None
    spe_valid_until: Optional[date] = None
    default_aliquot: Decimal = Field(default=Decimal("16"), ge=0, le=100)
    status: str = "ACTIVE"


class TaxBookGeneratePayload(BaseModel):
    book: str
    period_start: date
    period_end: date


class TaxBookLockPayload(BaseModel):
    allow_z_exception: bool = False
    z_exception_reason: Optional[str] = None


class TaxBookReissuePayload(BaseModel):
    reason: str = Field(min_length=1, max_length=2000)


class WithholdingPayload(BaseModel):
    direction: str
    agent_rif: str = Field(min_length=1, max_length=50)
    agent_name: Optional[str] = Field(default=None, max_length=200)
    subject_rif: str = Field(min_length=1, max_length=50)
    subject_name: Optional[str] = Field(default=None, max_length=200)
    base_bs: Decimal = Decimal("0")
    iva_bs: Decimal = Decimal("0")
    retencion_pct: Optional[Decimal] = None
    retencion_bs: Optional[Decimal] = None
    certificate_no: str = Field(min_length=1, max_length=60)
    certificate_date: Optional[date] = None
    period_start: date
    period_end: date
    status: str = "RECEIVED"
    source_type: Optional[str] = Field(default=None, max_length=30)
    source_id: int = 0
    attachment_path: Optional[str] = None
    external_id: Optional[str] = Field(default=None, max_length=120)


class WithholdingIntegrationPayload(WithholdingPayload):
    external_id: str = Field(min_length=1, max_length=120)


class ZReportPayload(BaseModel):
    z_no: str = Field(min_length=1, max_length=40)
    business_date: datetime
    terminal_id: Optional[int] = None
    terminal_code: Optional[str] = None
    invoice_from: Optional[str] = None
    invoice_to: Optional[str] = None
    invoice_count: int = 0
    gross_bs: Decimal = Decimal("0")
    exempt_bs: Decimal = Decimal("0")
    base_bs: Decimal = Decimal("0")
    tax_bs: Decimal = Decimal("0")
    igtf_bs: Decimal = Decimal("0")
    total_bs: Optional[Decimal] = None
    erp_total_bs: Optional[Decimal] = None
    status: str = "CLOSED"
    raw_response: Optional[str] = None
    diff_detail: Optional[str] = None
