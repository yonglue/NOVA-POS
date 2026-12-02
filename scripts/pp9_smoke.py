#!/usr/bin/env python3
"""对真机跑一遍 PP9 驱动（走正式代码路径，不是临时脚本）。

只做两件事：
1. probe：ENQ + S1，确认模式与身份
2. issue_invoice：一张训练模式的小票，验证驱动拼出来的命令序列真能被机器接受

用法: .venv/bin/python scripts/pp9_smoke.py [端口]
"""

from __future__ import annotations

import glob
import sys
from decimal import Decimal

from app.fiscal.drivers.base import FiscalProtocolError
from app.fiscal.drivers.pp9 import PP9_SERIAL_DEFAULTS, Pp9Driver
from app.fiscal.drivers.transport import SerialTransport


def find_port() -> str:
    if len(sys.argv) > 1:
        return sys.argv[1]
    ports = sorted(glob.glob("/dev/cu.usbmodem*"))
    if not ports:
        raise SystemExit("No hay /dev/cu.usbmodem*; revise el cable USB.")
    return ports[0]


def main() -> int:
    port = find_port()
    print(f"puerto: {port}")

    transport = SerialTransport(port, **PP9_SERIAL_DEFAULTS)
    driver = Pp9Driver(transport, mode="training", allow_z=False)
    try:
        status = driver.probe()
        print(f"modo: {status.mode}  listo: {status.ready}  estado: {status.error_message or 'OK'}")
        print(f"ultima factura: {status.last_invoice_no}  RIF: {status.rif}")
        print(f"registro: {status.machine_registration}")

        if status.mode != "TRAINING":
            print("La maquina no esta en Entrenamiento; no se emite nada.")
            return 2

        document = {
            "client_rif": "V-123456789",
            "client_name": "CLIENTE PRUEBA TOS",
            "lines": [
                {
                    "description": "PRODUCTO IVA 16",
                    "quantity": "1",
                    "unit_price_bs": "10.00",
                    "tax_rate": "16.00",
                    "base_bs": "10.00",
                    "tax_bs": "1.60",
                },
                {
                    "description": "PRODUCTO EXENTO",
                    "quantity": "1",
                    "unit_price_bs": "5.00",
                    "tax_rate": "0",
                    "base_bs": "5.00",
                    "tax_bs": "0.00",
                },
            ],
            "payments": [{"method_code": "01", "amount_bs": "16.60"}],
            "total_bs": "16.60",
        }
        result = driver.issue_invoice(document)
        print(
            f"factura: {result.invoice_no}  total: {result.total_bs}  "
            f"training: {result.is_training}"
        )
        for warning in result.capability_warnings:
            print(f"  ! {warning}")

        # 模式闸门：配置成 fiscal 时必须一条命令都不发。
        strict = Pp9Driver(SerialTransport(port, **PP9_SERIAL_DEFAULTS), mode="fiscal")
        try:
            strict.get_status()
            try:
                strict.issue_invoice(document)
            except FiscalProtocolError as exc:
                print(f"mode guard OK: {exc.code}")
            else:
                print("mode guard FALLO: emitio con configuracion fiscal")
        finally:
            strict.close()
    finally:
        driver.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
