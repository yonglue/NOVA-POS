"""打印格式模板服务（不含税控发票）。

模型：一份模板 = 单据类型 (doc_type) × 纸张 (paper) × 渲染器 (renderer)。

- 内置默认模板由本文件的注册表生成，等价于升级前写死在代码里的版式；
- 自定义模板按版本存 `print_template` 表；同一组合任一时刻最多一条 `active`；
- 没有 `active` 时 `resolve_template()` 回落到内置默认（空表 = 零变化）；
- 模板 body 只存开关 / 顺序 / 数值；文案与金额不进模板。

渲染器（pdf / html / escpos）各自读取同一份 body，不各自定义格式。
"""

from __future__ import annotations

import json
import math
import re
from copy import deepcopy
from datetime import datetime, timezone
from typing import Any, Optional

from sqlmodel import Session, select

from app.models import PrintTemplate

SCHEMA_VERSION = 1

# 标签自定义尺寸的上下限（毫米）与默认尺寸
LABEL_SIZE_LIMITS: dict[str, tuple[float, float]] = {"width_mm": (20.0, 120.0), "height_mm": (20.0, 150.0)}
DEFAULT_LABEL_SIZE = {"width_mm": 40.0, "height_mm": 60.0}

# 标签版式（模板 body.layout）：0 值表示沿用按纸张尺寸推导的自动值，
# 默认值全部等于改造前写死的版式。
LABEL_LAYOUT_SPECS: dict[str, dict[str, Any]] = {
    "padding_mm": {"type": "int", "default": 0, "min": 0, "max": 6, "label": "Relleno interior (mm, 0 = automático)"},
    "border_style": {"type": "enum", "default": "auto", "choices": ["auto", "solid", "dashed", "dotted", "none"], "label": "Estilo del borde"},
    "border_width": {"type": "int", "default": 0, "min": 0, "max": 5, "label": "Grosor del borde (mm, 0 = automático)"},
    "block_gap_mm": {"type": "int", "default": 0, "min": 0, "max": 6, "label": "Separación entre bloques (mm, 0 = automático)"},
    "font_scale": {"type": "int", "default": 100, "min": 70, "max": 130, "label": "Escala de fuente (%)"},
    "a4_cols": {"type": "int", "default": 0, "min": 0, "max": 12, "label": "Columnas en hoja A4 (0 = automático)"},
    "a4_rows": {"type": "int", "default": 0, "min": 0, "max": 12, "label": "Filas en hoja A4 (0 = automático)"},
    "a4_margin_mm": {"type": "int", "default": 8, "min": 0, "max": 20, "label": "Margen de hoja A4 (mm)"},
    "start_cell": {"type": "int", "default": 1, "min": 1, "max": 60, "label": "Celda inicial por defecto"},
}
LABEL_LAYOUT_DEFAULTS: dict[str, Any] = {k: v["default"] for k, v in LABEL_LAYOUT_SPECS.items()}

# 可视化排版（模板 body.positions）：A4 支持水平偏移 + 宽度；标签支持 x/y/宽/高。
# 未出现在 positions 的区块仍按原本流式布局，保证默认输出不变。
POSITION_SPECS: dict[str, dict[str, Any]] = {
    "x_mm": {"type": "float", "min": 0, "max": 205, "label": "X (mm)"},
    "y_mm": {"type": "float", "min": 0, "max": 280, "label": "Y (mm)"},
    "w_mm": {"type": "float", "min": 5, "max": 210, "label": "Ancho (mm)"},
    "h_mm": {"type": "float", "min": 3, "max": 280, "label": "Alto (mm)"},
    # 区块样式参数（与几何坐标一起存在 positions[block] 内；仅 PDF 订单类模板开放）。
    "font_scale": {"type": "int", "min": 70, "max": 150, "default": 100},
    "align": {"type": "enum", "choices": ["auto", "left", "center", "right"], "default": "auto"},
    "padding_mm": {"type": "float", "min": 0, "max": 10, "default": 0},
    "border": {"type": "bool", "default": False},
    "border_width_mm": {"type": "float", "min": 0.1, "max": 2.0, "default": 0.3},
    "border_color": {"type": "color", "default": ""},
    "background_color": {"type": "color", "default": ""},
}
_PDF_POSITION_FIELDS = (
    "x_mm", "y_mm", "w_mm", "h_mm",
    "font_scale", "align", "padding_mm", "border", "border_width_mm", "border_color", "background_color",
)
POSITION_FIELDS_BY_FAMILY: dict[str, tuple[str, ...]] = {
    "pdf": _PDF_POSITION_FIELDS,
    "label": ("x_mm", "y_mm", "w_mm", "h_mm"),
}
POSITION_BLOCKS_BY_FAMILY: dict[str, tuple[str, ...]] = {
    "pdf": ("header", "parties", "items", "totals", "payments", "notes", "signatures"),
    "label": ("name", "barcode", "price", "product_code", "type"),
}

# 模板通用设置（模板 body.settings，所有单据共用）：默认值等于改造前行为。
TEMPLATE_SETTINGS_SPECS: dict[str, dict[str, Any]] = {
    "copies": {"type": "int", "default": 1, "min": 1, "max": 5, "label": "Copias a imprimir por defecto"},
    "hide_empty_blocks": {"type": "bool", "default": False, "label": "Ocultar bloques vacíos automáticamente"},
}
TEMPLATE_SETTINGS_DEFAULTS: dict[str, Any] = {k: v["default"] for k, v in TEMPLATE_SETTINGS_SPECS.items()}

# ---------------------------------------------------------------------------
# 表格列配置（items.options.columns）：列显示 / 顺序 / 宽度 / 对齐 / 自定义表头
# 默认值 = 改造前写死的列版式；旧模板没有 columns 时按 show_* / label_* 迁移。
# ---------------------------------------------------------------------------

COLUMN_SHOW_KEYS: dict[str, str] = {
    "item_no": "show_item_no",
    "code": "show_code",
    "unit_price": "show_unit_price",
    "qty": "show_qty",
    "total": "show_total",
    "system": "show_system",
    "real": "show_real",
    "difference": "show_difference",
    "cashier": "show_cashier",
    "closed_at": "show_closed_at",
    "due_date": "show_due_date",
    "days_overdue": "show_days_overdue",
    "paid": "show_paid",
    "pending": "show_pending",
    "iva": "show_iva",
    "total_ref": "show_total_ref",
    "total_bs": "show_total_bs",
    "asig_bs": "show_asig_bs",
    "asig_usd": "show_asig_usd",
    "ded_bs": "show_ded_bs",
    "ded_usd": "show_ded_usd",
}

COLUMN_LABEL_KEYS: dict[str, str] = {
    "item_no": "label_item_no",
    "code": "label_code",
    "unit_price": "label_unit_price",
    "qty": "label_qty",
    "total": "label_total",
}

COLUMN_ALIGN_CHOICES = ["auto", "left", "center", "right"]


def _col_defs(*rows: tuple[str, str]) -> list[dict[str, Any]]:
    return [
        {
            "key": key,
            "label": label,
            "show_key": COLUMN_SHOW_KEYS.get(key),
            "label_key": COLUMN_LABEL_KEYS.get(key),
        }
        for key, label in rows
    ]


_DOC_ORDER_COLS = [
    ("item_no", "Nro. / Item"),
    ("code", "Código"),
    ("desc", "Descripción"),
    ("unit_price", "Precio unitario"),
    ("qty", "Cantidad"),
    ("total", "Total"),
]
_DOC_STATEMENT_COLS = [
    ("order_no", "Nro. Orden"),
    ("date", "Fecha Emisión"),
    ("due_date", "Vencimiento"),
    ("days_overdue", "Días Vencidos"),
    ("total", "Total"),
    ("paid", "Pagado"),
    ("pending", "Pendiente"),
]

TABLE_COLUMN_DEFS: dict[str, list[dict[str, Any]]] = {
    "sales_order": _col_defs(*_DOC_ORDER_COLS),
    "quotation": _col_defs(*_DOC_ORDER_COLS),
    "purchase_order": _col_defs(
        ("item_no", "Nro. / Item"),
        ("desc", "Descripción"),
        ("code", "SKU / Ref"),
        ("qty", "Cantidad / Pedido"),
        ("unit_price", "Precio unitario"),
        ("total", "Total / Importe"),
        ("received", "Recibido"),
        ("pending", "Pendiente"),
    ),
    "client_statement": _col_defs(*_DOC_STATEMENT_COLS),
    "shift_close": _col_defs(
        ("label", "Canal"), ("system", "Sistema"), ("real", "Real"), ("difference", "Diferencia")
    ),
    "daily_close": _col_defs(
        ("label", "Turno"),
        ("cashier", "Cajero"),
        ("closed_at", "Cierre"),
        ("system", "Sistema USD"),
        ("real", "Real USD"),
        ("difference", "Diferencia"),
    ),
    "control_interno": _col_defs(
        ("code", "CÓDIGO"),
        ("desc", "DESCRIPCIÓN"),
        ("qty", "CANT."),
        ("unit", "UNIDAD"),
        ("unit_price", "REF."),
        ("iva", "IVA %"),
        ("total_ref", "TOTAL REF."),
        ("total_bs", "TOTAL BS"),
    ),
    "payroll_slip": _col_defs(
        ("concept", "Concepto"),
        ("asig_bs", "Asig. Bs"),
        ("asig_usd", "Asig. USD"),
        ("ded_bs", "Ded. Bs"),
        ("ded_usd", "Ded. USD"),
    ),
}


