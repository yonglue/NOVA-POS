"""Pago Móvil 参考号标准化与人工核验口径。

NOVA POS 不调用银行接口，也不依赖公网：
- 参考号由收银员录入并标准化（大写、去空格与符号）；
- 参考号仅在本机数据库内防重；
- 核验是收银员对照银行 App 后的手动确认，记录核验人与时间。
"""

from __future__ import annotations

import re

from fastapi import HTTPException

from app.i18n import t

PAGO_MOVIL_REF_MIN_LEN = 4
PAGO_MOVIL_REF_MAX_LEN = 24
_NON_ALNUM_RE = re.compile(r"[^A-Z0-9]")


def normalize_pago_movil_reference(value: object) -> str:
    """标准化参考号：去空格/连字符/符号并转大写。"""
    text = str(value or "").strip().upper()
    # 西语输入可能出现重音字母；NFKD 不需要，参考号只接受 ASCII 字母数字。
    return _NON_ALNUM_RE.sub("", text)


def validate_pago_movil_reference(value: object) -> tuple[str, str]:
    """校验参考号并返回 (原始修剪文本, 标准化参考号)。

    缺失、格式不合法都抛出 400，错误码供前端/测试稳定识别。
    """
    raw = str(value or "").strip()
    normalized = normalize_pago_movil_reference(raw)
    if not raw or not normalized:
        raise HTTPException(
            status_code=400,
            detail={
                "code": "PAGO_MOVIL_REFERENCE_REQUIRED",
                "message": t("PAGO_MOVIL_REFERENCE_REQUIRED"),
            },
        )
    if not (PAGO_MOVIL_REF_MIN_LEN <= len(normalized) <= PAGO_MOVIL_REF_MAX_LEN):
        raise HTTPException(
            status_code=400,
            detail={
                "code": "PAGO_MOVIL_REFERENCE_INVALID",
                "message": t("PAGO_MOVIL_REFERENCE_INVALID"),
            },
        )
    return raw, normalized


def is_pago_movil_method(payment_method: object) -> bool:
    """判断客户端声明的付款方式是否是纯 Pago Móvil（兼容空格/下划线/大小写）。"""
    return normalize_pago_movil_reference(payment_method) == "PAGOMOVIL"
