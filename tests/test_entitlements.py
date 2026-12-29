"""授权基础：features/limits 解析、旧 License 兼容、门店/终端数量上限。"""

import pytest
from fastapi import HTTPException
from sqlmodel import select

from app.models import PosDevice, Store
from app.services import entitlements, license_state
from app.services.inventory_balance import ensure_default_context


def _patch_license(monkeypatch, source, payload=None):
    monkeypatch.setattr(
        license_state, "current_context", lambda: (source, payload), raising=True
    )
    monkeypatch.setattr(
        license_state, "enforcement_enabled", lambda: True, raising=True
    )


def test_dev_environment_has_all_features_and_no_limits(client):
    data = entitlements.entitlements()
    assert data["features"] == ["all"]
    assert data["limits"] == {"stores": None, "terminals": None, "warehouses": None}
    assert entitlements.has_feature(entitlements.FEATURE_MULTI_STORE)
    assert entitlements.limit_for("stores") is None


def test_legacy_license_without_valid_new_fields_is_unrestricted(monkeypatch):
    _patch_license(monkeypatch, "file", {"edition": "full"})
    assert entitlements.has_feature(entitlements.FEATURE_STOCK_TRANSFERS)
    assert entitlements.limit_for("stores") is None
    assert entitlements.limit_for("terminals") is None


def test_limited_license_blocks_unlisted_feature_and_respects_limits(monkeypatch):
    _patch_license(
        monkeypatch,
        "file",
        {
            "edition": "basico",
            "features": [entitlements.FEATURE_MULTI_STORE],
            "limits": {"stores": 2, "terminals": 1},
        },
    )
    assert entitlements.has_feature(entitlements.FEATURE_MULTI_STORE) is True
    assert entitlements.has_feature(entitlements.FEATURE_STOCK_TRANSFERS) is False
    with pytest.raises(HTTPException) as exc:
        entitlements.require_feature(entitlements.FEATURE_STOCK_TRANSFERS)
    assert exc.value.status_code == 403
    assert exc.value.detail["code"] == "FEATURE_NOT_LICENSED"
    assert entitlements.limit_for("stores") == 2
    assert entitlements.limit_for("terminals") == 1
    assert entitlements.limit_for("warehouses") is None


def test_trial_caps_stores_and_terminals(monkeypatch):
    _patch_license(monkeypatch, "trial", {})
    assert entitlements.has_feature(entitlements.FEATURE_MULTI_STORE) is True
    assert entitlements.limit_for("stores") == 1
    assert entitlements.limit_for("terminals") == 1


def test_store_capacity_enforced_on_active_stores(session, monkeypatch):
    ensure_default_context(session)
    _patch_license(
        monkeypatch, "file", {"edition": "basico", "limits": {"stores": 1}}
    )
    with pytest.raises(HTTPException) as exc:
        entitlements.assert_store_capacity(session)
    assert exc.value.status_code == 403
    assert exc.value.detail["code"] == "STORE_LIMIT_REACHED"
    assert exc.value.detail["limit"] == 1

    # 放宽到 2 店后，当前 1 家可再加 1 家
    _patch_license(
        monkeypatch, "file", {"edition": "full", "limits": {"stores": 2}}
    )
    entitlements.assert_store_capacity(session)
    session.add(Store(code="S02", name="Sucursal 2", is_active=True))
    session.flush()
    with pytest.raises(HTTPException) as exc:
        entitlements.assert_store_capacity(session)
    assert exc.value.detail["current"] == 2


def test_terminal_capacity_enforced_on_bound_devices(session, monkeypatch):
    _patch_license(
        monkeypatch, "file", {"edition": "full", "limits": {"terminals": 1}}
    )
    session.add(
        PosDevice(
            device_id="DEV-000000000001",
            fingerprint="fp-1",
            status="BOUND",
            register_code="caja1",
        )
    )
    session.commit()
    with pytest.raises(HTTPException) as exc:
        entitlements.assert_terminal_capacity(session)
    assert exc.value.status_code == 403
    assert exc.value.detail["code"] == "TERMINAL_LIMIT_REACHED"
    # 已绑定设备自身改绑/幂等更新不应被自身占用卡住
    entitlements.assert_terminal_capacity(session, excluding_device_id="DEV-000000000001")


def test_license_status_and_capabilities_expose_entitlements(client, monkeypatch):
    _patch_license(
        monkeypatch,
        "file",
        {
            "edition": "basico",
            "features": [entitlements.FEATURE_MULTI_STORE],
            "limits": {"stores": 1, "terminals": 1},
        },
    )
    status = client.get("/api/license/status").json()
    assert status["features"] == [entitlements.FEATURE_MULTI_STORE]
    assert status["limits"]["stores"] == 1
    assert status["limits"]["warehouses"] is None

    caps = client.get("/api/capabilities").json()
    ent = caps["entitlements"]
    assert ent["features"] == [entitlements.FEATURE_MULTI_STORE]
    assert ent["limits"]["terminals"] == 1