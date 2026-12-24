"""ACLAS PP9 Plus 驱动：编解码、模式闸门、贷项单前置条件。

真机（训练模式）已验证的命令序列固化在这里做回归：
ENQ 状态、S1 身份、S3 flags、正单四档税率 + 小数重量、贷项单三要素。
"""

from datetime import datetime
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.fiscal.drivers.base import (
    FiscalProtocolError,
    FiscalResult,
    FiscalTimeoutError,
)
from app.fiscal.drivers.frame import ACK, ENQ, ETX, STX, build_frame, lrc
from app.fiscal.drivers.pp9 import (
    PP9_SERIAL_DEFAULTS,
    Pp9Codec,
    Pp9Driver,
)
from app.fiscal.models import FiscalDocument, FiscalTerminal
from app.models import Order, Product, Client

STATUS_TRAINING_IDLE = bytes([STX, 0x40, 0x40, ETX, lrc(bytes([0x40, 0x40, ETX]))])
STATUS_FISCAL_IDLE = bytes([STX, 0x60, 0x40, ETX, lrc(bytes([0x60, 0x40, ETX]))])
STATUS_TRAINING_PAPER_OUT = bytes(
    [STX, 0x40, 0x41, ETX, lrc(bytes([0x40, 0x41, ETX]))]
)


def _s1_payload(*, last_invoice: int = 2, last_credit: int = 0, z_count: int = 1) -> bytes:
    fields = [
        "00000000000000000",  # total ventas del día
        f"{last_invoice:08d}",
        "00000",
        "00000000",
        "00000",
        f"{last_credit:08d}",
        "00000",
        "00000008",
        "00001",
        "0000",
        f"{z_count:04d}",
        "???????????",  # RIF sin programar
        "??????????",  # registro sin programar
        "135747",
        "021226",
    ]
    return ("S100\n" + "\n".join(fields) + "\n").encode("latin-1")


class FakeTransport:
    def __init__(self, response: bytes = b""):
        self.response = bytearray(response)
        self.writes: list[bytes] = []
        self.opened = False

    def open(self) -> None:
        self.opened = True

    def close(self) -> None:
        pass

    def write(self, data: bytes) -> None:
        self.writes.append(data)

    def read(self, size: int = 1) -> bytes:
        if not self.response:
            return b""
        chunk = bytes(self.response[:size])
        del self.response[:size]
        return chunk


class ScriptedTransport:
    """按写入内容决定应答：ENQ 回状态帧，S1 回身份帧，其余回 ACK。"""

    def __init__(self, *, training: bool = True, s1_state: dict | None = None):
        self.training = training
        self.state = s1_state or {"last_invoice": 2, "last_credit": 0}
        self.flags = {f"{index:02d}": "00" for index in range(64)}
        self.queue = bytearray()
        self.writes: list[bytes] = []

    def open(self) -> None:
        pass

    def close(self) -> None:
        pass

    def write(self, data: bytes) -> None:
        self.writes.append(data)
        payload = data[1:-2] if data[:1] == bytes([STX]) else data
        if data == bytes([ENQ]):
            self.queue.extend(STATUS_TRAINING_IDLE if self.training else STATUS_FISCAL_IDLE)
        elif payload.startswith(b"S3"):
            self.queue.extend(
                build_frame(
                    b"S321600\n20800\n23100\n"
                    + "".join(self.flags.values()).encode("latin-1")
                )
            )
        elif payload.startswith(b"S1"):
            frame = build_frame(
                _s1_payload(
                    last_invoice=self.state["last_invoice"],
                    last_credit=self.state["last_credit"],
                )
            )
            self.queue.extend(frame)
        else:
            if payload.startswith(b"PJ") and len(payload) == 6:
                self.flags[payload[2:4].decode()] = payload[4:6].decode()
            self.queue.extend(bytes([ACK]))

    def read(self, size: int = 1) -> bytes:
        if not self.queue:
            return b""
        chunk = bytes(self.queue[:size])
        del self.queue[:size]
        return chunk


# ---------- 编解码 ----------


def test_status_parser_treats_0x40_as_training():
    codec = Pp9Codec()
    status = codec.parse_status(STATUS_TRAINING_IDLE)
    assert status.mode == "TRAINING"
    assert status.fiscal_mode is False
    assert status.ready is True
    assert status.flags["training_mode"] is True


def test_status_parser_treats_0x60_as_fiscal():
    codec = Pp9Codec()
    status = codec.parse_status(STATUS_FISCAL_IDLE)
    assert status.mode == "FISCAL"
    assert status.fiscal_mode is True