def _default_columns(doc_type: str, legacy_opts: Optional[dict[str, Any]] = None) -> list[dict[str, Any]]:
    """按单据的列注册表生成默认列配置；可带入旧模板的 show_* / label_* 值。"""
    legacy_opts = legacy_opts if isinstance(legacy_opts, dict) else {}
    entries: list[dict[str, Any]] = []
    for spec in TABLE_COLUMN_DEFS.get(doc_type, []):
        visible = True
        show_key = spec.get("show_key")
        if show_key and isinstance(legacy_opts.get(show_key), bool):
            visible = legacy_opts[show_key]
        label = ""
        label_key = spec.get("label_key")
        if label_key and isinstance(legacy_opts.get(label_key), str):
            label = legacy_opts[label_key].strip()[:30]
        entries.append(
            {"key": spec["key"], "visible": visible, "width": 0, "align": "auto", "label": label}
        )
    return entries


def _normalize_columns(doc_type: str, raw: Any, legacy_opts: Any = None) -> list[dict[str, Any]]:
    specs = TABLE_COLUMN_DEFS.get(doc_type) or []
    spec_by_key = {spec["key"]: spec for spec in specs}
    legacy_opts = legacy_opts if isinstance(legacy_opts, dict) else {}
    if raw is None:
        return _default_columns(doc_type, legacy_opts)
    if not isinstance(raw, list):
        raise TemplateValidationError("COLUMNS_INVALID", "columns 必须是数组")
    seen: set[str] = set()
    normalized: list[dict[str, Any]] = []
    for index, item in enumerate(raw):
        if not isinstance(item, dict):
            raise TemplateValidationError("COLUMNS_ENTRY_INVALID", f"第 {index + 1} 列必须是对象")
        key = item.get("key")
        if not isinstance(key, str) or key not in spec_by_key:
            raise TemplateValidationError("COLUMNS_UNKNOWN", f"第 {index + 1} 列 key 无效：{key!r}")
        if key in seen:
            raise TemplateValidationError("COLUMNS_DUPLICATE", f"列重复：{key}")
        unknown_fields = sorted(set(item) - {"key", "visible", "width", "align", "label"})
        if unknown_fields:
            raise TemplateValidationError(
                "COLUMNS_FIELD_UNKNOWN", f"列 {key} 含未知字段：{', '.join(unknown_fields)}"
            )
        seen.add(key)
        spec = spec_by_key[key]
        show_key = spec.get("show_key")
        default_visible = True
        if show_key and isinstance(legacy_opts.get(show_key), bool):
            default_visible = legacy_opts[show_key]
        visible = item.get("visible", default_visible)
        if not isinstance(visible, bool):
            raise TemplateValidationError("COLUMNS_FIELD_TYPE", f"列 {key} 的 visible 必须是布尔值")
        width = item.get("width", 0)
        if isinstance(width, bool) or not isinstance(width, int):
            raise TemplateValidationError("COLUMNS_FIELD_TYPE", f"列 {key} 的 width 必须是整数")
        if width < 0 or width > 60:
            raise TemplateValidationError("COLUMNS_FIELD_RANGE", f"列 {key} 的 width 须在 0–60 之间")
        align = item.get("align", "auto")
        if align not in COLUMN_ALIGN_CHOICES:
            raise TemplateValidationError(
                "COLUMNS_FIELD_ENUM", f"列 {key} 的 align 只能是 {' / '.join(COLUMN_ALIGN_CHOICES)}"
            )
        label_key = spec.get("label_key")
        default_label = ""
        if label_key and isinstance(legacy_opts.get(label_key), str):
            default_label = legacy_opts[label_key].strip()[:30]
        label = item.get("label", default_label)
        if not isinstance(label, str):
            raise TemplateValidationError("COLUMNS_FIELD_TYPE", f"列 {key} 的 label 必须是文本")
        label = label.strip()
        if len(label) > 30:
            raise TemplateValidationError("COLUMNS_FIELD_RANGE", f"列 {key} 的 label 最长 30 个字符")
        normalized.append(
            {"key": key, "visible": visible, "width": width, "align": align, "label": label}
        )
    missing = [spec for spec in specs if spec["key"] not in seen]
    if missing:
        defaults_by_key = {e["key"]: e for e in _default_columns(doc_type, legacy_opts)}
        for spec in missing:
            normalized.append(defaults_by_key[spec["key"]])
    return normalized


def column_config_map(opts: Any) -> dict[str, dict[str, Any]]:
    """渲染器读取 items.options.columns → {key: entry}（缺省/非法安全）。"""
    raw = opts.get("columns") if isinstance(opts, dict) else None
    result: dict[str, dict[str, Any]] = {}
    if isinstance(raw, list):
        for entry in raw:
            if isinstance(entry, dict) and isinstance(entry.get("key"), str):
                result[entry["key"]] = entry
    return result


def column_order(opts: Any) -> dict[str, int]:
    raw = opts.get("columns") if isinstance(opts, dict) else None
    if not isinstance(raw, list):
        return {}
    order: dict[str, int] = {}
    for index, entry in enumerate(raw):
        if isinstance(entry, dict) and isinstance(entry.get("key"), str):
            order.setdefault(entry["key"], index)
    return order


def column_visible(opts: Any, key: str) -> bool:
    """列可见 = 新配置 visible !== false 且旧 show_* 开关不为 false（兼容旧模板）。"""
    entry = column_config_map(opts).get(key)
    if entry is not None and entry.get("visible") is False:
        return False
    show_key = COLUMN_SHOW_KEYS.get(key)
    if show_key and isinstance(opts, dict) and opts.get(show_key) is False:
        return False
    return True


def column_custom_label(opts: Any, key: str) -> str:
    entry = column_config_map(opts).get(key)
    if entry and str(entry.get("label") or "").strip():
        return str(entry["label"]).strip()
    label_key = COLUMN_LABEL_KEYS.get(key)
    if label_key and isinstance(opts, dict):
        return str(opts.get(label_key) or "").strip()
    return ""


def column_entry(opts: Any, key: str) -> dict[str, Any]:
    return column_config_map(opts).get(key) or {}

_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")

STATUS_DRAFT = "draft"
STATUS_ACTIVE = "active"
STATUS_ARCHIVED = "archived"


class TemplateNotFoundError(LookupError):
    """单据 / 纸张 / 渲染器组合或版本不存在（→ 404）。"""


class TemplateValidationError(ValueError):
    """模板 body 校验失败（→ 400），code 供前端定位。"""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


# ---------------------------------------------------------------------------
# 注册表：纸张 / 单据 / 区块与选项
# ---------------------------------------------------------------------------

# 纸张档案。family 决定可用区块集合：
#   pdf / preprint / thermal / label
PAPERS: dict[str, dict[str, Any]] = {
    "a4": {"label": "A4 (210 × 297 mm)", "family": "pdf"},
    "a5": {"label": "A5 (148 × 210 mm)", "family": "pdf"},
    "letter": {"label": "Carta (216 × 279 mm)", "family": "pdf"},
    "preprint": {"label": "Formulario preimpreso (Control Interno)", "family": "preprint"},
    "thermal80": {"label": "Térmica 80 mm", "family": "thermal", "chars": 42},
    "thermal58": {"label": "Térmica 58 mm", "family": "thermal", "chars": 32},
    "label": {"label": "Etiqueta de precio (medida libre)", "family": "label"},
}

# 单据类型（税控发票不在内）
DOC_TYPES: dict[str, dict[str, Any]] = {
    "sales_order": {
        "label": "FORMA LIBRE",
        "papers": ["a4", "a5", "letter"],
        "renderers": ["pdf"],
    },
    "quotation": {
        "label": "Cotización",
        "papers": ["a4", "a5", "letter"],
        "renderers": ["pdf"],
    },
    "control_interno": {
        "label": "Control Interno (preimpreso)",
        "papers": ["preprint"],
        "renderers": ["pdf"],
    },
    "purchase_order": {
        "label": "Orden de compra",
        "papers": ["a4", "a5", "letter"],
        "renderers": ["pdf"],
    },
    "sales_receipt": {
        "label": "Recibo de caja",
        "papers": ["thermal80", "thermal58"],
        "renderers": ["html", "escpos"],
    },
    "label": {
        "label": "Etiqueta de precio",
        "papers": ["label"],
        "renderers": ["html"],
    },
    "client_statement": {
        "label": "Estado de cuenta (cliente)",
        "papers": ["a4"],
        "renderers": ["pdf"],
    },
    "shift_close": {
        "label": "Acta de cierre de caja (Z)",
        "papers": ["a4"],
        "renderers": ["pdf"],
    },
    "daily_close": {
        "label": "Acta de cierre diario",
        "papers": ["a4"],
        "renderers": ["pdf"],
    },
    "payroll_slip": {
        "label": "Recibo de pago (nómina)",
        "papers": ["a4"],
        "renderers": ["pdf"],
    },
}

RENDERER_LABELS: dict[str, str] = {
    "pdf": "PDF (reportlab)",
    "html": "Impresión del navegador (HTML)",
    "escpos": "Impresión directa ESC/POS (agente)",
}

