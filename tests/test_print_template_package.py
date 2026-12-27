"""打印格式模板整店包（导出 / 预检 / 导入）测试。"""

import copy

from sqlmodel import select

from app.models import AuditLog

BASE = "/api/print-templates"


def _default_body(client, doc_type="sales_order", paper="a4", renderer="pdf"):
    res = client.get(f"{BASE}/{doc_type}/{paper}/{renderer}")
    assert res.status_code == 200, res.text
    return copy.deepcopy(res.json()["body"])


def _save(client, body, *, doc_type="sales_order", paper="a4", renderer="pdf", name="", note="", activate=False):
    res = client.put(
        f"{BASE}/{doc_type}/{paper}/{renderer}",
        json={"body": body, "name": name, "note": note, "activate": activate},
    )
    assert res.status_code == 200, res.text
    return res.json()


def _export(client):
    res = client.get(f"{BASE}/package")
    assert res.status_code == 200, res.text
    return res.json()


def _tweak(body, rows_per_page):
    out = copy.deepcopy(body)
    for block in out["blocks"]:
        if block["type"] == "items":
            block["options"]["rows_per_page"] = rows_per_page
    return out


def _rows(client):
    return {(i["doc_type"], i["paper"], i["renderer"]): i for i in client.get(BASE).json()["items"]}


def _error(client, path, payload):
    res = client.post(path, json=payload)
    assert res.status_code == 400, res.text
    return res.json()["detail"]


def test_export_empty_store_returns_package_envelope(client):
    pkg = _export(client)
    assert pkg["format"] == "nova-pos-print-template-pack"
    assert pkg["format_version"] == 1
    assert pkg["exported_at"]
    assert pkg["summary"] == {"total": 0, "active": 0, "draft": 0, "combinations": 0}
    assert pkg["templates"] == []


def test_export_includes_active_and_draft_custom_templates(client):
    source = _default_body(client)
    _save(client, _tweak(source, 18), name="Compacta", note="nota activa", activate=True)
    _save(client, _tweak(source, 15), name="Borrador", note="nota borrador", activate=False)

    pkg = _export(client)
    assert pkg["summary"] == {"total": 2, "active": 1, "draft": 1, "combinations": 1}
    by_status = {item["status"]: item for item in pkg["templates"]}
    assert by_status["active"]["name"] == "Compacta"
    assert by_status["active"]["note"] == "nota activa"
    assert by_status["active"]["version"] == 1
    assert by_status["draft"]["name"] == "Borrador"
    assert by_status["draft"]["version"] == 2
    assert by_status["active"]["updated_by"]
    assert by_status["active"]["updated_at"]


def test_export_skips_builtin_templates(client):
    # 仅有默认模板时不导出内置模板
    assert _export(client)["templates"] == []


def test_preview_plan_actions_create_update_skip_without_writing(client):
    source = _default_body(client)
    # 目标已有：sales_order/a4/pdf active 与默认相同内容但名称不同 → update
    _save(client, _tweak(source, 20), name="Actual", activate=True)
    payload = {
        "format": "nova-pos-print-template-pack",
        "format_version": 1,
        "templates": [
            {
                "doc_type": "sales_order",
                "paper": "a4",
                "renderer": "pdf",
                "status": "active",
                "version": 9,
                "name": "Actual",
                "note": "",
                "body": _tweak(source, 20),
            },
            {
                "doc_type": "quotation",
                "paper": "a4",
                "renderer": "pdf",
                "status": "active",
                "name": "Nueva",
                "note": "",
                "body": _tweak(_default_body(client, "quotation"), 12),
            },
        ],
    }

    res = client.post(f"{BASE}/package/preview", json=payload)
    assert res.status_code == 200, res.text
    preview = res.json()
    assert preview["total"] == 2
    assert preview["create"] == 1
    assert preview["update"] == 0
    assert preview["skip"] == 1
    actions = {(i["doc_type"], i["status"]): i["action"] for i in preview["items"]}
    assert actions == {("sales_order", "active"): "skip", ("quotation", "active"): "create"}
    assert preview["items"][0]["source_version"] == 9
    # 预检不写库
    rows = _rows(client)
    assert rows[("quotation", "a4", "pdf")]["source"] == "builtin"
    assert rows[("sales_order", "a4", "pdf")]["active_version"] == 1