def test_status_parser_reports_paper_out_and_not_ready():
    codec = Pp9Codec()
    status = codec.parse_status(STATUS_TRAINING_PAPER_OUT)
    assert status.ready is False
    assert status.error_code == "SIN_PAPEL"


def test_s1_parser_reads_real_capture():
    codec = Pp9Codec()
    identity = codec.parse_s1(_s1_payload(last_invoice=2, z_count=1))
    assert identity.last_invoice_no == "00000002"
    assert identity.last_nonfiscal_no == "00000008"
    assert identity.z_count == 1
    assert identity.rif == "???????????"
    assert identity.registered is False
    assert identity.issued_at == datetime(2026, 12, 2, 13, 57, 47)


def test_s3_flags_must_be_128_chars():
    codec = Pp9Codec()
    payload = ("S321600\n20800\n23100\n" + "00" * 64 + "\n").encode()
    flags = codec.parse_s3_flags(payload)
    assert len(flags) == 64
    assert flags["50"] == "00"

    with pytest.raises(FiscalProtocolError):
        codec.parse_s3_flags(b"S321600\n20800\n23100\n0000\n")


def test_invoice_item_line_marks_tax_rate():
    codec = Pp9Codec()
    assert codec.item_line(
        description="QUESO", unit_price_bs="120.00", quantity="1.250", tax_rate="16.00"
    ) == "!000001200000001250" + "QUESO".ljust(40)
    assert codec.item_line(
        description="CAFE", unit_price_bs="80.00", quantity="0.750", tax_rate="0"
    ).startswith(" 000000800000000750")
    assert codec.item_line(
        description="LUJO", unit_price_bs="1.00", quantity="1", tax_rate="31"
    ).startswith("#")


def test_credit_note_item_line_uses_d_prefix():
    codec = Pp9Codec()
    line = codec.item_line(
        description="DEV",
        unit_price_bs="10.00",
        quantity="1",
        tax_rate="16",
        credit_note=True,
    )
    assert line.startswith("d10000001000" + "00001000")


def test_quantity_uses_three_decimals():
    codec = Pp9Codec()
    assert "00001250" in codec.item_line(
        description="X", unit_price_bs="1.00", quantity="1.250", tax_rate="0"
    )
    assert "00000250" in codec.item_line(
        description="X", unit_price_bs="1.00", quantity="0.250", tax_rate="0"
    )


def test_payment_code_rejects_zero_and_out_of_range():
    codec = Pp9Codec()
    assert codec.direct_payment_line("01") == "101"
    with pytest.raises(ValueError):
        codec.direct_payment_line("00")
    with pytest.raises(ValueError):
        codec.direct_payment_line("25")


# ---------- 驱动闸门 ----------


def _driver(transport, **kwargs) -> Pp9Driver:
    return Pp9Driver(transport, **kwargs)


def _bump_invoice_on_close(transport) -> None:
    """假机器：收到关单命令（1+方式，或多笔的最后一笔 2）就递增 S1 末票号。"""
    original_write = transport.write

    def write(data):
        original_write(data)
        payload = data[1:-2] if data[:1] == bytes([STX]) else data
        if (payload[:1] == b"1" and len(payload) == 3) or (
            payload[:1] == b"2" and len(payload) == 15
        ):
            transport.state["last_invoice"] += 1

    transport.write = write  # type: ignore[method-assign]


def _invoice_doc(**overrides):
    doc = {
        "client_rif": "V-123456789",
        "client_name": "CLIENTE PRUEBA",
        "lines": [
            {
                "description": "PRODUCTO 16",
                "quantity": "1",
                "unit_price_bs": "10.00",
                "tax_rate": "16.00",
                "base_bs": "10.00",
                "tax_bs": "1.60",
            }
        ],
        "payments": [{"method_code": "01", "amount_bs": "11.60"}],
        "total_bs": "11.60",
    }
    doc.update(overrides)
    return doc


def test_driver_refuses_fiscal_config_on_training_machine():
    driver = _driver(ScriptedTransport(training=True), mode="fiscal")
    with pytest.raises(FiscalProtocolError) as exc:
        driver.issue_invoice(_invoice_doc())
    assert exc.value.code == "MODE_MISMATCH_TRAINING"
    # 一票都不许发：除了 ENQ 探状态，不应写入任何命令帧。
    assert driver.transport.writes == [bytes([ENQ])]