# 每个区块家族的选项定义。
# spec: type = bool | int | text | color | enum
#       default / label / min,max（int） / max_len（text） / choices（enum）
BLOCK_DEFS: dict[str, dict[str, dict[str, dict[str, Any]]]] = {
    "pdf": {
        "header": {
            "label": "Encabezado",
            "options": {
                "show_company": {"type": "bool", "default": True, "label": "Mostrar nombre de la empresa"},
                "show_logo": {"type": "bool", "default": False, "label": "Mostrar logo de la empresa (desde Ajustes)"},
                "show_title": {"type": "bool", "default": True, "label": "Mostrar título del documento"},
                "show_doc_no": {"type": "bool", "default": True, "label": "Mostrar número de documento"},
                "title_text": {"type": "text", "default": "", "max_len": 80, "label": "Título personalizado (vacío = por defecto)"},
                "title_color": {"type": "color", "default": "", "label": "Color del título (vacío = color por defecto)"},
                "page_margin_mm": {"type": "int", "default": 0, "min": 0, "max": 20, "label": "Margen lateral de página (mm, 0 = estándar)"},
                "watermark_text": {"type": "text", "default": "", "max_len": 40, "label": "Marca de agua: texto (vacío = sin marca)"},
                "watermark_color": {"type": "color", "default": "", "label": "Marca de agua: color (vacío = gris claro)"},
            },
        },
        "parties": {
            "label": "Empresa y cliente",
            "options": {
                "show_company": {"type": "bool", "default": True, "label": "Mostrar datos de la empresa"},
                "show_client": {"type": "bool", "default": True, "label": "Mostrar datos del cliente"},
                "show_rif": {"type": "bool", "default": True, "label": "Mostrar RIF de la empresa"},
                "show_address": {"type": "bool", "default": True, "label": "Mostrar dirección de la empresa"},
                "show_phone": {"type": "bool", "default": True, "label": "Mostrar teléfonos de la empresa"},
                "show_email": {"type": "bool", "default": True, "label": "Mostrar email de la empresa"},
            },
        },
        "meta": {
            "label": "Datos del documento",
            "options": {
                "show_status": {"type": "bool", "default": True, "label": "Mostrar estado"},
                "show_terms": {"type": "bool", "default": True, "label": "Mostrar condiciones"},
                "show_due_date": {"type": "bool", "default": True, "label": "Mostrar fecha de vencimiento"},
                "show_delivery": {"type": "bool", "default": True, "label": "Mostrar datos de entrega"},
            },
        },
        "items": {
            "label": "Detalle de artículos",
            "options": {
                "show_item_no": {"type": "bool", "default": True, "label": "Mostrar columna Nro. / Item"},
                "show_code": {"type": "bool", "default": True, "label": "Mostrar columna Código"},
                "show_unit_price": {"type": "bool", "default": True, "label": "Mostrar columna Precio unitario"},
                "show_qty": {"type": "bool", "default": True, "label": "Mostrar columna Cantidad"},
                "show_total": {"type": "bool", "default": True, "label": "Mostrar columna Total"},
                "rows_per_page": {"type": "int", "default": 25, "min": 0, "max": 60, "label": "Filas por página (0 = sin límite)"},
                "row_height_mm": {"type": "int", "default": 0, "min": 0, "max": 12, "label": "Altura de fila (mm, 0 = automática)"},
                "header_height_mm": {"type": "int", "default": 0, "min": 0, "max": 12, "label": "Altura de encabezado de tabla (mm, 0 = automática)"},
                "compact": {"type": "bool", "default": True, "label": "Filas compactas"},
                "font_size": {"type": "enum", "default": "normal", "choices": ["small", "normal", "large"], "label": "Tamaño de letra de la tabla"},
                "header_font_size": {"type": "enum", "default": "auto", "choices": ["auto", "small", "normal", "large"], "label": "Tamaño de letra del encabezado de tabla (auto = general)"},
                "body_font_size": {"type": "enum", "default": "auto", "choices": ["auto", "small", "normal", "large"], "label": "Tamaño de letra del cuerpo de la tabla (auto = general)"},
                "align": {"type": "enum", "default": "auto", "choices": ["auto", "left", "center"], "label": "Alineación de columnas"},
                "column_width": {"type": "enum", "default": "auto", "choices": ["auto", "equal", "first_wide"], "label": "Ancho de columnas"},
                "striped": {"type": "bool", "default": True, "label": "Filas alternas (zebra)"},
                "label_item_no": {"type": "text", "default": "", "max_len": 30, "label": "Encabezado personalizado: Nro. / Item (vacío = por defecto)"},
                "label_code": {"type": "text", "default": "", "max_len": 30, "label": "Encabezado personalizado: Código"},
                "label_unit_price": {"type": "text", "default": "", "max_len": 30, "label": "Encabezado personalizado: Precio unitario"},
                "label_qty": {"type": "text", "default": "", "max_len": 30, "label": "Encabezado personalizado: Cantidad"},
                "label_total": {"type": "text", "default": "", "max_len": 30, "label": "Encabezado personalizado: Total"},
                "columns": {"type": "columns", "default": [], "label": "Columnas de la tabla"},
            },
        },
        "totals": {
            "label": "Totales",
            "options": {
                "dual_currency": {"type": "bool", "default": True, "label": "Mostrar total en Bs y USD"},
                "pin_to_footer": {"type": "bool", "default": True, "label": "Fijar totales al pie"},
                "show_bcv_rate": {"type": "bool", "default": True, "label": "Mostrar tasa BCV"},
                "show_discount": {"type": "bool", "default": True, "label": "Mostrar descuento"},
                "show_tax": {"type": "bool", "default": True, "label": "Mostrar IVA / IGTF"},
                "show_subtotal": {"type": "bool", "default": True, "label": "Mostrar subtotal"},
            },
        },
        "payments": {
            "label": "Pagos",
            "options": {
                "show_reference": {"type": "bool", "default": True, "label": "Mostrar referencia del pago"},
                "show_change": {"type": "bool", "default": True, "label": "Mostrar vuelto"},
            },
        },
        "notes": {
            "label": "Notas",
            "options": {
                "text": {"type": "text", "default": "", "max_len": 200, "label": "Texto adicional en observaciones"},
            },
        },
        "signatures": {
            "label": "Firmas",
            "options": {
                "first_label": {"type": "text", "default": "", "max_len": 40, "label": "Texto primera firma (vacío = por defecto)"},
                "second_label": {"type": "text", "default": "", "max_len": 40, "label": "Texto segunda firma (vacío = por defecto)"},
            },
        },
        "footer": {
            "label": "Pie de página",
            "options": {
                "show_page_numbers": {"type": "bool", "default": False, "label": "Mostrar numeración de páginas"},
                "text": {"type": "text", "default": "", "max_len": 200, "label": "Texto al pie"},
            },
        },
    },
    "preprint": {
        "header": {
            "label": "Encabezado (empresa)",
            "options": {
                "show_company": {"type": "bool", "default": True, "label": "Dibujar nombre y RIF de la empresa"},
            },
        },
        "client_block": {
            "label": "Bloque del cliente",
            "options": {
                "show_client": {"type": "bool", "default": True, "label": "Mostrar nombre del cliente"},
                "show_client_rif": {"type": "bool", "default": True, "label": "Mostrar RIF del cliente"},
                "show_client_phone": {"type": "bool", "default": True, "label": "Mostrar teléfono del cliente"},
                "show_client_address": {"type": "bool", "default": True, "label": "Mostrar dirección del cliente"},
            },
        },
        "meta": {
            "label": "Datos del documento",
            "options": {
                "show_doc_no": {"type": "bool", "default": True, "label": "Mostrar número de documento"},
                "show_date": {"type": "bool", "default": True, "label": "Mostrar fecha"},
                "offset_x_mm": {"type": "float", "default": 0.0, "min": -10, "max": 10, "step": 0.5, "label": "Ajuste horizontal X (mm, + derecha)"},
                "offset_y_mm": {"type": "float", "default": 0.0, "min": -10, "max": 10, "step": 0.5, "label": "Ajuste vertical Y (mm, + abajo)"},
            },
        },
        "items": {
            "label": "Detalle de artículos",
            "options": {
                "show_code": {"type": "bool", "default": True, "label": "Mostrar columna Código"},
                "show_unit_price": {"type": "bool", "default": True, "label": "Mostrar columna Precio unitario"},
                "show_iva": {"type": "bool", "default": True, "label": "Mostrar columna IVA %"},
                "show_total_ref": {"type": "bool", "default": True, "label": "Mostrar columna TOTAL REF."},
                "show_total_bs": {"type": "bool", "default": True, "label": "Mostrar columna TOTAL BS"},
                "rows_per_page": {"type": "int", "default": 18, "min": 1, "max": 18, "label": "Filas por página (máx. 18)"},
                "header_font_size": {"type": "enum", "default": "auto", "choices": ["auto", "small", "normal", "large"], "label": "Tamaño de letra del encabezado de tabla (auto = general)"},
                "body_font_size": {"type": "enum", "default": "auto", "choices": ["auto", "small", "normal", "large"], "label": "Tamaño de letra del cuerpo de la tabla (auto = general)"},
                "columns": {"type": "columns", "default": [], "label": "Columnas de la tabla"},
            },
        },
        "totals": {
            "label": "Totales",
            "options": {
                "dual_currency": {"type": "bool", "default": True, "label": "Mostrar total en Bs"},
                "show_rate": {"type": "bool", "default": True, "label": "Mostrar tasa de cambio BCV"},
            },
        },
        "notes": {"label": "Notas", "options": {}},
        "signature": {"label": "Firma", "options": {}},
    },
    "thermal": {
        "header": {
            "label": "Encabezado",
            "options": {
                "show_company": {"type": "bool", "default": True, "label": "Mostrar nombre de la empresa"},
                "show_rif": {"type": "bool", "default": True, "label": "Mostrar RIF"},
                "show_address": {"type": "bool", "default": True, "label": "Mostrar dirección"},
                "show_phone": {"type": "bool", "default": True, "label": "Mostrar teléfono"},
                "show_copy_label": {"type": "bool", "default": True, "label": "Mostrar etiqueta de copia"},
                "show_doc_title": {"type": "bool", "default": True, "label": "Mostrar título del documento"},
                "text": {"type": "text", "default": "", "max_len": 80, "label": "Texto adicional en encabezado"},
                "font_scale": {"type": "enum", "default": "normal", "choices": ["small", "normal", "large"], "label": "Tamaño de fuente"},
                "separator_style": {"type": "enum", "default": "dashed", "choices": ["dashed", "solid", "none"], "label": "Estilo de separador"},
            },
        },
        "meta": {
            "label": "Datos del documento",
            "options": {
                "show_doc_no": {"type": "bool", "default": True, "label": "Mostrar número de recibo"},
                "show_date": {"type": "bool", "default": True, "label": "Mostrar fecha y hora"},
                "show_client": {"type": "bool", "default": True, "label": "Mostrar cliente"},
                "show_client_rif": {"type": "bool", "default": True, "label": "Mostrar RIF del cliente"},
                "show_fiscal_control": {"type": "bool", "default": True, "label": "Mostrar Nro. de control fiscal"},
                "show_fiscal_machine": {"type": "bool", "default": True, "label": "Mostrar número de máquina fiscal"},
                "show_cashier": {"type": "bool", "default": True, "label": "Mostrar cajero"},
            },
        },
        "items": {
            "label": "Artículos",
            "options": {
                "name_lines": {"type": "int", "default": 2, "min": 1, "max": 3, "label": "Líneas por nombre de artículo"},
                "show_code": {"type": "bool", "default": False, "label": "Mostrar código del artículo"},
                "show_unit_price": {"type": "bool", "default": True, "label": "Mostrar precio unitario"},
                "show_qty": {"type": "bool", "default": True, "label": "Mostrar cantidad"},
                "show_unit": {"type": "bool", "default": True, "label": "Mostrar unidad después de la cantidad"},
                "show_line_total": {"type": "bool", "default": True, "label": "Mostrar importe por artículo"},
            },
        },
        "totals": {
            "label": "Totales",
            "options": {
                "show_discount": {"type": "bool", "default": True, "label": "Mostrar descuento"},
                "show_subtotal": {"type": "bool", "default": True, "label": "Mostrar subtotal"},
                "show_tax": {"type": "bool", "default": True, "label": "Mostrar IVA / impuesto"},
                "show_igtf": {"type": "enum", "default": "auto", "choices": ["auto", "show", "hide"], "label": "Mostrar IGTF (auto = igual que IVA / impuesto)"},
                "show_rate": {"type": "bool", "default": True, "label": "Mostrar tasa BCV"},
            },
        },
        "payments": {
            "label": "Pagos y cambio",
            "options": {
                "show_change": {"type": "bool", "default": True, "label": "Mostrar cambio"},
                "show_reference": {"type": "bool", "default": True, "label": "Mostrar referencia del pago"},
                "show_title": {"type": "bool", "default": True, "label": "Mostrar título del bloque de pagos"},
                "title": {"type": "text", "default": "", "max_len": 40, "label": "Título del bloque de pagos (vacío = predeterminado)"},
            },
        },
        "footer": {
            "label": "Pie",
            "options": {
                "show_thanks": {"type": "bool", "default": True, "label": "Mostrar mensaje de agradecimiento"},
                "thanks_text": {"type": "text", "default": "¡Gracias por su compra!", "max_len": 80, "label": "Mensaje de agradecimiento"},
                "text": {"type": "text", "default": "", "max_len": 120, "label": "Texto al pie"},
                "show_qr": {"type": "bool", "default": False, "label": "Mostrar código QR al pie"},
                "qr_content": {"type": "enum", "default": "doc_no", "choices": ["doc_no", "total", "custom"], "label": "Contenido del QR"},
                "qr_text": {"type": "text", "default": "", "max_len": 200, "label": "Texto personalizado del QR"},
                "qr_size_mm": {"type": "int", "default": 24, "min": 14, "max": 40, "label": "Tamaño del QR (mm)"},
                "qr_ec": {"type": "enum", "default": "M", "choices": ["L", "M", "Q", "H"], "label": "Nivel de corrección de errores del QR"},
                "show_barcode": {"type": "bool", "default": False, "label": "Mostrar código de barras al pie"},
                "barcode_content": {"type": "enum", "default": "doc_no", "choices": ["doc_no", "total"], "label": "Contenido del código de barras"},
                "barcode_format": {"type": "enum", "default": "code128", "choices": ["code128", "ean13"], "label": "Formato del código de barras (EAN13 solo válido para 12/13 dígitos)"},
                "barcode_width": {"type": "int", "default": 1, "min": 1, "max": 3, "label": "Grosor del código de barras"},
                "barcode_height_mm": {"type": "int", "default": 14, "min": 8, "max": 30, "label": "Alto del código de barras (mm)"},
                "copies": {"type": "int", "default": 1, "min": 1, "max": 5, "label": "Copias a imprimir"},
            },
        },
    },
    "report": {
        "header": {
            "label": "Encabezado",
            "options": {
                "show_company": {"type": "bool", "default": True, "label": "Mostrar nombre de la empresa"},
                "show_doc_no": {"type": "bool", "default": True, "label": "Mostrar número de documento"},
                "title_text": {"type": "text", "default": "", "max_len": 80, "label": "Título personalizado (vacío = por defecto)"},
                "title_color": {"type": "color", "default": "", "label": "Color del título (vacío = color por defecto)"},
                "page_margin_mm": {"type": "int", "default": 0, "min": 0, "max": 20, "label": "Margen lateral de página (mm, 0 = estándar)"},
            },
        },
        "parties": {
            "label": "Bloques laterales",
            "options": {
                "show_company": {"type": "bool", "default": True, "label": "Mostrar bloque izquierdo (empresa)"},
                "show_client": {"type": "bool", "default": True, "label": "Mostrar bloque derecho (resumen)"},
                "show_fiscal_base": {"type": "bool", "default": True, "label": "Mostrar Base imponible en resumen derecho"},
                "show_fiscal_iva": {"type": "bool", "default": True, "label": "Mostrar IVA en resumen derecho"},
                "show_fiscal_igtf": {"type": "bool", "default": True, "label": "Mostrar IGTF en resumen derecho"},
                "show_daily_sales": {"type": "bool", "default": True, "label": "Mostrar Ventas del día en resumen derecho (Acta diaria)"},
            },
        },
        "meta": {
            "label": "Datos del documento",
            "options": {
                "show_opening": {"type": "bool", "default": True, "label": "Mostrar línea Apertura (Acta Z)"},
                "show_closing": {"type": "bool", "default": True, "label": "Mostrar línea Cierre (Acta Z)"},
                "show_operator": {"type": "bool", "default": True, "label": "Mostrar línea Operador / Cerró (Acta Z)"},
                "show_operation_date": {"type": "bool", "default": True, "label": "Mostrar línea Fecha de operación (Acta diaria)"},
                "show_issued_at": {"type": "bool", "default": True, "label": "Mostrar línea Emitido (Acta diaria)"},
                "show_closed_shifts": {"type": "bool", "default": True, "label": "Mostrar línea Turnos cerrados (Acta diaria)"},
                "show_internal_note": {"type": "bool", "default": True, "label": "Mostrar línea Documento interno"},
            },
        },
        "items": {
            "label": "Tabla de datos",
            "options": {
                "rows_per_page": {"type": "int", "default": 0, "min": 0, "max": 60, "label": "Filas por página (0 = sin límite)"},
                "row_height_mm": {"type": "int", "default": 0, "min": 0, "max": 12, "label": "Altura de fila (mm, 0 = automática)"},
                "header_height_mm": {"type": "int", "default": 0, "min": 0, "max": 12, "label": "Altura de encabezado de tabla (mm, 0 = automática)"},
                "compact": {"type": "bool", "default": False, "label": "Filas compactas"},
                "font_size": {"type": "enum", "default": "normal", "choices": ["small", "normal", "large"], "label": "Tamaño de letra de la tabla"},
                "header_font_size": {"type": "enum", "default": "auto", "choices": ["auto", "small", "normal", "large"], "label": "Tamaño de letra del encabezado de tabla (auto = general)"},
                "body_font_size": {"type": "enum", "default": "auto", "choices": ["auto", "small", "normal", "large"], "label": "Tamaño de letra del cuerpo de la tabla (auto = general)"},
                "align": {"type": "enum", "default": "auto", "choices": ["auto", "left", "center"], "label": "Alineación de columnas"},
                "column_width": {"type": "enum", "default": "auto", "choices": ["auto", "equal", "first_wide"], "label": "Ancho de columnas"},
                "show_system": {"type": "bool", "default": True, "label": "Mostrar columna Sistema"},
                "show_real": {"type": "bool", "default": True, "label": "Mostrar columna Real"},
                "show_difference": {"type": "bool", "default": True, "label": "Mostrar columna Diferencia"},
                "show_cashier": {"type": "bool", "default": True, "label": "Mostrar columna Cajero (Acta diaria)"},
                "show_closed_at": {"type": "bool", "default": True, "label": "Mostrar columna Cierre (Acta diaria)"},
                "columns": {"type": "columns", "default": [], "label": "Columnas de la tabla"},
            },
        },
        "totals": {
            "label": "Totales",
            "options": {
                "show_bcv_rate": {"type": "bool", "default": True, "label": "Mostrar fila Tasa BCV (Acta Z)"},
                "show_revenue": {"type": "bool", "default": True, "label": "Mostrar fila Ventas del día (Acta Z)"},
                "show_opening_float": {"type": "bool", "default": True, "label": "Mostrar fila Fondo inicial (Acta Z)"},
                "show_shifts": {"type": "bool", "default": True, "label": "Mostrar fila Turnos consolidados (Acta diaria)"},
                "show_system_total": {"type": "bool", "default": True, "label": "Mostrar fila Sistema total (Acta diaria)"},
                "show_real_total": {"type": "bool", "default": True, "label": "Mostrar fila Real total (Acta diaria)"},
                "show_difference": {"type": "bool", "default": True, "label": "Mostrar fila Diferencia total"},
            },
        },
        "notes": {
            "label": "Observaciones",
            "options": {
                "text": {"type": "text", "default": "", "max_len": 200, "label": "Texto adicional"},
            },
        },
        "signatures": {
            "label": "Firmas",
            "options": {
                "first_label": {"type": "text", "default": "", "max_len": 40, "label": "Texto firma 1 (vacío = por defecto)"},
                "second_label": {"type": "text", "default": "", "max_len": 40, "label": "Texto firma 2 (vacío = por defecto)"},
                "third_label": {"type": "text", "default": "", "max_len": 40, "label": "Texto firma 3 (vacío = por defecto)"},
            },
        },
        "footer": {
            "label": "Pie de página",
            "options": {
                "show_page_numbers": {"type": "bool", "default": True, "label": "Mostrar numeración de páginas"},
                "text": {"type": "text", "default": "", "max_len": 200, "label": "Texto al pie"},
            },
        },
    },
    "statement": {
        "header": {
            "label": "Encabezado",
            "options": {
                "show_title": {"type": "bool", "default": True, "label": "Mostrar título del estado de cuenta"},
                "title_text": {"type": "text", "default": "", "max_len": 80, "label": "Título personalizado (vacío = por defecto)"},
                "show_date": {"type": "bool", "default": True, "label": "Mostrar fecha de emisión"},
                "date_format": {"type": "enum", "default": "YYYY-MM-DD", "choices": ["YYYY-MM-DD", "DD/MM/YYYY", "DD-MM-YYYY"], "label": "Formato de fecha"},
                "title_color": {"type": "color", "default": "", "label": "Color del título (vacío = color por defecto)"},
            },
        },
        "parties": {
            "label": "Empresa y cliente",
            "options": {
                "show_company": {"type": "bool", "default": True, "label": "Mostrar datos de la empresa"},
                "show_client": {"type": "bool", "default": True, "label": "Mostrar datos del cliente"},
                "show_client_address": {"type": "bool", "default": True, "label": "Mostrar dirección del cliente"},
                "show_client_phone": {"type": "bool", "default": True, "label": "Mostrar teléfono del cliente"},
            },
        },
        "totals": {
            "label": "Deuda total y vencida",
            "options": {
                "show_total_debt": {"type": "bool", "default": True, "label": "Mostrar deuda total"},
                "show_overdue": {"type": "bool", "default": True, "label": "Mostrar monto vencido"},
            },
        },
        "items": {
            "label": "Facturas pendientes",
            "options": {
                "show_due_date": {"type": "bool", "default": True, "label": "Mostrar columna Vencimiento"},
                "show_days_overdue": {"type": "bool", "default": True, "label": "Mostrar columna Días vencidos"},
                "show_total": {"type": "bool", "default": True, "label": "Mostrar columna Total"},
                "show_paid": {"type": "bool", "default": True, "label": "Mostrar columna Pagado"},
                "show_pending": {"type": "bool", "default": True, "label": "Mostrar columna Pendiente"},
                "highlight_overdue": {"type": "bool", "default": True, "label": "Resaltar días vencidos en rojo"},
                "columns": {"type": "columns", "default": [], "label": "Columnas de la tabla"},
            },
        },
        "footer": {
            "label": "Pie de página",
            "options": {
                "show_page_numbers": {"type": "bool", "default": True, "label": "Mostrar numeración de páginas"},
                "text": {"type": "text", "default": "", "max_len": 200, "label": "Texto al pie"},
            },
        },
    },
    "payslip": {
        "header": {"label": "Encabezado", "options": {
            "show_company": {"type": "bool", "default": True, "label": "Mostrar nombre y RIF de la empresa"},
            "show_address": {"type": "bool", "default": True, "label": "Mostrar dirección de la empresa"},
            "show_phone": {"type": "bool", "default": True, "label": "Mostrar teléfono de la empresa"},
            "show_doc_no": {"type": "bool", "default": True, "label": "Mostrar número de recibo"},
            "title_text": {"type": "text", "default": "", "max_len": 80, "label": "Título personalizado (vacío = por defecto)"},
        }},
        "items": {
            "label": "Conceptos de nómina",
            "options": {
                "show_asig_bs": {"type": "bool", "default": True, "label": "Mostrar columna Asig. Bs"},
                "show_asig_usd": {"type": "bool", "default": True, "label": "Mostrar columna Asig. USD"},
                "show_ded_bs": {"type": "bool", "default": True, "label": "Mostrar columna Ded. Bs"},
                "show_ded_usd": {"type": "bool", "default": True, "label": "Mostrar columna Ded. USD"},
                "show_employer_contributions": {"type": "bool", "default": True, "label": "Mostrar aportes patronales (informativo)"},
                "row_height_mm": {"type": "int", "default": 0, "min": 0, "max": 12, "label": "Altura de fila (mm, 0 = automática)"},
                "header_height_mm": {"type": "int", "default": 0, "min": 0, "max": 10, "label": "Altura de encabezado de tabla (mm, 0 = automática)"},
                "columns": {"type": "columns", "default": [], "label": "Columnas de la tabla"},
            },
        },
        "totals": {
            "label": "Totales y neto a pagar",
            "options": {
                "show_payment_status": {"type": "bool", "default": True, "label": "Mostrar estado y forma de pago"},
                "emphasize_net": {"type": "bool", "default": True, "label": "Resaltar monto neto a pagar"},
            },
        },
        "signatures": {
            "label": "Firmas",
            "options": {
                "left_label": {"type": "text", "default": "", "max_len": 40, "label": "Texto de firma izquierda (vacío = por defecto)"},
                "right_label": {"type": "text", "default": "", "max_len": 40, "label": "Texto de firma derecha (vacío = por defecto)"},
            },
        },
        "footer": {
            "label": "Pie de página",
            "options": {
                "text": {"type": "text", "default": "", "max_len": 200, "label": "Texto al pie"},
            },
        },
    },
    "label": {
        "name": {
            "label": "Nombre del artículo",
            "options": {
                "lines": {"type": "int", "default": 2, "min": 1, "max": 4, "label": "Líneas del nombre"},
                "show_brand": {"type": "bool", "default": True, "label": "Mostrar marca"},
                "font_size": {"type": "int", "default": 0, "min": 0, "max": 24, "label": "Tamaño de fuente (pt, 0 = automático)"},
                "align": {"type": "enum", "default": "center", "choices": ["left", "center", "right"], "label": "Alineación del nombre"},
                "uppercase": {"type": "bool", "default": False, "label": "Nombre en mayúsculas"},
            },
        },
        "barcode": {
            "label": "Código de barras",
            "options": {
                "format": {"type": "enum", "default": "auto", "choices": ["auto", "ean13", "code128", "qr"], "label": "Formato del código (qr = código QR)"},
                "height_mm": {"type": "int", "default": 12, "min": 5, "max": 25, "label": "Alto del código / tamaño del QR (mm)"},
                "show_text": {"type": "bool", "default": True, "label": "Mostrar número bajo el código"},
            },
        },
        "price": {
            "label": "Precio",
            "options": {
                "show_usd": {"type": "bool", "default": True, "label": "Mostrar precio en USD"},
                "show_bs": {"type": "bool", "default": True, "label": "Mostrar precio en Bs"},
                "show_discount": {"type": "bool", "default": False, "label": "Mostrar descuento"},
                "font_size": {"type": "int", "default": 0, "min": 0, "max": 28, "label": "Tamaño de fuente (pt, 0 = automático)"},
                "align": {"type": "enum", "default": "right", "choices": ["left", "center", "right"], "label": "Alineación del precio"},
            },
        },
        "product_code": {
            "label": "Código y referencia",
            "options": {
                "show_product_code": {"type": "bool", "default": True, "label": "Mostrar código del producto"},
                "show_code": {"type": "bool", "default": True, "label": "Mostrar código interno"},
                "font_size": {"type": "int", "default": 0, "min": 0, "max": 18, "label": "Tamaño de fuente (pt, 0 = automático)"},
                "align": {"type": "enum", "default": "left", "choices": ["left", "center", "right"], "label": "Alineación de códigos"},
            },
        },
        "type": {
            "label": "Tipo / categoría",
            "options": {
                "show_type": {"type": "bool", "default": True, "label": "Mostrar categoría"},
                "font_size": {"type": "int", "default": 0, "min": 0, "max": 18, "label": "Tamaño de fuente (pt, 0 = automático)"},
                "align": {"type": "enum", "default": "left", "choices": ["left", "center", "right"], "label": "Alineación del tipo"},
            },
        },
    },
}

