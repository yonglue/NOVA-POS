from datetime import datetime, timedelta, timezone

from app.services import license_state


def _payload(expires_at, edition="trial"):
    return {
        "license_id": "a" * 32,
        "machine_id": "TESTMACHINE00001",
        "fingerprint_sources": ["machine_guid"],
        "customer": "Cliente Prueba",
        "issued_at": "2026-01-01T00:00:00Z",
        "expires_at": expires_at,
        "edition": edition,
    }


def _expired_at(days: int) -> str:
    return (datetime.now(timezone.utc) + timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")


def test_license_status_reports_expired_as_read_only(monkeypatch):
    monkeypatch.setattr(license_state, "_source", "file")
    monkeypatch.setattr(license_state, "_payload", _payload("2020-01-01T00:00:00Z"))
    monkeypatch.setattr(license_state, "_error", "")

    state = license_state.status()
    assert state["status"] == "expired"
    assert state["read_only"] is True
    assert state["edition"] == "trial"
    assert state["days_left"] == 0


def test_license_status_reports_days_left_for_active_trial(monkeypatch):
    monkeypatch.setattr(license_state, "_source", "file")
    monkeypatch.setattr(license_state, "_payload", _payload(_expired_at(30)))
    monkeypatch.setattr(license_state, "_error", "")

    state = license_state.status()
    assert state["status"] == "valid"
    assert state["read_only"] is False
    assert state["days_left"] == 30


def test_read_only_guard_blocks_business_write(client, monkeypatch):
    monkeypatch.setattr(license_state, "_source", "file")
    monkeypatch.setattr(license_state, "_payload", _payload("2020-01-01T00:00:00Z"))
    monkeypatch.setattr(license_state, "_error", "")

    response = client.post("/api/clients", json={"name": "No debería crearse"})
    assert response.status_code == 423
    assert response.json()["code"] == "LICENSE_READ_ONLY"


def test_read_only_guard_allows_read_endpoints(client, monkeypatch):
    monkeypatch.setattr(license_state, "_source", "file")
    monkeypatch.setattr(license_state, "_payload", _payload("2020-01-01T00:00:00Z"))
    monkeypatch.setattr(license_state, "_error", "")

    response = client.get("/api/license/status")
    assert response.status_code == 200
    data = response.json()
    assert data["read_only"] is True
    assert data["trial"] is True