def test_driver_refuses_training_config_on_fiscal_machine():
    driver = _driver(ScriptedTransport(training=False), mode="training")
    with pytest.raises(FiscalProtocolError) as exc:
        driver.issue_invoice(_invoice_doc())
    assert exc.value.code == "MODE_MISMATCH_FISCAL"


def test_training_invoice_is_flagged_as_training():
    transport = ScriptedTransport(training=True)
    driver = _driver(transport, mode="training")
    transport.state["last_invoice"] = 2

    def _bump():
        transport.state["last_invoice"] += 1

    original_write = transport.write

    def write(data):
        original_write(data)
        payload = data[1:-2] if data[:1] == bytes([STX]) else data
        if payload.startswith(b"I"):
            pass
        if payload == b"101":
            _bump()

    transport.write = write  # type: ignore[method-assign]

    result = driver.issue_invoice(_invoice_doc())
    assert result.success is True
    assert result.is_training is True
    assert result.invoice_no == "00000003"
    assert result.total_bs == Decimal("11.60")


def test_credit_note_requires_affected_invoice_and_serial():
    driver = _driver(ScriptedTransport(training=True), mode="training")
    doc = _invoice_doc(
        affected_invoice_no="00000000001",
        affected_invoice_date="02/12/2026",
        affected_serial="",
    )
    with pytest.raises(ValueError) as exc:
        driver.issue_credit_note(doc)
    assert "serial" in str(exc.value).lower()


def test_credit_note_rejects_placeholder_serial():
    driver = _driver(ScriptedTransport(training=True), mode="training")
    doc = _invoice_doc(
        affected_invoice_no="00000000001",
        affected_invoice_date="02/12/2026",
        affected_serial="??????????",
    )
    with pytest.raises(ValueError):
        driver.issue_credit_note(doc)


def test_credit_note_builds_mandatory_header_lines():
    codec = Pp9Codec()
    assert codec.affected_invoice_line("00000000001") == "iF*00000000001"
    assert codec.affected_date_line("02/12/2026") == "iD*02/12/2026"
    assert codec.affected_date_line("02-12-2026") == "iD*02/12/2026"
    assert codec.client_rif_line("V-123456789") == "iR*V-123456789"
    assert codec.client_name_line("CLIENTE") == "iS*CLIENTE"
    with pytest.raises(ValueError):
        codec.affected_date_line("2026-12-02")


def test_igtf_document_is_rejected_before_any_write():
    driver = _driver(ScriptedTransport(training=True), mode="training")
    with pytest.raises(Exception):
        driver.issue_invoice(_invoice_doc(igtf_bs="0.30"))
    assert all(w != bytes([ACK]) for w in driver.transport.writes)


def test_multiple_payments_not_implemented():
    driver = _driver(ScriptedTransport(training=True), mode="training")
    doc = _invoice_doc(
        payments=[
            {"method_code": "01", "amount_bs": "5.00"},
            {"method_code": "02", "amount_bs": "6.60"},
        ]
    )
    with pytest.raises(Exception):
        driver.issue_invoice(doc)


def test_probe_merges_identity():
    driver = _driver(ScriptedTransport(training=True), mode="training")
    status = driver.probe()
    assert status.mode == "TRAINING"
    assert status.last_invoice_no == "00000002"
    assert status.rif == "???????????"


# ---------- 服务层：训练票不得记 ISSUED ----------


class _TrainingDriver:
    def __init__(self, invoice_no: str = "00000001"):
        self.invoice_no = invoice_no
        self.payloads = []

    def issue_invoice(self, document):
        self.payloads.append(document)
        return FiscalResult(
            success=True,
            invoice_no=self.invoice_no,
            issued_at=datetime(2026, 12, 2, 14, 30, 0),
            total_bs=Decimal("11.60"),
            is_training=True,
        )

    def close(self):
        pass


def _setup_product(session: Session) -> int:
    session.add(
        Product(
            code="PP9-FISCAL-1",
            name="Harina de maíz 1kg",
            brand="GENERAL",
            stock=10,
            price=10.0,
            tax_rate=0.16,
            cost_price=5.0,
        )
    )
    buyer = Client(name="Cliente fiscal PP9", rif_or_cedula="J-12345678-9")
    session.add(buyer)
    session.commit()
    session.refresh(buyer)
    return buyer.id


