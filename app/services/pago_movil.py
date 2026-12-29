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