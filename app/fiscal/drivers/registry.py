"""驱动注册表：按 FiscalTerminal.driver_key 选择 adapter。"""

from __future__ import annotations

from app.fiscal.drivers.agent import AgentFiscalDriver
from app.fiscal.drivers.base import DriverCapabilities, FiscalDriver
from app.fiscal.drivers.hka80 import Hka80Driver
from app.fiscal.drivers.pp9 import Pp9Driver
from app.fiscal.drivers.rigazsa_dll import RigazsaDllDriver
from app.fiscal.drivers.rigazsa_serial import RigazsaSerialDriver

_DRIVER_CLASSES: dict[str, type[FiscalDriver]] = {
    AgentFiscalDriver.driver_key: AgentFiscalDriver,
    Hka80Driver.driver_key: Hka80Driver,
    Pp9Driver.driver_key: Pp9Driver,
    RigazsaDllDriver.driver_key: RigazsaDllDriver,
    RigazsaSerialDriver.driver_key: RigazsaSerialDriver,
}


class UnknownDriverError(KeyError):
    def __init__(self, driver_key: str):
        super().__init__(driver_key)
        self.driver_key = driver_key


def get_driver_class(driver_key: str) -> type[FiscalDriver]:
    try:
        return _DRIVER_CLASSES[driver_key]
    except KeyError as exc:
        raise UnknownDriverError(driver_key) from exc


def get_driver_capabilities(driver_key: str) -> DriverCapabilities:
    return get_driver_class(driver_key).capabilities


def list_driver_keys() -> tuple[str, ...]:
    return tuple(sorted(_DRIVER_CLASSES))
