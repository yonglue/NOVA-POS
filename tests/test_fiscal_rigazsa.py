"""RIGAZSA DLL adapter 的离线契约测试。"""

import pytest

from app.fiscal.drivers.base import FiscalConnectionError, FiscalNotImplementedError
from app.fiscal.drivers.rigazsa_dll import RigazsaDllDriver, normalize_port
from app.fiscal.drivers.rigazsa_mock import RigazsaMockDll
from app.fiscal.drivers.registry import get_driver_capabilities, get_driver_class, list_driver_keys


@pytest.mark.parametrize(
    ("value", "expected"),
    [("3", "3"), ("COM3", "3"), ("com3", "3"), ("\\\\.\\COM3", "3"), ("  COM12 ", "12")],
)
def test_normalize_port(value, expected):
    assert normalize_port(value) == expected


def test_probe_opens_port_and_reads_status():
    dll = RigazsaMockDll(status="OK,MOCK")
    driver = RigazsaDllDriver("COM3", lib=dll)

    status = driver.probe()

    assert status.ready is True
    assert status.mode == "FISCAL"
    assert dll.calls == [("PFabrepuerto", ("3",)), ("PFestatus", ())]


def test_status_error_is_not_ready():
    dll = RigazsaMockDll(status="ER,PD")
    driver = RigazsaDllDriver("3", lib=dll)

    status = driver.probe()

    assert status.ready is False
    assert status.error_code == "ER,PD"
    assert "ER,PD" in (status.error_message or "")


def test_open_failure_raises_connection_error():
    dll = RigazsaMockDll(open_result="ER,PD")
    driver = RigazsaDllDriver("3", lib=dll)

    with pytest.raises(FiscalConnectionError, match="COM3"):
        driver.probe()
    assert dll.calls == [("PFabrepuerto", ("3",))]


def test_close_is_idempotent():
    dll = RigazsaMockDll()
    driver = RigazsaDllDriver("3", lib=dll)
    driver.probe()

    driver.close()
    driver.close()

    assert dll.calls[-1] == ("PFcierrapuerto", ())
    assert dll.calls.count(("PFcierrapuerto", ())) == 1


def test_invoice_is_explicitly_not_implemented():
    driver = RigazsaDllDriver("3", lib=RigazsaMockDll())

    with pytest.raises(FiscalNotImplementedError, match="máquina real"):
        driver.issue_invoice({"document_type": "INVOICE"})


def test_registry_exposes_rigazsa_probe_only():
    assert "rigazsa_dll" in list_driver_keys()
    assert get_driver_class("rigazsa_dll") is RigazsaDllDriver
    caps = get_driver_capabilities("rigazsa_dll")
    assert caps.fiscal_capable is True
    assert caps.implemented_operations == ("probe", "get_status")
