"""RIGAZSA 串口协议离线测试。"""

import pytest

from app.fiscal.drivers.base import FiscalNotImplementedError, FiscalTimeoutError
from app.fiscal.drivers.rigazsa_serial import (
    build_frame,
    parse_frame,
    parse_status_payload,
    read_frame,
    status_payload,
    RigazsaSerialDriver,
)
from app.fiscal.drivers.registry import get_driver_capabilities, list_driver_keys


class FakeTransport:
    def __init__(self, response: bytes = b""):
        self.response = bytearray(response)
        self.writes: list[bytes] = []
        self.opened = False
        self.closed = False

    def open(self):
        self.opened = True

    def close(self):
        self.closed = True

    def write(self, data: bytes):
        self.writes.append(data)

    def read(self, size: int = 1) -> bytes:
        if not self.response:
            return b""
        chunk = bytes(self.response[:size])
        del self.response[:size]
        return chunk


def _status_frame(printer: str = "0000", fiscal: str = "0000", tail: str = "") -> bytes:
    payload = f"{printer}\x1c{fiscal}\x1c{tail}".encode("ascii")
    return build_frame(payload, 0x20)


def test_status_frame_matches_netsoft_8583_style():
    frame = build_frame(status_payload(), 0x20)
    assert frame == b"\x02 M\x1cN\x0300DC"
    assert parse_frame(frame).payload == b"M\x1cN"


def test_parse_status_ready():
    status = parse_status_payload(parse_frame(_status_frame()).payload)
    assert status.ready is True
    assert status.mode == "FISCAL"
    assert status.flags["printer_or_logico"] is False
    assert status.flags["fiscal_factura_fiscal_abierta"] is False


def test_parse_status_blocks_on_open_invoice_or_printer_error():
    open_invoice = parse_status_payload(parse_frame(_status_frame(fiscal="1000")).payload)
    assert open_invoice.ready is False
    assert open_invoice.flags["fiscal_factura_fiscal_abierta"] is True

    printer_error = parse_status_payload(parse_frame(_status_frame(printer="8000")).payload)
    assert printer_error.ready is False
    assert printer_error.flags["printer_or_logico"] is True


def test_probe_writes_status_frame_and_parses_response():
    transport = FakeTransport(_status_frame())
    driver = RigazsaSerialDriver("COM3", transport=transport)

    status = driver.probe()

    assert transport.opened is True
    assert transport.writes == [b"\x02 M\x1cN\x0300DC"]
    assert status.ready is True


def test_bad_bcc_is_rejected():
    frame = bytearray(_status_frame())
    frame[-1] = ord("0")
    with pytest.raises(ValueError, match="BCC"):
        parse_frame(bytes(frame))


def test_no_response_times_out():
    with pytest.raises(FiscalTimeoutError, match="完整帧"):
        read_frame(FakeTransport(), timeout=0.01)


def test_invoice_not_implemented():
    driver = RigazsaSerialDriver("COM3", transport=FakeTransport())
    with pytest.raises(FiscalNotImplementedError, match="máquina real"):
        driver.issue_invoice({"document_type": "INVOICE"})


def test_registry_exposes_both_rigazsa_transports():
    assert "rigazsa_serial" in list_driver_keys()
    caps = get_driver_capabilities("rigazsa_serial")
    assert caps.implemented_operations == ("probe", "get_status")
    assert caps.max_line_length == 39