def _order_payload(client_id: int) -> dict:
    return {
        "client_name": "Cliente fiscal PP9",
        "client_id": client_id,
        "document_kind": "FISCAL_INVOICE",
        "client_rif": "J-12345678-9",
        "payment_method": "Cash_USD",
        "sale_mode": "detal",
        "payment_splits": {"cashUsd": 10},
        "igtf_amount": 0,
        "items": [
            {
                "code": "PP9-FISCAL-1",
                "name": "Harina de maíz 1kg",
                "brand": "GENERAL",
                "quantity": 1,
                "price": 10.0,
                "unit_code": "base",
            }
        ],
    }


def _register_pp9(client: TestClient) -> dict:
    res = client.post(
        "/api/fiscal/terminals",
        json={
            "code": "PP9-01",
            "name": "ACLAS PP9 Plus",
            "driver_key": "pp9",
            "port": "/dev/null-pp9-test",
            "mode": "training",
            "payment_methods": {"cash": "01"},
            "is_default": True,
        },
    )
    assert res.status_code == 200, res.text
    return res.json()["terminal"]


def test_training_invoice_is_stored_as_test_issued(
    client: TestClient, session: Session, monkeypatch
):
    buyer_id = _setup_product(session)
    order_id = client.post("/api/pos/orders", json=_order_payload(buyer_id)).json()["order_id"]

    monkeypatch.setattr(
        "app.fiscal.service.build_driver", lambda terminal: _TrainingDriver()
    )
    _register_pp9(client)

    res = client.post(f"/api/fiscal/orders/{order_id}/invoice", json={})
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["document"]["status"] == "TEST_ISSUED"
    assert body["document"]["fiscal_invoice_no"] == "00000001"
    # 训练票不是税务凭证：订单必须留在待开票状态。
    assert body["billing_status"] == "PENDING"

    session.expire_all()
    assert session.get(Order, order_id).billing_status == "PENDING"


def test_real_invoice_after_test_creates_new_document(
    client: TestClient, session: Session, monkeypatch
):
    buyer_id = _setup_product(session)
    order_id = client.post("/api/pos/orders", json=_order_payload(buyer_id)).json()["order_id"]

    monkeypatch.setattr(
        "app.fiscal.service.build_driver", lambda terminal: _TrainingDriver("00000001")
    )
    _register_pp9(client)
    first = client.post(f"/api/fiscal/orders/{order_id}/invoice", json={})
    assert first.json()["document"]["status"] == "TEST_ISSUED"

    class _FiscalDriver(_TrainingDriver):
        def issue_invoice(self, document):
            return FiscalResult(
                success=True,
                invoice_no="00000002",
                issued_at=datetime(2026, 12, 2, 15, 0, 0),
                total_bs=Decimal("11.60"),
                is_training=False,
            )

    monkeypatch.setattr(
        "app.fiscal.service.build_driver", lambda terminal: _FiscalDriver()
    )
    second = client.post(f"/api/fiscal/orders/{order_id}/invoice", json={})
    assert second.status_code == 200, second.text
    assert second.json()["document"]["status"] == "ISSUED"
    assert second.json()["billing_status"] == "INVOICED"

    session.expire_all()
    docs = session.exec(
        select(FiscalDocument).where(FiscalDocument.order_id == order_id)
    ).all()
    assert sorted(doc.status for doc in docs) == ["ISSUED", "TEST_ISSUED"]


def test_factory_builds_pp9_driver_with_training_mode():
    terminal = FiscalTerminal(
        code="PP9-FACTORY",
        name="ACLAS PP9 Plus",
        driver_key="pp9",
        connection_type="serial",
        fiscal_serial=None,
        connection_config='{"port": "/dev/cu.usbmodem-test", "mode": "training"}',
    )

    from app.fiscal.drivers.factory import build_driver

    driver = build_driver(terminal)
    try:
        assert driver.transport.port == "/dev/cu.usbmodem-test"
        assert driver.transport.baudrate == 9600
        assert driver.transport.parity == "N"
        assert driver.mode == "training"
        assert driver.allow_z is False
    finally:
        driver.close()


def test_pp9_serial_defaults_are_usb_cdc_friendly():
    assert PP9_SERIAL_DEFAULTS["parity"] == "N"
    assert PP9_SERIAL_DEFAULTS["baudrate"] == 9600


def test_payment_method_line_trims_and_validates():
    codec = Pp9Codec()
    assert codec.payment_method_line("5", "efectivo usd") == "PE05EFECTIVO USD"
    with pytest.raises(ValueError):
        codec.payment_method_line("02", "TARJETA DEBITO PLUS")
    assert codec.payment_method_line("20", "IGTF") == "PE20IGTF"  # 驱动层才拦 20-24


