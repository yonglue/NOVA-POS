"""P2 打印 Agent：服务器只转发，真正的打印在收银机本地。

钉四件事：
  1. 驱动把单据原样转成 HTTP，结果能反序列化回来（金额/时间/训练标志）
  2. Agent 掉线、超时、钥匙不对、机器拒绝，各自映射成可判定的错误码
  3. factory 认 driver_key="agent"，缺 agent_url 直接报配置错
  4. 注册接口只认 agent_key，重复注册覆盖不堆行，pairing-key 能轮换
"""

import json

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.fiscal.drivers.agent import AgentFiscalDriver
from app.fiscal.drivers.base import (
    FiscalConnectionError,
    FiscalDriverError,
    FiscalProtocolError,
    FiscalTimeoutError,
)
from app.fiscal.drivers.factory import build_driver
from app.fiscal.models import FiscalAgent, FiscalTerminal
from app.fiscal.service import upsert_terminal

import httpx as _httpx


class _Resp:
    def __init__(self, status_code=200, payload=None, text=None):
        self.status_code = status_code
        self._payload = payload if payload is not None else {}
        self.text = text if text is not None else json.dumps(self._payload)

    def json(self):
        if self.text and not isinstance(self._payload, dict):
            raise ValueError("bad json")
        return self._payload


def _patch_post(monkeypatch, handler):
    calls = []

    def fake_post(url, headers=None, json=None, timeout=None):
        calls.append({"url": url, "headers": headers or {}, "json": json, "timeout": timeout})
        return handler(url, json or {})

    def fake_get(url, headers=None, timeout=None):
        calls.append({"url": url, "headers": headers or {}, "json": None, "timeout": timeout})
        return handler(url, {})

    monkeypatch.setattr(_httpx, "post", fake_post)
    monkeypatch.setattr(_httpx, "get", fake_get)
    monkeypatch.setattr("app.fiscal.drivers.agent.httpx.post", fake_post)
    monkeypatch.setattr("app.fiscal.drivers.agent.httpx.get", fake_get)
    return calls


def test_agent_driver_forwards_invoice_and_parses_result(monkeypatch):
    def handler(url, payload):
        assert payload["driver_key"] == "hka80"
        assert payload["config"]["port"] == "COM3"
        assert payload["document"]["invoice_no_hint"] == "A-1"
        return _Resp(
            payload={
                "success": True,
                "invoice_no": "00000123",
                "control_no": "00-00000123",
                "fiscal_serial": "ABC123",
                "issued_at": "2026-12-06T10:30:00",
                "total_bs": "1234.56",
                "tax_bs": "170.28",
                "igtf_bs": "0.00",
                "is_training": True,
                "capability_warnings": ["paper low"],
            }
        )

    calls = _patch_post(monkeypatch, handler)
    driver = AgentFiscalDriver(
        "http://127.0.0.1:8765/",
        agent_key="nva_test",
        upstream_driver_key="hka80",
        upstream_config={"port": "COM3"},
    )
    result = driver.issue_invoice({"invoice_no_hint": "A-1"})

    assert calls[0]["url"] == "http://127.0.0.1:8765/invoice"
    assert calls[0]["headers"]["Authorization"] == "Bearer nva_test"
    assert result.success is True
    assert result.invoice_no == "00000123"
    assert str(result.total_bs) == "1234.56"
    assert result.issued_at.isoformat() == "2026-12-06T10:30:00"
    assert result.is_training is True
    assert result.capability_warnings == ("paper low",)


def test_agent_driver_maps_timeout(monkeypatch):
    def handler(url, payload):
        raise _httpx.TimeoutException("boom")

    _patch_post(monkeypatch, handler)
    driver = AgentFiscalDriver("http://127.0.0.1:8765")
    with pytest.raises(FiscalTimeoutError):
        driver.probe()


def test_agent_driver_maps_network_error(monkeypatch):
    def handler(url, payload):
        raise _httpx.ConnectError("refused")

    _patch_post(monkeypatch, handler)
    driver = AgentFiscalDriver("http://127.0.0.1:8765")
    with pytest.raises(FiscalConnectionError):
        driver.issue_invoice({})


def test_agent_driver_maps_unauthorized_and_machine_rejection(monkeypatch):
    def unauthorized(url, payload):
        return _Resp(status_code=401, payload={"detail": {"code": "AGENT_UNAUTHORIZED", "message": "no"}})

    _patch_post(monkeypatch, unauthorized)
    driver = AgentFiscalDriver("http://127.0.0.1:8765", agent_key="bad")
    with pytest.raises(FiscalProtocolError) as exc:
        driver.probe()
    assert exc.value.code == "AGENT_UNAUTHORIZED"

    def rejected(url, payload):
        return _Resp(status_code=409, payload={"detail": {"code": "MACHINE_REJECTED", "message": "sin papel"}})

    _patch_post(monkeypatch, rejected)
    with pytest.raises(FiscalDriverError) as exc2:
        driver.issue_invoice({})
    assert exc2.value.code == "MACHINE_REJECTED"
    assert "papel" in exc2.value.message


