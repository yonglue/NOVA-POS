"""税控协议骨架测试：帧、LRC、HKA80 状态探测。"""

import pytest

from app.fiscal.drivers.base import FiscalNotImplementedError, FiscalProtocolError
from app.fiscal.drivers.frame import ENQ, ETX, STX, build_frame, lrc, parse_frame, read_frame
from app.fiscal.drivers.hka80 import HKA80_SERIAL_DEFAULTS, Hka80Codec, Hka80Driver
from app.fiscal.drivers.registry import (
    UnknownDriverError,
    get_driver_capabilities,
    get_driver_class,
    list_driver_keys,
)


class FakeTransport:
    def __init__(self, response: bytes = b""):
        self.response = bytearray(response)
        self.writes: list[bytes] = []
        self.opened = False
        self.closed = False

    def open(self) -> None:
        self.opened = True

    def close(self) -> None:
        self.closed = True

    def write(self, data: bytes) -> None:
        self.writes.append(data)

    def read(self, size: int = 1) -> bytes:
        if not self.response:
            return b""
        chunk = bytes(self.response[:size])
        del self.response[:size]
        return chunk


def test_lrc_includes_etx():
    payload = b"S1"
    body = payload + bytes([ETX])
    assert lrc(body) == 0x53 ^ 0x31 ^ ETX


def test_frame_roundtrip():
    frame = build_frame(b"S1")
    assert frame[0] == STX
    assert frame[-2] == ETX

    decoded = parse_frame(frame)
    assert decoded.payload == b"S1"
    assert decoded.raw == frame
    assert decoded.lrc == lrc(b"S1" + bytes([ETX]))


def test_frame_accepts_leading_noise():
    frame = build_frame(b"S1")
    decoded = parse_frame(b"\x00\xff" + frame)
    assert decoded.payload == b"S1"
    assert decoded.raw == frame


def test_frame_rejects_bad_lrc():
    frame = bytearray(build_frame(b"S1"))
    frame[-1] ^= 0xFF
    with pytest.raises(FiscalProtocolError, match="LRC"):
        parse_frame(bytes(frame))


def test_hka80_status_request_is_enq():
    codec = Hka80Codec()
    assert codec.build_status_request() == bytes([ENQ])


def test_hka80_parse_status_sets_fiscal_mode():
    codec = Hka80Codec()
    # 0x61 = modo fiscal + transcripción fiscal；0x00 = sin error adicional.
    status = codec.parse_status(build_frame(bytes([0x61, 0x00])))
    assert status.fiscal_mode is True
    assert status.ready is True
    assert status.mode == "FISCAL"
    assert status.raw_frame[0] == STX


def test_hka80_probe_writes_enq_and_reads_status():
    transport = FakeTransport(build_frame(bytes([0x61, 0x00])))
    driver = Hka80Driver(transport, status_timeout=0.2)

    status = driver.probe()

    assert transport.opened is True
    assert transport.writes == [bytes([ENQ])]
    assert status.fiscal_mode is True
    assert status.ready is True


def test_hka80_invoice_is_explicitly_not_implemented():
    driver = Hka80Driver(FakeTransport())
    with pytest.raises(FiscalNotImplementedError, match="secuencia de facturación"):
        driver.issue_invoice({"document_type": "INVOICE"})


def test_hka80_serial_defaults_match_protocol_manual():
    assert HKA80_SERIAL_DEFAULTS == {
        "baudrate": 9600,
        "bytesize": 8,
        "parity": "E",
        "stopbits": 1,
    }


def test_driver_registry_resolves_hka80():
    assert list_driver_keys() == ("hka80", "rigazsa_dll", "rigazsa_serial")
    assert get_driver_class("hka80") is Hka80Driver
    assert get_driver_capabilities("hka80").fiscal_capable is True


def test_driver_registry_rejects_unknown_driver():
    with pytest.raises(UnknownDriverError):
        get_driver_class("brand-x")