DEFAULT_ORDER: dict[str, list[str]] = {
    "pdf": ["header", "parties", "meta", "items", "totals", "payments", "notes", "signatures", "footer"],
    "preprint": ["header", "client_block", "meta", "items", "totals", "notes", "signature"],
    "thermal": ["header", "meta", "items", "totals", "payments", "footer"],
    "label": ["name", "barcode", "price", "product_code", "type"],
    "report": ["header", "parties", "meta", "items", "totals", "notes", "signatures", "footer"],
    "statement": ["header", "parties", "totals", "items", "footer"],
    "payslip": ["header", "items", "totals", "signatures", "footer"],
}

# 复用 A4 纸张但使用专属区块定义的单据（避免给每种单据暴露无效参数）
DOC_FAMILY: dict[str, str] = {
    "client_statement": "statement",
    "shift_close": "report",
    "daily_close": "report",
    "payroll_slip": "payslip",
}

# 不同单据在默认模板里关掉的区块（其它区块默认开启）
_DOC_DEFAULT_DISABLED: dict[str, set[str]] = {
    "sales_order": {"signatures"},
    "quotation": {"signatures"},
    "control_interno": set(),
    "purchase_order": set(),
    "sales_receipt": set(),
    "label": set(),
    "client_statement": set(),
    "shift_close": set(),
    "daily_close": set(),
    "payroll_slip": set(),
}

