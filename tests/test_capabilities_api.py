import app.routers.capabilities as capabilities_router


def test_capabilities_normal_mode(client):
    response = client.get("/api/capabilities")

    assert response.status_code == 200
    payload = response.json()
    assert payload["readonly"] is False
    assert payload["can_export"] is True
    assert payload["stale"] is False
    assert payload["mode"] in {"local", "mirror"}
    assert payload["version"]


def test_capabilities_mirror_mode(client, monkeypatch):
    monkeypatch.setattr(capabilities_router, "IS_MIRROR", True)
    monkeypatch.setattr(
        capabilities_router,
        "read_sync_state",
        lambda: {
            "data_as_of": "2026-12-11T12:00:00Z",
            "stale": True,
            "age_seconds": 7200,
            "last_error": "sync unavailable",
        },
    )

    response = client.get("/api/capabilities")

    assert response.status_code == 200
    payload = response.json()
    assert payload["readonly"] is True
    assert payload["can_export"] is False
    assert payload["stale"] is True
    assert payload["mode"] == "mirror"
    assert payload["data_as_of"] == "2026-12-11T12:00:00Z"
    assert payload["age_seconds"] == 7200
    assert payload["last_error"] == "sync unavailable"
