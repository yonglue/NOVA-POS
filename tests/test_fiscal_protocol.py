"""税控协议骨架测试：帧、LRC、HKA80 状态探测。"""

from decimal import Decimal

import pytest

from app.fiscal.drivers.base import FiscalNotImplementedError, FiscalProtocolError
from app.fiscal.drivers.frame import ENQ, ETX, STX, build_frame, lrc, parse_frame, read_frame
from app.fiscal.drivers.hka80 import (
    HKA80_SERIAL_DEFAULTS,
    Hka80Codec,
    Hka80Driver,
    _fixed_digits as hka80_fixed_digits,
)
from app.fiscal.drivers.pp9 import (
    PP9_SERIAL_DEFAULTS,
    Pp9Codec,
    Pp9Driver,
    _fixed_digits as pp9_fixed_digits,
)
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


@pytest.mark.parametrize(
    ("codec_name", "fixed_digits"),
    [
        ("PP9", pp9_fixed_digits),
        ("HKA80", hka80_fixed_digits),
    ],
)
def test_fixed_digits_golden_values(codec_name, fixed_digits):
    assert fixed_digits("1.005", width=10, decimals=2, label="precio") == "0000000101"
    assert fixed_digits("1.250", width=8, decimals=3, label="cantidad") == "00001250"
    assert fixed_digits("0", width=12, decimals=2, label="monto") == "000000000000"


@pytest.mark.parametrize(
    ("codec_name", "fixed_digits"),
    [
        ("PP9", pp9_fixed_digits),
        ("HKA80", hka80_fixed_digits),
    ],
)
def test_fixed_digits_reject_negative_nonfinite_and_overflow(codec_name, fixed_digits):
    with pytest.raises(ValueError, match=f"{codec_name}.*negativo"):
        fixed_digits("-0.01", width=10, decimals=2, label="precio")

    with pytest.raises(ValueError, match=f"{codec_name}.*inválido"):
        fixed_digits("NaN", width=10, decimals=2, label="precio")

    with pytest.raises(ValueError, match=f"{codec_name}.*dígitos"):
        fixed_digits("999999999", width=10, decimals=2, label="precio")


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


def _hka_s1_payload(invoice_no: str = "00031886") -> bytes:
    fields = [
        "00000000000000000",
        invoice_no,
        "00000",
        "00000001",
        "00000",
        "00000001",
        "00000",
        "00000671",
        "00006",
        "0000",
        "0606",
        "J-501315655",
        "Z7C7022986",
        "163813",
        "301126",
    ]
    return ("S104\n" + "\n".join(fields) + "\n").encode("cp850")


def test_hka80_codec_formats_customer_and_item_lines():
    codec = Hka80Codec()
    assert codec.customer_line(0, "J-501315655") == "i00" + "J-501315655".ljust(40)
    assert codec.item_line(
        description="PRUEBA TOS",
        unit_price_bs="1.00",
        quantity="1",
        tax_rate="16",
    ) == "!" + "0000000100" + "00001000" + "PRUEBA TOS".ljust(40)
    assert codec.subtotal_line() == "3"
    assert codec.direct_payment_line("01") == "101"
    assert codec.partial_payment_line("01", "0.50") == "201000000000050"


def test_hka80_codec_rejects_unregistered_tax_rate():
    codec = Hka80Codec()
    with pytest.raises(ValueError, match="tasa de IVA no registrada"):
        codec.item_line(
            description="X",
            unit_price_bs="1.00",
            quantity="1",
            tax_rate="12",
        )


def test_hka80_parse_s1_reads_last_invoice_and_machine_identity():
    codec = Hka80Codec()
    s1 = codec.parse_s1(_hka_s1_payload())
    assert s1.cashier == "04"
    assert s1.last_invoice_no == "00031886"
    assert s1.rif == "J-501315655"
    assert s1.machine_registration == "Z7C7022986"
    assert s1.last_z_no == "0606"
    assert s1.issued_at is not None
    assert s1.issued_at.strftime("%d-%m-%Y %H:%M:%S") == "30-11-2026 16:38:13"


