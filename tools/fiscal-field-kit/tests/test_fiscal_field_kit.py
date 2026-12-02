"""fiscal-field-kit 离线回归测试。

只跑代码路径，不接税控机、不写税控内存、不产生 fiscal 记录。
运行：
    cd tools/fiscal-field-kit
    python3 -m unittest discover -s tests -v
"""

from __future__ import annotations

import contextlib
import copy
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

KIT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KIT))

import fiscal_sim as sim  # noqa: E402
import fiscal_try as ft  # noqa: E402
import rigazsa_frames as rf  # noqa: E402

BASE_CONFIG = ft.load_config(KIT / "fiscal_try_config.json")
SAMPLE_DOC = json.loads((KIT / "sample_document.json").read_text(encoding="utf-8"))


def cfg(**overrides) -> dict:
    return ft.deep_merge(copy.deepcopy(BASE_CONFIG), overrides)


def doc(**overrides) -> dict:
    base = copy.deepcopy(SAMPLE_DOC)
    base.update(overrides)
    return base


def log_entries(log_dir: str) -> list[dict]:
    files = sorted(Path(log_dir).glob("try-*.jsonl"))
    assert files, f"没有找到 try 日志：{log_dir}"
    return [json.loads(line) for line in files[-1].read_text(encoding="utf-8").splitlines() if line]


class FrameCoreTests(unittest.TestCase):
    def test_status_vector_exact(self):
        frame = rf.build_frame(b"\x4d\x1c\x4e", 0x20)
        self.assertEqual(frame.hex(" ").upper(), "02 20 4D 1C 4E 03 30 30 44 43")
        self.assertEqual(rf.bcc_ascii(frame[:-4]), b"00DC")

    def test_bcc_is_arithmetic_sum_not_xor(self):
        body = bytes.fromhex("02 20 4D 1C 4E 03")
        self.assertEqual(sum(body), 0x00DC)
        self.assertEqual(rf.bcc_ascii(body), b"00DC")

    def test_sequence_first_is_0x20_and_wraps(self):
        alloc = ft.SequenceAllocator(cfg())
        self.assertEqual([alloc.next() for _ in range(3)], [0x20, 0x21, 0x22])
        alloc = ft.SequenceAllocator(cfg(sequence={"first": 0x7F, "step": 1, "wrap": 0x20}))
        self.assertEqual([alloc.next() for _ in range(2)], [0x7F, 0x20])

    def test_legacy_0x1f_requires_explicit_allow(self):
        with self.assertRaises(ft.Abort):
            ft.SequenceAllocator(cfg(sequence={"first": 0x1F}))
        alloc = ft.SequenceAllocator(cfg(sequence={"first": 0x1F, "allow_legacy_0x1f": True}))
        self.assertEqual(alloc.next(), 0x1F)

    def test_single_frame_send_is_rejected(self):
        args = ft.build_parser().parse_args([
            "--frame", "0x40", "--send",
            "--config", str(KIT / "fiscal_try_config.json"),
            "--document", str(KIT / "sample_document.json"),
        ])
        with self.assertRaises(ft.Abort):
            ft.run(args)

    def test_full_plan_names_order_and_bcc(self):
        plans = ft.build_plans(cfg(), doc(), None)
        ft.assign_frames(plans, ft.SequenceAllocator(cfg()))
        self.assertEqual(
            [p.name for p in plans],
            ["STATUS 0x4D", "OPEN 0x40 (N)", "TEXT1 0x41", "ITEM1 0x42", "PAY1 0x44", "CLOSE 0x45"],
        )
        self.assertEqual([p.seq for p in plans], [0x20, 0x21, 0x22, 0x23, 0x24, 0x25])
        for plan in plans:
            parsed = rf.parse_frame(plan.frame)
            self.assertEqual(parsed.seq, plan.seq)
            self.assertEqual(parsed.payload, plan.payload)