def test_program_payment_methods_writes_pe_frames():
    transport = ScriptedTransport(training=True)
    driver = _driver(transport, mode="training")
    results = driver.program_payment_methods(
        [
            {"code": "01", "name": "EFECTIVO BS"},
            {"code": "05", "name": "EFECTIVO USD"},
        ]
    )
    assert [item["code"] for item in results] == ["01", "05"]
    payloads = [frame[1:-2] for frame in transport.writes if frame[:1] == bytes([STX])]
    assert b"PE01EFECTIVO BS" in payloads
    assert b"PE05EFECTIVO USD" in payloads


def test_program_payment_methods_opens_temporary_window_for_usd_slots():
    """20–24 只在 Flag 50=01 时可写；驱动要临时开窗、写完恢复原值。"""
    transport = ScriptedTransport(training=True)
    driver = _driver(transport, mode="training")
    results = driver.program_payment_methods([{"code": "20", "name": "EFECTIVO USD"}])
    assert results[0]["code"] == "20"
    payloads = [frame[1:-2] for frame in transport.writes if frame[:1] == bytes([STX])]
    assert b"PJ5001" in payloads and b"PJ5000" in payloads
    assert payloads.index(b"PJ5001") < payloads.index(b"PE20EFECTIVO USD") < payloads.index(b"PJ5000")
    assert transport.flags["50"] == "00"  # 窗口已复位


def test_multi_payment_invoice_sends_partial_then_closes():
    transport = ScriptedTransport(training=True)
    _bump_invoice_on_close(transport)
    driver = _driver(transport, mode="training")
    document = _invoice_doc(
        payments=[
            {"method_code": "01", "amount_bs": "5.00"},
            {"method_code": "02", "amount_bs": "4.00"},
            {"method_code": "05", "amount_bs": "2.60"},
        ]
    )
    result = driver.issue_invoice(document)
    assert result.success is True

    payloads = [frame[1:-2] for frame in transport.writes if frame[:1] == bytes([STX])]
    payments = [item.decode() for item in payloads if item[:1] == b"2"]
    assert payments == [
        "201000000000500",
        "202000000000400",
        "205000000000260",
    ]
    # 多笔时不发 1（直接总额化），全靠最后一笔部分付款清零关单。
    assert not [item for item in payloads if item[:1] == b"1" and len(item) == 3]


def test_multi_payment_sum_must_match_total():
    driver = _driver(ScriptedTransport(training=True), mode="training")
    document = _invoice_doc(
        payments=[
            {"method_code": "01", "amount_bs": "5.00"},
            {"method_code": "02", "amount_bs": "4.00"},
        ]
    )
    with pytest.raises(ValueError) as exc:
        driver.issue_invoice(document)
    assert "no coincide con el total" in str(exc.value)


def test_single_payment_still_uses_direct_totalization():
    transport = ScriptedTransport(training=True)
    _bump_invoice_on_close(transport)
    driver = _driver(transport, mode="training")
    driver.issue_invoice(_invoice_doc())
    payloads = [frame[1:-2] for frame in transport.writes if frame[:1] == bytes([STX])]
    assert b"101" in payloads


def test_service_maps_mixed_payments_to_terminal_codes():
    from app.fiscal.service import _payment_entries
    from app.models import Order

    order = Order(
        order_no="T-PAY-1",
        total_bs=1000.0,
        bcv_rate=100.0,
        payment_method="Mixto",
        payment_splits='{"cashUsd": 2, "cashBs": 300, "cardPos": 400, "pagoMovil": 100}',
    )
    terminal = FiscalTerminal(
        code="PP9-01",
        name="PP9",
        driver_key="pp9",
        connection_type="serial",
        connection_config=(
            '{"port": "x", "mode": "training", "payment_methods": '
            '{"cash_bs": "01", "card": "02", "pago_movil": "04", "cash_usd": "05"}}'
        ),
    )
    entries = _payment_entries(order, terminal, Decimal("1000.00"))
    assert [(item["method_code"], item["amount_bs"]) for item in entries] == [
        ("05", "200.00"),
        ("01", "300.00"),
        ("02", "400.00"),
        ("04", "100.00"),
    ]


def test_parse_s4_maps_fields_to_methods_two_to_24():
    codec = Pp9Codec()
    values = "\n".join(["0000000000400"] + ["0000000000000"] * 21 + ["0000000000760"])
    payload = f"S4-000000002920\n{values}\n".encode("latin-1")
    totals = codec.parse_s4(payload)
    assert len(totals) == 23
    assert totals["02"] == Decimal("4.00")
    assert totals["24"] == Decimal("7.60")
    assert totals["03"] == Decimal("0.00")
    # 方式 01（现金）不在 S4 里。
    assert "01" not in totals


