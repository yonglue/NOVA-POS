"""Sistema（BackupView）跨模块集成：设置/汇率、设备、备份、导出与版本。"""

from __future__ import annotations

import fitz
from sqlmodel import select

from app.models import Order, Product


def _set_company(client, **overrides):
    payload = {
        "company_name": "ABASTOS SISTEMA C.A.",
        "rif": "J-40123456-7",
        "address": "Caracas, Distrito Capital",
        "phone": "0212-5550000",
        "issuer_phone": "0412-5550000",
        "email": "sistema@example.com",
        "purchase_price_alert_pct": 30,
        "purchase_price_admin_pct": 50,
        "fiscal_mode_enabled": True,
    }
    payload.update(overrides)
    res = client.post("/api/settings", json=payload)
    assert res.status_code == 200, res.text
    return payload


def test_system_settings_and_rate_flow_to_quotation_pos_and_audit(client, session):
    """Empresa/Tasas 保存后，报价、POS 和服务端审计必须立即用新口径。"""
    _set_company(client)

    current = client.get("/api/settings")
    assert current.status_code == 200, current.text
    assert current.json()["company_name"] == "ABASTOS SISTEMA C.A."
    assert current.json()["rif"] == "J-40123456-7"

    rate = client.post("/api/settings/bcv-rate", json={"rate": 52.75})
    assert rate.status_code == 200, rate.text
    assert rate.json()["rate"] == 52.75
    assert rate.json()["source"] == "manual_override"

    live_rate = client.get("/api/settings/bcv-rate")
    assert live_rate.status_code == 200, live_rate.text
    assert live_rate.json()["rate"] == 52.75
    assert live_rate.json()["locked"] is True

    quotation = client.post(
        "/api/quotations/generate",
        json={
            "client_name": "CLIENTE SISTEMA",
            "lang": "es",
            "items": [
                {
                    "oem": "SYS-QUOTE-1",
                    "name": "Servicio de instalación",
                    "brand": "SERVICIO",
                    "quantity": 2,
                    "price": 10,
                }
            ],
        },
    )
    assert quotation.status_code == 200, quotation.text
    quote_body = quotation.json()
    assert quote_body["printData"]["companyName"] == "ABASTOS SISTEMA C.A."
    assert quote_body["printData"]["companyRif"] == "J-40123456-7"
    assert quote_body["printData"]["tasa"] == 52.75
    assert quote_body["printData"]["total_usd"] == 20.0
    assert quote_body["printData"]["total_bs"] == 1055.0
    assert quote_body["quotation_no"].startswith("QT-")

    quoted = client.get("/api/quotations").json()
    assert len(quoted) == 1
    assert quoted[0]["bcv_rate"] == 52.75
    assert quoted[0]["total_bs"] == 1055.0

    shift = client.post("/api/pos/shifts/open", json={"opening_float_usd": 10})
    assert shift.status_code == 200, shift.text

    product = Product(
        oem="SYS-POS-1",
        name="Artículo Sistema",
        brand="GENERAL",
        stock=5,
        price=10.0,
        cost_price=4.0,
        tax_rate=0.0,
    )
    session.add(product)
    session.commit()

    sale = client.post(
        "/api/pos/orders",
        json={
            "client_name": "Cliente General",
            "payment_method": "Cash_USD",
            # 客户端旧缓存故意给错；POS 必须使用服务端刚保存的权威汇率。
            "bcv_rate": 999999.0,
            "items": [
                {
                    "oem": "SYS-POS-1",
                    "name": "Artículo Sistema",
                    "brand": "GENERAL",
                    "quantity": 2,
                    "price": 10.0,
                }
            ],
        },
    )
    assert sale.status_code == 200, sale.text
    session.expire_all()
    order = session.exec(select(Order).order_by(Order.id.desc())).first()
    assert order is not None
    assert order.bcv_rate == 52.75
    assert order.total_usd == 20.0
    assert order.total_bs == 1055.0

    logs = client.get("/api/audit-logs?limit=500").json()["data"]
    actions = {row["action"] for row in logs}
    assert {"UPDATE_SETTINGS", "UPDATE_BCV", "CREATE_QUOTATION"}.issubset(actions)
    setting_log = next(row for row in logs if row["action"] == "UPDATE_SETTINGS")
    assert "ABASTOS SISTEMA C.A." in setting_log["details"]

    # 报表/导出也读取同一份系统抬头，不能出现设置页与 PDF 两套公司名。
    export = client.get("/api/export/quotations?lang=es&format=pdf")
    assert export.status_code == 200, export.text
    text = "\n".join(page.get_text() for page in fitz.open(stream=export.content, filetype="pdf"))
    assert "ABASTOS SISTEMA C.A." in text