# 单据级别的默认选项覆盖：必须等于该构建器「改造前写死在代码里的参数」，
# 这样内置默认模板用起来与升级前逐字节一致。
_DOC_OPTION_OVERRIDES: dict[str, dict[str, dict[str, Any]]] = {
    "sales_order": {
        "header": {"title_color": "#c00000"},
        "items": {"rows_per_page": 25, "compact": True},
        "totals": {"dual_currency": True, "pin_to_footer": True, "show_bcv_rate": True},
        "footer": {"show_page_numbers": False},
    },
    "quotation": {
        "items": {"rows_per_page": 25, "compact": True},
        "totals": {"dual_currency": True, "pin_to_footer": True, "show_bcv_rate": True},
        "footer": {"show_page_numbers": False},
    },
    "purchase_order": {
        "items": {"rows_per_page": 0, "compact": False},
        "totals": {"dual_currency": True, "pin_to_footer": False, "show_bcv_rate": True},
        "footer": {"show_page_numbers": True},
    },
    "shift_close": {
        "items": {"rows_per_page": 0, "compact": False},
        "footer": {"show_page_numbers": True},
    },
    "daily_close": {
        "items": {"rows_per_page": 0, "compact": False},
        "footer": {"show_page_numbers": True},
    },
}

# 纸张级别的默认选项覆盖（58 mm 更窄：默认不印地址、商品名 1 行）
_PAPER_OPTION_OVERRIDES: dict[str, dict[str, dict[str, Any]]] = {
    "thermal58": {
        "header": {"show_address": False, "show_phone": False},
        "items": {"name_lines": 1},
    },
}