class OpenFrameTests(unittest.TestCase):
    def test_normal_dll_layout_has_refund_first_and_blank_header(self):
        p = ft.build_open(cfg(), doc())
        fields = p.payload.split(b"\x1c")
        self.assertEqual(fields[0], b"\x40")
        self.assertEqual(fields[1], b" ")                       # 被退发票号
        self.assertEqual(fields[2], b"CONSUMIDOR FINAL")        # 客户名
        self.assertEqual(fields[3], b" ")                       # RIF 留空
        self.assertEqual(fields[4], b" ")                       # 序列留空
        self.assertEqual(fields[5], b" ")                       # 日期留空
        self.assertEqual(fields[6], b" ")                       # 时间留空
        self.assertEqual(fields[7], b"N")                       # 正单
        self.assertEqual(fields[8:], [b"", b""])                # Campo8/9

    def test_credit_layout_uses_refund_customer_rif_and_date(self):
        p = ft.build_open(cfg(), doc(
            kind="D",
            refund_invoice_no="00000001",
            client_rif="V-00000000-0",
            credit_date="261129",
            credit_time="1200",
        ))
        fields = p.payload.split(b"\x1c")
        self.assertEqual(fields[0], b"\x40")
        self.assertEqual(fields[1], b"00000001")
        self.assertEqual(fields[2], b"CONSUMIDOR FINAL")
        self.assertEqual(fields[3], b"V-00000000-0")
        self.assertEqual(fields[5], b"261129")
        self.assertEqual(fields[6], b"1200")
        self.assertEqual(fields[7], b"D")

    def test_pnp_layout_customer_first(self):
        p = ft.build_open(cfg(open_invoice={"layout": "pnp"}), doc())
        fields = p.payload.split(b"\x1c")
        self.assertEqual(fields[1], b"CONSUMIDOR FINAL")
        self.assertEqual(fields[3], b" ")  # 被退发票号在 PNP 第 3 位

    def test_fill_header_sends_date_and_time(self):
        p = ft.build_open(
            cfg(open_invoice={"normal_header": "fill"}),
            doc(date="261129", time="1200"),
        )
        fields = p.payload.split(b"\x1c")
        self.assertEqual(fields[5], b"261129")
        self.assertEqual(fields[6], b"1200")


class ItemAndPaymentTests(unittest.TestCase):
    def test_integer_qty_and_amount(self):
        item = ft.build_items(cfg(), doc())[0]
        fields = item.payload.split(b"\x1c")
        self.assertEqual(fields[2], b"0001000")
        self.assertEqual(fields[3], b"0000000001")
        self.assertEqual(fields[4], b"0001")
        self.assertEqual(fields[5], b"M")

    def test_dot_qty_and_amount(self):
        item = ft.build_items(cfg(amount={"format": "dot"}), doc())[0]
        fields = item.payload.split(b"\x1c")
        self.assertEqual(fields[2], b"1.000")
        self.assertEqual(fields[3], b"0.01")

    def test_line_amount_semantics_multiplies_qty(self):
        item = ft.build_items(
            cfg(item={"amount_semantics": "line_amount"}),
            doc(items=[{"description": "X", "quantity": "2", "unit_price": "0.01", "tax_rate": "0002", "modifier": "M"}]),
        )[0]
        fields = item.payload.split(b"\x1c")
        self.assertEqual(fields[2], b"0002000")
        self.assertEqual(fields[3], b"0000000002")

    def test_tax_rate_is_required(self):
        with self.assertRaises(ft.Abort):
            ft.build_items(cfg(tax_rate_code=None), doc(items=[
                {"description": "X", "quantity": "1", "unit_price": "0.01"}
            ]))

    def test_payment_over_total_is_rejected(self):
        with self.assertRaises(ft.Abort):
            ft.build_close(cfg(), doc(payments=[
                {"description": "EFECTIVO", "amount": "0.02", "type": "T", "code": "0000"}
            ]))

    def test_credit_payment_is_rejected(self):
        with self.assertRaises(ft.Abort):
            ft.build_close(cfg(), doc(kind="D", payments=[
                {"description": "EFECTIVO", "amount": "0.01", "type": "T", "code": "0000"}
            ]))

    def test_i_payment_only_in_payment_line_path(self):
        with self.assertRaises(ft.Abort):
            ft.build_payments(cfg(), doc(payments=[
                {"description": "IGTF", "amount": "0.01", "type": "I", "code": "0000"}
            ]))


