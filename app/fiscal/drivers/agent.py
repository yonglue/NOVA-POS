"""Agent 驱动：把单据转发给收银机本地的打印代理。

为什么需要：串口在收银机本地，后端跑在门店服务器上。只用一台默认终端时
后端自己打没问题；一旦多台收银机各接一台税控机，后端就够不到别人机器的
COM 口。这时 Terminal.driver_key 配成 "agent"，后端只负责 HTTP 转发，
真正的厂商协议仍由 Agent 那一侧用同一套 drivers 执行。

协议（Agent 侧实现见 agent/nova_print_agent.py）：
    GET  /health                 → {status, version, upstream_driver_key, serial_ports}
    POST /probe                  → TerminalStatus
    POST /invoice                → FiscalResult
    POST /credit-note | /void | /reprint | /report-x | /report-z

所有请求都带 Authorization: Bearer <agent_key>；key 来自
terminal.connection_config.agent_key，空则不加（仅限本机回环调试）。
"""

from __future__ import annotations

import json
from datetime import datetime
from decimal import Decimal
from typing import Any, ClassVar, Mapping

import httpx

from app.fiscal.drivers.base import (
    DriverCapabilities,
    FiscalConnectionError,
    FiscalDriver,
    FiscalDriverError,
    FiscalProtocolError,
    FiscalResult,
    FiscalTimeoutError,
    TerminalStatus,
)
DRIVER_AGENT = "agent"
AGENT_TIMEOUT_SECONDS = 20.0
PROBE_TIMEOUT_SECONDS = 8.0


def _to_decimal(value: Any) -> Decimal | None:
    if value is None or value == "":
        return None
    try:
        return Decimal(str(value))
    except Exception:  # noqa: BLE001 - 机器回传异常数值不该炸业务
        return None


def _to_datetime(value: Any) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value))
    except ValueError:
        return None


