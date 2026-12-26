"""P3 运维看板：服务器这边看到的是"Agent 活着吗、机器活着吗"。

钉三件事：
  1. 心跳年龄换算成 ONLINE / STALE / OFFLINE / NEVER_SEEN 四档
  2. 一键探测走 Agent（不是服务器开串口），成功回写终端 READY，失败回写 last_error
  3. 列表把"工位 → 税控机"带出来，界面不用再拼两次请求
"""

import json
from datetime import datetime, timedelta

import httpx as _httpx
import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from app.fiscal.models import FiscalAgent, FiscalTerminal
from app.fiscal.service import upsert_terminal
from app.utils.timezone import VENEZUELA_TZ


def _now() -> datetime:
    return datetime.now(VENEZUELA_TZ).replace(tzinfo=None)


def _agent_terminal(session: Session, code: str = "AG-MON", key: str = "nva_key") -> FiscalTerminal:
    terminal = upsert_terminal(
        session,
        code=code,
        name="Caja monitor",
        driver_key="agent",
        agent_url="http://192.168.1.21:8765",
        agent_key=key,
        upstream_driver_key="hka80",
        is_default=True,
    )
    session.commit()
    return terminal


def _agent(session: Session, terminal_id: str, *, age_seconds: int = 0, base_url: str = "http://192.168.1.21:8765") -> FiscalAgent:
    agent = FiscalAgent(
        terminal_id=terminal_id,
        name="Caja",
        base_url=base_url,
        version="1.0.0",
        upstream_driver_key="hka80",
        status="ONLINE",
        last_seen=_now() - timedelta(seconds=age_seconds),
        created_at=_now(),
        updated_at=_now(),
    )
    session.add(agent)
    session.commit()
    return agent


def test_list_reports_status_and_bound_terminal(client: TestClient, session: Session):
    terminal = _agent_terminal(session)
    _agent(session, "caja-fresh", age_seconds=3)

    payload = client.get("/api/fiscal/agents").json()
    assert payload["total"] == 1
    item = payload["items"][0]
    assert item["status"] == "ONLINE"
    assert item["fiscal_terminal"]["code"] == terminal.code
    assert item["fiscal_terminal"]["driver_key"] == "agent"


@pytest.mark.parametrize(
    "age,expected",
    [(3, "ONLINE"), (60, "STALE"), (300, "OFFLINE")],
)
def test_status_thresholds(client: TestClient, session: Session, age, expected):
    _agent_terminal(session)
    _agent(session, "caja-t", age_seconds=age)
    assert client.get("/api/fiscal/agents").json()["items"][0]["status"] == expected


def test_never_seen_status(client: TestClient, session: Session):
    _agent_terminal(session)
    agent = FiscalAgent(terminal_id="caja-never", created_at=_now(), updated_at=_now())
    session.add(agent)
    session.commit()
    assert client.get("/api/fiscal/agents").json()["items"][0]["status"] == "NEVER_SEEN"


def test_probe_success_updates_terminal(client: TestClient, session: Session, monkeypatch):
    terminal = _agent_terminal(session)
    _agent(session, "caja-1")

    def fake_get(url, headers=None, timeout=None):
        assert url == "http://192.168.1.21:8765/probe"
        assert headers["Authorization"] == "Bearer nva_key"
        return type(
            "R",
            (),
            {
                "status_code": 200,
                "text": "{}",
                "json": lambda self=None: {
                    "ready": True,
                    "mode": "fiscal",
                    "fiscal_mode": True,
                    "flags": {"paper": True},
                    "last_invoice_no": "00000456",
                    "invoice_count": 456,
                },
            },
        )()

    monkeypatch.setattr(_httpx, "get", fake_get)
    monkeypatch.setattr("app.fiscal.drivers.agent.httpx.get", fake_get)

    res = client.post("/api/fiscal/agents/caja-1/probe")
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["status"] == "ok"
    assert body["ready"] is True
    assert body["last_invoice_no"] == "00000456"

    session.refresh(terminal)
    assert terminal.status == "READY"
    assert terminal.last_invoice_no == "00000456"


def test_probe_failure_records_error(client: TestClient, session: Session, monkeypatch):
    _agent_terminal(session)
    _agent(session, "caja-1")

    def fake_get(url, headers=None, timeout=None):
        raise _httpx.ConnectError("refused")

    monkeypatch.setattr(_httpx, "get", fake_get)
    monkeypatch.setattr("app.fiscal.drivers.agent.httpx.get", fake_get)

    res = client.post("/api/fiscal/agents/caja-1/probe")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "error"
    assert body["code"] == "CONNECTION"

    stored = session.exec(
        __import__("sqlmodel").select(FiscalAgent).where(FiscalAgent.terminal_id == "caja-1")
    ).first()
    session.refresh(stored)
    assert stored.last_error and "CONNECTION" in stored.last_error


def test_probe_unknown_agent(client: TestClient, session: Session):
    _agent_terminal(session)
    res = client.post("/api/fiscal/agents/nope/probe")
    assert res.status_code == 404
    assert res.json()["detail"]["code"] == "AGENT_NOT_FOUND"


def test_register_agent_handles_domain_error_and_rate_limits(client: TestClient, session: Session, monkeypatch):
    from app.fiscal.service import FiscalDomainError
    from app.routers import fiscal_terminals as rt

    def fail_resolve(*args, **kwargs):
        raise FiscalDomainError("TERMINAL_DISABLED", "disabled", status_code=409)

    monkeypatch.setattr(rt, "resolve_workstation_terminal", fail_resolve)
    rate_key = "testclient|caja-missing"
    rt.fiscal_agent_register_limiter.reset(rate_key)
    try:
        for _ in range(5):
            res = client.post(
                "/api/fiscal/agents/register",
                json={"terminal_id": "caja-missing"},
                headers={"Authorization": "Bearer wrong-key"},
            )
            assert res.status_code == 409
            assert res.json()["detail"]["code"] == "TERMINAL_DISABLED"
        blocked = client.post(
            "/api/fiscal/agents/register",
            json={"terminal_id": "caja-missing"},
            headers={"Authorization": "Bearer wrong-key"},
        )
        assert blocked.status_code == 429
    finally:
        rt.fiscal_agent_register_limiter.reset(rate_key)
