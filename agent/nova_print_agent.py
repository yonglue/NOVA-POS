"""NOVA POS · 税控打印代理（Print Agent）

跑在收银机上，替门店服务器打票：服务器够不到收银机的 COM 口，把单据 HTTP
转给这里，这里用同一套 app.fiscal.drivers 真打。

启动（Windows 示例）：
    python nova_print_agent.py --config agent.config.json

agent.config.json：
    {
      "terminal_id": "caja-1",
      "agent_key": "与服务器终端配置里的 agent_key 一致",
      "driver_key": "hka80",
      "connection_config": {"port": "COM3", "baudrate": 9600},
      "host": "0.0.0.0",
      "port": 8765,
      "server_url": "http://192.168.1.10:8000"
    }

只在本机/局域网监听；没有 agent_key 时拒绝非回环请求，避免同一网段随便人
拿着地址打票。
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import httpx  # noqa: E402
from fastapi import Body, Depends, FastAPI, Header, HTTPException, Request  # noqa: E402

from app.fiscal.drivers.base import FiscalDriverError  # noqa: E402
from app.fiscal.drivers.factory import build_driver  # noqa: E402

AGENT_VERSION = "1.0.0"
logger = logging.getLogger("nova.print_agent")

CONFIG: dict[str, Any] = {}


def load_config(path: str | None) -> dict[str, Any]:
    if not path:
        return {}
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise SystemExit("agent.config.json 必须是一个对象")
    return data


def _terminal_shim(payload: dict[str, Any]) -> SimpleNamespace:
    """factory 只认 driver_key / connection_config / fiscal_serial 三个字段。"""
    config = payload.get("config") or {}
    if not isinstance(config, dict):
        config = {}
    return SimpleNamespace(
        driver_key=str(payload.get("driver_key") or CONFIG.get("driver_key") or ""),
        connection_config=json.dumps(config, ensure_ascii=False),
        fiscal_serial=payload.get("fiscal_serial"),
    )


def _require_key(authorization: str | None, request: Request) -> None:
    expected = str(CONFIG.get("agent_key") or "").strip()
    if not expected:
        # 没配 key：只允许本机回环，局域网访问一律拒绝
        host = request.client.host if request.client else ""
        if host not in {"127.0.0.1", "::1", "localhost"}:
            raise HTTPException(
                status_code=401,
                detail={"code": "AGENT_KEY_REQUIRED", "message": "Configure agent_key."},
            )
        return
    token = (authorization or "").removeprefix("Bearer ").strip()
    if token != expected:
        raise HTTPException(
            status_code=401,
            detail={"code": "AGENT_UNAUTHORIZED", "message": "Clave del agente inválida."},
        )


def _serial_ports() -> list[dict[str, str]]:
    try:
        from serial.tools import list_ports  # type: ignore
    except Exception:  # noqa: BLE001 - 没装 pyserial 也不该让 Agent 起不来
        return []
    out = []
    for port in list_ports.comports():
        out.append({"device": port.device, "description": port.description or ""})
    return out


app = FastAPI(title="NOVA POS Print Agent", version=AGENT_VERSION)


@app.get("/health")
def health(request: Request, authorization: str | None = Header(default=None)):
    _require_key(authorization, request)
    return {
        "status": "ok",
        "version": AGENT_VERSION,
        "terminal_id": CONFIG.get("terminal_id", ""),
        "driver_key": CONFIG.get("driver_key", ""),
        "serial_ports": _serial_ports(),
    }


def _guarded(authorization: str | None, request: Request) -> None:
    _require_key(authorization, request)


@app.post("/probe")
def probe(
    request: Request,
    payload: dict[str, Any] = Body(default_factory=dict),
    authorization: str | None = Header(default=None),
):
    _guarded(authorization, request)
    driver = None
    try:
        driver = build_driver(_terminal_shim(payload))
        status = driver.probe()
        return {
            "ready": status.ready,
            "mode": status.mode,
            "fiscal_mode": status.fiscal_mode,
            "flags": status.flags,
            "last_invoice_no": status.last_invoice_no,
            "invoice_count": status.invoice_count,
            "rif": status.rif,
            "machine_registration": status.machine_registration,
            "error_code": status.error_code,
            "error_message": status.error_message,
        }
    except FiscalDriverError as exc:
        raise HTTPException(status_code=409, detail={"code": exc.code, "message": exc.message})
    except Exception as exc:  # noqa: BLE001 - Agent 不能把堆栈变成 500，看板要能读懂
        raise HTTPException(
            status_code=502,
            detail={"code": "AGENT_DRIVER_ERROR", "message": f"{type(exc).__name__}: {exc}"},
        )
    finally:
        if driver is not None:
            driver.close()


def _result_payload(result) -> dict[str, Any]:
    return {
        "success": bool(result.success),
        "invoice_no": result.invoice_no,
        "control_no": result.control_no,
        "fiscal_serial": result.fiscal_serial,
        "issued_at": result.issued_at.isoformat() if result.issued_at else None,
        "total_bs": str(result.total_bs) if result.total_bs is not None else None,
        "tax_bs": str(result.tax_bs) if result.tax_bs is not None else None,
        "igtf_bs": str(result.igtf_bs) if result.igtf_bs is not None else None,
        "error_code": result.error_code,
        "error_message": result.error_message,
        "retryable": bool(result.retryable),
        "is_training": bool(result.is_training),
        "capability_warnings": list(result.capability_warnings or ()),
    }


@app.post("/invoice")
def invoice(
    request: Request,
    payload: dict[str, Any] = Body(...),
    authorization: str | None = Header(default=None),
):
    _guarded(authorization, request)
    driver = None
    try:
        driver = build_driver(_terminal_shim(payload))
        return _result_payload(driver.issue_invoice(payload.get("document") or {}))
    except FiscalDriverError as exc:
        raise HTTPException(status_code=409, detail={"code": exc.code, "message": exc.message})
    except Exception as exc:  # noqa: BLE001 - Agent 不能把堆栈变成 500，看板要能读懂
        raise HTTPException(
            status_code=502,
            detail={"code": "AGENT_DRIVER_ERROR", "message": f"{type(exc).__name__}: {exc}"},
        )
    finally:
        if driver is not None:
            driver.close()


@app.post("/credit-note")
def credit_note(
    request: Request,
    payload: dict[str, Any] = Body(...),
    authorization: str | None = Header(default=None),
):
    _guarded(authorization, request)
    driver = None
    try:
        driver = build_driver(_terminal_shim(payload))
        return _result_payload(driver.issue_credit_note(payload.get("document") or {}))
    except FiscalDriverError as exc:
        raise HTTPException(status_code=409, detail={"code": exc.code, "message": exc.message})
    except Exception as exc:  # noqa: BLE001 - Agent 不能把堆栈变成 500，看板要能读懂
        raise HTTPException(
            status_code=502,
            detail={"code": "AGENT_DRIVER_ERROR", "message": f"{type(exc).__name__}: {exc}"},
        )
    finally:
        if driver is not None:
            driver.close()


@app.post("/void")
def void(
    request: Request,
    payload: dict[str, Any] = Body(...),
    authorization: str | None = Header(default=None),
):
    _guarded(authorization, request)
    driver = None
    try:
        driver = build_driver(_terminal_shim(payload))
        return _result_payload(
            driver.void_document(payload.get("document") or {}, str(payload.get("reason") or ""))
        )
    except FiscalDriverError as exc:
        raise HTTPException(status_code=409, detail={"code": exc.code, "message": exc.message})
    except Exception as exc:  # noqa: BLE001 - Agent 不能把堆栈变成 500，看板要能读懂
        raise HTTPException(
            status_code=502,
            detail={"code": "AGENT_DRIVER_ERROR", "message": f"{type(exc).__name__}: {exc}"},
        )
    finally:
        if driver is not None:
            driver.close()


@app.post("/reprint")
def reprint(
    request: Request,
    payload: dict[str, Any] = Body(...),
    authorization: str | None = Header(default=None),
):
    _guarded(authorization, request)
    driver = None
    try:
        driver = build_driver(_terminal_shim(payload))
        return _result_payload(
            driver.reprint(payload.get("document") or {}, str(payload.get("copy_label") or "COPIA"))
        )
    except FiscalDriverError as exc:
        raise HTTPException(status_code=409, detail={"code": exc.code, "message": exc.message})
    except Exception as exc:  # noqa: BLE001 - Agent 不能把堆栈变成 500，看板要能读懂
        raise HTTPException(
            status_code=502,
            detail={"code": "AGENT_DRIVER_ERROR", "message": f"{type(exc).__name__}: {exc}"},
        )
    finally:
        if driver is not None:
            driver.close()


@app.post("/report-x")
def report_x(
    request: Request,
    payload: dict[str, Any] = Body(default_factory=dict),
    authorization: str | None = Header(default=None),
):
    _guarded(authorization, request)
    driver = None
    try:
        driver = build_driver(_terminal_shim(payload))
        return _result_payload(driver.report_x())
    except FiscalDriverError as exc:
        raise HTTPException(status_code=409, detail={"code": exc.code, "message": exc.message})
    except Exception as exc:  # noqa: BLE001 - Agent 不能把堆栈变成 500，看板要能读懂
        raise HTTPException(
            status_code=502,
            detail={"code": "AGENT_DRIVER_ERROR", "message": f"{type(exc).__name__}: {exc}"},
        )
    finally:
        if driver is not None:
            driver.close()


@app.post("/report-z")
def report_z(
    request: Request,
    payload: dict[str, Any] = Body(default_factory=dict),
    authorization: str | None = Header(default=None),
):
    _guarded(authorization, request)
    driver = None
    try:
        driver = build_driver(_terminal_shim(payload))
        return _result_payload(driver.report_z())
    except FiscalDriverError as exc:
        raise HTTPException(status_code=409, detail={"code": exc.code, "message": exc.message})
    except Exception as exc:  # noqa: BLE001 - Agent 不能把堆栈变成 500，看板要能读懂
        raise HTTPException(
            status_code=502,
            detail={"code": "AGENT_DRIVER_ERROR", "message": f"{type(exc).__name__}: {exc}"},
        )
    finally:
        if driver is not None:
            driver.close()


# ── 心跳：让服务器的运维看板知道这台机器的 Agent 还活着 ──────────────────

def _heartbeat_loop() -> None:
    server = str(CONFIG.get("server_url") or "").rstrip("/")
    if not server:
        logger.info("未配置 server_url，跳过心跳注册")
        return
    url = f"{server}/api/fiscal/agents/register"
    headers = {"Content-Type": "application/json"}
    key = str(CONFIG.get("agent_key") or "")
    if key:
        headers["Authorization"] = f"Bearer {key}"
    body = {
        "terminal_id": CONFIG.get("terminal_id", ""),
        "name": CONFIG.get("name", ""),
        "base_url": f"http://{CONFIG.get('advertise_host') or '127.0.0.1'}:{CONFIG.get('port', 8765)}",
        "version": AGENT_VERSION,
        "upstream_driver_key": CONFIG.get("driver_key", ""),
        "printer_serial": CONFIG.get("printer_serial"),
        "serial_ports": [p["device"] for p in _serial_ports()],
    }
    while True:
        try:
            httpx.post(url, json=body, headers=headers, timeout=8.0)
        except Exception as exc:  # noqa: BLE001 - 心跳失败不该退出进程
            logger.warning("心跳失败: %s", exc)
        time.sleep(max(10, int(CONFIG.get("heartbeat_seconds", 20))))


def main() -> None:
    parser = argparse.ArgumentParser(description="NOVA POS 税控打印代理")
    parser.add_argument("--config", default=os.environ.get("NOVA_AGENT_CONFIG", "agent.config.json"))
    parser.add_argument("--host", default=None)
    parser.add_argument("--port", type=int, default=None)
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s · %(message)s")
    CONFIG.update(load_config(args.config if Path(args.config).exists() else None))
    if args.host:
        CONFIG["host"] = args.host
    if args.port:
        CONFIG["port"] = args.port
    CONFIG.setdefault("host", "0.0.0.0")
    CONFIG.setdefault("port", 8765)

    threading.Thread(target=_heartbeat_loop, daemon=True).start()

    import uvicorn

    logger.info(
        "Print Agent %s 启动：terminal=%s driver=%s %s:%s",
        AGENT_VERSION,
        CONFIG.get("terminal_id", "(未设置)"),
        CONFIG.get("driver_key", "(未设置)"),
        CONFIG["host"],
        CONFIG["port"],
    )
    uvicorn.run(app, host=str(CONFIG["host"]), port=int(CONFIG["port"]), log_level="info")


if __name__ == "__main__":
    main()