def test_import_creates_updates_skips_and_publishes_active(client, session):
    source = _default_body(client)
    _save(client, _tweak(source, 20), name="Actual", activate=True)
    payload = {
        "format": "nova-pos-print-template-pack",
        "format_version": 1,
        "templates": [
            {
                "doc_type": "sales_order",
                "paper": "a4",
                "renderer": "pdf",
                "status": "active",
                "version": 1,
                "name": "Actual",
                "note": "",
                "body": _tweak(source, 20),
            },
            {
                "doc_type": "quotation",
                "paper": "a4",
                "renderer": "pdf",
                "status": "active",
                "name": "Cotización nueva",
                "note": "importada",
                "body": _tweak(_default_body(client, "quotation"), 12),
            },
            {
                "doc_type": "quotation",
                "paper": "a4",
                "renderer": "pdf",
                "status": "draft",
                "name": "Cotización borrador",
                "note": "",
                "body": _tweak(_default_body(client, "quotation"), 10),
            },
        ],
    }

    res = client.post(f"{BASE}/package", json=payload)
    assert res.status_code == 200, res.text
    result = res.json()
    assert result["total"] == 3
    assert result["imported"] == 2
    assert result["created"] == 2
    assert result["updated"] == 0
    assert result["skipped"] == 1
    assert "items" in result and len(result["items"]) == 3

    rows = _rows(client)
    assert rows[("sales_order", "a4", "pdf")]["active_version"] == 1
    assert rows[("quotation", "a4", "pdf")]["source"] == "custom"
    assert rows[("quotation", "a4", "pdf")]["has_draft"] is True
    assert rows[("quotation", "a4", "pdf")]["active_version"] == 1

    resolved = client.get(f"{BASE}/quotation/a4/pdf").json()
    assert resolved["version"] == 1
    assert resolved["name"] == "Cotización nueva"
    items_block = {b["type"]: b for b in resolved["body"]["blocks"]}["items"]
    assert items_block["options"]["rows_per_page"] == 12
    draft_res = client.get(f"{BASE}/quotation/a4/pdf?version=2")
    assert draft_res.status_code == 200
    assert draft_res.json()["name"] == "Cotización borrador"

    logs = session.exec(select(AuditLog).where(AuditLog.action == "PRINT_TEMPLATE_PACKAGE_IMPORT")).all()
    assert len(logs) == 1
    assert "2 importadas" in logs[0].details
    assert "1 sin cambios" in logs[0].details

    # 再次预览全部为 skip（幂等）
    preview = client.post(f"{BASE}/package/preview", json=payload)
    assert preview.status_code == 200, preview.text
    assert preview.json()["skip"] == 3
    assert preview.json()["create"] == 0 and preview.json()["update"] == 0


def test_import_updates_existing_active_template_as_new_version(client):
    body = _default_body(client)
    _save(client, body, name="Vieja", activate=True)
    payload = {
        "format": "nova-pos-print-template-pack",
        "format_version": 1,
        "templates": [
            {
                "doc_type": "sales_order",
                "paper": "a4",
                "renderer": "pdf",
                "status": "active",
                "name": "Nueva",
                "body": _tweak(body, 11),
            }
        ],
    }
    result = client.post(f"{BASE}/package", json=payload).json()
    assert result["update"] == 1 and result["updated"] == 1 and result["imported"] == 1
    resolved = client.get(f"{BASE}/sales_order/a4/pdf").json()
    assert resolved["version"] == 2
    assert resolved["name"] == "Nueva"
    assert {b["type"]: b for b in resolved["body"]["blocks"]}["items"]["options"]["rows_per_page"] == 11


def test_import_validation_errors_are_atomic(client):
    body = _default_body(client)
    good = {
        "doc_type": "sales_order",
        "paper": "a4",
        "renderer": "pdf",
        "status": "active",
        "name": "Ok",
        "body": _tweak(body, 12),
    }
    cases = [
        ({"format": "otro", "format_version": 1, "templates": []}, "PACKAGE_FORMAT_INVALID"),
        ({"format": "nova-pos-print-template-pack", "format_version": 99, "templates": []}, "PACKAGE_VERSION_UNSUPPORTED"),
        ({"format": "nova-pos-print-template-pack", "format_version": 1, "templates": "x"}, "PACKAGE_TEMPLATES_INVALID"),
        (
            {"format": "nova-pos-print-template-pack", "format_version": 1, "templates": [good, good]},
            "PACKAGE_ITEM_DUPLICATE",
        ),
        (
            {
                "format": "nova-pos-print-template-pack",
                "format_version": 1,
                "templates": [good, {**good, "status": "draft", "body": _tweak(body, 999)}],
            },
            "PACKAGE_ITEM_INVALID",
        ),
    ]
    for payload, expected_code in cases:
        detail = _error(client, f"{BASE}/package", payload)
        assert detail["code"] == expected_code, (expected_code, detail)

    # 非法包整包回滚：不应留下任何已写入项
    assert _export(client)["summary"]["total"] == 0


def test_default_package_routes_follow_permissions(client):
    from app.deps import Actor, get_current_actor
    from app.main import app

    def limited_actor():
        return Actor(username="cashier", role="cashier", permissions=["pos:sell"])

    previous = app.dependency_overrides[get_current_actor]
    app.dependency_overrides[get_current_actor] = limited_actor
    try:
        assert client.get(f"{BASE}/package").status_code == 200
        assert client.post(f"{BASE}/package/preview", json={"format": "x"}).status_code == 400
        res = client.post(f"{BASE}/package", json={"format": "x"})
        assert res.status_code == 403
    finally:
        app.dependency_overrides[get_current_actor] = previous