class CloseFrameTests(unittest.TestCase):
    def _doc(self, paid: str, *, foreign: str | None = None) -> dict:
        result = doc(
            items=[{"description": "X", "quantity": "1", "unit_price": "0.02", "tax_rate": "0002"}],
            payments=[{"description": "EFECTIVO", "amount": paid, "type": "T", "code": "0000"}],
        )
        if foreign is not None:
            result["foreign_amount"] = foreign
            result["igtf"] = {"enabled": True}
        return result

    def test_full_close_is_T(self):
        self.assertEqual(ft.build_close(cfg(), self._doc("0.02")).payload, bytes([0x45]) + b"\x1cT")

    def test_partial_close_is_A(self):
        self.assertEqual(ft.build_close(cfg(), self._doc("0.01")).payload, bytes([0x45]) + b"\x1cA")

    def test_full_with_igtf_is_U_with_foreign_amount(self):
        self.assertEqual(
            ft.build_close(cfg(), self._doc("0.02", foreign="0.01")).payload,
            bytes([0x45]) + b"\x1cU\x1c0000000001",
        )

    def test_partial_with_igtf_is_B_with_foreign_amount(self):
        self.assertEqual(
            ft.build_close(cfg(), self._doc("0.01", foreign="0.01")).payload,
            bytes([0x45]) + b"\x1cB\x1c0000000001",
        )

    def test_igtf_payment_line_path_adds_I_line(self):
        c = cfg(igtf={"path": "payment_line", "payment_line_tail_char": "X"})
        d = doc(igtf={"enabled": True, "amount": "0.01"})
        plans = ft.build_payments(c, d)
        self.assertEqual([p.name for p in plans], ["PAY1 0x44", "IGTF 0x44"])
        self.assertIn(b"\x1cI\x1cX", plans[1].payload)
        self.assertEqual(ft.build_close(c, d).payload, bytes([0x45]) + b"\x1cT")


class ResponseTests(unittest.TestCase):
    def test_close_response_without_indexes_is_raw_only(self):
        resp = rf.parse_frame(rf.build_frame(
            bytes([0x45]) + b"\x1c0000\x1c0001\x1c000123\x1c0001\x1c0000", 0x25
        ))
        info = ft.parse_close_response(resp, cfg())
        self.assertTrue(info["positions_unconfigured"])
        self.assertEqual(len(info["raw_fields"]), 5)

    def test_close_response_configured_indexes_strip_command(self):
        c = cfg(response={"fields": {
            "status": 0, "invoice_count": 1, "invoice_no": 2, "credit_count": 3, "igtf_amount": 4
        }})
        resp = rf.parse_frame(rf.build_frame(
            bytes([0x45]) + b"\x1c0000\x1c0001\x1c000123\x1c0001\x1c0000", 0x25
        ))
        info = ft.parse_close_response(resp, c)
        self.assertEqual(info["invoice_no"], "000123")
        self.assertEqual(info["status"], "0000")

    def test_close_response_invalid_index_is_not_crash(self):
        c = cfg(response={"fields": {"invoice_no": 99}})
        resp = rf.parse_frame(rf.build_frame(bytes([0x45]) + b"\x1cT\x1c000123", 0x25))
        info = ft.parse_close_response(resp, c)
        self.assertIn("parse_error", info)

    def test_status_ready_gates(self):
        cases = {
            b"0000\x1c0000": True,
            b"0000\x1c1000": False,   # 发票未关
            b"0000\x1c0800": False,   # 需要 Z
            b"0000\x1c2000": False,   # 非税控单未关
            b"0004\x1c0000": False,   # 打印机故障
            b"0002\x1c0000": False,  # 开盖
            b"0000\x1c8000": False,   # OR
        }
        for payload, expected in cases.items():
            self.assertEqual(rf.decode_status(payload).ready, expected, payload)


