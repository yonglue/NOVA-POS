#!/usr/bin/env python3
"""PP9 税控文档测试工具（仅训练模式使用）。

用法:
  .venv/bin/python scripts/pp9_fiscal.py factura_mixta
  .venv/bin/python scripts/pp9_fiscal.py factura_pesada
  .venv/bin/python scripts/pp9_fiscal.py nota_credito <num_factura>
  .venv/bin/python scripts/pp9_fiscal.py corte_x
  .venv/bin/python scripts/pp9_fiscal.py corte_z
  .venv/bin/python scripts/pp9_fiscal.py status
"""
from __future__ import annotations

import sys
import time

import serial

STX, ETX, ENQ, ACK, NAK = 0x02, 0x03, 0x05, 0x06, 0x15
PORT_DEFAULT = "/dev/cu.usbmodem65624B9401321"


def lrc(data: bytes) -> int:
    v = 0
    for b in data:
        v ^= b
    return v


def frame(payload: bytes) -> bytes:
    body = payload + bytes([ETX])
    return bytes([STX]) + body + bytes([lrc(body)])


def drain(ser: serial.Serial, wait: float = 2.5) -> bytes:
    deadline = time.time() + wait
    buf = bytearray()
    while time.time() < deadline:
        n = ser.in_waiting
        if n:
            buf += ser.read(n)
            deadline = time.time() + 0.30
        else:
            time.sleep(0.02)
    return bytes(buf)


def send(ser: serial.Serial, payload: str, label: str = "", wait: float = 2.5) -> bytes:
    ser.reset_input_buffer()
    ser.write(frame(payload.encode("latin-1")))
    ser.flush()
    r = drain(ser, wait)
    tag = label or payload
    if r[:1] == bytes([ACK]):
        print(f"  ACK  <- {tag}")
    elif r[:1] == bytes([NAK]):
        print(f"  NAK  <- {tag}   {r.hex(' ').upper()}")
    else:
        print(f"  ??   <- {tag}   {r.hex(' ').upper()}")
    return r


def status(ser: serial.Serial) -> tuple[int, int]:
    ser.reset_input_buffer()
    ser.write(bytes([ENQ]))
    ser.flush()
    r = drain(ser, 1.0)
    if len(r) >= 3 and r[0] == STX:
        return r[1], r[2]
    return -1, -1


def show_status(ser: serial.Serial, label: str = "STATUS") -> None:
    a, b = status(ser)
    print(f"  [{label}] STS1=0x{a:02X} STS2=0x{b:02X}")


def read_cmd(ser: serial.Serial, cmd: str) -> str:
    ser.reset_input_buffer()
    ser.write(frame(cmd.encode("ascii")))
    ser.flush()
    r = drain(ser, 2.5)
    if r[:1] == bytes([ACK]):
        # 回 ACK 后需再发 ENQ 取数据（老固件）；新固件直回数据帧
        ser.write(bytes([ENQ]))
        ser.flush()
        r = drain(ser, 1.5)
    if r[:1] == bytes([STX]):
        return r[1:-2].decode("latin-1")
    return f"<{r.hex(' ').upper() or '空'}>"


def price(s: str) -> str:
    """'10.00' -> '0000001000'"""
    v = round(float(s) * 100)
    return f"{v:010d}"


def qty(s: str) -> str:
    """'1.250' -> '00001250'"""
    v = round(float(s) * 1000)
    if v > 99999999:
        raise ValueError("cantidad fuera de rango")
    return f"{v:08d}"


TASA_CHAR = {"E": " ", "1": "!", "2": '"', "3": "#"}


def item(ser: serial.Serial, tasa: str, precio: str, cantidad: str, desc: str) -> None:
    payload = f"{TASA_CHAR[tasa]}{price(precio)}{qty(cantidad)}{desc}"
    send(ser, payload, f"item {tasa} {precio} x {cantidad}  {desc}")


def open_port() -> serial.Serial:
    port = sys.argv[2] if len(sys.argv) > 2 and sys.argv[2].startswith("/dev/") else PORT_DEFAULT
    return serial.Serial(port, 9600, bytesize=8, parity=serial.PARITY_NONE,
                         stopbits=1, timeout=0.5)


