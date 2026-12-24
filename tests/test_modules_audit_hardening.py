"""模块审计加固回归：报价核销/负单价/自动建档、主数据导入、挂单删除权限。"""

import csv
import io
import zipfile
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from sqlmodel import select

from app.deps import Actor, get_current_actor
from app.models import Client, Order, QuotationRecord


def _quote_payload(**overrides):
    payload = {
        "client_name": "Cliente General",
        "payment_method": "Cash_USD",
        "sale_mode": "mayor",
        "items": [
            {
                "code": "MOD-SEC-1",
                "name": "Producto Auditoría",
                "brand": "GENERAL",
                "quantity": 1,
                "price": 10.0,
            }
        ],
    }
    payload.update(overrides)
    return payload


def _create_quote(client, session, **overrides):
    res = client.post("/api/quotations/generate", json=_quote_payload(**overrides))
    assert res.status_code == 200, res.text
    session.expire_all()
    return session.get(QuotationRecord, res.json()["quotation_id"])


def _make_mayor_order(session, *, total=10.0, order_no="MOD-ORD-1", operator="test_bot"):
    order = Order(
        order_no=order_no,
        client_name="Cliente General",
        operator=operator,
        sale_mode="mayor",
        total_usd=total,
        total_bs=total * 36.5,
        bcv_rate=36.5,
        payment_method="Cash_USD",
    )
    session.add(order)
    session.commit()
    session.refresh(order)
    return order


# ───────────────────────── 报价单 ─────────────────────────

def test_mark_quotation_converted_requires_existing_order(client, session):
    quote = _create_quote(client, session)

    missing = client.post(
        f"/api/quotations/{quote.id}/mark-converted", json={"order_id": 999999}
    )
    assert missing.status_code == 404
    session.expire_all()
    assert session.get(QuotationRecord, quote.id).converted_order_id is None

    bad_type = client.post(
        f"/api/quotations/{quote.id}/mark-converted", json={"order_id": "not-a-number"}
    )
    assert bad_type.status_code == 422
    no_id = client.post(f"/api/quotations/{quote.id}/mark-converted", json={})
    assert no_id.status_code == 422
    negative = client.post(
        f"/api/quotations/{quote.id}/mark-converted", json={"order_id": -1}
    )
    assert negative.status_code == 422

    order = _make_mayor_order(session)
    ok = client.post(
        f"/api/quotations/{quote.id}/mark-converted", json={"order_id": order.id}
    )
    assert ok.status_code == 200, ok.text
    assert ok.json()["order_id"] == order.id
    session.expire_all()
    assert session.get(QuotationRecord, quote.id).converted_order_id == order.id


def test_quotation_negative_price_is_rejected(client):
    payload = _quote_payload()
    payload["items"][0]["price"] = -10
    res = client.post("/api/quotations/generate", json=payload)
    assert res.status_code in (400, 422)
    payload["items"][0]["price"] = 0
    # 0 元赠品行仍允许，非负约束不应误伤
    res_zero = client.post("/api/quotations/generate", json=payload)
    assert res_zero.status_code == 200, res_zero.text


def test_quotation_generate_does_not_create_client_without_permission(client, session):
    client.app.dependency_overrides[get_current_actor] = lambda: Actor(
        "cajero_cotiza", "cashier", ["pos:access"]
    )
    res = client.post(
        "/api/quotations/generate",
        json=_quote_payload(client_name="Cliente Fantasma"),
    )
    assert res.status_code == 200, res.text
    session.expire_all()
    assert session.exec(select(Client).where(Client.name == "Cliente Fantasma")).first() is None
    quote = session.get(QuotationRecord, res.json()["quotation_id"])
    assert quote.client_id is None

    # 有 clients:manage 的账号保留原有自动建档行为
    client.app.dependency_overrides[get_current_actor] = lambda: Actor(
        "admin_clientes", "manager", ["pos:access", "clients:manage"]
    )
    res_admin = client.post(
        "/api/quotations/generate",
        json=_quote_payload(client_name="Cliente Con Permiso"),
    )
    assert res_admin.status_code == 200, res_admin.text
    session.expire_all()
    assert session.exec(select(Client).where(Client.name == "Cliente Con Permiso")).first() is not None


def test_quotation_image_download_rejects_path_chars(client):
    for bad_no in ("../evil", "Q/1", "Q\\1", "Q:1", "Q..1"):
        res = client.get("/api/quotation/image/download", params={"quotation_no": bad_no})
        assert res.status_code == 400, (bad_no, res.text)


# ───────────────────────── 主数据导入 ─────────────────────────

def test_client_template_columns_and_sample_are_aligned_and_importable(client, session):
    res = client.get("/api/import/template/clients")
    assert res.status_code == 200
    text = res.content.decode("utf-8-sig")
    rows = list(csv.reader(io.StringIO(text)))
    headers, sample = rows[0], rows[1]
    assert len(headers) == 16
    assert len(sample) == len(headers)
    by_header = dict(zip(headers, sample))
    assert by_header["descuento_cliente"] == "5"
    assert by_header["limite_credito"] == "500"
    assert by_header["dias_credito"] == "30"
    assert by_header["deuda_inicial"] == "0"
    assert by_header["fecha_saldo_inicial"] == "2025-12-31"
    assert by_header["condicion_fiscal"] == "NONE"
    assert by_header["notas"] == "Cliente de prueba"

    imported = client.post(
        "/api/import/clients?dry_run=true",
        files={"file": ("plantilla_clientes.csv", text.encode("utf-8"), "text/csv")},
    )
    assert imported.status_code == 200, imported.text
    data = imported.json()
    assert data["created_count"] == 1
    assert data["error_count"] == 0


