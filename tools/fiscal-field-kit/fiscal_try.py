"""RIGAZSA / PNP 单张开票帧生成器（现场工具箱，阶段 2）。

默认只做 dry-run：组帧、逐字节解释、打印十六进制，一个字节都不发。
真正发送必须同时给 `--send` 并手输 `FISCAL`；没有 `--yes` 绕过。

边界：
- 只落在 tools/fiscal-field-kit/，不碰 app/、FiscalService、routers、frontend。
- 不改 ERP 单据状态，不写数据库。
- 真机未到前，这里只证明“帧生成和校验逻辑自洽”，不证明已经具备开票能力。

所有不确定项都在 fiscal_try_config.json：
序号起点、0x40 线序、日期格式、数量/金额写法、0x42 金额语义、
关单修饰符、IGTF 路径、空字段占位、响应字段索引。
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, ROUND_DOWN
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rigazsa_frames as rf  # noqa: E402

CONFIRM_WORD = "FISCAL"
ENC = "cp1252"

COMMANDS = {
    0x40: "开单",
    0x41: "文本行",
    0x42: "商品行",
    0x44: "付款/折扣/IGTF 行",
    0x45: "关单",
    0x4D: "状态查询",
}

DEFAULT_CONFIG = {
    "port": "COM4",
    "serial": {
        "baud": 9600,
        "bytesize": 8,
        "parity": "N",
        "stopbits": 1,
        "timeout": 3.0,
    },
    "sequence": {
        "first": 0x20,
        "step": 1,
        "wrap": 0x20,
        "allow_legacy_0x1f": False,
    },
    "blank_style": "space",
    "date_format": "AAMMDD",
    "open_invoice": {
        "layout": "rigazsa_dll",
        "normal_header": "blank",
        "campo8_9": "two_sep",
        "max_customer": 38,
        "max_rif": 12,
        "max_refund": 12,
        "max_serial": 12,
    },
    "tax_rate_code": None,
    "amount": {
        "format": "integer",
        "qty_width": 7,
        "qty_decimals": 3,
        "amount_width": 10,
        "amount_decimals": 2,
        "dot_pad": False,
    },
    "item": {
        "amount_semantics": "unit_price",
        "max_description": 20,
        "default_modifier": "M",
    },
    "payment": {
        "default_type": "T",
        "allowed_types": ["T", "D", "P", "I", "C"],
        "default_code": "0000",
        "max_description": 20,
    },
    "close": {
        "full": "T",
        "partial": "A",
        "full_igtf": "U",
        "partial_igtf": "B",
        "credit": "T",
    },
    "igtf": {
        "path": "close_modifier",
        "base": "foreign_payment",
        "fx_rate": None,
        "rate": "0.03",
        "rounding": "half_up",
        "payment_line_tail_char": None,
    },
    "response": {
        "fields": {
            "status": None,
            "invoice_count": None,
            "invoice_no": None,
            "credit_count": None,
            "igtf_amount": None,
        }
    },
}


class Abort(Exception):
    """任何不该继续的情况都用它中止；不自动重试、不自动取消。"""


def deep_merge(base: dict, override: dict) -> dict:
    out = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = deep_merge(out[key], value)
        else:
            out[key] = value
    return out


def load_json(path: Path) -> dict:
    if not path.exists():
        raise Abort(f"找不到文件：{path}")
    try:
        with path.open(encoding="utf-8") as fh:
            return json.load(fh)
    except json.JSONDecodeError as exc:
        raise Abort(f"{path} 不是合法 JSON：{exc}") from exc


def load_config(path: Path) -> dict:
    raw = load_json(path)
    # 兼容旧键 sequence.start：新语义是“首帧=first”，不是“首帧=start+1”。
    seq = raw.get("sequence")
    if isinstance(seq, dict) and "start" in seq and "first" not in seq:
        raw["sequence"] = dict(seq)
        raw["sequence"]["first"] = seq["start"]
    return deep_merge(DEFAULT_CONFIG, raw)


def dec(value, label: str) -> Decimal:
    if value is None or str(value).strip() == "":
        raise Abort(f"{label} 不能为空")
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise Abort(f"{label} 不是合法数字：{value!r}") from exc


def positive(value: Decimal, label: str, *, allow_zero: bool = False):
    if value < 0 or (value == 0 and not allow_zero):
        raise Abort(f"{label} 必须{'大于等于' if allow_zero else '大于'} 0：{value}")


def blank_raw(cfg: dict) -> bytes:
    style = str(cfg.get("blank_style", "space"))
    if style == "space":
        return b" "
    if style == "empty":
        return b""
    if style == "del_7f":
        return b"\x7f"
    raise Abort(f"未知 blank_style={style}；可选 space / empty / del_7f")


def blank_text(cfg: dict) -> str:
    raw = blank_raw(cfg)
    if raw == b" ":
        return "<SP>"
    if raw == b"\x7f":
        return "<DEL>"
    return "<EMPTY>"


def clean_text(value, *, limit: int, label: str, required: bool = False) -> str:
    text = "" if value is None else str(value).strip()
    if not text:
        if required:
            raise Abort(f"{label} 不能为空")
        return ""
    if any(ch in text for ch in ("\x02", "\x03", "\x1c")):
        raise Abort(f"{label} 不能包含 STX/ETX/0x1C：{text!r}")
    if len(text) > limit:
        raise Abort(f"{label} 超长：{len(text)} > {limit} 字符：{text!r}")
    try:
        raw = text.encode(ENC)
    except UnicodeEncodeError as exc:
        raise Abort(f"{label} 不能编码为 {ENC}：{text!r}") from exc
    if len(raw) > limit:
        raise Abort(f"{label} 编码后超长：{len(raw)} > {limit} 字节：{text!r}")
    return text


@dataclass
class FramePart:
    label: str
    text: str
    raw: bytes


def make_field(
    label: str,
    value,
    cfg: dict,
    *,
    limit: int,
    required: bool = False,
) -> FramePart:
    text = clean_text(value, limit=limit, label=label, required=required)
    if text:
        return FramePart(label=label, text=text, raw=text.encode(ENC))
    return FramePart(label=label, text=blank_text(cfg), raw=blank_raw(cfg))


def make_raw_field(label: str, text: str, raw: bytes) -> FramePart:
    return FramePart(label=label, text=text, raw=raw)


def format_qty(value: Decimal, cfg: dict) -> str:
    amt = cfg["amount"]
    style = str(amt.get("format", "integer"))
    width = int(amt.get("qty_width", 7))
    places = int(amt.get("qty_decimals", 3))
    quant = Decimal(1).scaleb(-places)
    scaled = (value * (10 ** places)).quantize(Decimal(1), rounding=ROUND_HALF_UP)
    if style == "integer" and value > 0 and int(scaled) == 0:
        raise Abort(f"数量精度低于 1/{10 ** places}，会变成 0：{value}")
    if style == "integer":
        text = f"{int(scaled):0{width}d}"
    elif style == "dot":
        text = format(value.quantize(quant, rounding=ROUND_HALF_UP), f".{places}f")
        if amt.get("dot_pad"):
            text = text.rjust(width, "0")
    else:
        raise Abort(f"未知 amount.format={style}；可选 integer / dot")
    if len(text) > width:
        raise Abort(f"数量字段超宽：{text!r} > {width}")
    return text


def format_amount(value: Decimal, cfg: dict) -> str:
    amt = cfg["amount"]
    style = str(amt.get("format", "integer"))
    width = int(amt.get("amount_width", 10))
    places = int(amt.get("amount_decimals", 2))
    quant = Decimal(1).scaleb(-places)
    scaled = (value * (10 ** places)).quantize(Decimal(1), rounding=ROUND_HALF_UP)
    if style == "integer" and value > 0 and int(scaled) == 0:
        raise Abort(f"金额精度低于 1/{10 ** places}，会变成 0：{value}")
    if style == "integer":
        text = f"{int(scaled):0{width}d}"
    elif style == "dot":
        text = format(value.quantize(quant, rounding=ROUND_HALF_UP), f".{places}f")
        if amt.get("dot_pad"):
            text = text.rjust(width, "0")
    else:
        raise Abort(f"未知 amount.format={style}；可选 integer / dot")
    if len(text) > width:
        raise Abort(f"金额字段超宽：{text!r} > {width}")
    return text


def format_tax(value, cfg: dict) -> str:
    if value is None or str(value).strip() == "":
        raise Abort(
            "税率代码为空。先查机器税率表，填 tax_rate_code 或 item.tax_rate；"
            "不要默认 0001，PNP 里 0001 可能是代扣。"
        )
    text = str(value).strip()
    if len(text) != 4 or not text.isdigit():
        raise Abort(f"税率代码必须是 4 位数字：{text!r}")
    return text


def format_code(value, cfg: dict) -> str:
    text = "" if value is None else str(value).strip()
    if not text:
        text = str(cfg["payment"].get("default_code", "0000"))
    if len(text) != 4 or not text.isdigit():
        raise Abort(f"付款代码必须是 4 位数字：{text!r}")
    return text


def format_type(value, cfg: dict) -> str:
    text = "" if value is None else str(value).strip()
    if not text:
        text = str(cfg["payment"].get("default_type", "T"))
    allowed = set(cfg["payment"].get("allowed_types", ["T", "D", "P", "I", "C"]))
    if text not in allowed:
        raise Abort(f"付款类型 {text!r} 不在允许集合 {sorted(allowed)}；先确认机器分类")
    return text


def format_date(value, cfg: dict, *, label: str, required: bool = False) -> str:
    text = "" if value is None else str(value).strip()
    if not text:
        if required:
            raise Abort(f"{label} 不能为空")
        return ""
    if len(text) != 6 or not text.isdigit():
        raise Abort(f"{label} 必须是 6 位数字：{text!r}")
    fmt = str(cfg.get("date_format", "AAMMDD"))
    try:
        if fmt == "AAMMDD":
            datetime.strptime(text, "%y%m%d")
        elif fmt == "DDMMAA":
            datetime.strptime(text, "%d%m%y")
        else:
            raise Abort(f"未知 date_format={fmt}; 可选 AAMMDD / DDMMAA")
    except ValueError as exc:
        raise Abort(f"{label} 与 date_format={fmt} 不匹配：{text!r}") from exc
    return text


def format_time(value, cfg: dict, *, label: str, required: bool = False) -> str:
    text = "" if value is None else str(value).strip()
    if not text:
        if required:
            raise Abort(f"{label} 不能为空")
        return ""
    if len(text) != 4 or not text.isdigit():
        raise Abort(f"{label} 必须是 4 位数字 HHMM：{text!r}")
    try:
        datetime.strptime(text, "%H%M")
    except ValueError as exc:
        raise Abort(f"{label} 不是合法 HHMM：{text!r}") from exc
    return text


def now_date(cfg: dict) -> str:
    fmt = str(cfg.get("date_format", "AAMMDD"))
    return time.strftime("%y%m%d" if fmt == "AAMMDD" else "%d%m%y", time.localtime())


@dataclass
class FramePlan:
    name: str
    command: int
    fields: list[FramePart]
    note: str = ""
    seq: int = 0
    frame: bytes = b""

    @property
    def payload(self) -> bytes:
        return bytes([self.command, rf.SEP]) + bytes([rf.SEP]).join(part.raw for part in self.fields)


def make_plan(name: str, command: int, fields: list[FramePart], note: str = "") -> FramePlan:
    return FramePlan(name=name, command=command, fields=fields, note=note)


def build_open(cfg: dict, doc: dict) -> FramePlan:
    kind = str(doc.get("kind", "N")).strip().upper()
    if kind not in ("N", "D"):
        raise Abort(f"kind 只能是 N（正单）或 D（贷项）：{kind!r}")

    layout = str(cfg["open_invoice"].get("layout", "rigazsa_dll"))
    if layout not in ("rigazsa_dll", "pnp"):
        raise Abort(f"未知 open_invoice.layout={layout}")

    customer = make_field(
        "客户名", doc.get("client_name"), cfg,
        limit=int(cfg["open_invoice"].get("max_customer", 38)), required=True,
    )

    if kind == "D":
        refund = make_field(
            "被退发票号", doc.get("refund_invoice_no"), cfg,
            limit=int(cfg["open_invoice"].get("max_refund", 12)), required=True,
        )
        rif = make_field(
            "RIF", doc.get("client_rif"), cfg,
            limit=int(cfg["open_invoice"].get("max_rif", 12)), required=True,
        )
        serial = make_field(
            "机器序列", doc.get("machine_serial"), cfg,
            limit=int(cfg["open_invoice"].get("max_serial", 12)),
        )
        credit_date = doc.get("credit_date") or doc.get("invoice_date")
        credit_time = doc.get("credit_time") or doc.get("invoice_time")
        date_text = format_date(credit_date, cfg, label="贷项原发票日期", required=True)
        time_text = format_time(credit_time, cfg, label="贷项原发票时间", required=True)
    else:
        refund = make_field("被退发票号", "", cfg, limit=int(cfg["open_invoice"].get("max_refund", 12)))
        customer_text = clean_text(doc.get("client_name"), limit=int(cfg["open_invoice"].get("max_customer", 38)),
                                   label="客户名", required=True)
        customer = make_raw_field("客户名", customer_text, customer_text.encode(ENC))
        if str(cfg["open_invoice"].get("normal_header", "blank")) == "blank":
            rif = make_field("RIF", "", cfg, limit=int(cfg["open_invoice"].get("max_rif", 12)))
            serial = make_field("机器序列", "", cfg, limit=int(cfg["open_invoice"].get("max_serial", 12)))
            date_text = ""
            time_text = ""
        else:
            rif = make_field("RIF", doc.get("client_rif"), cfg,
                             limit=int(cfg["open_invoice"].get("max_rif", 12)))
            serial = make_field("机器序列", doc.get("machine_serial"), cfg,
                                limit=int(cfg["open_invoice"].get("max_serial", 12)))
            date_text = format_date(doc.get("date") or now_date(cfg), cfg, label="开单日期")
            time_text = format_time(doc.get("time") or time.strftime("%H%M", time.localtime()), cfg,
                                    label="开单时间")

    if str(cfg["open_invoice"].get("campo8_9", "two_sep")) == "two_sep":
        campo8 = FramePart("Campo8", "", b"")
        campo9 = FramePart("Campo9", "", b"")
    else:
        campo8 = make_field("Campo8", "", cfg, limit=12)
        campo9 = make_field("Campo9", "", cfg, limit=12)

    date_field = make_raw_field("日期", date_text or blank_text(cfg),
                                (date_text or "").encode(ENC) or blank_raw(cfg))
    time_field = make_raw_field("时间", time_text or blank_text(cfg),
                                (time_text or "").encode(ENC) or blank_raw(cfg))

    if layout == "rigazsa_dll":
        fields = [refund, customer, rif, serial, date_field, time_field,
                  make_raw_field("类型", kind, kind.encode()), campo8, campo9]
    else:
        fields = [customer, rif, refund, serial, date_field, time_field,
                  make_raw_field("类型", kind, kind.encode()), campo8, campo9]
    return make_plan(f"OPEN 0x40 ({kind})", 0x40, fields,
                     note="正单 RIF/序列/日期/时间按 DLL 留空由机器补；贷项填原单号与原单日期/时间。")


def build_texts(cfg: dict, doc: dict) -> list[FramePlan]:
    texts = doc.get("texts")
    if texts is None:
        single = doc.get("text")
        texts = [single] if single else []
    if not isinstance(texts, list):
        raise Abort("texts 必须是数组")
    plans = []
    audit = bool(doc.get("audit_text", True))
    for i, value in enumerate(texts, 1):
        text = clean_text(value, limit=40, label=f"文本{i}", required=True)
        flag = " " if audit else "S"
        plans.append(make_plan(f"TEXT{i} 0x41", 0x41, [
            make_raw_field("文本", text, text.encode(ENC)),
            make_raw_field("审计标记", flag, flag.encode(ENC)),
        ], note="S = 不打入审计带；空格 = 正常审计。"))
    return plans


def build_items(cfg: dict, doc: dict) -> list[FramePlan]:
    items = doc.get("items") or []
    if not isinstance(items, list) or not items:
        raise Abort("items 不能为空")
    plans = []
    semantics = str(cfg["item"].get("amount_semantics", "unit_price"))
    if semantics not in ("unit_price", "line_amount"):
        raise Abort(f"未知 item.amount_semantics={semantics}")
    for i, item in enumerate(items, 1):
        desc = clean_text(item.get("description"), limit=int(cfg["item"].get("max_description", 20)),
                          label=f"商品{i}描述", required=True)
        qty = dec(item.get("quantity", 1), f"商品{i}数量")
        positive(qty, f"商品{i}数量")
        unit_price = dec(item.get("unit_price", 0), f"商品{i}单价")
        positive(unit_price, f"商品{i}单价", allow_zero=True)
        numeric = unit_price if semantics == "unit_price" else qty * unit_price
        tax = format_tax(item.get("tax_rate") or cfg.get("tax_rate_code"), cfg)
        modifier = clean_text(item.get("modifier"), limit=1, label=f"商品{i}修饰符")
        if not modifier:
            modifier = clean_text(cfg["item"].get("default_modifier"), limit=1, label="默认商品修饰符")
        qty_text = format_qty(qty, cfg)
        amount_text = format_amount(numeric, cfg)
        plans.append(make_plan(f"ITEM{i} 0x42", 0x42, [
            make_raw_field("描述", desc, desc.encode(ENC)),
            make_raw_field("数量", qty_text, qty_text.encode(ENC)),
            make_raw_field("金额", amount_text, amount_text.encode(ENC)),
            make_raw_field("税率", tax, tax.encode(ENC)),
            make_field("修饰符", modifier, cfg, limit=1),
        ], note=f"金额语义={semantics}；税率={tax}。"))
    return plans


def build_payments(cfg: dict, doc: dict) -> list[FramePlan]:
    payments = doc.get("payments") or []
    if not isinstance(payments, list):
        raise Abort("payments 必须是数组")
    plans = []
    for i, pay in enumerate(payments, 1):
        desc = clean_text(pay.get("description"), limit=int(cfg["payment"].get("max_description", 20)),
                          label=f"付款{i}描述", required=True)
        amount = dec(pay.get("amount"), f"付款{i}金额")
        positive(amount, f"付款{i}金额")
        kind = format_type(pay.get("type"), cfg)
        if kind == "I" and str(cfg["igtf"].get("path", "close_modifier")) != "payment_line":
            raise Abort("付款类型 I 只允许在 igtf.path=payment_line 时使用；"
                        "默认路径下 IGTF 走 0x45 的 B/U，不要额外发 I 行")
        code = format_code(pay.get("code"), cfg)
        amount_text = format_amount(amount, cfg)
        plans.append(make_plan(f"PAY{i} 0x44", 0x44, [
            make_raw_field("描述", desc, desc.encode(ENC)),
            make_raw_field("金额", amount_text, amount_text.encode(ENC)),
            make_raw_field("分类", kind, kind.encode(ENC)),
            make_raw_field("代码", code, code.encode(ENC)),
        ], note="分类按 PNP：T/D/P/I/C；I 仅用于 IGTF 特殊路径。"))

    igtf = doc.get("igtf") or {}
    if str(cfg["igtf"].get("path", "close_modifier")) == "payment_line" and bool(igtf.get("enabled")):
        amount = dec(igtf.get("amount") or doc.get("igtf_amount"), "IGTF 金额")
        positive(amount, "IGTF 金额")
        tail = cfg["igtf"].get("payment_line_tail_char")
        if tail is None or str(tail) == "":
            raise Abort("igtf.path=payment_line 但 payment_line_tail_char 未配置；不要猜尾字符")
        tail_text = clean_text(tail, limit=1, label="IGTF 尾字符", required=True)
        amount_text = format_amount(amount, cfg)
        plans.append(make_plan("IGTF 0x44", 0x44, [
            make_raw_field("描述", "IGTF", b"IGTF"),
            make_raw_field("金额", amount_text, amount_text.encode(ENC)),
            make_raw_field("分类", "I", b"I"),
            make_raw_field("尾字符", tail_text, tail_text.encode(ENC)),
        ], note="RIGAZSA DLL 观察路径；默认关闭，真机确认后才用。"))
    return plans


def invoice_total(doc: dict) -> Decimal:
    total = Decimal("0")
    for item in doc.get("items") or []:
        total += dec(item.get("quantity", 1), "数量") * dec(item.get("unit_price", 0), "单价")
    return total


def payments_total(doc: dict) -> Decimal:
    total = Decimal("0")
    for pay in doc.get("payments") or []:
        total += dec(pay.get("amount"), "付款金额")
    return total


def expected_igtf(doc: dict, cfg: dict) -> Decimal | None:
    """本地估算，只用于打印提示；不代替机器计算。

    官方路径的基数是“外币支付金额”，要换算成 Bs 必须知道汇率。
    没配 igtf.fx_rate 就不估算，避免把 0.01 USD 的 3% 误当成 0.01 Bs 的 3%。
    """
    igtf = doc.get("igtf") or {}
    if not (bool(igtf.get("enabled")) or doc.get("foreign_amount") is not None):
        return None
    if str(cfg["igtf"].get("path", "close_modifier")) != "close_modifier":
        return None
    base_mode = str(cfg["igtf"].get("base", "foreign_payment"))
    foreign = dec(doc.get("foreign_amount") or igtf.get("foreign_amount"), "外币金额")
    if base_mode == "total":
        base = invoice_total(doc)
    elif base_mode == "foreign_payment":
        fx_rate = cfg["igtf"].get("fx_rate")
        if fx_rate is None or str(fx_rate).strip() == "":
            return None
        base = foreign * dec(fx_rate, "IGTF 汇率")
    else:
        raise Abort(f"未知 igtf.base={base_mode}")
    rate = dec(cfg["igtf"].get("rate", "0.03"), "IGTF 税率")
    rounding = str(cfg["igtf"].get("rounding", "half_up"))
    mode = ROUND_HALF_UP if rounding == "half_up" else ROUND_DOWN if rounding == "truncate" else None
    if mode is None:
        raise Abort(f"未知 igtf.rounding={rounding}; 可选 half_up / truncate")
    return (base * rate).quantize(Decimal("0.01"), rounding=mode)


def build_close(cfg: dict, doc: dict) -> FramePlan:
    kind = str(doc.get("kind", "N")).strip().upper()
    close_cfg = cfg["close"]
    if kind == "D":
        if doc.get("payments"):
            raise Abort("PNP 贷项里不允许出现付款；请删掉 payments")
        modifier = str(close_cfg.get("credit", "T"))
        return make_plan("CLOSE 0x45 (D)", 0x45, [
            make_raw_field("关单修饰符", modifier, modifier.encode(ENC)),
        ], note="贷项按 fiscal 文档关单；修饰符仍需真机确认。")

    if not doc.get("payments"):
        raise Abort("正单至少需要一笔付款；否则不能判断 T/A")
    total = invoice_total(doc)
    paid = payments_total(doc)
    if paid > total:
        raise Abort(f"付款合计 {paid} 大于商品合计 {total}；拒绝组帧")
    full = paid == total

    igtf_path = str(cfg["igtf"].get("path", "close_modifier"))
    has_igtf = bool((doc.get("igtf") or {}).get("enabled")) or doc.get("foreign_amount") is not None
    if has_igtf and igtf_path == "close_modifier":
        foreign = dec(doc.get("foreign_amount") or (doc.get("igtf") or {}).get("foreign_amount"), "外币金额")
        positive(foreign, "外币金额")
        modifier = str(close_cfg.get("full_igtf" if full else "partial_igtf", "U" if full else "B"))
        foreign_text = format_amount(foreign, cfg)
        fields = [
            make_raw_field("关单修饰符", modifier, modifier.encode(ENC)),
            make_raw_field("外币金额", foreign_text, foreign_text.encode(ENC)),
        ]
        estimate = expected_igtf(doc, cfg)
        if estimate is None:
            note = (f"IGTF 基数={cfg['igtf'].get('base')}；未配置 igtf.fx_rate，"
                    "不做本地 IGTF 估算，以机器票面为准。")
        else:
            note = (f"IGTF 基数={cfg['igtf'].get('base')}；预计 IGTF={estimate}"
                    "（本地估算，含 fx_rate，以机器票面为准）。")
    elif has_igtf:
        modifier = str(close_cfg.get("full" if full else "partial", "T" if full else "A"))
        fields = [make_raw_field("关单修饰符", modifier, modifier.encode(ENC))]
        note = "IGTF 走 0x44 行；关单只做 T/A。"
    else:
        modifier = str(close_cfg.get("full" if full else "partial", "T" if full else "A"))
        fields = [make_raw_field("关单修饰符", modifier, modifier.encode(ENC))]
        note = ""
    return make_plan("CLOSE 0x45", 0x45, fields, note=note)


def build_status(cfg: dict) -> FramePlan:
    return make_plan("STATUS 0x4D", 0x4D, [
        make_raw_field("参数", "N", b"N"),
    ], note="状态查询 0x4D 1C 4E；不是 0x38 的独立状态码。响应 Campo1=打印机、Campo2=fiscal。")


def build_plans(cfg: dict, doc: dict, only: int | None = None) -> list[FramePlan]:
    plans: list[FramePlan] = []
    if only == 0x4D:
        return [build_status(cfg)]
    if only in (None, 0x4D):
        plans.append(build_status(cfg))
    if only in (None, 0x40):
        plans.append(build_open(cfg, doc))
    if only in (None, 0x41):
        plans.extend(build_texts(cfg, doc))
    if only in (None, 0x42):
        plans.extend(build_items(cfg, doc))
    if only in (None, 0x44):
        plans.extend(build_payments(cfg, doc))
    if only in (None, 0x45):
        plans.append(build_close(cfg, doc))
    if not plans:
        raise Abort(f"没有可生成的帧：--frame 0x{only:02X} 对应内容为空" if only else "没有可生成的帧")
    return plans


class SequenceAllocator:
    def __init__(self, cfg: dict):
        seq = cfg["sequence"]
        self.first = int(seq.get("first", 0x20))
        self.step = int(seq.get("step", 1))
        self.wrap = int(seq.get("wrap", 0x20))
        self.allow_legacy = bool(seq.get("allow_legacy_0x1f", False))
        if self.step <= 0:
            raise Abort("sequence.step 必须大于 0")
        if not 0x1F <= self.first <= 0x7F:
            raise Abort(f"sequence.first 越界：0x{self.first:02X}")
        if self.first == 0x1F and not self.allow_legacy:
            raise Abort("sequence.first=0x1F 是 NetSoft 遗留值，PNP 范围从 0x20 开始；"
                        "要试必须显式 allow_legacy_0x1f=true")
        if not 0x1F <= self.wrap <= 0x7F:
            raise Abort(f"sequence.wrap 越界：0x{self.wrap:02X}")
        self.current: int | None = None

    def next(self) -> int:
        if self.current is None:
            self.current = self.first
        else:
            nxt = self.current + self.step
            if nxt > 0x7F:
                nxt = self.wrap
            self.current = nxt
        return self.current


def assign_frames(plans: list[FramePlan], alloc: SequenceAllocator) -> None:
    for plan in plans:
        plan.seq = alloc.next()
        plan.frame = rf.build_frame(plan.payload, plan.seq)


def describe_byte(part: FramePart, index: int) -> str:
    b = part.raw[index]
    if 32 <= b < 127:
        return f"{part.label} 第{index + 1}字节 = {chr(b)!r}"
    if b == 0x7F:
        return f"{part.label} 第{index + 1}字节 = <DEL>"
    return f"{part.label} 第{index + 1}字节"


def explain_plan(plan: FramePlan) -> None:
    if not plan.frame:
        raise Abort("帧尚未分配序号，不能解释")
    print(f"\n字节解释：{plan.name}")
    print("偏移    hex  含义")
    print("0x0000  02   STX")
    print(f"0x0001  {plan.seq:02X}   序号 0x{plan.seq:02X}")
    print(f"0x0002  {plan.command:02X}   命令 0x{plan.command:02X}（{COMMANDS.get(plan.command, '未知')}）")
    pos = 3
    for part in plan.fields:
        print(f"0x{pos:04X}  1C   字段分隔，后面是「{part.label}」")
        pos += 1
        if not part.raw:
            print(f"0x{pos:04X}  --   「{part.label}」空字段（0 字节）")
            continue
        for i in range(len(part.raw)):
            print(f"0x{pos + i:04X}  {part.raw[i]:02X}   {describe_byte(part, i)}")
        pos += len(part.raw)
    print(f"0x{pos:04X}  03   ETX")
    bcc = plan.frame[pos + 1: pos + 5]
    print(f"0x{pos + 1:04X}..0x{pos + 4:04X}  {bcc.hex(' ').upper()}   BCC ASCII = {bcc.decode('ascii', 'replace')!r}")


def print_plan(plan: FramePlan, *, explain: bool) -> None:
    print(f"\n[{plan.name}] seq=0x{plan.seq:02X} command=0x{plan.command:02X}")
    print(f"    payload = {plan.payload.hex(' ').upper()}")
    print(rf.hexdump(plan.frame, prefix="    TX "))
    if plan.note:
        print(f"    说明：{plan.note}")
    if explain:
        explain_plan(plan)


def write_log(path: Path, entry: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, ensure_ascii=False) + "\n")


class Link:
    def __init__(self, cfg: dict, log_path: Path):
        try:
            import serial
        except ImportError as exc:
            raise Abort(
                "缺少 pyserial，不能发送。请在项目 venv 里运行："
                "../../.venv/bin/python fiscal_try.py --send ...；"
                "或先安装 pip install pyserial==3.5"
            ) from exc
        sc = cfg.get("serial", {})
        try:
            self.ser = serial.Serial(
                port=cfg["port"],
                baudrate=sc.get("baud", 9600),
                bytesize=sc.get("bytesize", 8),
                parity=sc.get("parity", "N"),
                stopbits=sc.get("stopbits", 1),
                timeout=0.25,
                write_timeout=0.5,
            )
        except Exception as exc:
            raise Abort(
                f"打不开串口 {cfg.get('port')}：{exc}\n"
                "先跑 fiscal_probe.py ports 确认端口；不要靠多试几次。"
            ) from exc
        self.timeout = float(sc.get("timeout", 3.0))
        self.log_path = log_path

    def log(self, entry: dict) -> None:
        write_log(self.log_path, entry)

    def send(self, plan: FramePlan) -> rf.Frame:
        print(f"\n[{plan.name}] seq=0x{plan.seq:02X} payload={plan.payload.hex(' ').upper()}")
        print(rf.hexdump(plan.frame, prefix="    TX "))
        self.log({"event": "tx", "step": plan.name, "seq": plan.seq,
                  "payload": plan.payload.hex(), "frame": plan.frame.hex()})

        try:
            self.ser.reset_input_buffer()
            self.ser.write(plan.frame)
            self.ser.flush()
        except Exception as exc:
            self.log({"event": "tx_error", "step": plan.name, "frame": plan.frame.hex(), "error": str(exc)})
            raise Abort(
                f"[{plan.name}] 写串口失败：{exc}\n"
                "  不要重发，先查端口是否被占用/线是否松，再查状态/审计。"
            ) from exc
        try:
            raw = rf.read_raw_frame(self.ser, timeout=self.timeout)
        except Exception as exc:
            self.log({"event": "rx_error", "step": plan.name, "tx": plan.frame.hex(), "error": str(exc)})
            raise Abort(
                f"[{plan.name}] 读串口失败：{exc}\n"
                "  不要重发，先查状态/审计。"
            ) from exc

        # 先落原始字节、先 hexdump，再解析；解析失败也不能丢 payload。
        print(rf.hexdump(raw.raw, prefix="    RX ") if raw.raw else "    RX (无字节)")
        self.log({"event": "rx_raw", "step": plan.name, "tx": plan.frame.hex(),
                  "rx": raw.raw.hex(), "error": raw.error})
        if raw.error:
            raise Abort(
                f"[{plan.name}] 没有收到完整响应：{raw.error}\n"
                "  不要重发，先查状态/审计：fiscal_probe.py status、0xBA 审计、票面是否已经出纸。"
            )
        try:
            resp = rf.parse_frame(raw.raw)
        except ValueError as exc:
            self.log({"event": "rx_parse_error", "step": plan.name, "rx": raw.raw.hex(), "error": str(exc)})
            raise Abort(
                f"[{plan.name}] 收到原始字节但帧不合法：{exc}\n"
                "  原始 payload 已保留在日志。不要重发，先查参数/状态/审计。"
            ) from exc
        self.log({"event": "rx_parsed", "step": plan.name, "rx": resp.raw.hex(),
                  "seq": resp.seq, "bcc": resp.bcc})
        print(f"    RX seq=0x{resp.seq:02X} BCC={resp.bcc}")
        fields = resp.payload.split(bytes([rf.SEP]))
        print("    字段：")
        for i, f in enumerate(fields, 1):
            print(f"      {i:>2}. {f.hex(' ').upper():<24} | {f.decode(ENC, 'replace')}")
        self.log({"event": "rx_fields", "step": plan.name,
                  "fields": [f.hex() for f in fields]})
        if b"ERROR" in resp.payload.upper():
            raise Abort(f"[{plan.name}] 机器返回 ERROR；原始响应已保存，不要重发。")
        return resp

    def close(self) -> None:
        try:
            self.ser.close()
        except Exception:
            pass


def parse_close_response(resp: rf.Frame, cfg: dict) -> dict:
    raw_fields = resp.payload.split(bytes([rf.SEP]))
    # 响应 payload 可能以命令字节 0x45 开头；字段索引从业务字段算，
    # 否则 invoice_no=1 会误取到修饰符 T。
    if raw_fields and raw_fields[0] == bytes([0x45]):
        raw_fields = raw_fields[1:]
    schema = cfg["response"]["fields"]
    if not any(v is not None for v in schema.values()):
        return {"positions_unconfigured": True,
                "raw_fields": [f.hex() for f in raw_fields]}
    out = {"positions_unconfigured": False}
    for key, idx in schema.items():
        if idx is None:
            continue
        if not isinstance(idx, int) or idx < 0 or idx >= len(raw_fields):
            return {"parse_error": f"{key} index={idx} 超出 {len(raw_fields)} 个业务字段",
                    "raw_fields": [f.hex() for f in raw_fields]}
        out[key] = raw_fields[idx].decode(ENC, "replace").strip()
    if not out.get("invoice_no"):
        out["warning"] = "invoice_no 为空；不能判定已开票"
    return out


def run(args) -> int:
    cfg = load_config(Path(args.config))
    doc = load_json(Path(args.document))
    if args.port:
        cfg["port"] = args.port

    only = args.frame
    if args.send and only is not None:
        raise Abort("拒绝单帧 --send：开票必须按 0x40→…→0x45 完整走，不能只发一帧")

    plans = build_plans(cfg, doc, only)
    alloc = SequenceAllocator(cfg)
    assign_frames(plans, alloc)

    print("=" * 72)
    print("RIGAZSA 单张开票帧生成器")
    print(f"端口 {cfg.get('port')}  模式 {'发送模式（确认后发送）' if args.send else 'DRY-RUN（不发送）'}")
    print(f"序号首帧 0x{alloc.first:02X}  0x40 线序 {cfg['open_invoice']['layout']}  "
          f"金额 {cfg['amount']['format']}  IGTF {cfg['igtf']['path']}")
    print("=" * 72)

    for plan in plans:
        print_plan(plan, explain=bool(args.explain))

    if not args.send:
        log_path = Path(args.log_dir) / f"dry-{time.strftime('%Y%m%d-%H%M%S')}.jsonl"
        for plan in plans:
            write_log(log_path, {"event": "dry", "step": plan.name, "seq": plan.seq,
                                 "payload": plan.payload.hex(), "frame": plan.frame.hex()})
        print("\nDRY-RUN 结束。预检未执行，一个字节都没有发送。")
        print("要真正发送：加 --send，并手输确认词；没有 --yes 绕过。")
        print(f"dry 日志：{log_path}")
        return 0

    print("\n这一步会在税控机里产生真实 fiscal 记录，且当天必须做 Z。")
    try:
        typed = input(f"确认继续，请输入 {CONFIRM_WORD}: ").strip()
    except EOFError:
        print("没有输入确认词，已取消。")
        return 1
    if typed != CONFIRM_WORD:
        print("未确认，已取消。")
        return 1

    log_path = Path(args.log_dir) / f"try-{time.strftime('%Y%m%d-%H%M%S')}.jsonl"
    link = Link(cfg, log_path)
    try:
        # 预检必须是第一帧；任何状态位不干净都拒绝继续。
        resp = link.send(plans[0])
        try:
            status = rf.decode_status(resp.payload, raw_frame=resp.raw)
        except ValueError as exc:
            link.log({"event": "status_parse_error", "rx": resp.raw.hex(), "error": str(exc)})
            raise Abort(f"状态响应帧合法但字段不能解析：{exc}\n原始响应已保存，不要开单。") from exc
        print(f"\n状态：打印机 {status.printer_hex} / fiscal {status.fiscal_hex}")
        print(f"置位：{status.describe()}")
        print(f"可否开单：{'是' if status.ready else '否'}")
        if not status.ready:
            active = [k for k, v in {**status.printer_bits, **status.fiscal_bits}.items() if v]
            raise Abort("预检未通过：" + "、".join(active) +
                        "\n有未关发票 / 需要 Z / 税存异常 / 打印机故障时，拒绝开新单。")

        # 预检之后才是开单 → 文本 → 商品 → 付款 → 关单。
        for plan in plans[1:]:
            resp = link.send(plan)
            if plan.command == 0x45:
                info = parse_close_response(resp, cfg)
                if "parse_error" in info:
                    link.log({"event": "close_parse_error", "rx": resp.raw.hex(), "info": info})
                    raise Abort("关单已发出，但响应字段索引解析失败。不要重发，先查状态/审计。")
                if info.get("positions_unconfigured"):
                    print("\n关单原始字段已保存；response.fields 未配置，标记 positions_unconfigured。")
                else:
                    print(f"\n关单解析：{info}")
                    if info.get("warning"):
                        print(f"! {info['warning']}")
        print("\n流程完成，但不等于已开票。以票面发票号、控制号、RIF、金额、IGTF 和审计记录为准。")
        print("不要重发；当天必须做 Z。")
    except Abort as exc:
        print(f"\n✗ 中止：{exc}")
        print(f"  日志：{log_path}")
        return 2
    finally:
        link.close()
        print(f"\n日志已保存：{log_path}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="RIGAZSA / PNP 单张开票帧生成器（默认 dry-run）")
    p.add_argument("--config", default="fiscal_try_config.json")
    p.add_argument("--document", default="sample_document.json")
    p.add_argument("--port", help="覆盖配置里的端口")
    p.add_argument("--send", action="store_true", help="真正发送；必须手输 FISCAL，无 --yes")
    p.add_argument("--frame", type=lambda x: int(x, 16), choices=[0x4D, 0x40, 0x41, 0x42, 0x44, 0x45],
                   help="只打印/解释某一帧，如 --frame 0x40；0x4D 是状态预检帧")
    p.add_argument("--explain", action="store_true", help="逐字节解释每个字段")
    p.add_argument("--log-dir", default="logs")
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return run(args)
    except Abort as exc:
        print(f"✗ {exc}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
