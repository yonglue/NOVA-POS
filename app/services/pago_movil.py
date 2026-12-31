"""Pago Móvil 自动核验（可插拔银行/支付网关适配）。

P0 目标是把“自动向银行核验”的接口与收银端调用契约先落下来：
- 配置了环境变量 PAGO_MOVIL_VERIFY_URL（可选 PAGO_MOVIL_VERIFY_TOKEN）时，
  POST JSON {reference, amount_bs, phone, bank} 到该网关，网关返回
  {"verified": true/false, "status": "...", "message": "..."}；
- 未配置时返回 status="not_configured"，收银端继续走现有“手工填参考号”流程，
  不会阻断销售；
- 任何网络/解析异常返回 status="error"，同样不阻断，由收银员人工确认。
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Optional
import re

from fastapi import HTTPException

from app.i18n import t

VERIFY_TIMEOUT_SECONDS = 12


@dataclass
class VerifyResult:
    status: str  # verified / rejected / not_found / not_configured / error
    message: str
    verified: Optional[bool] = None

    def to_dict(self) -> dict:
        return {
            "status": self.status,
            "verified": self.verified,
            "message": self.message,
        }


def is_configured() -> bool:
    return bool((os.getenv("PAGO_MOVIL_VERIFY_URL") or "").strip())


def verify_payment(
    *,
    reference: str,
    amount_bs: float,
    phone: str = "",
    bank: str = "",
) -> VerifyResult:
    url = (os.getenv("PAGO_MOVIL_VERIFY_URL") or "").strip()
    token = (os.getenv("PAGO_MOVIL_VERIFY_TOKEN") or "").strip()
    if not url:
        return VerifyResult(
            status="not_configured",
            message="La verificación automática de Pago Móvil no está configurada.",
            verified=None,
        )
    if not (reference or "").strip():
        return VerifyResult(
            status="rejected",
            message="Ingrese el número de referencia para verificar.",
            verified=False,
        )
    body = json.dumps(
        {
            "reference": (reference or "").strip(),
            "amount_bs": float(amount_bs or 0),
            "phone": (phone or "").strip(),
            "bank": (bank or "").strip(),
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        method="POST",
        headers={
            "Content-Type": "application/json",
            **({"Authorization": f"Bearer {token}"} if token else {}),
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=VERIFY_TIMEOUT_SECONDS) as resp:
            payload = json.loads(resp.read().decode("utf-8") or "{}")
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        return VerifyResult(
            status="error",
            message=f"No se pudo consultar la verificación: {exc}",
            verified=None,
        )
    verified = payload.get("verified")
    if verified is True:
        return VerifyResult(
            status="verified",
            message=str(payload.get("message") or "Pago Móvil verificado."),
            verified=True,
        )
    if verified is False:
        declared_status = str(payload.get("status") or "").strip().lower()
        status = (
            declared_status if declared_status in ("rejected", "not_found") else "rejected"
        )
        return VerifyResult(
            status=status,
            message=str(payload.get("message") or "Pago Móvil no verificado."),
            verified=False,
        )
    return VerifyResult(
        status="error",
        message="Respuesta de verificación inválida.",
        verified=None,
    )


# ==== 参考号标准化与人工核验（本地数据库防重，不依赖外网） ====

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
