from datetime import datetime, timedelta, timezone
import json

from app.license import trial
from app.services import license_state


def _setup(tmp_path, monkeypatch):
    trial._reset_for_tests()
    monkeypatch.setattr(trial, "_state_paths", lambda: [tmp_path / ".license_trial"])
    monkeypatch.setattr(
        trial, "compute_machine_id",
        lambda: ("TESTMACHINE00001", ["machine_guid"]),
    )


def _read_state(tmp_path):
    return json.loads((tmp_path / ".license_trial").read_text(encoding="utf-8"))


def _write_state(tmp_path, payload, machine_id="TESTMACHINE00001"):
    (tmp_path / ".license_trial").write_text(
        json.dumps({"payload": payload, "signature": trial._sign(payload, machine_id)}),
        encoding="utf-8",
    )


def test_new_trial_starts_valid_for_30_days(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch)

    payload = trial.ensure_trial()

    assert payload["edition"] == "trial"
    assert payload["trial"] is True
    assert trial.is_read_only() is False
    status = trial.status()
    assert status["status"] == "valid"
    assert status["days_left"] == 30
    assert status["trial"] is True


def test_one_deleted_state_copy_is_recovered(tmp_path, monkeypatch):
    trial._reset_for_tests()
    first = tmp_path / "first.trial"
    second = tmp_path / "second.trial"
    monkeypatch.setattr(trial, "_state_paths", lambda: [first, second])
    monkeypatch.setattr(
        trial, "compute_machine_id",
        lambda: ("TESTMACHINE00001", ["machine_guid"]),
    )

    trial.ensure_trial()
    first.unlink()
    trial._reset_for_tests()

    payload = trial.ensure_trial()
    assert payload.get("tampered") is not True
    assert trial.is_read_only() is False
    assert second.exists()


def test_tampered_signature_does_not_restart_trial(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch)
    trial.ensure_trial()

    doc = _read_state(tmp_path)
    doc["payload"]["expires_at"] = "2099-01-01T00:00:00Z"
    (tmp_path / ".license_trial").write_text(json.dumps(doc), encoding="utf-8")
    trial._reset_for_tests()

    payload = trial.ensure_trial()
    assert payload.get("tampered") is True
    assert trial.is_read_only() is True
    assert trial.status()["status"] == "expired"


def test_clock_rollback_locks_trial(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch)
    trial.ensure_trial()

    payload = _read_state(tmp_path)["payload"]
    payload["last_seen_at"] = (
        datetime.now(timezone.utc) + timedelta(days=2)
    ).strftime("%Y-%m-%dT%H:%M:%SZ")
    _write_state(tmp_path, payload)
    trial._reset_for_tests()

    result = trial.ensure_trial()
    assert result.get("tampered") is True
    assert trial.is_read_only() is True


def test_consume_prevents_reverting_to_trial(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch)
    trial.ensure_trial()
    trial.consume()
    trial._reset_for_tests()

    result = trial.ensure_trial()
    assert result["consumed"] is True
    assert trial.is_read_only() is True


def test_license_state_starts_trial_without_license_file(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch)
    monkeypatch.setattr(license_state, "enforcement_enabled", lambda: True)
    monkeypatch.setattr(license_state, "get_license_path", lambda: tmp_path / "missing.json")
    monkeypatch.setattr(license_state, "_payload", None)
    monkeypatch.setattr(license_state, "_source", "dev")
    monkeypatch.setattr(license_state, "_error", "")
    monkeypatch.setattr(license_state, "_initialized", False)

    license_state.initialize()

    state = license_state.status()
    assert state["status"] == "valid"
    assert state["edition"] == "trial"
    assert state["trial"] is True
    assert license_state.is_read_only() is False


def test_legacy_state_without_schema_restarts_trial(tmp_path, monkeypatch):
    """4.5.x 签出的老状态（没有 schema 字段）不能把升级后的客户锁成只读。"""
    _setup(tmp_path, monkeypatch)
    legacy = {
        "license_id": "legacy123",
        "machine_id": "TESTMACHINE00001",
        "fingerprint_sources": ["machine_guid"],
        "customer": "Cliente Trial",
        "issued_at": "2025-01-01T00:00:00Z",
        "expires_at": "2025-01-31T00:00:00Z",
        "edition": "trial",
        "trial": True,
        "trial_id": "legacy123",
        "started_at": "2025-01-01T00:00:00Z",
        "last_seen_at": "2025-01-01T00:00:00Z",
        "consumed": False,
    }
    (tmp_path / ".license_trial").write_text(
        json.dumps({"payload": legacy, "signature": "0" * 64}, ensure_ascii=False),
        encoding="utf-8",
    )

    payload = trial.ensure_trial()

    assert payload.get("tampered") is not True
    assert trial.is_read_only() is False
    assert trial.status()["days_left"] == 30


def test_machine_id_drift_keeps_trial_alive(tmp_path, monkeypatch):
    """同一台机器换运行环境（采集源变多/变少）不应被判成换了机器。"""
    _setup(tmp_path, monkeypatch)
    trial.ensure_trial()

    doc = _read_state(tmp_path)
    drifted = dict(doc["payload"])
    drifted["machine_id"] = "DRIFTEDMACHINE01"
    drifted["fingerprint_sources"] = ["machine_guid", "cpu"]
    (tmp_path / ".license_trial").write_text(
        json.dumps(
            {"payload": drifted, "signature": trial._sign(drifted, "TESTMACHINE00001")},
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(
        "app.license.fingerprint.compute_machine_id",
        lambda collectors=None: ("DRIFTEDMACHINE01", ["machine_guid", "cpu"]),
    )
    trial._reset_for_tests()

    payload = trial.ensure_trial()

    assert payload.get("tampered") is not True
    assert trial.is_read_only() is False