def test_system_device_backup_cleanup_version_and_export_closure(
    client, session, monkeypatch, tmp_path
):
    """Dispositivos/Respaldos/Versión/Exportación 的接口闭环，且维护动作不伤业务数据。"""
    _set_company(client, company_name="ABASTOS RESPALDO C.A.")

    install_id = "sistema-install-0001"
    enrolled = client.post(
        "/api/pos/device/enroll",
        json={
            "install_id": install_id,
            "hostname": "Caja Sistema",
            "os_name": "Windows",
            "app_version": "test",
        },
    )
    assert enrolled.status_code == 200, enrolled.text
    device = enrolled.json()
    assert device["status"] == "PENDING"

    bound = client.post(
        f"/api/pos/devices/{device['device_id']}/bind",
        json={"register_code": "caja-sistema"},
    )
    assert bound.status_code == 200, bound.text
    assert bound.json()["status"] == "BOUND"

    listed = client.get("/api/pos/devices")
    assert listed.status_code == 200, listed.text
    assert "caja-sistema" in listed.json()["bound_codes"]

    headers = {
        "X-Device-Id": device["device_id"],
        "X-Install-Id": install_id,
    }
    shift = client.post(
        "/api/pos/shifts/open",
        json={"opening_float_usd": 10},
        headers=headers,
    )
    assert shift.status_code == 200, shift.text
    assert shift.json()["shift"]["terminal_id"] == "caja-sistema"

    product = Product(
        oem="SYS-BACKUP-1",
        name="Artículo Respaldo",
        brand="GENERAL",
        stock=3,
        price=8.0,
        cost_price=3.0,
        tax_rate=0.0,
    )
    session.add(product)
    session.commit()

    sale = client.post(
        "/api/pos/orders",
        json={
            "client_name": "Cliente General",
            "payment_method": "Cash_USD",
            "items": [
                {
                    "oem": "SYS-BACKUP-1",
                    "name": "Artículo Respaldo",
                    "brand": "GENERAL",
                    "quantity": 1,
                    "price": 8.0,
                }
            ],
        },
        headers=headers,
    )
    assert sale.status_code == 200, sale.text
    session.expire_all()
    order = session.exec(select(Order).order_by(Order.id.desc())).first()
    assert order is not None
    assert order.terminal_id == "caja-sistema"

    from app.routers import backup as backup_router

    backup_dir = tmp_path / "backups"
    backup_dir.mkdir()
    fake_backup = backup_dir / "backup_20261209_120000.zip.enc"
    fake_backup.write_bytes(b"-- fake encrypted backup\n")
    monkeypatch.setattr(backup_router, "BACKUP_DIR", str(backup_dir))
    monkeypatch.setattr(backup_router, "perform_backup", lambda: True)

    triggered = client.post("/api/backup/trigger")
    assert triggered.status_code == 200, triggered.text
    backups = client.get("/api/backup/list")
    assert backups.status_code == 200, backups.text
    row = next(item for item in backups.json() if item["filename"] == fake_backup.name)
    assert row["kind"] == "full"
    assert client.get(f"/api/backup/download/{fake_backup.name}").content == b"-- fake encrypted backup\n"
    assert "backup" in client.get("/api/backup/status").json()

    bad_upload = client.post(
        "/api/backup/upload-restore",
        files={"file": ("notes.txt", b"not a backup", "text/plain")},
    )
    assert bad_upload.status_code == 400, bad_upload.text

    cleanup = client.post("/api/settings/cleanup")
    assert cleanup.status_code == 200, cleanup.text
    session.expire_all()
    assert session.get(Product, product.id) is not None
    assert session.get(Order, order.id) is not None

    version = client.get("/api/system/version")
    assert version.status_code == 200, version.text
    assert version.json()["version"]
    assert version.json()["build_date"]

    lan = client.get("/api/system/lan-info")
    assert lan.status_code == 200, lan.text
    assert lan.json()["ip"]
    assert lan.json()["url"].startswith("http")

    shortcut = client.get("/api/system/client-shortcut")
    assert shortcut.status_code == 200, shortcut.text
    assert "NOVA POS" in shortcut.text
    assert "attachment" in shortcut.headers.get("content-disposition", "")

    # 系统维护动作也会进入审计，便于之后追踪是谁动了设置/备份。
    logs = client.get("/api/audit-logs?limit=500").json()["data"]
    actions = {item["action"] for item in logs}
    assert {"BACKUP_CREATE", "DB_CLEANUP"}.issubset(actions)

    # 导出的 PDF 抬头同样来自当前系统设置。
    export = client.get("/api/export/parts?lang=es&format=pdf")
    assert export.status_code == 200, export.text
    text = "\n".join(page.get_text() for page in fitz.open(stream=export.content, filetype="pdf"))
    assert "ABASTOS RESPALDO C.A." in text


def test_store_logo_upload_replaces_and_deletes(client):
    """Logo 上传只接受图片、替换时删旧文件，删除后 POS 回退到店铺信息。"""
    _set_company(client)
    png = b"\x89PNG\r\n\x1a\n" + b"logo-test"

    first = client.post(
        "/api/settings/logo",
        files={"file": ("logo.png", png, "image/png")},
    )
    assert first.status_code == 200, first.text
    first_url = first.json()["logo_url"]
    assert first_url.startswith("/uploads/logo_")
    assert client.get("/api/settings").json()["logo_url"] == first_url
    assert client.get(first_url).status_code == 200

    second = client.post(
        "/api/settings/logo",
        files={"file": ("logo.webp", png, "image/webp")},
    )
    assert second.status_code == 200, second.text
    second_url = second.json()["logo_url"]
    assert second_url != first_url
    assert client.get(first_url).status_code == 404

    removed = client.delete("/api/settings/logo")
    assert removed.status_code == 200, removed.text
    assert removed.json()["logo_url"] == ""
    assert client.get("/api/settings").json()["logo_url"] == ""
    assert client.get(second_url).status_code == 404