# ---------------------------------------------------------------------------
# 组合键辅助
# ---------------------------------------------------------------------------


def paper_family(paper: str) -> str:
    return PAPERS[paper]["family"]


def doc_family(doc_type: str, paper: str) -> str:
    """单据的区块家族：优先单据专属家族，否则按纸张家族。"""
    return DOC_FAMILY.get(doc_type) or paper_family(paper)


def iterate_combos():
    """按注册表顺序产出全部 (doc_type, paper, renderer)。"""
    for doc_type, doc in DOC_TYPES.items():
        for paper in doc["papers"]:
            for renderer in doc["renderers"]:
                yield doc_type, paper, renderer


def combo_exists(doc_type: str, paper: str, renderer: str) -> bool:
    doc = DOC_TYPES.get(doc_type)
    if not doc:
        return False
    if paper not in doc["papers"] or paper not in PAPERS:
        return False
    return renderer in doc["renderers"]


def ensure_combo(doc_type: str, paper: str, renderer: str) -> None:
    if combo_exists(doc_type, paper, renderer):
        return
    raise TemplateNotFoundError(f"模板组合不存在：{doc_type} / {paper} / {renderer}")


def _default_options(family: str, block_type: str) -> dict[str, Any]:
    specs = BLOCK_DEFS[family][block_type]["options"]
    return {key: deepcopy(spec["default"]) for key, spec in specs.items()}


def default_body(doc_type: str, paper: str, renderer: str) -> dict[str, Any]:
    """生成某组合的内置默认模板 body（= 升级前写死的版式）。"""
    ensure_combo(doc_type, paper, renderer)
    family = doc_family(doc_type, paper)
    disabled = _DOC_DEFAULT_DISABLED.get(doc_type, set())
    overrides = _PAPER_OPTION_OVERRIDES.get(paper, {})
    doc_overrides = _DOC_OPTION_OVERRIDES.get(doc_type, {})
    body: dict[str, Any] = {"schema": SCHEMA_VERSION, "settings": dict(TEMPLATE_SETTINGS_DEFAULTS)}
    if family == "label":
        body["paper_size"] = dict(DEFAULT_LABEL_SIZE)
        body["layout"] = dict(LABEL_LAYOUT_DEFAULTS)
    blocks = []
    for block_type in DEFAULT_ORDER[family]:
        options = _default_options(family, block_type)
        options.update(overrides.get(block_type, {}))
        options.update(doc_overrides.get(block_type, {}))
        if block_type == "items" and doc_type in TABLE_COLUMN_DEFS:
            options["columns"] = _default_columns(doc_type, options)
        blocks.append(
            {
                "type": block_type,
                "enabled": block_type not in disabled,
                "options": options,
            }
        )
    body["blocks"] = blocks
    return body


# ---------------------------------------------------------------------------
# 校验
# ---------------------------------------------------------------------------


def _validate_option_value(block_type: str, key: str, spec: dict[str, Any], value: Any) -> Any:
    kind = spec["type"]
    label = f"{block_type}.{key}"
    if kind == "bool":
        if not isinstance(value, bool):
            raise TemplateValidationError("OPTION_TYPE", f"{label} 必须是布尔值")
        return value
    if kind == "int":
        if isinstance(value, bool) or not isinstance(value, int):
            raise TemplateValidationError("OPTION_TYPE", f"{label} 必须是整数")
        if value < spec["min"] or value > spec["max"]:
            raise TemplateValidationError(
                "OPTION_RANGE", f"{label} 须在 {spec['min']}–{spec['max']} 之间"
            )
        return value
    if kind == "float":
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
            raise TemplateValidationError("OPTION_TYPE", f"{label} 必须是数字")
        number = round(float(value), 2)
        if number < spec["min"] or number > spec["max"]:
            raise TemplateValidationError(
                "OPTION_RANGE", f"{label} 须在 {spec['min']}–{spec['max']} 之间"
            )
        return number
    if kind == "text":
        if not isinstance(value, str):
            raise TemplateValidationError("OPTION_TYPE", f"{label} 必须是文本")
        text = value.strip()
        if len(text) > spec["max_len"]:
            raise TemplateValidationError(
                "OPTION_TOO_LONG", f"{label} 最长 {spec['max_len']} 个字符"
            )
        return text
    if kind == "color":
        if not isinstance(value, str):
            raise TemplateValidationError("OPTION_TYPE", f"{label} 必须是颜色值")
        text = value.strip()
        if text and not _COLOR_RE.match(text):
            raise TemplateValidationError("OPTION_COLOR", f"{label} 须为 #RRGGBB 或留空")
        return text.lower()
    if kind == "enum":
        if value not in spec["choices"]:
            raise TemplateValidationError(
                "OPTION_ENUM", f"{label} 只能是 {' / '.join(spec['choices'])}"
            )
        return value
    raise TemplateValidationError("OPTION_SPEC", f"{label} 的选项定义无效")


def _validate_options(
    doc_type: str, family: str, block_type: str, raw_options: Any
) -> dict[str, Any]:
    specs = BLOCK_DEFS[family][block_type]["options"]
    if raw_options is None:
        raw_options = {}
    if not isinstance(raw_options, dict):
        raise TemplateValidationError("BLOCK_OPTIONS_NOT_OBJECT", f"区块 {block_type} 的 options 必须是对象")
    unknown = sorted(set(raw_options) - set(specs))
    if unknown:
        raise TemplateValidationError(
            "OPTION_UNKNOWN", f"区块 {block_type} 含未知选项：{', '.join(unknown)}"
        )
    normalized: dict[str, Any] = {}
    for key, spec in specs.items():
        if key == "columns":
            normalized[key] = _normalize_columns(doc_type, raw_options.get(key), raw_options)
            continue
        value = raw_options.get(key, deepcopy(spec["default"]))
        normalized[key] = _validate_option_value(block_type, key, spec, value)
    return normalized


def _validate_paper_size(size: Any) -> dict[str, float]:
    if not isinstance(size, dict):
        raise TemplateValidationError("PAPER_SIZE_INVALID", "paper_size 必须是 {width_mm, height_mm}")
    normalized: dict[str, float] = {}
    for key in ("width_mm", "height_mm"):
        value = size.get(key)
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
            raise TemplateValidationError("PAPER_SIZE_INVALID", f"paper_size.{key} 必须是数字（毫米）")
        lo, hi = LABEL_SIZE_LIMITS[key]
        if value < lo or value > hi:
            raise TemplateValidationError(
                "PAPER_SIZE_RANGE", f"标签 {key} 须在 {int(lo)}–{int(hi)} mm 之间"
            )
        normalized[key] = round(float(value), 1)
    return normalized


def _validate_label_layout(raw: Any) -> dict[str, Any]:
    if raw is None:
        raw = {}
    if not isinstance(raw, dict):
        raise TemplateValidationError("LAYOUT_INVALID", "layout 必须是对象")
    unknown = sorted(set(raw) - set(LABEL_LAYOUT_SPECS))
    if unknown:
        raise TemplateValidationError(
            "LAYOUT_UNKNOWN", f"layout 含未知选项：{', '.join(unknown)}"
        )
    normalized: dict[str, Any] = {}
    for key, spec in LABEL_LAYOUT_SPECS.items():
        value = raw.get(key, deepcopy(spec["default"]))
        normalized[key] = _validate_option_value("layout", key, spec, value)
    return normalized


def _validate_positions(raw: Any, family: str) -> Optional[dict[str, dict[str, Any]]]:
    if raw is None:
        return None
    if not isinstance(raw, dict):
        raise TemplateValidationError("POSITIONS_INVALID", "positions 必须是对象")
    allowed_fields = POSITION_FIELDS_BY_FAMILY[family]
    allowed_blocks = POSITION_BLOCKS_BY_FAMILY[family]
    normalized: dict[str, dict[str, Any]] = {}
    for block_type, box in raw.items():
        if block_type not in allowed_blocks:
            raise TemplateValidationError(
                "POSITION_UNKNOWN_BLOCK", f"positions 含不支持的区块：{block_type}"
            )
        if not isinstance(box, dict):
            raise TemplateValidationError("POSITION_INVALID", f"区块 {block_type} 的位置必须是对象")
        unknown = sorted(set(box) - set(allowed_fields))
        if unknown:
            raise TemplateValidationError(
                "POSITION_FIELD_UNKNOWN",
                f"区块 {block_type} 的位置不支持：{', '.join(unknown)}",
            )
        item: dict[str, Any] = {}
        for key, value in box.items():
            spec = POSITION_SPECS[key]
            item[key] = _validate_option_value("positions", key, spec, value)
        if item:
            normalized[block_type] = item
    return normalized or None


