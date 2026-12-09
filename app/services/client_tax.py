"""客户税务身份：一套客户档案，商业价格档与税务身份分开。

`tax_agent_type` 是税账本、税控单据和 IGTF 门禁的唯一来源；
`is_special_taxpayer` 只保留给旧接口、旧导入和旧查询兼容，写入口统一
通过本模块同步，避免两个字段各说各话。
"""

from datetime import date, datetime
from typing import Optional

from app.models import Client


TAX_AGENT_TYPES = ("NONE", "SPE", "STATE", "PRECIOUS_METALS")
SPECIAL_TAX_AGENT_TYPES = frozenset({"SPE", "STATE", "PRECIOUS_METALS"})

# 旧导入/旧接口可能把普通客户写成 Ordinario / Consumidor final。
_TAX_AGENT_ALIASES = {
    "ORDINARY": "NONE",
    "ORDINARIO": "NONE",
    "CONSUMIDOR_FINAL": "NONE",
    "CONSUMIDORFINAL": "NONE",
    "NO_AGENTE": "NONE",
    "NOAGENTE": "NONE",
}


class ClientTaxIdentityError(ValueError):
    """客户税务身份不合法，路由层转成 400。"""


def effective_tax_agent_type(client: Optional[Client]) -> str:
    """返回客户实际生效的税务身份，兼容只勾了旧布尔值的历史数据。"""
    if client is None:
        return "NONE"
    raw = (client.tax_agent_type or "").strip().upper().replace(" ", "_")
    raw = _TAX_AGENT_ALIASES.get(raw, raw)
    if raw in SPECIAL_TAX_AGENT_TYPES:
        return raw
    if client.is_special_taxpayer:
        return "SPE"
    return "NONE"


def _coerce_spe_date(value) -> Optional[date]:
    if value in (None, ""):
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value).strip()[:10])
    except (TypeError, ValueError) as exc:
        raise ClientTaxIdentityError(
            "Vigencia SPE inválida. Use el formato AAAA-MM-DD."
        ) from exc


def normalize_client_tax_identity(
    client: Client, *, legacy_boolean_fallback: bool = True
) -> Client:
    """校验并同步客户的税务身份。

    - `tax_agent_type` 必须是 NONE / SPE / STATE / PRECIOUS_METALS；
    - 旧数据只有 `is_special_taxpayer=true` 时，回退为 SPE；
    - 非 SPE 客户不允许保留 SPE 有效期；
    - `is_special_taxpayer` 同步为 tax_agent_type 的特殊身份镜像。

    `legacy_boolean_fallback=False` 用于调用方已经明确传了
    `tax_agent_type` 的场景：此时显式类型优先，旧布尔不能再把 NONE
    改回 SPE。
    """
    raw = (client.tax_agent_type or "NONE").strip().upper().replace(" ", "_")
    raw = _TAX_AGENT_ALIASES.get(raw, raw)
    if raw not in TAX_AGENT_TYPES:
        raise ClientTaxIdentityError(
            "Condición fiscal inválida. Use NONE, SPE, STATE o PRECIOUS_METALS."
        )

    # 兼容旧前端/旧导入：只传了 special=true，没有细分类型。
    if legacy_boolean_fallback and raw == "NONE" and client.is_special_taxpayer:
        raw = "SPE"

    spe_date = _coerce_spe_date(client.spe_valid_until)
    client.tax_agent_type = raw
    client.is_special_taxpayer = raw in SPECIAL_TAX_AGENT_TYPES
    client.spe_valid_until = spe_date if raw == "SPE" else None
    return client
