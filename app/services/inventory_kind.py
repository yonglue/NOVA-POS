"""库存流水业务类型归一。

`inventorytransaction.type` 只记录出入方向，业务类型还需要结合对方单位、
批次号和备注判断。这里保持与历史 `_tx_kind()` 完全一致的规则，供模型写入、
迁移回填和查询筛选共用。
"""

KIND_GROUPS = {
    "all": None,
    "in": {"in", "purchase", "mobile_in"},
    "out": {"sale", "out"},
    "adjust": {"adjust"},
    "refund": {"refund"},
}


def classify_inventory_kind(
    tx_type: str | None,
    counterparty: str | None = "",
    batch_no: str | None = "",
    reason: str | None = "",
) -> str:
    """把 type + 文本线索归一成业务类型。"""
    tx_type = (tx_type or "").strip().upper()
    counterparty = (counterparty or "").strip()
    batch_no = (batch_no or "").strip()
    reason = (reason or "").strip()

    if tx_type == "REFUND":
        return "refund"
    if tx_type in ("TRANSFER_OUT", "TRANSFER_IN", "TRANSFER_REJECT"):
        return tx_type.lower()
    if tx_type == "PURCHASE_RECEIVE":
        return "mobile_in" if counterparty.startswith("Ingreso rápido móvil") else "purchase"
    if counterparty.startswith("Ajuste de inventario") or batch_no.startswith("AUDIT-"):
        return "adjust"
    if tx_type == "OUT" and reason.startswith("POS"):
        return "sale"
    if tx_type == "IN":
        return "in"
    return "out"