class RawReadTests(unittest.TestCase):
    def test_complete_frame_is_parsed(self):
        ser = sim.FakeSerial("ok")
        ser.push(rf.build_frame(b"\x4d\x1c\x4e", 0x20))
        raw = rf.read_raw_frame(ser, timeout=0.1)
        self.assertIsNone(raw.error)
        self.assertEqual(rf.parse_frame(raw.raw).bcc, "00DC")

    def test_bad_bcc_keeps_raw_payload(self):
        ser = sim.FakeSerial("ok")
        good = rf.build_frame(b"\x4d\x1c\x4e", 0x20)
        ser.push(good[:-4] + b"0000")
        raw = rf.read_raw_frame(ser, timeout=0.1)
        self.assertIsNone(raw.error)
        with self.assertRaises(ValueError):
            rf.parse_frame(raw.raw)
        self.assertEqual(raw.raw[:-4].hex(), good[:-4].hex())

    def test_partial_is_kept_not_discarded(self):
        ser = sim.FakeSerial("ok")
        ser.push(rf.build_frame(b"\x4d\x1c\x4e", 0x20)[:3])
        raw = rf.read_raw_frame(ser, timeout=0.1)
        self.assertIsNotNone(raw.error)
        self.assertEqual(raw.raw.hex(" ").upper(), "02 20 4D")


class SimulatorFlowTests(unittest.TestCase):
    def _run(self, scenario: str) -> tuple[int, str]:
        tmp = tempfile.mkdtemp(prefix="fiscal-test-")
        with contextlib.redirect_stdout(io.StringIO()):
            code = sim.run_scenario(
                scenario,
                str(KIT / "fiscal_try_config.json"),
                str(KIT / "sample_document.json"),
                tmp,
            )
        return code, tmp

    def test_ok_full_flow_writes_six_tx(self):
        code, tmp = self._run("ok")
        self.assertEqual(code, 0)
        entries = log_entries(tmp)
        tx = [e for e in entries if e["event"] == "tx"]
        self.assertEqual(len(tx), 6)
        self.assertEqual([e["step"] for e in tx], [
            "STATUS 0x4D", "OPEN 0x40 (N)", "TEXT1 0x41", "ITEM1 0x42", "PAY1 0x44", "CLOSE 0x45"
        ])
        self.assertEqual(len([e for e in entries if e["event"] == "rx_raw"]), 6)

    def test_invoice_open_blocks_before_open(self):
        code, tmp = self._run("invoice_open")
        self.assertEqual(code, 2)
        tx = [e for e in log_entries(tmp) if e["event"] == "tx"]
        self.assertEqual([e["step"] for e in tx], ["STATUS 0x4D"])

    def test_timeout_does_not_retry(self):
        code, tmp = self._run("timeout")
        self.assertEqual(code, 2)
        entries = log_entries(tmp)
        tx = [e for e in entries if e["event"] == "tx"]
        self.assertEqual(len(tx), 1)
        self.assertEqual(tx[0]["step"], "STATUS 0x4D")
        raw = [e for e in entries if e["event"] == "rx_raw"]
        self.assertEqual(len(raw), 1)
        self.assertEqual(raw[0]["rx"], "")

    def test_bad_bcc_is_logged_before_parse(self):
        code, tmp = self._run("bad_bcc")
        self.assertEqual(code, 2)
        entries = log_entries(tmp)
        self.assertTrue(any(e["event"] == "rx_raw" and e["rx"] for e in entries))
        self.assertTrue(any(e["event"] == "rx_parse_error" for e in entries))

    def test_error_response_is_logged_and_aborts(self):
        code, tmp = self._run("error")
        self.assertEqual(code, 2)
        entries = log_entries(tmp)
        self.assertTrue(any(e["event"] == "rx_raw" for e in entries))
        self.assertTrue(any(e["event"] == "rx_fields" for e in entries))


if __name__ == "__main__":
    unittest.main(verbosity=2)