def test_client_aliases_keep_rif_slash_ci_and_chinese_tax_id(client, session):
    csv_text = (
        "nombre;税号;期初日期\n"
        "Cliente Alias Chino;V-12345678;2025-12-31\n"
        "Cliente Alias RIF;J-87654321;2025-12-31\n"
    )
    res = client.post(
        "/api/import/clients",
        files={"file": ("alias.csv", csv_text.encode("utf-8"), "text/csv")},
    )
    assert res.status_code == 200, res.text
    assert res.json()["created_count"] == 2
    session.expire_all()
    cn = session.exec(select(Client).where(Client.name == "Cliente Alias Chino")).first()
    assert cn.rif_or_cedula == "V-12345678"

    # 显式验证被重复键覆盖过的两个别名都能映射到同一字段
    from app.routers.master_data_import import _CLIENT_HEADER_MAP, _norm_header

    assert _CLIENT_HEADER_MAP[_norm_header("rif/ci")] == "rif_or_cedula"
    assert _CLIENT_HEADER_MAP[_norm_header("税号")] == "rif_or_cedula"
    assert _CLIENT_HEADER_MAP[_norm_header("rif/cedula")] == "rif_or_cedula"


def test_invalid_spe_date_is_row_error_not_500(client, session):
    csv_text = (
        "nombre;vigencia_spe;fecha_saldo_inicial\n"
        "Cliente Fecha Mala;31/02/2027;2025-12-31\n"
        "Cliente Fecha Buena;;2025-12-31\n"
    )
    res = client.post(
        "/api/import/clients",
        files={"file": ("dates.csv", csv_text.encode("utf-8"), "text/csv")},
    )
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["created_count"] == 1
    assert data["error_count"] == 1
    assert data["errors"][0]["row"] == 2
    session.expire_all()
    assert session.exec(select(Client).where(Client.name == "Cliente Fecha Mala")).first() is None
    assert session.exec(select(Client).where(Client.name == "Cliente Fecha Buena")).first() is not None


def test_master_data_import_upload_size_and_row_limits(client, monkeypatch):
    import app.routers.master_data_import as mdi

    csv_text = "nombre;telefono\nCliente Uno;0414\n"
    monkeypatch.setattr(mdi, "MAX_IMPORT_UPLOAD_BYTES", 10)
    too_big = client.post(
        "/api/import/clients",
        files={"file": ("big.csv", csv_text.encode("utf-8"), "text/csv")},
    )
    assert too_big.status_code == 413

    monkeypatch.setattr(mdi, "MAX_IMPORT_UPLOAD_BYTES", 10 * 1024 * 1024)
    monkeypatch.setattr(mdi, "MAX_IMPORT_ROWS", 2)
    many = "nombre\nCliente 1\nCliente 2\nCliente 3\n"
    too_many = client.post(
        "/api/import/clients",
        files={"file": ("many.csv", many.encode("utf-8"), "text/csv")},
    )
    assert too_many.status_code == 400
    assert "máximo" in too_many.json()["detail"].lower()


def test_master_data_import_rejects_xlsx_zip_bomb():
    import app.routers.master_data_import as mdi

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("xl/worksheets/sheet1.xml", b"0" * (2 * 1024 * 1024))
    with pytest.raises(HTTPException) as ei:
        mdi._validate_xlsx_archive(buf.getvalue())
    assert ei.value.status_code == 400


def test_supplier_template_rif_maps_to_rif_or_cedula(client, session):
    from app.models import Supplier

    csv_text = "nombre;rif;deuda_inicial\nProveedor RIF;J-55555555;0\n"
    res = client.post(
        "/api/import/suppliers",
        files={"file": ("sup.csv", csv_text.encode("utf-8"), "text/csv")},
    )
    assert res.status_code == 200, res.text
    session.expire_all()
    sup = session.exec(select(Supplier).where(Supplier.name == "Proveedor RIF")).first()
    assert sup.rif_or_cedula == "J-55555555"


# ───────────────────────── 挂单删除权限 ─────────────────────────

def _held_payload():
    return {
        "client_name": "Cliente general",
        "payment_method": "Pago_Mixto",
        "sale_mode": "detal",
        "sales_channel": "detal",
        "items": [
            {"code": "HOLD-SEC-1", "name": "挂单", "quantity": 1, "price": 10.0}
        ],
        "total_amount": 10.0,
    }


def test_only_owner_or_manager_can_delete_held_order(client, monkeypatch):
    client.app.dependency_overrides[get_current_actor] = lambda: Actor(
        "cajero_a", "cashier", ["pos:hold"]
    )
    created = client.post("/api/held-orders", json=_held_payload())
    assert created.status_code == 200, created.text
    held_id = created.json()["held_order"]["id"]

    client.app.dependency_overrides[get_current_actor] = lambda: Actor(
        "cajero_b", "cashier", ["pos:hold"]
    )
    forbidden = client.delete(f"/api/held-orders/{held_id}")
    assert forbidden.status_code == 403

    client.app.dependency_overrides[get_current_actor] = lambda: Actor(
        "cajero_a", "cashier", ["pos:hold"]
    )
    assert client.delete(f"/api/held-orders/{held_id}").status_code == 200

    client.app.dependency_overrides[get_current_actor] = lambda: Actor(
        "cajero_a", "cashier", ["pos:hold"]
    )
    second = client.post("/api/held-orders", json=_held_payload()).json()["held_order"]
    client.app.dependency_overrides[get_current_actor] = lambda: Actor(
        "gerente", "manager", ["pos:hold"]
    )
    assert client.delete(f"/api/held-orders/{second['id']}").status_code == 200