def test_parse_s4_rejects_short_frame():
    codec = Pp9Codec()
    with pytest.raises(FiscalProtocolError):
        codec.parse_s4(b"S4-000000000100\n0000000000100\n")


def test_flag_line_builds_pj_frame():
    codec = Pp9Codec()
    assert codec.flag_line(50, "01") == "PJ5001"
    assert codec.flag_line(50, "0") == "PJ5000"  # 单字符补零
    with pytest.raises(ValueError):
        codec.flag_line(64, "01")
    with pytest.raises(ValueError):
        codec.flag_line(50, "0Z")


def test_program_flag_switches_igtf_and_reads_back():
    transport = ScriptedTransport(training=True)
    driver = _driver(transport, mode="training")
    result = driver.program_flag(50, "01")
    assert result["before"] == "00"
    assert result["after"] == "01"
    assert result["applied"] is True
    payloads = [frame[1:-2] for frame in transport.writes if frame[:1] == bytes([STX])]
    assert b"PJ5001" in payloads


def test_program_flag_rejects_unlisted_flag():
    from app.fiscal.drivers.base import FiscalNotImplementedError

    driver = _driver(ScriptedTransport(training=True), mode="training")
    with pytest.raises(FiscalNotImplementedError):
        driver.program_flag(24, "01")


def test_program_flag_rejects_value_outside_whitelist():
    driver = _driver(ScriptedTransport(training=True), mode="training")
    with pytest.raises(ValueError):
        driver.program_flag(50, "02")


def test_igtf_invoice_sends_199_after_payments():
    """Flag 50=01 时收款后必须发 199 收尾，否则机器不回到待机。"""
    transport = ScriptedTransport(training=True)
    transport.flags["50"] = "01"
    _bump_invoice_on_close(transport)
    driver = _driver(transport, mode="training")
    document = _invoice_doc(
        payments=[{"method_code": "20", "amount_bs": "51.50"}],
        igtf_bs="1.50",
        total_bs="51.50",
    )
    driver.issue_invoice(document)
    payloads = [frame[1:-2] for frame in transport.writes if frame[:1] == bytes([STX])]
    assert b"199" in payloads
    # 199 必须紧跟收款之后，早于任何回读（S1 确认票号）。
    # 单笔走直接收款 1+方式（120 = 方式 20 全额）。
    assert payloads.index(b"199") > payloads.index(b"120")
    # 199 是关单后最后一条命令，之后才是回读 S1 确认票号。
    assert payloads[-2:] == [b"199", b"S1"]


def test_igtf_invoice_refuses_when_flag_off():
    transport = ScriptedTransport(training=True)
    driver = _driver(transport, mode="training")
    document = _invoice_doc(
        payments=[{"method_code": "20", "amount_bs": "10.00"}],
        igtf_bs="0.30",
        total_bs="10.00",
    )
    with pytest.raises(FiscalProtocolError) as exc:
        driver.issue_invoice(document)
    assert exc.value.code == "IGTF_DISABLED"


def test_short_description_keeps_word_boundary():
    from app.fiscal.drivers.pp9 import _short_description

    # 23 字符以内原样保留，不再截。
    assert _short_description("ACEITE DE MOTOR 20W50") == "ACEITE DE MOTOR 20W50"
    assert _short_description("PRODUCTO EJEMPLO") == "PRODUCTO EJEMPLO"
    # 超宽按词边界收，且不能断在 "DE" 这类连接词上。
    assert _short_description("ACEITE DE MOTOR 20W50 SINTETICO") == "ACEITE DE MOTOR 20W50"
    assert _short_description("CORREA DE DISTRIBUCION GATES 1285MM") == "CORREA DE DISTRIBUCION"
    # 单个超长词没有空格可断，只能硬截到 23。
    assert _short_description("ACDEFGHIJKLMNOPQRSTUVWXYZABCD") == "ACDEFGHIJKLMNOPQRSTUVWX"


def test_comment_chunks_split_at_word_boundary():
    from app.fiscal.drivers.pp9 import _comment_chunks

    chunks = _comment_chunks("ACEITE DE MOTOR 20W50 SINTETICO API SN 4L SUPER LARGO EXTRA")
    assert all(len(chunk) <= 36 for chunk in chunks)
    assert " ".join(chunks) == "ACEITE DE MOTOR 20W50 SINTETICO API SN 4L SUPER LARGO EXTRA"