def test_hka80_issue_invoice_sends_sequence_and_reads_new_s1():
    status_frame = build_frame(bytes([0x60, 0x00]))
    before_s1 = build_frame(_hka_s1_payload("00031886"))
    after_s1 = build_frame(_hka_s1_payload("00031887"))
    # 6 条简单命令各回一个 ACK：i00/i01/i02/item/3/101。
    transport = FakeTransport(
        status_frame + before_s1 + (bytes([0x06]) * 6) + after_s1
    )
    driver = Hka80Driver(transport, status_timeout=0.2)

    result = driver.issue_invoice(
        {
            "client_rif": "J-501315655",
            "client_name": "CLIENTE PRUEBA",
            "client_address": "DIRECCION: PRUEBA",
            "lines": [
                {
                    "description": "PRUEBA TOS",
                    "quantity": "1",
                    "unit_price_bs": "1.00",
                    "tax_rate": "16",
                    "base_bs": "1.00",
                    "tax_bs": "0.16",
                }
            ],
            "payments": [{"method_code": "01", "amount_bs": "1.16"}],
            "total_bs": "1.16",
        }
    )

    assert result.success is True
    assert result.invoice_no == "00031887"
    assert result.control_no is None
    assert result.total_bs == Decimal("1.16")
    assert result.tax_bs == Decimal("0.16")
    assert transport.writes[0] == bytes([ENQ])
    assert transport.writes[1] == build_frame("S1")
    assert transport.writes[2] == build_frame("i00" + "J-501315655".ljust(40))
    assert transport.writes[3] == build_frame("i01" + "CLIENTE PRUEBA".ljust(40))
    assert transport.writes[4] == build_frame("i02" + "DIRECCION: PRUEBA".ljust(40))
    assert transport.writes[5] == build_frame(
        "!" + "0000000100" + "00001000" + "PRUEBA TOS".ljust(40)
    )
    assert transport.writes[6] == build_frame("3")
    assert transport.writes[7] == build_frame("101")
    assert transport.writes[8] == build_frame("S1")


def test_hka80_issue_invoice_propagates_nak_without_retry():
    status_frame = build_frame(bytes([0x60, 0x00]))
    before_s1 = build_frame(_hka_s1_payload("00031886"))
    transport = FakeTransport(status_frame + before_s1 + bytes([0x15]))
    driver = Hka80Driver(transport, status_timeout=0.2)

    with pytest.raises(FiscalProtocolError) as exc:
        driver.issue_invoice(
            {
                "client_rif": "J-501315655",
                "client_name": "CLIENTE PRUEBA",
                "lines": [
                    {
                        "description": "PRUEBA TOS",
                        "quantity": "1",
                        "unit_price_bs": "1.00",
                        "tax_rate": "16",
                    }
                ],
                "payments": [{"method_code": "01", "amount_bs": "1.16"}],
                "total_bs": "1.16",
            }
        )

    assert exc.value.code == "MACHINE_NAK"
    # 只发了 ENQ、S1 和第二张 S1 前的 i00；没有重试。
    assert len(transport.writes) == 3


def test_hka80_report_x_sends_i0x():
    transport = FakeTransport(bytes([0x06]))
    driver = Hka80Driver(transport, command_timeout=0.2)
    result = driver.report_x()
    assert result.success is True
    assert transport.writes == [build_frame("I0X")]


def test_hka80_issue_invoice_uses_partial_then_final_payment():
    status_frame = build_frame(bytes([0x60, 0x00]))
    before_s1 = build_frame(_hka_s1_payload("00031886"))
    after_s1 = build_frame(_hka_s1_payload("00031887"))
    # i00 + item + 3 + 2XX + 1XX = 5 ACK。
    transport = FakeTransport(
        status_frame + before_s1 + (bytes([0x06]) * 5) + after_s1
    )
    driver = Hka80Driver(transport, status_timeout=0.2)

    result = driver.issue_invoice(
        {
            "client_rif": "J-501315655",
            "lines": [
                {
                    "description": "PRUEBA TOS",
                    "quantity": "1",
                    "unit_price_bs": "1.00",
                    "tax_rate": "16",
                }
            ],
            "payments": [
                {"method_code": "01", "amount_bs": "0.50"},
                {"method_code": "02", "amount_bs": "0.66"},
            ],
            "total_bs": "1.16",
        }
    )

    assert result.success is True
    assert transport.writes[5] == build_frame("201000000000050")
    assert transport.writes[6] == build_frame("102")
    assert transport.writes[7] == build_frame("S1")


def test_hka80_report_z_is_guarded_by_default():
    driver = Hka80Driver(FakeTransport(bytes([0x06])))
    with pytest.raises(FiscalNotImplementedError, match="reporte Z deshabilitado"):
        driver.report_z()


def test_hka80_credit_note_is_explicitly_not_implemented():
    driver = Hka80Driver(FakeTransport())
    with pytest.raises(FiscalNotImplementedError, match="nota de crédito"):
        driver.issue_credit_note({"document_type": "CREDIT_NOTE"})


def test_hka80_serial_defaults_match_protocol_manual():
    assert HKA80_SERIAL_DEFAULTS == {
        "baudrate": 9600,
        "bytesize": 8,
        "parity": "E",
        "stopbits": 1,
    }


def test_driver_registry_resolves_hka80():
    # P2 起多了转发型 "agent"：服务器够不到收银机的串口时由本地 Agent 代打
    assert list_driver_keys() == ("agent", "hka80", "pp9", "rigazsa_dll", "rigazsa_serial")
    assert get_driver_class("hka80") is Hka80Driver
    assert get_driver_capabilities("hka80").fiscal_capable is True


def test_driver_registry_rejects_unknown_driver():
    with pytest.raises(UnknownDriverError):
        get_driver_class("brand-x")