def _validate_template_settings(raw: Any) -> dict[str, Any]:
    if raw is None:
        raw = {}
    if not isinstance(raw, dict):
        raise TemplateValidationError("SETTINGS_INVALID", "settings 必须是对象")
    unknown = sorted(set(raw) - set(TEMPLATE_SETTINGS_SPECS))
    if unknown:
        raise TemplateValidationError(
            "SETTINGS_UNKNOWN", f"settings 含未知选项：{', '.join(unknown)}"
        )
    normalized: dict[str, Any] = {}
    for key, spec in TEMPLATE_SETTINGS_SPECS.items():
        value = raw.get(key, deepcopy(spec["default"]))
        normalized[key] = _validate_option_value("settings", key, spec, value)
    return normalized


def validate_body(body: Any, *, doc_type: str, paper: str, renderer: str) -> dict[str, Any]:
    """校验并规范化模板 body。

    - 未知区块 / 重复区块 / 未知选项 / 类型或范围不对 → TemplateValidationError
    - 未列出的区块补到末尾且默认关闭，保证编辑器拿到的区块列表完整
    """
    ensure_combo(doc_type, paper, renderer)
    if not isinstance(body, dict):
        raise TemplateValidationError("BODY_NOT_OBJECT", "模板 body 必须是 JSON 对象")
    schema = body.get("schema", SCHEMA_VERSION)
    if isinstance(schema, bool) or schema != SCHEMA_VERSION:
        raise TemplateValidationError(
            "SCHEMA_UNSUPPORTED", f"不支持的模板 schema：{schema!r}（当前 {SCHEMA_VERSION}）"
        )

    family = doc_family(doc_type, paper)
    block_defs = BLOCK_DEFS[family]
    order = DEFAULT_ORDER[family]

    raw_blocks = body.get("blocks")
    if not isinstance(raw_blocks, list):
        raise TemplateValidationError("BLOCKS_NOT_LIST", "blocks 必须是数组")

    seen: set[str] = set()
    normalized_blocks: list[dict[str, Any]] = []
    for index, raw in enumerate(raw_blocks):
        if not isinstance(raw, dict):
            raise TemplateValidationError("BLOCK_NOT_OBJECT", f"第 {index + 1} 个区块必须是对象")
        block_type = raw.get("type")
        if not isinstance(block_type, str) or block_type not in block_defs:
            raise TemplateValidationError("BLOCK_UNKNOWN", f"第 {index + 1} 个区块类型无效：{block_type!r}")
        if block_type in seen:
            raise TemplateValidationError("BLOCK_DUPLICATE", f"区块重复：{block_type}")
        seen.add(block_type)
        enabled = raw.get("enabled", True)
        if not isinstance(enabled, bool):
            raise TemplateValidationError("BLOCK_ENABLED_NOT_BOOL", f"区块 {block_type} 的 enabled 必须是布尔值")
        normalized_blocks.append(
            {
                "type": block_type,
                "enabled": enabled,
                "options": _validate_options(doc_type, family, block_type, raw.get("options")),
            }
        )

    overrides = _PAPER_OPTION_OVERRIDES.get(paper, {})
    doc_overrides = _DOC_OPTION_OVERRIDES.get(doc_type, {})
    for block_type in order:
        if block_type not in seen:
            options = _default_options(family, block_type)
            options.update(overrides.get(block_type, {}))
            options.update(doc_overrides.get(block_type, {}))
            if block_type == "items" and doc_type in TABLE_COLUMN_DEFS:
                options["columns"] = _default_columns(doc_type, options)
            normalized_blocks.append(
                {
                    "type": block_type,
                    "enabled": False,
                    "options": options,
                }
            )

    result: dict[str, Any] = {
        "schema": SCHEMA_VERSION,
        "settings": _validate_template_settings(body.get("settings")),
    }
    if family == "label":
        result["paper_size"] = _validate_paper_size(body.get("paper_size", DEFAULT_LABEL_SIZE))
        result["layout"] = _validate_label_layout(body.get("layout"))
    else:
        if "paper_size" in body:
            raise TemplateValidationError("PAPER_SIZE_NOT_ALLOWED", "只有标签（label）模板可以设置 paper_size")
        if "layout" in body:
            raise TemplateValidationError("LAYOUT_NOT_ALLOWED", "只有标签（label）模板可以设置 layout")
        if "positions" in body and family not in POSITION_FIELDS_BY_FAMILY:
            raise TemplateValidationError(
                "POSITIONS_NOT_ALLOWED", "只有 A4 与标签模板可以设置 positions"
            )
    if family in POSITION_FIELDS_BY_FAMILY:
        positions = _validate_positions(body.get("positions"), family)
        if positions:
            result["positions"] = positions
    result["blocks"] = normalized_blocks
    return result


# ---------------------------------------------------------------------------
# 查询 / 解析
# ---------------------------------------------------------------------------


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _fmt_dt(value: Optional[datetime]) -> Optional[str]:
    return value.strftime("%Y-%m-%d %H:%M:%S") if value else None


def _key_filter(doc_type: str, paper: str, renderer: str, store_id: Optional[int]):
    return (
        PrintTemplate.doc_type == doc_type,
        PrintTemplate.paper == paper,
        PrintTemplate.renderer == renderer,
        PrintTemplate.store_id == store_id,
    )


def _rows_for_key(session: Session, doc_type: str, paper: str, renderer: str, store_id: Optional[int] = None) -> list[PrintTemplate]:
    stmt = (
        select(PrintTemplate)
        .where(*_key_filter(doc_type, paper, renderer, store_id))
        .order_by(PrintTemplate.version.desc())
    )
    return list(session.exec(stmt).all())


def _parse_body(raw: Optional[str]) -> Optional[dict[str, Any]]:
    try:
        parsed = json.loads(raw or "")
    except (TypeError, ValueError):
        return None
    return parsed if isinstance(parsed, dict) else None


def get_active_template(
    session: Session,
    doc_type: str,
    paper: str,
    renderer: str,
    store_id: Optional[int] = None,
) -> Optional[PrintTemplate]:
    for row in _rows_for_key(session, doc_type, paper, renderer, store_id):
        if row.status == STATUS_ACTIVE:
            return row
    return None


def hydrate_body(doc_type: str, paper: str, renderer: str, body: Optional[dict[str, Any]]) -> dict[str, Any]:
    """给存量模板 body 补齐新增选项的默认值（只补缺省键，不改已保存值）。"""
    if not isinstance(body, dict):
        return {}
    defaults = {
        b["type"]: b.get("options") or {}
        for b in default_body(doc_type, paper, renderer).get("blocks", [])
        if isinstance(b, dict)
    }
    blocks = []
    for block in body.get("blocks") or []:
        if not isinstance(block, dict):
            continue
        item = dict(block)
        btype = str(item.get("type") or "")
        if btype in defaults:
            raw_opts = item.get("options") or {}
            # 丢弃已从定义中移除的旧选项（避免老模板保存时触发 OPTION_UNKNOWN）
            opts = {k: v for k, v in raw_opts.items() if k in defaults[btype]}
            for key, value in defaults[btype].items():
                if key not in opts:
                    opts[key] = value
            if btype == "items" and doc_type in TABLE_COLUMN_DEFS:
                try:
                    opts["columns"] = _normalize_columns(doc_type, raw_opts.get("columns"), opts)
                except TemplateValidationError:
                    opts["columns"] = _default_columns(doc_type, opts)
            item["options"] = opts
        blocks.append(item)
    raw_settings = body.get("settings") if isinstance(body.get("settings"), dict) else {}
    settings = {key: raw_settings.get(key, deepcopy(default)) for key, default in TEMPLATE_SETTINGS_DEFAULTS.items()}
    result = {**body, "settings": settings, "blocks": blocks}
    if doc_family(doc_type, paper) == "label":
        raw_layout = body.get("layout") if isinstance(body.get("layout"), dict) else {}
        result["layout"] = {
            key: raw_layout.get(key, deepcopy(default)) for key, default in LABEL_LAYOUT_DEFAULTS.items()
        }
    return result


def resolve_template(
    session: Session,
    doc_type: str,
    paper: str,
    renderer: str,
    store_id: Optional[int] = None,
) -> dict[str, Any]:
    """解析某组合当前生效的模板。

    返回 {"source": "builtin"|"custom", "template_id", "version", "name",
           "updated_at", "updated_by", "body"}。
    没有生效自定义模板、或存量 body 损坏 → 回落到内置默认，绝不让打印失败。
    """
    ensure_combo(doc_type, paper, renderer)
    row = get_active_template(session, doc_type, paper, renderer, store_id)
    if row is None and store_id is not None:
        row = get_active_template(session, doc_type, paper, renderer, None)
    if row is not None:
        body = _parse_body(row.body)
        if body is not None and body.get("schema") == SCHEMA_VERSION:
            return {
                "source": "custom",
                "template_id": row.id,
                "version": row.version,
                "name": row.name,
                "updated_at": _fmt_dt(row.updated_at),
                "updated_by": row.updated_by,
                "body": hydrate_body(doc_type, paper, renderer, body),
            }
    return {
        "source": "builtin",
        "template_id": None,
        "version": None,
        "name": "",
        "updated_at": None,
        "updated_by": "",
        "body": default_body(doc_type, paper, renderer),
    }


def layout_blocks(layout: Optional[dict[str, Any]]) -> Optional[dict[str, dict[str, Any]]]:
    """把模板 body 折成 {block_type: options}（只含 enabled 的区块）。

    layout 为空 → None，渲染器据此走「不读模板」的旧代码路径。
    """
    if not layout:
        return None
    blocks: dict[str, dict[str, Any]] = {}
    for block in layout.get("blocks") or []:
        if not isinstance(block, dict) or not block.get("enabled"):
            continue
        options = block.get("options")
        blocks[str(block.get("type") or "")] = options if isinstance(options, dict) else {}
    return blocks