def test_long_description_prints_comment_line_after_item():
    """商品行放短名，完整名称用 @ 补充行紧跟其后。"""
    transport = ScriptedTransport(training=True)
    _bump_invoice_on_close(transport)
    driver = _driver(transport, mode="training")
    document = _invoice_doc(
        lines=[
            {
                "description": "ACEITE DE MOTOR 20W50 SINTETICO",
                "quantity": "1",
                "unit_price_bs": "10.00",
                "tax_rate": "0",
                "base_bs": "10.00",
                "tax_bs": "0.00",
            }
        ],
        payments=[{"method_code": "01", "amount_bs": "10.00"}],
        total_bs="10.00",
    )
    driver.issue_invoice(document)
    payloads = [frame[1:-2] for frame in transport.writes if frame[:1] == bytes([STX])]
    item_index = next(i for i, p in enumerate(payloads) if p[:1] == b" ")
    assert payloads[item_index].decode("cp850").rstrip().endswith("ACEITE DE MOTOR 20W50")
    assert payloads[item_index + 1] == b"@ACEITE DE MOTOR 20W50 SINTETICO"
    # 短名商品不额外占行。
    assert sum(1 for p in payloads if p[:1] == b"@") == 1


def test_short_description_does_not_add_comment_line():
    transport = ScriptedTransport(training=True)
    _bump_invoice_on_close(transport)
    driver = _driver(transport, mode="training")
    driver.issue_invoice(_invoice_doc())
    payloads = [frame[1:-2] for frame in transport.writes if frame[:1] == bytes([STX])]
    assert not [p for p in payloads if p[:1] == b"@"]


def test_reprint_last_document_uses_ru_with_zeros():
    codec = Pp9Codec()
    assert codec.reprint_last_line() == "RU00000000000000"


def test_reprint_range_line_pads_sequence_to_seven():
    codec = Pp9Codec()
    assert codec.reprint_range_line("F", 15, 15) == "RF00000150000015"
    assert codec.reprint_range_line("Z", "0001", 2) == "RZ00000010000002"


def test_reprint_range_line_rejects_bad_type_and_inverted_range():
    codec = Pp9Codec()
    with pytest.raises(ValueError):
        codec.reprint_range_line("Q", 1, 1)
    with pytest.raises(ValueError):
        codec.reprint_range_line("F", 5, 1)


def test_reprint_invoice_sends_frame_and_waits():
    transport = ScriptedTransport(training=True)
    driver = _driver(transport, mode="training")
    driver.reprint_invoice(15)
    payloads = [frame[1:-2] for frame in transport.writes if frame[:1] == bytes([STX])]
    assert b"RF00000150000015" in payloads


def test_reprint_z_without_number_uses_s1_counter():
    """Z 不能用 RU 兜底：RU 会打到最后一份单据，可能是一张发票。"""
    transport = ScriptedTransport(training=True)
    driver = _driver(transport, mode="training")
    driver.reprint_z()
    payloads = [frame[1:-2] for frame in transport.writes if frame[:1] == bytes([STX])]
    assert b"RU00000000000000" not in payloads
    assert any(p.startswith(b"RZ") for p in payloads)


class _ReprintDriver:
    """只记录重打调用的假驱动，不碰串口。"""

    def __init__(self):
        self.calls = []

    def reprint_last_document(self, *, wait=True):
        self.calls.append(("last",))
        return FiscalResult(success=True, raw_payload=b"RU", capability_warnings=("ok",))

    def last_number_of(self, doc_type):
        self.calls.append(("resolve", doc_type))
        return {"F": "00000015", "Z": "0000001"}[doc_type]

    def reprint_document(self, doc_type, start, end=None, *, wait=True):
        self.calls.append((doc_type, start, end))
        return FiscalResult(success=True, raw_payload=b"R", capability_warnings=("ok",))

    def close(self):
        pass


def test_reprint_endpoint_prints_last_document(
    client: TestClient, session: Session, monkeypatch
):
    driver = _ReprintDriver()
    monkeypatch.setattr("app.routers.fiscal_documents.build_driver", lambda terminal: driver)
    terminal = _register_pp9(client)

    res = client.post(f"/api/fiscal/terminals/{terminal['id']}/reprint", json={"doc_type": "F"})
    assert res.status_code == 200, res.text
    # 不给编号也要先解析出具体票号，避免 RU 打到别的单据类型上。
    assert driver.calls == [("resolve", "F"), ("F", "00000015", None)]
    assert res.json()["warnings"] == ["ok"]


