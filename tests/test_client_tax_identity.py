from datetime import date

from sqlmodel import Session

from app.models import Client
from app.services.client_tax import (
    effective_tax_agent_type,
    normalize_client_tax_identity,
)


def _basic_payload(name: str, **extra):
    payload = {
        "name": name,
        "client_type": "Normal",
        "phone": "0414-1234567",
        "address": "Av. Principal",
        "rif_or_cedula": "J-12345678-9",
        "notes": "",
        "credit_limit": 500,
        "discount_percent": 0,
        "payment_terms": 30,
    }
    payload.update(extra)
    return payload


def test_create_client_tax_identity_and_api_shape(client):
    res = client.post(
        "/api/clients",
        json=_basic_payload(
            "Cliente Estado",
            tax_agent_type="STATE",
            spe_valid_until="2027-12-31",
        ),
    )
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["tax_agent_type"] == "STATE"
    assert data["is_special_taxpayer"] is True
    # 非 SPE 不保留 SPE 证明日期，避免身份切换后留下脏日期。
    assert data["spe_valid_until"] is None

    profile = client.get(f"/api/clients/{data['id']}/edit-profile").json()
    assert profile["tax_agent_type"] == "STATE"
    assert profile["is_special_taxpayer"] is True
    assert profile["spe_valid_until"] is None


def test_update_client_tax_identity_persists_and_clears_spe_date(client):
    created = client.post(
        "/api/clients",
        json=_basic_payload(
            "Cliente SPE",
            tax_agent_type="SPE",
            spe_valid_until="2027-12-31",
        ),
    )
    assert created.status_code == 200, created.text
    row = created.json()
    assert row["tax_agent_type"] == "SPE"
    assert row["spe_valid_until"] == "2027-12-31"

    updated = client.put(
        f"/api/clients/{row['id']}",
        json=_basic_payload(
            "Cliente SPE",
            tax_agent_type="NONE",
            is_special_taxpayer=False,
            spe_valid_until="2027-12-31",
        ),
    )
    assert updated.status_code == 200, updated.text
    data = updated.json()
    assert data["tax_agent_type"] == "NONE"
    assert data["is_special_taxpayer"] is False
    assert data["spe_valid_until"] is None

    profile = client.get(f"/api/clients/{row['id']}/edit-profile").json()
    assert profile["tax_agent_type"] == "NONE"
    assert profile["is_special_taxpayer"] is False
    assert profile["spe_valid_until"] is None


def test_legacy_boolean_only_falls_back_to_spe(client, session: Session):
    legacy = Client(
        name="Cliente Legacy SPE",
        is_special_taxpayer=True,
        tax_agent_type="NONE",
        rif_or_cedula="J-22345678-9",
    )
    session.add(legacy)
    session.commit()
    session.refresh(legacy)

    profile = client.get(f"/api/clients/{legacy.id}/edit-profile").json()
    assert profile["tax_agent_type"] == "SPE"
    assert profile["is_special_taxpayer"] is True

    lookup = client.get("/api/clients/lookup?q=Legacy%20SPE").json()["items"]
    assert lookup[0]["tax_agent_type"] == "SPE"
    assert lookup[0]["is_special_taxpayer"] is True


def test_update_without_tax_fields_preserves_subtype(client, session: Session):
    """旧客户端 PUT 只传商业字段时，不能把 STATE 冲成 NONE。"""
    row = Client(
        name="Cliente Preservado",
        tax_agent_type="STATE",
        is_special_taxpayer=True,
        spe_valid_until=date(2027, 12, 31),
        rif_or_cedula="J-32345678-9",
    )
    session.add(row)
    session.commit()
    session.refresh(row)

    res = client.put(
        f"/api/clients/{row.id}",
        json=_basic_payload("Cliente Preservado"),
    )
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["tax_agent_type"] == "STATE"
    assert data["is_special_taxpayer"] is True
    # STATE 不是 SPE，更新时顺手清掉历史 SPE 日期。
    assert data["spe_valid_until"] is None


def test_legacy_boolean_false_clears_spe(client):
    created = client.post(
        "/api/clients",
        json=_basic_payload(
            "Cliente Baja SPE",
            tax_agent_type="SPE",
            spe_valid_until="2027-12-31",
        ),
    ).json()

    res = client.put(
        f"/api/clients/{created['id']}",
        json=_basic_payload("Cliente Baja SPE", is_special_taxpayer=False),
    )
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["tax_agent_type"] == "NONE"
    assert data["is_special_taxpayer"] is False
    assert data["spe_valid_until"] is None


def test_invalid_tax_agent_type_is_rejected(client):
    res = client.post(
        "/api/clients",
        json=_basic_payload("Cliente Inválido", tax_agent_type="BAD"),
    )
    assert res.status_code == 400
    assert "Condición fiscal" in res.json()["detail"]


def test_effective_tax_agent_type_keeps_state_and_precious_metals():
    state = Client(name="Estado", tax_agent_type="STATE", is_special_taxpayer=False)
    precious = Client(
        name="Metales",
        tax_agent_type="PRECIOUS_METALS",
        is_special_taxpayer=False,
    )
    assert effective_tax_agent_type(state) == "STATE"
    assert effective_tax_agent_type(precious) == "PRECIOUS_METALS"

    normalize_client_tax_identity(state)
    normalize_client_tax_identity(precious)
    assert state.is_special_taxpayer is True
    assert precious.is_special_taxpayer is True


def test_clients_export_includes_tax_identity_columns(client):
    created = client.post(
        "/api/clients",
        json=_basic_payload(
            "Cliente Export SPE",
            tax_agent_type="SPE",
            spe_valid_until="2027-12-31",
        ),
    )
    assert created.status_code == 200, created.text

    res = client.get("/api/export/clients?format=csv&lang=es")
    assert res.status_code == 200, res.text
    assert "Condición fiscal" in res.text
    assert "Vigencia SPE" in res.text
    assert "SPE" in res.text
    assert "2027-12-31" in res.text