def layout_settings(layout: Optional[dict[str, Any]]) -> dict[str, Any]:
    """读取模板 body.settings（缺省回落到默认值，老模板/None 安全）。"""
    raw = layout.get("settings") if isinstance(layout, dict) and isinstance(layout.get("settings"), dict) else {}
    copies = raw.get("copies", 1)
    try:
        copies = max(1, min(5, int(copies)))
    except (TypeError, ValueError):
        copies = 1
    return {
        "copies": copies,
        "hide_empty_blocks": bool(raw.get("hide_empty_blocks", False)),
    }


def apply_pdf_copies(pdf_path: str, layout: Optional[dict[str, Any]]) -> None:
    """模板设置了默认份数时，把生成好的 PDF 整份重复合并。默认 1 份不碰文件。"""
    copies = layout_settings(layout)["copies"]
    if copies <= 1:
        return
    import os
    import fitz

    src = fitz.open(pdf_path)
    out = fitz.open()
    try:
        for _ in range(copies):
            out.insert_pdf(src)
        tmp = f"{pdf_path}.copies.pdf"
        out.save(tmp)
    finally:
        src.close()
        out.close()
    os.replace(tmp, pdf_path)


def template_layout(session: Session, doc_type: str, paper: str, renderer: str = "pdf") -> Optional[dict[str, Any]]:
    """给渲染器用的 layout：只有「用户自定义且已发布」才返回 body。

    没有自定义生效模板 → None，渲染器走改造前的旧路径（升级当天输出零变化）。
    """
    resolved = resolve_template(session, doc_type, paper, renderer)
    if resolved["source"] != "custom":
        return None
    return resolved["body"]


def _row_summary(row: PrintTemplate) -> dict[str, Any]:
    return {
        "id": row.id,
        "doc_type": row.doc_type,
        "paper": row.paper,
        "renderer": row.renderer,
        "store_id": row.store_id,
        "version": row.version,
        "status": row.status,
        "name": row.name,
        "note": row.note,
        "updated_by": row.updated_by,
        "created_at": _fmt_dt(row.created_at),
        "updated_at": _fmt_dt(row.updated_at),
    }


def list_combos(session: Session, store_id: Optional[int] = None) -> list[dict[str, Any]]:
    """全部「单据 × 纸张 × 渲染器」组合的状态摘要（给设置页列表用）。"""
    stmt = (
        select(PrintTemplate)
        .where(PrintTemplate.store_id == store_id)
        .order_by(PrintTemplate.version.desc())
    )
    rows_by_key: dict[tuple[str, str, str], list[PrintTemplate]] = {}
    for row in session.exec(stmt).all():
        rows_by_key.setdefault((row.doc_type, row.paper, row.renderer), []).append(row)

    result: list[dict[str, Any]] = []
    for doc_type, paper, renderer in iterate_combos():
        rows = rows_by_key.get((doc_type, paper, renderer), [])
        active = next((r for r in rows if r.status == STATUS_ACTIVE), None)
        draft = next((r for r in rows if r.status == STATUS_DRAFT), None)
        result.append(
            {
                "doc_type": doc_type,
                "doc_label": DOC_TYPES[doc_type]["label"],
                "paper": paper,
                "paper_label": PAPERS[paper]["label"],
                "renderer": renderer,
                "renderer_label": RENDERER_LABELS[renderer],
                "source": "custom" if active else "builtin",
                "active_version": active.version if active else None,
                "active_template_id": active.id if active else None,
                "active_updated_at": _fmt_dt(active.updated_at) if active else None,
                "active_updated_by": active.updated_by if active else "",
                "has_draft": draft is not None,
                "draft_version": draft.version if draft else None,
                "version_count": len(rows),
                "latest_version": rows[0].version if rows else None,
            }
        )
    return result


def list_versions(session: Session, doc_type: str, paper: str, renderer: str, store_id: Optional[int] = None) -> list[dict[str, Any]]:
    ensure_combo(doc_type, paper, renderer)
    return [_row_summary(row) for row in _rows_for_key(session, doc_type, paper, renderer, store_id)]


def get_version_detail(session: Session, doc_type: str, paper: str, renderer: str, version: int, store_id: Optional[int] = None) -> dict[str, Any]:
    ensure_combo(doc_type, paper, renderer)
    row = next(
        (r for r in _rows_for_key(session, doc_type, paper, renderer, store_id) if r.version == version),
        None,
    )
    if row is None:
        raise TemplateNotFoundError(f"模板版本不存在：{doc_type} / {paper} / {renderer} v{version}")
    summary = _row_summary(row)
    summary["body"] = hydrate_body(doc_type, paper, renderer, _parse_body(row.body))
    return summary


# ---------------------------------------------------------------------------
# 写入：保存 / 发布 / 回滚 / 恢复默认
# ---------------------------------------------------------------------------


def save_template(
    session: Session,
    doc_type: str,
    paper: str,
    renderer: str,
    body: Any,
    *,
    name: str = "",
    note: str = "",
    activate: bool = False,
    username: str = "",
    store_id: Optional[int] = None,
) -> PrintTemplate:
    """校验 body，存为新版本（草稿或直接发布）。不 commit，由调用方提交并写审计。"""
    normalized = validate_body(body, doc_type=doc_type, paper=paper, renderer=renderer)
    rows = _rows_for_key(session, doc_type, paper, renderer, store_id)
    next_version = (rows[0].version if rows else 0) + 1
    now = _utcnow()
    if activate:
        for row in rows:
            if row.status == STATUS_ACTIVE:
                row.status = STATUS_ARCHIVED
                row.updated_at = now
                session.add(row)
    new_row = PrintTemplate(
        doc_type=doc_type,
        paper=paper,
        renderer=renderer,
        store_id=store_id,
        version=next_version,
        status=STATUS_ACTIVE if activate else STATUS_DRAFT,
        name=(name or "").strip()[:120],
        body=json.dumps(normalized, ensure_ascii=False, separators=(",", ":")),
        note=(note or "").strip()[:255],
        updated_by=(username or "")[:64],
        created_at=now,
        updated_at=now,
    )
    session.add(new_row)
    session.flush()
    return new_row


def activate_version(
    session: Session,
    doc_type: str,
    paper: str,
    renderer: str,
    version: int,
    *,
    username: str = "",
    store_id: Optional[int] = None,
) -> PrintTemplate:
    """把指定版本设为生效；同 key 原 active 归档。不 commit。"""
    ensure_combo(doc_type, paper, renderer)
    rows = _rows_for_key(session, doc_type, paper, renderer, store_id)
    target = next((r for r in rows if r.version == version), None)
    if target is None:
        raise TemplateNotFoundError(f"模板版本不存在：{doc_type} / {paper} / {renderer} v{version}")
    if target.status == STATUS_ACTIVE:
        return target
    now = _utcnow()
    actor_name = (username or "")[:64]
    for row in rows:
        if row.status == STATUS_ACTIVE:
            row.status = STATUS_ARCHIVED
            row.updated_at = now
            row.updated_by = actor_name
            session.add(row)
    target.status = STATUS_ACTIVE
    target.updated_at = now
    target.updated_by = actor_name
    session.add(target)
    session.flush()
    return target


def delete_drafts(
    session: Session,
    doc_type: str,
    paper: str,
    renderer: str,
    *,
    version: Optional[int] = None,
    store_id: Optional[int] = None,
) -> list[int]:
    """删除草稿版本（version=None 删除该组合全部草稿；不影响 active/archived）。不 commit。"""
    ensure_combo(doc_type, paper, renderer)
    rows = _rows_for_key(session, doc_type, paper, renderer, store_id)
    targets = [
        row
        for row in rows
        if row.status == STATUS_DRAFT and (version is None or row.version == version)
    ]
    if version is not None and not targets:
        raise TemplateNotFoundError(
            f"草稿版本不存在：{doc_type} / {paper} / {renderer} v{version}"
        )
    deleted = [row.version for row in targets]
    for row in targets:
        session.delete(row)
    session.flush()
    return deleted


def reset_template(
    session: Session,
    doc_type: str,
    paper: str,
    renderer: str,
    *,
    username: str = "",
    store_id: Optional[int] = None,
) -> int:
    """恢复内置默认：停用当前生效的自定义版本（历史保留）。返回被停用的条数。不 commit。"""
    ensure_combo(doc_type, paper, renderer)
    now = _utcnow()
    actor_name = (username or "")[:64]
    deactivated = 0
    for row in _rows_for_key(session, doc_type, paper, renderer, store_id):
        if row.status == STATUS_ACTIVE:
            row.status = STATUS_ARCHIVED
            row.updated_at = now
            row.updated_by = actor_name
            session.add(row)
            deactivated += 1
    session.flush()
    return deactivated


def get_meta() -> dict[str, Any]:
    """给设置页编辑器的完整目录：单据 / 纸张 / 渲染器 / 区块定义 / 尺寸限制。"""
    return {
        "schema": SCHEMA_VERSION,
        "doc_types": DOC_TYPES,
        "papers": PAPERS,
        "renderers": RENDERER_LABELS,
        "block_defs": BLOCK_DEFS,
        "doc_families": DOC_FAMILY,
        "default_order": DEFAULT_ORDER,
        "default_disabled": {k: sorted(v) for k, v in _DOC_DEFAULT_DISABLED.items()},
        "label_limits": {k: {"min": v[0], "max": v[1]} for k, v in LABEL_SIZE_LIMITS.items()},
        "default_label_size": DEFAULT_LABEL_SIZE,
        "label_layout": {
            "defaults": LABEL_LAYOUT_DEFAULTS,
            "options": [{"key": key, **spec} for key, spec in LABEL_LAYOUT_SPECS.items()],
        },
        "template_settings": {
            "defaults": TEMPLATE_SETTINGS_DEFAULTS,
            "options": [{"key": key, **spec} for key, spec in TEMPLATE_SETTINGS_SPECS.items()],
        },
        "table_columns": TABLE_COLUMN_DEFS,
    }