def test_reprint_endpoint_resolves_z_number_instead_of_last_document(
    client: TestClient, session: Session, monkeypatch
):
    driver = _ReprintDriver()
    monkeypatch.setattr("app.routers.fiscal_documents.build_driver", lambda terminal: driver)
    terminal = _register_pp9(client)

    res = client.post(f"/api/fiscal/terminals/{terminal['id']}/reprint", json={"doc_type": "Z"})
    assert res.status_code == 200, res.text
    assert driver.calls == [("resolve", "Z"), ("Z", "0000001", None)]


def test_reprint_endpoint_honours_number_and_range(
    client: TestClient, session: Session, monkeypatch
):
    driver = _ReprintDriver()
    monkeypatch.setattr("app.routers.fiscal_documents.build_driver", lambda terminal: driver)
    terminal = _register_pp9(client)

    res = client.post(
        f"/api/fiscal/terminals/{terminal['id']}/reprint",
        json={"doc_type": "F", "number": "15", "end_number": "16"},
    )
    assert res.status_code == 200, res.text
    assert driver.calls == [("F", "15", "16")]


def test_reprint_document_endpoint_uses_document_terminal_and_number(
    client: TestClient, session: Session, monkeypatch
):
    driver = _ReprintDriver()
    monkeypatch.setattr("app.routers.fiscal_documents.build_driver", lambda terminal: driver)
    terminal = _register_pp9(client)
    doc = FiscalDocument(
        terminal_id=terminal["id"],
        document_type="INVOICE",
        status="ISSUED",
        idempotency_key="reprint-doc-test",
        fiscal_invoice_no="00000015",
    )
    session.add(doc)
    session.commit()
    session.refresh(doc)

    res = client.post(f"/api/fiscal/documents/{doc.id}/reprint", json={})
    assert res.status_code == 200, res.text
    assert driver.calls == [("F", "00000015", None)]
    assert res.json()["invoice_no"] == "00000015"


def test_reprint_document_endpoint_missing_terminal_returns_404(
    client: TestClient, session: Session, monkeypatch
):
    from app.fiscal.service import FiscalDomainError

    terminal = FiscalTerminal(code="PP9-MISSING", name="PP9 missing")
    session.add(terminal)
    session.commit()
    session.refresh(terminal)

    doc = FiscalDocument(
        terminal_id=terminal.id,
        document_type="INVOICE",
        status="ISSUED",
        idempotency_key="reprint-doc-missing-terminal",
        fiscal_invoice_no="00000016",
    )
    session.add(doc)
    session.commit()
    session.refresh(doc)

    # PostgreSQL 有外键约束，不能真的插入指向不存在终端的文档；
    # 这里模拟终端在开票后被删除，验证路由的兜底 404 分支。
    def _missing_terminal(*_args, **_kwargs):
        raise FiscalDomainError(
            "FISCAL_TERMINAL_NOT_FOUND",
            f"Terminal fiscal {doc.terminal_id} no encontrado.",
            404,
        )

    monkeypatch.setattr("app.routers.fiscal_documents.get_terminal", _missing_terminal)

    res = client.post(f"/api/fiscal/documents/{doc.id}/reprint", json={})
    assert res.status_code == 404, res.text
    assert res.json()["detail"]["code"] == "FISCAL_TERMINAL_NOT_FOUND"


def test_report_x_endpoint_prints_without_closing_day(
    client: TestClient, session: Session, monkeypatch
):
    calls = []

    class _XDriver(_ReprintDriver):
        def report_x(self):
            calls.append("x")
            return FiscalResult(success=True, raw_payload=b"I0X", capability_warnings=("x ok",))

        def wait_until_ready(self, timeout=20.0):
            calls.append("wait")
            return True

    monkeypatch.setattr("app.routers.fiscal_reports.build_driver", lambda terminal: _XDriver())
    terminal = _register_pp9(client)

    res = client.post(f"/api/fiscal/terminals/{terminal['id']}/report-x")
    assert res.status_code == 200, res.text
    assert calls == ["x", "wait"]
    assert res.json()["warnings"] == ["x ok"]


@pytest.fixture(autouse=True)
def _open_drawer(request):
    """4.12.0 起不再自动开班：这些用例都假定抽屉已开，先点钞开班。"""
    if request.node.get_closest_marker("no_drawer"):
        return
    from tests.shift_helpers import open_cash_shift

    if "concurrent_client" in request.fixturenames:
        open_cash_shift(request.getfixturevalue("concurrent_client"))
    else:
        open_cash_shift(request.getfixturevalue("client"))