def client(ser: serial.Serial, rif: str, nombre: str) -> None:
    send(ser, "iR" + rif, f"iR {rif}")
    send(ser, "iS" + nombre, f"iS {nombre}")


def factura_mixta(ser: serial.Serial) -> None:
    print("== FACTURA: exento + 16% + 8% + 31% ==")
    show_status(ser, "antes")
    client(ser, "V-123456789", "CLIENTE PRUEBA TOS")
    item(ser, "E", "10.00", "1", "PRODUCTO EXENTO")
    item(ser, "1", "10.00", "1", "PRODUCTO IVA 16")
    item(ser, "2", "10.00", "1", "PRODUCTO IVA 8")
    item(ser, "3", "10.00", "1", "PRODUCTO IVA 31")
    show_status(ser, "tras items")
    print("  S2:", read_cmd(ser, "S2")[:200].replace("\n", " | "))
    send(ser, "3", "SUBTOTAL impreso")
    send(ser, "101", "PAGO DIRECTO medio 01")
    time.sleep(1.0)
    show_status(ser, "despues")


def factura_pesada(ser: serial.Serial) -> None:
    print("== FACTURA: cantidades fraccionables (1,250 kg / 0,750 kg) ==")
    show_status(ser, "antes")
    item(ser, "1", "120.00", "1.250", "QUESO AMARILLO KG")
    item(ser, "E", "80.00", "0.750", "CAFE EN GRANO KG")
    show_status(ser, "tras items")
    print("  S2:", read_cmd(ser, "S2")[:200].replace("\n", " | "))
    send(ser, "3", "SUBTOTAL impreso")
    send(ser, "101", "PAGO DIRECTO medio 01")
    time.sleep(1.0)
    show_status(ser, "despues")


def nota_credito(ser: serial.Serial, num_fac: str) -> None:
    """走驱动实现；旧的手工 d1 拼接会 NAK（缺 iR*/iS*/iD*/iI* 前置）。"""
    from app.fiscal.drivers.pp9 import Pp9Driver
    from app.fiscal.drivers.transport import SerialTransport

    port = ser.port
    ser.close()
    driver = Pp9Driver(
        SerialTransport(port, baudrate=9600, bytesize=8, parity="N", stopbits=1),
        mode="training",
        fiscal_serial="0000000000",
    )
    try:
        document = {
            "client_rif": "V-123456789",
            "client_name": "CLIENTE PRUEBA TOS",
            "affected_invoice_no": num_fac,
            "affected_invoice_date": "02/12/2026",
            "affected_serial": "0000000000",
            "lines": [
                {
                    "description": "PRODUCTO IVA 16",
                    "quantity": "1",
                    "unit_price_bs": "10.00",
                    "tax_rate": "16.00",
                }
            ],
            "payments": [{"method_code": "01", "amount_bs": "11.60"}],
            "total_bs": "11.60",
        }
        result = driver.issue_credit_note(document)
        print(f"nota de credito: {result.invoice_no} total {result.total_bs}")
        for warning in result.capability_warnings:
            print(f"  ! {warning}")
    finally:
        driver.close()
    with open_port() as fresh:
        show_status(fresh, "despues")


def corte_x(ser: serial.Serial) -> None:
    print("== REPORTE X ==")
    send(ser, "I0X", "REPORTE X", wait=12.0)
    time.sleep(1.0)
    show_status(ser, "despues")


def corte_z(ser: serial.Serial) -> None:
    print("== REPORTE Z ==")
    send(ser, "I0Z", "REPORTE Z", wait=15.0)
    time.sleep(1.0)
    show_status(ser, "despues")


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    cmd = sys.argv[1]
    with open_port() as ser:
        if cmd == "status":
            a, b = status(ser)
            print(f"STS1=0x{a:02X} STS2=0x{b:02X}")
            print("S1:", read_cmd(ser, "S1").replace("\n", " | "))
        elif cmd == "factura_mixta":
            factura_mixta(ser)
        elif cmd == "factura_pesada":
            factura_pesada(ser)
        elif cmd == "nota_credito":
            nota_credito(ser, sys.argv[3] if len(sys.argv) > 3 else "00000000001")
        elif cmd == "corte_x":
            corte_x(ser)
        elif cmd == "corte_z":
            corte_z(ser)
        else:
            print("comando desconocido")
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