class AgentFiscalDriver(FiscalDriver):
    """转发型驱动；本地不碰串口，只认 Agent 的 HTTP 应答。"""

    driver_key: ClassVar[str] = DRIVER_AGENT
    capabilities: ClassVar[DriverCapabilities] = DriverCapabilities(
        fiscal_capable=True,
        supports_invoice=True,
        implemented_operations=("probe", "invoice"),
        connection_type="agent",
        notes=("Delegated to the local print agent.",),
    )

    def __init__(
        self,
        base_url: str,
        *,
        agent_key: str = "",
        upstream_driver_key: str = "",
        upstream_config: Mapping[str, Any] | None = None,
        timeout: float = AGENT_TIMEOUT_SECONDS,
    ):
        self.base_url = (base_url or "").rstrip("/")
        if not self.base_url:
            raise FiscalDriverError(
                "Falta connection_config.agent_url para la impresora por agente.",
                code="AGENT_URL_NOT_CONFIGURED",
            )
        self.agent_key = (agent_key or "").strip()
        self.upstream_driver_key = (upstream_driver_key or "").strip()
        self.upstream_config = dict(upstream_config or {})
        self.timeout = timeout
        if self.upstream_driver_key:
            # 上级机器能做什么，Agent 这条链路就能做什么；UI 看 implemented_operations
            # 延迟 import：registry 反过来要 import 本模块登记驱动类
            from app.fiscal.drivers.registry import get_driver_capabilities

            self.capabilities = get_driver_capabilities(self.upstream_driver_key)

    # ── HTTP 基础 ────────────────────────────────────────────────

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.agent_key:
            headers["Authorization"] = f"Bearer {self.agent_key}"
        return headers

    def _call(self, path: str, payload: Mapping[str, Any] | None = None, *, timeout: float | None = None) -> dict[str, Any]:
        url = f"{self.base_url}{path}"
        try:
            if payload is None:
                response = httpx.get(url, headers=self._headers(), timeout=timeout or self.timeout)
            else:
                response = httpx.post(
                    url, headers=self._headers(), json=dict(payload), timeout=timeout or self.timeout
                )
        except httpx.TimeoutException as exc:
            raise FiscalTimeoutError(
                f"El agente de impresión no respondió a tiempo ({path})."
            ) from exc
        except httpx.HTTPError as exc:
            raise FiscalConnectionError(
                f"No se pudo contactar el agente de impresión: {exc}"
            ) from exc

        if response.status_code == 401:
            raise FiscalProtocolError(
                "El agente rechazó la clave (agent_key).", code="AGENT_UNAUTHORIZED"
            )
        if response.status_code >= 500:
            raise FiscalConnectionError(
                f"El agente falló con {response.status_code}: {response.text[:200]}"
            )
        try:
            data = response.json()
        except ValueError as exc:
            raise FiscalProtocolError(
                f"El agente devolvió una respuesta ilegible: {response.text[:200]}"
            ) from exc
        if response.status_code >= 400:
            detail = data.get("detail") if isinstance(data, dict) else None
            code = "AGENT_REJECTED"
            message = f"El agente rechazó la operación ({response.status_code})."
            if isinstance(detail, dict):
                code = str(detail.get("code") or code)
                message = str(detail.get("message") or message)
            elif isinstance(detail, str) and detail:
                message = detail
            raise FiscalDriverError(message, code=code)
        if isinstance(data, dict) and data.get("error_code"):
            raise FiscalDriverError(
                str(data.get("error_message") or "El agente reportó un error."),
                code=str(data["error_code"]),
            )
        return data if isinstance(data, dict) else {}

    # ── 契约实现 ────────────────────────────────────────────────

    def _status_from(self, data: Mapping[str, Any]) -> TerminalStatus:
        flags = data.get("flags") or {}
        return TerminalStatus(
            ready=bool(data.get("ready")),
            mode=str(data.get("mode") or "UNKNOWN"),
            fiscal_mode=bool(data.get("fiscal_mode")),
            flags={str(k): bool(v) for k, v in dict(flags).items()},
            last_invoice_no=data.get("last_invoice_no"),
            invoice_count=data.get("invoice_count"),
            rif=data.get("rif"),
            machine_registration=data.get("machine_registration"),
            error_code=data.get("error_code"),
            error_message=data.get("error_message"),
        )

    def _result_from(self, data: Mapping[str, Any]) -> FiscalResult:
        return FiscalResult(
            success=bool(data.get("success")),
            invoice_no=data.get("invoice_no"),
            control_no=data.get("control_no"),
            fiscal_serial=data.get("fiscal_serial"),
            issued_at=_to_datetime(data.get("issued_at")),
            total_bs=_to_decimal(data.get("total_bs")),
            tax_bs=_to_decimal(data.get("tax_bs")),
            igtf_bs=_to_decimal(data.get("igtf_bs")),
            error_code=data.get("error_code"),
            error_message=data.get("error_message"),
            retryable=bool(data.get("retryable")),
            is_training=bool(data.get("is_training")),
            capability_warnings=tuple(data.get("capability_warnings") or ()),
        )

    def probe(self) -> TerminalStatus:
        return self._status_from(self._call("/probe", timeout=PROBE_TIMEOUT_SECONDS))

    def get_status(self) -> TerminalStatus:
        return self.probe()

    def _payload(self, document: Mapping[str, Any]) -> dict[str, Any]:
        return {
            "driver_key": self.upstream_driver_key,
            "config": self.upstream_config,
            "document": json.loads(json.dumps(document, default=str)),
        }

    def issue_invoice(self, document: Mapping[str, Any]) -> FiscalResult:
        return self._result_from(self._call("/invoice", self._payload(document)))

    def issue_credit_note(self, document: Mapping[str, Any]) -> FiscalResult:
        return self._result_from(self._call("/credit-note", self._payload(document)))

    def void_document(self, document_ref: Mapping[str, Any], reason: str) -> FiscalResult:
        payload = self._payload(document_ref)
        payload["reason"] = reason
        return self._result_from(self._call("/void", payload))

    def reprint(self, document_ref: Mapping[str, Any], copy_label: str) -> FiscalResult:
        payload = self._payload(document_ref)
        payload["copy_label"] = copy_label
        return self._result_from(self._call("/reprint", payload))

    def report_x(self) -> FiscalResult:
        return self._result_from(self._call("/report-x", self._base_payload()))

    def report_z(self) -> FiscalResult:
        return self._result_from(self._call("/report-z", self._base_payload()))

    def _base_payload(self) -> dict[str, Any]:
        return {"driver_key": self.upstream_driver_key, "config": self.upstream_config}

    def close(self) -> None:  # pragma: no cover - 无持久连接
        return None
