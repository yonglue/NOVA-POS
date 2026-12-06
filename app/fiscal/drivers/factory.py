"""根据 FiscalTerminal 配置构造真实驱动实例。"""

import json
from typing import Any

from app.fiscal.constants import (
    DRIVER_AGENT,
    DRIVER_HKA80,
    DRIVER_PP9,
    DRIVER_RIGAZSA_DLL,
    DRIVER_RIGAZSA_SERIAL,
)
from app.fiscal.drivers.agent import AgentFiscalDriver
from app.fiscal.drivers.base import FiscalDriver, FiscalDriverError
from app.fiscal.drivers.hka80 import HKA80_SERIAL_DEFAULTS, Hka80Driver
from app.fiscal.drivers.pp9 import PP9_SERIAL_DEFAULTS, Pp9Driver
from app.fiscal.drivers.rigazsa_dll import RigazsaDllDriver
from app.fiscal.drivers.rigazsa_serial import RigazsaSerialDriver
from app.fiscal.drivers.transport import SerialTransport
from app.fiscal.models import FiscalTerminal


def _connection_config(terminal: FiscalTerminal) -> dict[str, Any]:
    try:
        loaded = json.loads(terminal.connection_config or "{}")
    except (TypeError, ValueError) as exc:
        raise FiscalDriverError(
            f"Configuración de terminal inválida: {exc}",
            code="INVALID_TERMINAL_CONFIG",
        ) from exc
    if not isinstance(loaded, dict):
        raise FiscalDriverError(
            "connection_config debe ser un objeto JSON.",
            code="INVALID_TERMINAL_CONFIG",
        )
    return loaded


def _serial_transport(terminal: FiscalTerminal, config: dict[str, Any]) -> SerialTransport:
    port = str(config.get("port") or "").strip()
    if not port:
        raise FiscalDriverError(
            "Falta connection_config.port para la impresora fiscal.",
            code="FISCAL_PORT_NOT_CONFIGURED",
        )
    serial_options = {
        key: config[key]
        for key in ("baudrate", "bytesize", "parity", "stopbits", "rtscts", "dsrdtr")
        if key in config
    }
    return SerialTransport(port, **serial_options)


def build_driver(terminal: FiscalTerminal) -> FiscalDriver:
    """按 terminal.driver_key 构造驱动；Mock 不在这里构造。

    connection_config 示例：
        {"port": "/dev/cu.usbmodem...", "cashier_secret": "0000",
         "allow_z": false, "payment_methods": {"cash": "01", ...}}
    """
    config = _connection_config(terminal)
    driver_key = (terminal.driver_key or "").strip()

    if driver_key == DRIVER_AGENT:
        # Agent 只做转发：真正的驱动与串口参数留在收银机本地
        return AgentFiscalDriver(
            str(config.get("agent_url") or "").strip(),
            agent_key=str(config.get("agent_key") or ""),
            upstream_driver_key=str(config.get("upstream_driver_key") or "").strip(),
            upstream_config=config,
        )

    if driver_key == DRIVER_HKA80:
        serial_options = {
            key: config[key]
            for key in ("baudrate", "bytesize", "parity", "stopbits")
            if key in config
        }
        defaults = {**HKA80_SERIAL_DEFAULTS, **serial_options}
        return Hka80Driver(
            _serial_transport(terminal, {**config, **defaults}),
            cashier_secret=str(config.get("cashier_secret") or ""),
            fiscal_serial=terminal.fiscal_serial,
            allow_z=bool(config.get("allow_z", False)),
        )

    if driver_key == DRIVER_PP9:
        serial_options = {
            key: config[key]
            for key in ("baudrate", "bytesize", "parity", "stopbits")
            if key in config
        }
        defaults = {**PP9_SERIAL_DEFAULTS, **serial_options}
        return Pp9Driver(
            _serial_transport(terminal, {**config, **defaults}),
            mode=str(config.get("mode") or "training"),
            fiscal_serial=terminal.fiscal_serial,
            allow_z=bool(config.get("allow_z", False)),
            settle_seconds=float(config.get("settle_seconds", 0.8)),
        )

    if driver_key == DRIVER_RIGAZSA_SERIAL:
        return RigazsaSerialDriver(
            str(config.get("port") or ""),
            transport=_serial_transport(terminal, config),
        )

    if driver_key == DRIVER_RIGAZSA_DLL:
        port = str(config.get("port") or "").strip()
        if not port:
            raise FiscalDriverError(
                "Falta connection_config.port para la DLL fiscal.",
                code="FISCAL_PORT_NOT_CONFIGURED",
            )
        return RigazsaDllDriver(
            port,
            dll_path=config.get("dll_path"),
        )

    raise FiscalDriverError(
        f"El driver '{driver_key}' no tiene constructor real.",
        code="UNSUPPORTED_FISCAL_DRIVER",
    )