def test_agent_driver_requires_url():
    with pytest.raises(FiscalDriverError) as exc:
        AgentFiscalDriver("")
    assert exc.value.code == "AGENT_URL_NOT_CONFIGURED"


def test_factory_builds_agent_driver_and_rejects_missing_url(session: Session):
    terminal = upsert_terminal(
        session,
        code="AG-01",
        name="Caja 1 remota",
        driver_key="agent",
        port="ignored",
        is_default=True,
    )
    terminal.connection_config = json.dumps(
        {
            "agent_url": "http://192.168.1.21:8765",
            "agent_key": "nva_x",
            "upstream_driver_key": "hka80",
            "port": "COM3",
        }
    )
    session.add(terminal)
    session.commit()

    driver = build_driver(terminal)
    assert isinstance(driver, AgentFiscalDriver)
    assert driver.base_url == "http://192.168.1.21:8765"
    assert driver.upstream_driver_key == "hka80"

    broken = upsert_terminal(
        session, code="AG-02", name="Sin URL", driver_key="agent", port="x", is_default=False
    )
    broken.connection_config = json.dumps({"agent_key": "nva_x"})
    session.add(broken)
    session.commit()
    with pytest.raises(FiscalDriverError) as exc:
        build_driver(broken)
    assert exc.value.code == "AGENT_URL_NOT_CONFIGURED"


def _agent_terminal(session: Session, key: str = "nva_secret") -> FiscalTerminal:
    terminal = upsert_terminal(
        session, code="AG-10", name="Caja agent", driver_key="agent", port="COM3", is_default=True
    )
    terminal.connection_config = json.dumps(
        {"agent_url": "http://127.0.0.1:8765", "agent_key": key, "upstream_driver_key": "hka80"}
    )
    session.add(terminal)
    session.commit()
    return terminal


def test_register_requires_matching_key(client: TestClient, session: Session):
    _agent_terminal(session)
    body = {"terminal_id": "caja-1", "version": "1.0.0", "base_url": "http://127.0.0.1:8765"}

    no_key = client.post("/api/fiscal/agents/register", json=body)
    assert no_key.status_code == 401

    wrong = client.post(
        "/api/fiscal/agents/register", json=body, headers={"Authorization": "Bearer nope"}
    )
    assert wrong.status_code == 401
    assert wrong.json()["detail"]["code"] == "AGENT_UNAUTHORIZED"

    ok = client.post(
        "/api/fiscal/agents/register", json=body, headers={"Authorization": "Bearer nva_secret"}
    )
    assert ok.status_code == 200, ok.text
    assert ok.json()["terminal_id"] == "caja-1"


def test_register_is_idempotent_and_listed(client: TestClient, session: Session):
    _agent_terminal(session)
    headers = {"Authorization": "Bearer nva_secret"}
    for version in ("1.0.0", "1.0.1"):
        client.post(
            "/api/fiscal/agents/register",
            json={
                "terminal_id": "caja-1",
                "name": "Caja 1",
                "base_url": "http://127.0.0.1:8765",
                "version": version,
                "serial_ports": ["COM3"],
            },
            headers=headers,
        )

    rows = session.exec(select(FiscalAgent).where(FiscalAgent.terminal_id == "caja-1")).all()
    assert len(rows) == 1
    assert rows[0].version == "1.0.1"

    listing = client.get("/api/fiscal/agents").json()
    assert listing["total"] == 1
    item = listing["items"][0]
    assert item["status"] == "ONLINE"
    assert item["serial_ports"] == ["COM3"]
    assert item["upstream_driver_key"] == "agent"


def test_pairing_key_rotates_and_old_key_stops_working(client: TestClient, session: Session):
    terminal = _agent_terminal(session)
    res = client.post("/api/fiscal/agents/pairing-key", json={"fiscal_terminal_id": terminal.id})
    assert res.status_code == 200, res.text
    fresh = res.json()["agent_key"]
    assert fresh.startswith("nva_") and fresh != "nva_secret"

    old = client.post(
        "/api/fiscal/agents/register",
        json={"terminal_id": "caja-1"},
        headers={"Authorization": "Bearer nva_secret"},
    )
    assert old.status_code == 401

    new = client.post(
        "/api/fiscal/agents/register",
        json={"terminal_id": "caja-1"},
        headers={"Authorization": f"Bearer {fresh}"},
    )
    assert new.status_code == 200


def test_delete_agent(client: TestClient, session: Session):
    _agent_terminal(session)
    client.post(
        "/api/fiscal/agents/register",
        json={"terminal_id": "caja-1"},
        headers={"Authorization": "Bearer nva_secret"},
    )
    assert client.delete("/api/fiscal/agents/caja-1").status_code == 200
    assert client.delete("/api/fiscal/agents/caja-1").status_code == 404
    assert client.get("/api/fiscal/agents").json()["total"] == 0
