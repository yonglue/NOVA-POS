"""内置模板预设库（经典 / 紧凑 / 极简 / 详细）。

预设只是「内置默认模板 + 版式改写」的完整 body，不落库；前端应用后先进入草稿，
用户预览满意再保存为新版本，所以不会影响未选择的模板或默认输出。
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from app.services import print_templates as tpl

PRESET_CATALOG: list[dict[str, str]] = [
    {
        "id": "classic",
        "label": "Clásico",
        "description": "El diseño original de NOVA, sin cambios.",
    },
    {
        "id": "compact",
        "label": "Compacto",
        "description": "Letra y espacios más ajustados para ahorrar papel.",
    },
    {
        "id": "minimal",
        "label": "Minimalista",
        "description": "Solo lo esencial: menos bloques y campos.",
    },
    {
        "id": "detailed",
        "label": "Completo",
        "description": "Información completa y secciones adicionales.",
    },
]

_PDF_BLOCKS = ("header", "parties", "meta", "items", "totals", "payments", "notes", "signatures", "footer")
_REPORT_BLOCKS = ("header", "parties", "meta", "items", "totals", "notes", "signatures", "footer")
_THERMAL_BLOCKS = ("header", "meta", "items", "totals", "payments", "footer")
_LABEL_BLOCKS = ("name", "barcode", "price", "product_code", "type")


def _block(body: dict[str, Any], block_type: str) -> dict[str, Any] | None:
    for block in body.get("blocks", []):
        if isinstance(block, dict) and block.get("type") == block_type:
            return block
    return None


def _enable(body: dict[str, Any], block_type: str, enabled: bool = True) -> None:
    block = _block(body, block_type)
    if block is not None:
        block["enabled"] = bool(enabled)


def _opt(body: dict[str, Any], block_type: str, key: str, value: Any) -> None:
    block = _block(body, block_type)
    if block is None:
        return
    options = block.get("options")
    if isinstance(options, dict) and key in options:
        options[key] = value


def _column(body: dict[str, Any], column_key: str, visible: bool) -> None:
    block = _block(body, "items")
    if block is None:
        return
    options = block.get("options")
    if not isinstance(options, dict):
        return
    legacy_key = tpl.COLUMN_SHOW_KEYS.get(column_key)
    if legacy_key and legacy_key in options:
        options[legacy_key] = bool(visible)
    columns = options.get("columns")
    if isinstance(columns, list):
        for entry in columns:
            if isinstance(entry, dict) and entry.get("key") == column_key:
                entry["visible"] = bool(visible)


def _all_columns_visible(body: dict[str, Any]) -> None:
    block = _block(body, "items")
    if block is None:
        return
    options = block.get("options")
    if not isinstance(options, dict):
        return
    for legacy_key in tpl.COLUMN_SHOW_KEYS.values():
        if legacy_key in options:
            options[legacy_key] = True
    columns = options.get("columns")
    if isinstance(columns, list):
        for entry in columns:
            if isinstance(entry, dict):
                entry["visible"] = True


def _pdf_compact(body: dict[str, Any]) -> None:
    _opt(body, "header", "page_margin_mm", 8)
    _opt(body, "parties", "show_address", False)
    _opt(body, "parties", "show_phone", False)
    _opt(body, "parties", "show_email", False)
    _opt(body, "items", "compact", True)
    _opt(body, "items", "font_size", "small")
    _opt(body, "items", "striped", False)
    _opt(body, "items", "column_width", "first_wide")
    _opt(body, "items", "rows_per_page", 32)
    _column(body, "item_no", False)
    _opt(body, "totals", "pin_to_footer", True)


def _pdf_minimal(body: dict[str, Any]) -> None:
    for block_type in ("meta", "payments", "notes", "signatures"):
        _enable(body, block_type, False)
    _opt(body, "header", "show_logo", False)
    _opt(body, "parties", "show_address", False)
    _opt(body, "parties", "show_phone", False)
    _opt(body, "parties", "show_email", False)
    _opt(body, "items", "compact", True)
    _opt(body, "items", "font_size", "small")
    _opt(body, "items", "striped", False)
    _opt(body, "items", "column_width", "first_wide")
    _opt(body, "items", "rows_per_page", 30)
    _column(body, "item_no", False)
    _column(body, "code", False)
    _opt(body, "footer", "show_page_numbers", True)


def _pdf_detailed(body: dict[str, Any]) -> None:
    for block_type in _PDF_BLOCKS:
        _enable(body, block_type, True)
    _opt(body, "header", "show_logo", True)
    for key in ("show_company", "show_client", "show_rif", "show_address", "show_phone", "show_email"):
        _opt(body, "parties", key, True)
    for key in ("show_status", "show_terms", "show_due_date", "show_delivery"):
        _opt(body, "meta", key, True)
    _opt(body, "items", "compact", False)
    _opt(body, "items", "font_size", "normal")
    _opt(body, "items", "header_font_size", "normal")
    _opt(body, "items", "body_font_size", "normal")
    _opt(body, "items", "striped", True)
    _opt(body, "items", "column_width", "auto")
    _opt(body, "items", "rows_per_page", 20)
    _all_columns_visible(body)
    for key in ("dual_currency", "pin_to_footer", "show_bcv_rate", "show_discount", "show_tax", "show_subtotal"):
        _opt(body, "totals", key, True)
    _opt(body, "payments", "show_reference", True)
    _opt(body, "payments", "show_change", True)
    _opt(body, "footer", "show_page_numbers", True)


def _preprint_compact(body: dict[str, Any]) -> None:
    _opt(body, "client_block", "show_client_phone", False)
    _opt(body, "client_block", "show_client_address", False)
    _opt(body, "items", "header_font_size", "small")
    _opt(body, "items", "body_font_size", "small")
    _opt(body, "items", "rows_per_page", 18)
    _opt(body, "totals", "show_rate", False)


def _preprint_minimal(body: dict[str, Any]) -> None:
    _opt(body, "client_block", "show_client_phone", False)
    _opt(body, "client_block", "show_client_address", False)
    _opt(body, "items", "header_font_size", "small")
    _opt(body, "items", "body_font_size", "small")
    for column_key in ("code", "iva"):
        _column(body, column_key, False)
    _opt(body, "totals", "show_rate", False)
    _enable(body, "notes", False)


def _preprint_detailed(body: dict[str, Any]) -> None:
    for block_type in ("header", "client_block", "meta", "items", "totals", "notes", "signature"):
        _enable(body, block_type, True)
    _opt(body, "client_block", "show_client", True)
    _opt(body, "client_block", "show_client_rif", True)
    _opt(body, "client_block", "show_client_phone", True)
    _opt(body, "client_block", "show_client_address", True)
    _opt(body, "items", "header_font_size", "normal")
    _opt(body, "items", "body_font_size", "normal")
    _opt(body, "items", "rows_per_page", 18)
    _all_columns_visible(body)
    _opt(body, "totals", "dual_currency", True)
    _opt(body, "totals", "show_rate", True)


def _thermal_compact(body: dict[str, Any]) -> None:
    _opt(body, "header", "show_address", False)
    _opt(body, "header", "show_phone", False)
    _opt(body, "header", "font_scale", "small")
    _opt(body, "header", "separator_style", "dashed")
    _opt(body, "items", "name_lines", 1)
    _opt(body, "items", "show_code", False)
    _opt(body, "items", "show_unit", False)
    # 折扣行只在有折扣时输出，不占无折扣小票的纸，所以精简版式不再隐藏它。
    _opt(body, "totals", "show_discount", True)
    _opt(body, "totals", "show_subtotal", False)
    _opt(body, "totals", "show_rate", False)
    _opt(body, "payments", "show_change", False)
    _opt(body, "payments", "show_reference", False)
    _opt(body, "payments", "show_title", False)
    _opt(body, "footer", "show_qr", False)
    _opt(body, "footer", "show_barcode", False)


def _thermal_minimal(body: dict[str, Any]) -> None:
    _opt(body, "header", "show_address", False)
    _opt(body, "header", "show_phone", False)
    _opt(body, "header", "show_copy_label", False)
    _opt(body, "header", "separator_style", "solid")
    for key in ("show_client_rif", "show_fiscal_control", "show_fiscal_machine", "show_cashier"):
        _opt(body, "meta", key, False)
    _opt(body, "items", "name_lines", 1)
    _opt(body, "items", "show_code", False)
    _opt(body, "items", "show_unit_price", False)
    _opt(body, "items", "show_unit", False)
    # 折扣行只在有折扣时输出，不占无折扣小票的纸，所以精简版式不再隐藏它。
    _opt(body, "totals", "show_discount", True)
    _opt(body, "totals", "show_subtotal", False)
    _opt(body, "totals", "show_rate", False)
    _opt(body, "payments", "show_change", False)
    _opt(body, "payments", "show_reference", False)
    _opt(body, "payments", "show_title", False)
    _opt(body, "footer", "show_qr", False)
    _opt(body, "footer", "show_barcode", False)


def _thermal_detailed(body: dict[str, Any]) -> None:
    for block_type in _THERMAL_BLOCKS:
        _enable(body, block_type, True)
    for key in (
        "show_company",
        "show_rif",
        "show_address",
        "show_phone",
        "show_copy_label",
        "show_doc_title",
    ):
        _opt(body, "header", key, True)
    _opt(body, "header", "font_scale", "normal")
    _opt(body, "header", "separator_style", "solid")
    for key in (
        "show_doc_no",
        "show_date",
        "show_client",
        "show_client_rif",
        "show_fiscal_control",
        "show_fiscal_machine",
        "show_cashier",
    ):
        _opt(body, "meta", key, True)
    for key in ("show_code", "show_unit_price", "show_qty", "show_unit", "show_line_total"):
        _opt(body, "items", key, True)
    _opt(body, "items", "name_lines", 3)
    for key in ("show_discount", "show_subtotal", "show_tax", "show_rate"):
        _opt(body, "totals", key, True)
    _opt(body, "totals", "show_igtf", "auto")
    for key in ("show_change", "show_reference", "show_title"):
        _opt(body, "payments", key, True)
    _opt(body, "footer", "show_thanks", True)
    _opt(body, "footer", "show_qr", True)
    _opt(body, "footer", "qr_content", "doc_no")
    _opt(body, "footer", "qr_size_mm", 22)
    _opt(body, "footer", "show_barcode", False)


def _report_compact(body: dict[str, Any]) -> None:
    _opt(body, "parties", "show_daily_sales", False)
    _opt(body, "items", "compact", True)
    _opt(body, "items", "font_size", "small")
    _opt(body, "items", "rows_per_page", 40)
    _opt(body, "footer", "show_page_numbers", True)


def _report_minimal(body: dict[str, Any]) -> None:
    _enable(body, "parties", False)
    _enable(body, "notes", False)
    _opt(body, "header", "show_company", True)
    _opt(body, "header", "show_doc_no", True)
    _opt(body, "items", "compact", True)
    _opt(body, "items", "font_size", "small")
    _opt(body, "items", "rows_per_page", 0)
    _opt(body, "totals", "show_bcv_rate", False)
    _opt(body, "footer", "show_page_numbers", True)


def _report_detailed(body: dict[str, Any]) -> None:
    for block_type in _REPORT_BLOCKS:
        _enable(body, block_type, True)
    for key in (
        "show_company",
        "show_client",
        "show_fiscal_base",
        "show_fiscal_iva",
        "show_fiscal_igtf",
        "show_daily_sales",
    ):
        _opt(body, "parties", key, True)
    for key in (
        "show_opening",
        "show_closing",
        "show_operator",
        "show_operation_date",
        "show_issued_at",
        "show_closed_shifts",
        "show_internal_note",
    ):
        _opt(body, "meta", key, True)
    _opt(body, "items", "compact", False)
    _opt(body, "items", "font_size", "normal")
    _opt(body, "items", "row_height_mm", 8)
    _opt(body, "items", "header_height_mm", 8)
    _opt(body, "items", "rows_per_page", 0)
    _all_columns_visible(body)
    for key in (
        "show_bcv_rate",
        "show_revenue",
        "show_opening_float",
        "show_shifts",
        "show_system_total",
        "show_real_total",
        "show_difference",
    ):
        _opt(body, "totals", key, True)
    _opt(body, "footer", "show_page_numbers", True)


def _statement_compact(body: dict[str, Any]) -> None:
    _opt(body, "parties", "show_client_address", False)
    _opt(body, "parties", "show_client_phone", False)
    _opt(body, "items", "show_days_overdue", False)
    _opt(body, "footer", "show_page_numbers", True)


def _statement_minimal(body: dict[str, Any]) -> None:
    _opt(body, "parties", "show_client_address", False)
    _opt(body, "parties", "show_client_phone", False)
    _opt(body, "totals", "show_overdue", False)
    _opt(body, "items", "show_days_overdue", False)
    _opt(body, "items", "show_paid", False)
    _opt(body, "footer", "show_page_numbers", False)


def _statement_detailed(body: dict[str, Any]) -> None:
    for block_type in ("header", "parties", "totals", "items", "footer"):
        _enable(body, block_type, True)
    _opt(body, "header", "date_format", "DD/MM/YYYY")
    for key in ("show_company", "show_client", "show_client_address", "show_client_phone"):
        _opt(body, "parties", key, True)
    for key in ("show_total_debt", "show_overdue"):
        _opt(body, "totals", key, True)
    for key in ("show_due_date", "show_days_overdue", "show_total", "show_paid", "show_pending", "highlight_overdue"):
        _opt(body, "items", key, True)
    _all_columns_visible(body)
    _opt(body, "footer", "show_page_numbers", True)


def _payslip_compact(body: dict[str, Any]) -> None:
    _opt(body, "header", "show_address", False)
    _opt(body, "header", "show_phone", False)
    _opt(body, "items", "show_employer_contributions", False)
    _opt(body, "items", "row_height_mm", 4)
    _opt(body, "items", "header_height_mm", 5)
    _opt(body, "totals", "emphasize_net", True)


def _payslip_minimal(body: dict[str, Any]) -> None:
    _opt(body, "header", "show_address", False)
    _opt(body, "header", "show_phone", False)
    _opt(body, "items", "show_employer_contributions", False)
    _opt(body, "items", "show_ded_usd", False)
    _opt(body, "totals", "show_payment_status", False)
    _opt(body, "totals", "emphasize_net", True)


def _payslip_detailed(body: dict[str, Any]) -> None:
    for block_type in ("header", "items", "totals", "signatures", "footer"):
        _enable(body, block_type, True)
    for key in ("show_company", "show_address", "show_phone", "show_doc_no"):
        _opt(body, "header", key, True)
    for key in (
        "show_asig_bs",
        "show_asig_usd",
        "show_ded_bs",
        "show_ded_usd",
        "show_employer_contributions",
    ):
        _opt(body, "items", key, True)
    _all_columns_visible(body)
    _opt(body, "items", "row_height_mm", 8)
    _opt(body, "items", "header_height_mm", 8)
    _opt(body, "totals", "show_payment_status", True)
    _opt(body, "totals", "emphasize_net", True)


def _label_compact(body: dict[str, Any]) -> None:
    _opt(body, "name", "lines", 1)
    _opt(body, "name", "show_brand", False)
    _opt(body, "barcode", "height_mm", 10)
    _enable(body, "type", False)
    layout = body.get("layout")
    if isinstance(layout, dict):
        layout.update(
            {
                "padding_mm": 1,
                "border_width": 0,
                "block_gap_mm": 1,
                "font_scale": 85,
                "a4_cols": 0,
                "a4_rows": 0,
            }
        )


def _label_minimal(body: dict[str, Any]) -> None:
    _enable(body, "product_code", False)
    _enable(body, "type", False)
    _opt(body, "name", "lines", 2)
    _opt(body, "name", "uppercase", True)
    _opt(body, "barcode", "show_text", False)
    _opt(body, "price", "show_discount", False)
    _opt(body, "price", "align", "center")
    layout = body.get("layout")
    if isinstance(layout, dict):
        layout.update(
            {
                "padding_mm": 2,
                "border_style": "none",
                "block_gap_mm": 2,
                "font_scale": 100,
                "a4_cols": 0,
                "a4_rows": 0,
            }
        )


def _label_detailed(body: dict[str, Any]) -> None:
    for block_type in _LABEL_BLOCKS:
        _enable(body, block_type, True)
    _opt(body, "name", "lines", 3)
    _opt(body, "name", "show_brand", True)
    _opt(body, "barcode", "height_mm", 16)
    _opt(body, "barcode", "show_text", True)
    _opt(body, "price", "show_discount", True)
    _opt(body, "price", "align", "right")
    _opt(body, "product_code", "show_product_code", True)
    _opt(body, "product_code", "show_code", True)
    _opt(body, "type", "show_type", True)
    layout = body.get("layout")
    if isinstance(layout, dict):
        layout.update(
            {
                "padding_mm": 3,
                "border_style": "solid",
                "border_width": 1,
                "block_gap_mm": 2,
                "font_scale": 100,
                "a4_cols": 0,
                "a4_rows": 0,
            }
        )


_STYLE_BY_FAMILY: dict[str, dict[str, Any]] = {
    "pdf": {"compact": _pdf_compact, "minimal": _pdf_minimal, "detailed": _pdf_detailed},
    "preprint": {"compact": _preprint_compact, "minimal": _preprint_minimal, "detailed": _preprint_detailed},
    "thermal": {"compact": _thermal_compact, "minimal": _thermal_minimal, "detailed": _thermal_detailed},
    "report": {"compact": _report_compact, "minimal": _report_minimal, "detailed": _report_detailed},
    "statement": {"compact": _statement_compact, "minimal": _statement_minimal, "detailed": _statement_detailed},
    "payslip": {"compact": _payslip_compact, "minimal": _payslip_minimal, "detailed": _payslip_detailed},
    "label": {"compact": _label_compact, "minimal": _label_minimal, "detailed": _label_detailed},
}


def template_presets(doc_type: str, paper: str, renderer: str) -> list[dict[str, Any]]:
    """返回某组合的 4 个内置预设（body 均已通过校验，可直接保存）。"""
    tpl.ensure_combo(doc_type, paper, renderer)
    family = tpl.doc_family(doc_type, paper)
    base = tpl.default_body(doc_type, paper, renderer)
    styles = _STYLE_BY_FAMILY.get(family, {})
    items: list[dict[str, Any]] = []
    for meta in PRESET_CATALOG:
        body = deepcopy(base)
        apply_style = styles.get(meta["id"])
        if apply_style is not None:
            apply_style(body)
        body = tpl.validate_body(body, doc_type=doc_type, paper=paper, renderer=renderer)
        items.append({**meta, "body": body})
    return items
