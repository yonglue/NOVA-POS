"""打印格式模板 API 与服务测试（不含税控发票）。"""

import json

import pytest

from app.models import PrintTemplate
from app.services import print_templates as svc

BASE = "/api/print-templates"


def _body_for(client, doc_type, paper, renderer):
    res = client.get(f"{BASE}/{doc_type}/{paper}/{renderer}")
    assert res.status_code == 200, res.text
    return res.json()


# ---------------------------------------------------------------------------
# 目录与默认模板
# ---------------------------------------------------------------------------


def test_meta_lists_all_docs_papers_and_label_limits(client):
    res = client.get(f"{BASE}/meta")
    assert res.status_code == 200, res.text
    meta = res.json()

    assert meta["schema"] == 1
    for doc_type in (
        "sales_order",
        "quotation",
        "control_interno",
        "purchase_order",
        "sales_receipt",
        "label",
    ):
        assert doc_type in meta["doc_types"]
    # 58 mm 与自定义标签都在
    assert "thermal58" in meta["papers"]
    assert meta["papers"]["thermal58"]["chars"] == 32
    assert meta["papers"]["thermal80"]["chars"] == 42
    assert meta["papers"]["label"]["family"] == "label"
    assert meta["label_limits"]["width_mm"] == {"min": 20.0, "max": 120.0}
    assert meta["label_limits"]["height_mm"] == {"min": 20.0, "max": 150.0}


def test_meta_combos_cover_all_doc_papers_renderers(client):
    meta = client.get(f"{BASE}/meta").json()
    listed = client.get(BASE).json()["items"]
    keys = {(i["doc_type"], i["paper"], i["renderer"]) for i in listed}
    expected = set()
    for doc_type, doc in meta["doc_types"].items():
        for paper in doc["papers"]:
            for renderer in doc["renderers"]:
                expected.add((doc_type, paper, renderer))
    assert keys == expected
    # 全是默认
    assert all(i["source"] == "builtin" for i in listed)
    assert all(i["active_version"] is None for i in listed)


def test_default_sales_order_a4_matches_legacy_layout(client):
    data = _body_for(client, "sales_order", "a4", "pdf")
    assert data["source"] == "builtin"
    assert data["version"] is None
    assert data["body"] == data["default_body"]

    blocks = {b["type"]: b for b in data["body"]["blocks"]}
    order = [b["type"] for b in data["body"]["blocks"]]
    assert order == ["header", "parties", "meta", "items", "totals", "payments", "notes", "signatures", "footer"]
    assert blocks["items"]["enabled"] is True
    assert blocks["items"]["options"]["rows_per_page"] == 25
    assert blocks["items"]["options"]["compact"] is True
    assert blocks["header"]["options"]["title_color"] == "#c00000"
    assert blocks["totals"]["options"]["dual_currency"] is True
    assert blocks["totals"]["options"]["pin_to_footer"] is True
    assert blocks["signatures"]["enabled"] is False


def test_default_control_interno_preprint_and_row_cap(client):
    data = _body_for(client, "control_interno", "preprint", "pdf")
    blocks = {b["type"]: b for b in data["body"]["blocks"]}
    assert blocks["items"]["options"]["rows_per_page"] == 18
    assert all(b["enabled"] for b in data["body"]["blocks"])
    assert "paper_size" not in data["body"]


def test_default_thermal58_narrower_defaults(client):
    d80 = _body_for(client, "sales_receipt", "thermal80", "escpos")
    d58 = _body_for(client, "sales_receipt", "thermal58", "escpos")
    b80 = {b["type"]: b for b in d80["body"]["blocks"]}
    b58 = {b["type"]: b for b in d58["body"]["blocks"]}
    assert b80["header"]["options"]["show_address"] is True
    assert b58["header"]["options"]["show_address"] is False
    assert b80["items"]["options"]["name_lines"] == 2
    assert b58["items"]["options"]["name_lines"] == 1
    # 同单据两个渲染器共享同一份默认版式
    assert d80["body"] == _body_for(client, "sales_receipt", "thermal80", "html")["body"]


def test_default_label_has_paper_size_and_blocks(client):
    data = _body_for(client, "label", "label", "html")
    assert data["body"]["paper_size"] == {"width_mm": 40.0, "height_mm": 60.0}
    assert [b["type"] for b in data["body"]["blocks"]] == ["name", "barcode", "price", "product_code", "type"]
    blocks = {b["type"]: b for b in data["body"]["blocks"]}
    assert blocks["barcode"]["options"]["format"] == "auto"
    assert blocks["barcode"]["options"]["height_mm"] == 12


# ---------------------------------------------------------------------------
# 保存 / 发布 / 回滚 / 重置
# ---------------------------------------------------------------------------


def test_save_draft_then_activate_and_resolve(client):
    default = _body_for(client, "sales_order", "a4", "pdf")["body"]
    body = json.loads(json.dumps(default))
    for b in body["blocks"]:
        if b["type"] == "items":
            b["options"]["rows_per_page"] = 18
            b["options"]["show_unit_price"] = False

    res = client.put(
        f"{BASE}/sales_order/a4/pdf",
        json={"body": body, "name": "Compacta", "note": "sin precio unitario"},
    )
    assert res.status_code == 200, res.text
    saved = res.json()
    assert saved["version"] == 1
    assert saved["status"] == "draft"

    # 草稿不影响生效模板
    assert _body_for(client, "sales_order", "a4", "pdf")["source"] == "builtin"
    listed = _rows(client)["sales_order", "a4", "pdf"]
    assert listed["has_draft"] is True and listed["draft_version"] == 1

    # 直接发布
    res = client.put(
        f"{BASE}/sales_order/a4/pdf",
        json={"body": body, "name": "Compacta", "activate": True},
    )
    assert res.status_code == 200, res.text
    assert res.json()["version"] == 2
    assert res.json()["status"] == "active"

    resolved = _body_for(client, "sales_order", "a4", "pdf")
    assert resolved["source"] == "custom"
    assert resolved["version"] == 2
    assert resolved["name"] == "Compacta"
    items = {b["type"]: b for b in resolved["body"]["blocks"]}["items"]
    assert items["options"]["rows_per_page"] == 18
    assert items["options"]["show_unit_price"] is False
    # 规范化：未列出的选项补默认值
    assert items["options"]["show_code"] is True
    assert resolved["default_body"]["blocks"] != resolved["body"]["blocks"]


def test_activate_publishes_draft_and_archives_current(client):
    default = _body_for(client, "quotation", "a4", "pdf")["body"]
    body = json.loads(json.dumps(default))
    body["blocks"][0]["options"]["title_color"] = "#112233"

    draft = client.put(f"{BASE}/quotation/a4/pdf", json={"body": body}).json()
    assert draft["status"] == "draft" and draft["version"] == 1

    # 发布草稿 v1
    act = client.post(f"{BASE}/quotation/a4/pdf/activate", json={"version": 1})
    assert act.status_code == 200 and act.json()["status"] == "active"

    # 再存一版直接发布：v1 被顶成 archived
    second = client.put(f"{BASE}/quotation/a4/pdf", json={"body": body, "activate": True}).json()
    assert second["status"] == "active" and second["version"] == 2

    versions = client.get(f"{BASE}/quotation/a4/pdf/versions").json()["items"]
    assert [v["version"] for v in versions] == [2, 1]
    statuses = {v["version"]: v["status"] for v in versions}
    assert statuses == {1: "archived", 2: "active"}


def test_activate_rolls_back_to_older_version(client):
    default = _body_for(client, "sales_order", "a4", "pdf")["body"]
    body1 = json.loads(json.dumps(default))
    body1["blocks"][-2]["enabled"] = True  # signatures on
    body2 = json.loads(json.dumps(default))
    body2["blocks"][0]["options"]["show_company"] = False

    client.put(f"{BASE}/sales_order/a4/pdf", json={"body": body1, "activate": True})
    client.put(f"{BASE}/sales_order/a4/pdf", json={"body": body2, "activate": True})
    assert _body_for(client, "sales_order", "a4", "pdf")["version"] == 2

    res = client.post(f"{BASE}/sales_order/a4/pdf/activate", json={"version": 1})
    assert res.status_code == 200, res.text
    assert res.json()["status"] == "active"

    resolved = _body_for(client, "sales_order", "a4", "pdf")
    assert resolved["version"] == 1
    blocks = {b["type"]: b for b in resolved["body"]["blocks"]}
    assert blocks["signatures"]["enabled"] is True
    assert blocks["header"]["options"]["show_company"] is True

    # 旧版本 body 可按版本取回
    old = client.get(f"{BASE}/sales_order/a4/pdf?version=2").json()
    assert old["version"] == 2
    assert old["body"]["blocks"][0]["options"]["show_company"] is False
    assert old["status"] == "archived"


def test_thermal_receipt_template_shared_between_html_and_escpos(client, session):
    from app.models import PrintTemplate
    from sqlmodel import select

    default = _body_for(client, "sales_receipt", "thermal80", "html")["body"]
    body = json.loads(json.dumps(default))
    blocks = {b["type"]: b for b in body["blocks"]}
    blocks["header"]["options"]["show_company"] = False
    blocks["footer"]["options"]["thanks_text"] = "PRESET SHARED TEST"

    saved = client.put(
        f"{BASE}/sales_receipt/thermal80/html",
        json={"body": body, "activate": True, "name": "Presupuestos"},
    )
    assert saved.status_code == 200, saved.text
    assert saved.json()["version"] == 1

    # 保存 html 模板后，escpos 实打立即命中同一份 active 模板
    escpos = _body_for(client, "sales_receipt", "thermal80", "escpos")
    assert escpos["source"] == "custom"
    assert escpos["version"] == 1
    assert escpos["name"] == "Presupuestos"
    escpos_blocks = {b["type"]: b for b in escpos["body"]["blocks"]}
    assert escpos_blocks["header"]["options"]["show_company"] is False
    assert escpos_blocks["footer"]["options"]["thanks_text"] == "PRESET SHARED TEST"

    # 列表里 html / escpos 两个入口都显示已自定义且版本一致
    combos = client.get(BASE).json()["items"]
    matched = {
        row["renderer"]: row
        for row in combos
        if row["doc_type"] == "sales_receipt" and row["paper"] == "thermal80"
    }
    assert matched["html"]["source"] == "custom"
    assert matched["escpos"]["source"] == "custom"
    assert matched["escpos"]["active_version"] == matched["html"]["active_version"] == 1
    assert matched["escpos"]["version_count"] == matched["html"]["version_count"] == 1

    # 从 escpos 入口再保存一版：仍写入唯一的 html 键，版本共享
    body2 = json.loads(json.dumps(body))
    body2_blocks = {b["type"]: b for b in body2["blocks"]}
    body2_blocks["footer"]["options"]["thanks_text"] = "PRESET V2"
    saved2 = client.put(
        f"{BASE}/sales_receipt/thermal80/escpos",
        json={"body": body2, "activate": True},
    )
    assert saved2.status_code == 200, saved2.text
    assert saved2.json()["renderer"] == "escpos"
    assert saved2.json()["version"] == 2

    html2 = _body_for(client, "sales_receipt", "thermal80", "html")
    escpos2 = _body_for(client, "sales_receipt", "thermal80", "escpos")
    assert html2["version"] == escpos2["version"] == 2
    assert {b["type"]: b for b in escpos2["body"]["blocks"]}["footer"]["options"]["thanks_text"] == "PRESET V2"

    rows = session.exec(
        select(PrintTemplate).where(
            PrintTemplate.doc_type == "sales_receipt",
            PrintTemplate.paper == "thermal80",
        )
    ).all()
    assert [row.renderer for row in rows] == ["html", "html"]
    html_versions = client.get(f"{BASE}/sales_receipt/thermal80/html/versions").json()["items"]
    escpos_versions = client.get(f"{BASE}/sales_receipt/thermal80/escpos/versions").json()["items"]
    assert [v["version"] for v in html_versions] == [2, 1]
    assert [v["version"] for v in escpos_versions] == [2, 1]

    # 从 escpos 入口恢复默认会同时停用共享模板
    reset = client.post(f"{BASE}/sales_receipt/thermal80/escpos/reset")
    assert reset.status_code == 200, reset.text
    assert reset.json()["deactivated"] == 1
    assert _body_for(client, "sales_receipt", "thermal80", "html")["source"] == "builtin"
    assert _body_for(client, "sales_receipt", "thermal80", "escpos")["source"] == "builtin"


def test_reset_falls_back_to_builtin_and_keeps_history(client):
    default = _body_for(client, "label", "label", "html")["body"]
    body = json.loads(json.dumps(default))
    body["paper_size"] = {"width_mm": 55, "height_mm": 35}
    body["blocks"][1]["options"]["height_mm"] = 8
    client.put(f"{BASE}/label/label/html", json={"body": body, "activate": True})
    assert _body_for(client, "label", "label", "html")["source"] == "custom"

    res = client.post(f"{BASE}/label/label/html/reset")
    assert res.status_code == 200, res.text
    payload = res.json()
    assert payload["deactivated"] == 1
    assert payload["source"] == "builtin"
    assert payload["body"] == payload["default_body"]

    versions = client.get(f"{BASE}/label/label/html/versions").json()["items"]
    assert len(versions) == 1
    assert versions[0]["status"] == "archived"


def test_delete_draft_deletes_only_drafts_and_keeps_active_history(client, session):
    from app.models import AuditLog
    from sqlmodel import select

    default = _body_for(client, "quotation", "a4", "pdf")["body"]
    body = json.loads(json.dumps(default))
    body["blocks"][0]["options"]["title_color"] = "#112233"

    # v1 发布，v2/v3 为草稿
    client.put(f"{BASE}/quotation/a4/pdf", json={"body": body, "activate": True})
    client.put(f"{BASE}/quotation/a4/pdf", json={"body": body})
    client.put(f"{BASE}/quotation/a4/pdf", json={"body": body})
    combo = _rows(client)[("quotation", "a4", "pdf")]
    assert combo["has_draft"] is True and combo["draft_version"] == 3
    assert combo["source"] == "custom" and combo["active_version"] == 1

    # 指定版本只删该草稿
    res = client.delete(f"{BASE}/quotation/a4/pdf/draft?version=2")
    assert res.status_code == 200, res.text
    payload = res.json()
    assert payload["deleted_versions"] == [2]
    assert payload["deleted"] == 1
    assert payload["source"] == "custom" and payload["version"] == 1
    versions = client.get(f"{BASE}/quotation/a4/pdf/versions").json()["items"]
    assert [v["version"] for v in versions] == [3, 1]
    assert {v["version"]: v["status"] for v in versions} == {1: "active", 3: "draft"}

    # 不传 version 删除剩余全部草稿，不影响已发布版本与历史
    res = client.delete(f"{BASE}/quotation/a4/pdf/draft")
    assert res.status_code == 200, res.text
    payload = res.json()
    assert payload["deleted_versions"] == [3]
    combo = _rows(client)[("quotation", "a4", "pdf")]
    assert combo["has_draft"] is False and combo["source"] == "custom"
    versions = client.get(f"{BASE}/quotation/a4/pdf/versions").json()["items"]
    assert [v["version"] for v in versions] == [1]
    assert versions[0]["status"] == "active"
    assert _body_for(client, "quotation", "a4", "pdf")["version"] == 1

    # 没有草稿时删除为幂等空操作
    res = client.delete(f"{BASE}/quotation/a4/pdf/draft")
    assert res.status_code == 200 and res.json()["deleted_versions"] == []

    # 不能通过草稿接口删除已发布版本
    assert client.delete(f"{BASE}/quotation/a4/pdf/draft?version=1").status_code == 404
    assert client.delete(f"{BASE}/quotation/a4/pdf/draft?version=99").status_code == 404
    # 删除操作写审计日志（空操作不写日志）
    logs = session.exec(
        select(AuditLog).where(AuditLog.action == "PRINT_TEMPLATE_DELETE_DRAFT")
    ).all()
    assert len(logs) == 2


# ---------------------------------------------------------------------------
# 校验
# ---------------------------------------------------------------------------


def _put_error(client, path, body, status=400):
    res = client.put(path, json={"body": body})
    assert res.status_code == status, res.text
    return res.json()["detail"]


def test_validation_rejects_unknown_option_and_wrong_type(client):
    default = _body_for(client, "sales_order", "a4", "pdf")["body"]

    body = json.loads(json.dumps(default))
    body["blocks"][0]["options"]["font_family"] = "Comic Sans"
    detail = _put_error(client, f"{BASE}/sales_order/a4/pdf", body)
    assert detail["code"] == "OPTION_UNKNOWN"

    body = json.loads(json.dumps(default))
    body["blocks"][0]["options"]["show_company"] = "yes"
    assert _put_error(client, f"{BASE}/sales_order/a4/pdf", body)["code"] == "OPTION_TYPE"

    body = json.loads(json.dumps(default))
    body["blocks"][0]["options"]["title_color"] = "red"
    assert _put_error(client, f"{BASE}/sales_order/a4/pdf", body)["code"] == "OPTION_COLOR"


def test_validation_rejects_range_and_block_errors(client):
    default = _body_for(client, "sales_order", "a4", "pdf")["body"]

    body = json.loads(json.dumps(default))
    for b in body["blocks"]:
        if b["type"] == "items":
            b["options"]["rows_per_page"] = -1
    assert _put_error(client, f"{BASE}/sales_order/a4/pdf", body)["code"] == "OPTION_RANGE"

    body = json.loads(json.dumps(default))
    for b in body["blocks"]:
        if b["type"] == "items":
            b["options"]["rows_per_page"] = 61
    assert _put_error(client, f"{BASE}/sales_order/a4/pdf", body)["code"] == "OPTION_RANGE"

    body = json.loads(json.dumps(default))
    body["blocks"].append({"type": "qr", "enabled": True})
    assert _put_error(client, f"{BASE}/sales_order/a4/pdf", body)["code"] == "BLOCK_UNKNOWN"

    body = json.loads(json.dumps(default))
    body["blocks"].append(json.loads(json.dumps(body["blocks"][0])))
    assert _put_error(client, f"{BASE}/sales_order/a4/pdf", body)["code"] == "BLOCK_DUPLICATE"

    body = json.loads(json.dumps(default))
    body["schema"] = 2
    assert _put_error(client, f"{BASE}/sales_order/a4/pdf", body)["code"] == "SCHEMA_UNSUPPORTED"

    res = client.put(f"{BASE}/sales_order/a4/pdf", json={"body": []})
    assert res.status_code == 422

    # 非标签模板不允许 paper_size
    body = json.loads(json.dumps(default))
    body["paper_size"] = {"width_mm": 50, "height_mm": 30}
    assert _put_error(client, f"{BASE}/sales_order/a4/pdf", body)["code"] == "PAPER_SIZE_NOT_ALLOWED"


def test_validation_label_paper_size_bounds(client):
    default = _body_for(client, "label", "label", "html")["body"]

    body = json.loads(json.dumps(default))
    body["paper_size"] = {"width_mm": 15, "height_mm": 35}
    assert _put_error(client, f"{BASE}/label/label/html", body)["code"] == "PAPER_SIZE_RANGE"

    body = json.loads(json.dumps(default))
    body["paper_size"] = {"width_mm": 55, "height_mm": 200}
    assert _put_error(client, f"{BASE}/label/label/html", body)["code"] == "PAPER_SIZE_RANGE"

    body = json.loads(json.dumps(default))
    body["paper_size"] = {"width_mm": 55}
    assert _put_error(client, f"{BASE}/label/label/html", body)["code"] == "PAPER_SIZE_INVALID"

    # 合法自定义尺寸：存小数会保留 1 位
    body = json.loads(json.dumps(default))
    body["paper_size"] = {"width_mm": 55, "height_mm": 35.54}
    for b in body["blocks"]:
        if b["type"] == "barcode":
            b["options"]["format"] = "code128"
    res = client.put(f"{BASE}/label/label/html", json={"body": body, "activate": True})
    assert res.status_code == 200, res.text
    resolved = _body_for(client, "label", "label", "html")
    assert resolved["body"]["paper_size"] == {"width_mm": 55.0, "height_mm": 35.5}
    blocks = {b["type"]: b for b in resolved["body"]["blocks"]}
    assert blocks["barcode"]["options"]["format"] == "code128"


def test_validation_enum_and_text_limits(client):
    default = _body_for(client, "label", "label", "html")["body"]
    body = json.loads(json.dumps(default))
    for b in body["blocks"]:
        if b["type"] == "barcode":
            b["options"]["format"] = "pdf417"
    assert _put_error(client, f"{BASE}/label/label/html", body)["code"] == "OPTION_ENUM"

    tdefault = _body_for(client, "sales_receipt", "thermal80", "escpos")["body"]
    body = json.loads(json.dumps(tdefault))
    for b in body["blocks"]:
        if b["type"] == "footer":
            b["options"]["text"] = "x" * 121
    assert _put_error(client, f"{BASE}/sales_receipt/thermal80/escpos", body)["code"] == "OPTION_TOO_LONG"


def test_normalize_appends_missing_blocks_disabled(client):
    body = {
        "schema": 1,
        "blocks": [
            {"type": "items", "enabled": True, "options": {"rows_per_page": 10}},
        ],
    }
    res = client.put(f"{BASE}/sales_order/a4/pdf", json={"body": body, "activate": True})
    assert res.status_code == 200, res.text
    resolved = _body_for(client, "sales_order", "a4", "pdf")
    blocks = resolved["body"]["blocks"]
    # 用户排在前面的保留位置，其余按默认顺序补在后面并关闭
    assert blocks[0]["type"] == "items"
    assert blocks[0]["options"]["rows_per_page"] == 10
    assert blocks[0]["options"]["show_code"] is True
    assert [b["type"] for b in blocks[1:]] == [
        "header",
        "parties",
        "meta",
        "totals",
        "payments",
        "notes",
        "signatures",
        "footer",
    ]
    assert all(b["enabled"] is False for b in blocks[1:])


def test_unknown_combo_and_version_404(client):
    assert client.get(f"{BASE}/sales_order/thermal80/pdf").status_code == 404
    assert client.get(f"{BASE}/nope/a4/pdf").status_code == 404
    assert client.put(f"{BASE}/sales_order/label/html", json={"body": {}}).status_code == 404
    assert client.post(f"{BASE}/sales_order/a4/pdf/activate", json={"version": 99}).status_code == 404
    assert client.get(f"{BASE}/sales_order/a4/pdf/versions").status_code == 200


def test_permission_read_open_write_requires_settings_manage(client):
    from app.deps import Actor, get_current_actor
    from app.main import app

    def limited_actor():
        return Actor(username="cashier", role="cashier", permissions=["pos:sell"])

    previous = app.dependency_overrides[get_current_actor]
    app.dependency_overrides[get_current_actor] = limited_actor
    try:
        assert client.get(f"{BASE}").status_code == 200
        assert client.get(f"{BASE}/sales_order/a4/pdf").status_code == 200
        res = client.put(f"{BASE}/sales_order/a4/pdf", json={"body": {"schema": 1, "blocks": []}})
        assert res.status_code == 403
        assert client.post(f"{BASE}/sales_order/a4/pdf/reset").status_code == 403
        assert client.delete(f"{BASE}/sales_order/a4/pdf/draft").status_code == 403
    finally:
        app.dependency_overrides[get_current_actor] = previous


# ---------------------------------------------------------------------------
# 容错与审计
# ---------------------------------------------------------------------------


def test_corrupted_stored_body_falls_back_to_builtin(client, session):
    session.add(
        PrintTemplate(
            doc_type="sales_order",
            paper="a4",
            renderer="pdf",
            version=1,
            status="active",
            body="{not json",
        )
    )
    session.commit()

    resolved = _body_for(client, "sales_order", "a4", "pdf")
    assert resolved["source"] == "builtin"
    assert resolved["body"] == resolved["default_body"]


def test_save_writes_audit_log(client, session):
    from app.models import AuditLog

    body = _body_for(client, "sales_order", "a4", "pdf")["body"]
    client.put(f"{BASE}/sales_order/a4/pdf", json={"body": body, "activate": True})

    from sqlmodel import select

    logs = [
        row
        for row in session.exec(select(AuditLog).where(AuditLog.action == "PRINT_TEMPLATE_SAVE")).all()
    ]
    assert len(logs) == 1
    assert "sales_order/a4/pdf v1" in logs[0].details


def test_resolve_template_service_returns_store_fallback(client, session):
    """store_id 为空 = 全局；指定 store_id 无专属模板时回落全局。"""
    body = _body_for(client, "sales_order", "a4", "pdf")["body"]
    client.put(f"{BASE}/sales_order/a4/pdf", json={"body": body, "activate": True})

    resolved = svc.resolve_template(session, "sales_order", "a4", "pdf", store_id=7)
    assert resolved["source"] == "custom"
    assert resolved["version"] == 1


def _rows(client):
    items = client.get(BASE).json()["items"]
    return {(i["doc_type"], i["paper"], i["renderer"]): i for i in items}

def test_thermal_qr_barcode_font_copies_and_label_layout_options(client):
    thermal = json.loads(json.dumps(_body_for(client, "sales_receipt", "thermal80", "html")["body"]))
    blocks = {b["type"]: b for b in thermal["blocks"]}
    assert blocks["header"]["options"]["font_scale"] == "normal"
    assert blocks["footer"]["options"]["show_qr"] is False
    assert blocks["footer"]["options"]["show_barcode"] is False
    assert blocks["footer"]["options"]["copies"] == 1
    blocks["header"]["options"]["font_scale"] = "large"
    blocks["footer"]["options"].update(
        {
            "show_qr": True,
            "qr_content": "custom",
            "qr_text": "https://nova.example/pedido/D-1",
            "qr_size_mm": 30,
            "show_barcode": True,
            "barcode_content": "total",
            "barcode_height_mm": 18,
            "copies": 3,
        }
    )
    validated = svc.validate_body(thermal, doc_type="sales_receipt", paper="thermal80", renderer="html")
    t_opts = {b["type"]: b["options"] for b in validated["blocks"]}
    assert t_opts["header"]["font_scale"] == "large"
    assert t_opts["footer"]["qr_text"] == "https://nova.example/pedido/D-1"
    assert t_opts["footer"]["qr_size_mm"] == 30
    assert t_opts["footer"]["copies"] == 3

    label = json.loads(json.dumps(_body_for(client, "label", "label", "html")["body"]))
    l_blocks = {b["type"]: b for b in label["blocks"]}
    assert l_blocks["name"]["options"]["font_size"] == 0
    assert l_blocks["name"]["options"]["align"] == "center"
    assert l_blocks["name"]["options"]["uppercase"] is False
    assert l_blocks["price"]["options"]["align"] == "right"
    assert l_blocks["product_code"]["options"]["align"] == "left"
    l_blocks["name"]["options"].update({"font_size": 12, "align": "left", "uppercase": True})
    l_blocks["barcode"]["options"].update({"format": "qr", "height_mm": 18})
    l_blocks["price"]["options"].update({"font_size": 16, "align": "center"})
    l_blocks["product_code"]["options"].update({"font_size": 7, "align": "right"})
    l_blocks["type"]["options"].update({"font_size": 8, "align": "center"})
    validated_label = svc.validate_body(label, doc_type="label", paper="label", renderer="html")
    ll = {b["type"]: b["options"] for b in validated_label["blocks"]}
    assert ll["barcode"]["format"] == "qr"
    assert ll["name"]["uppercase"] is True
    assert ll["name"]["font_size"] == 12
    assert ll["price"]["align"] == "center"
    assert ll["product_code"]["font_size"] == 7
    assert ll["type"]["align"] == "center"


def test_pdf_custom_headers_and_thermal_new_options_defaults():
    pdf = svc.default_body("sales_order", "a4", "pdf")
    items = {b["type"]: b for b in pdf["blocks"]}["items"]["options"]
    assert all(items.get(k) == "" for k in [
        "label_item_no", "label_code", "label_unit_price", "label_qty", "label_total",
    ])
    thermal = svc.default_body("sales_receipt", "thermal80", "escpos")
    blocks = {b["type"]: b["options"] for b in thermal["blocks"]}
    assert blocks["header"]["show_phone"] is True
    assert blocks["header"]["separator_style"] == "dashed"
    assert blocks["header"]["show_copy_label"] is True
    assert blocks["header"]["show_doc_title"] is True
    assert blocks["items"]["show_unit"] is True
    assert blocks["totals"]["show_igtf"] == "auto"
    assert blocks["payments"]["show_title"] is True
    assert blocks["payments"]["title"] == ""
    assert blocks["meta"]["show_client_rif"] is True
    assert blocks["meta"]["show_fiscal_control"] is True
    assert blocks["meta"]["show_fiscal_machine"] is True
    assert blocks["footer"]["qr_ec"] == "M"
    assert blocks["footer"]["barcode_format"] == "code128"
    assert blocks["footer"]["barcode_width"] == 1

    by_type = {x["type"]: x["options"] for x in thermal["blocks"]}
    by_type["header"]["show_phone"] = False
    by_type["header"]["separator_style"] = "solid"
    by_type["header"]["show_copy_label"] = False
    by_type["header"]["show_doc_title"] = False
    by_type["items"]["show_unit"] = False
    by_type["totals"]["show_igtf"] = "hide"
    by_type["payments"].update({"show_title": False, "title": "Forma de pago:"})
    by_type["footer"]["qr_ec"] = "H"
    by_type["footer"]["barcode_format"] = "ean13"
    by_type["footer"]["barcode_width"] = 3
    out = svc.validate_body(thermal, doc_type="sales_receipt", paper="thermal80", renderer="escpos")
    b = {x["type"]: x["options"] for x in out["blocks"]}
    assert b["footer"]["qr_ec"] == "H"
    assert b["footer"]["barcode_format"] == "ean13"
    assert b["footer"]["barcode_width"] == 3
    assert b["header"]["show_phone"] is False
    assert b["header"]["separator_style"] == "solid"
    assert b["header"]["show_copy_label"] is False
    assert b["header"]["show_doc_title"] is False
    assert b["items"]["show_unit"] is False
    assert b["totals"]["show_igtf"] == "hide"
    assert b["payments"]["show_title"] is False
    assert b["payments"]["title"] == "Forma de pago:"

    t58 = svc.default_body("sales_receipt", "thermal58", "escpos")
    b58 = {x["type"]: x["options"] for x in t58["blocks"]}
    assert b58["header"]["show_address"] is False
    assert b58["header"]["show_phone"] is False


def test_label_layout_options_defaults_validation_and_legacy_hydrate(client):
    default = _body_for(client, "label", "label", "html")["body"]
    assert default["layout"] == {
        "padding_mm": 0,
        "border_style": "auto",
        "border_width": 0,
        "block_gap_mm": 0,
        "font_scale": 100,
        "a4_cols": 0,
        "a4_rows": 0,
        "a4_margin_mm": 8,
        "start_cell": 1,
    }
    # 合法自定义版式可保存并读回
    body = json.loads(json.dumps(default))
    body["layout"].update({
        "padding_mm": 3,
        "border_style": "dashed",
        "border_width": 1,
        "block_gap_mm": 2,
        "font_scale": 120,
        "a4_cols": 3,
        "a4_rows": 4,
        "a4_margin_mm": 10,
        "start_cell": 5,
    })
    res = client.put(f"{BASE}/label/label/html", json={"body": body, "activate": True})
    assert res.status_code == 200, res.text
    saved = _body_for(client, "label", "label", "html")["body"]
    assert saved["layout"]["border_style"] == "dashed"
    assert saved["layout"]["font_scale"] == 120
    assert saved["layout"]["a4_cols"] == 3
    assert saved["layout"]["start_cell"] == 5

    # 老版本 body 没有 layout：读取时自动补齐默认值
    legacy = json.loads(json.dumps(default))
    legacy.pop("layout")
    res = client.put(f"{BASE}/label/label/html", json={"body": legacy, "activate": True})
    assert res.status_code == 200, res.text
    hydrated = _body_for(client, "label", "label", "html")["body"]
    assert hydrated["layout"] == default["layout"]

    # 非法值校验
    bad = json.loads(json.dumps(default))
    bad["layout"]["padding_mm"] = 9
    assert _put_error(client, f"{BASE}/label/label/html", bad)["code"] == "OPTION_RANGE"
    bad = json.loads(json.dumps(default))
    bad["layout"]["border_style"] = "double"
    assert _put_error(client, f"{BASE}/label/label/html", bad)["code"] == "OPTION_ENUM"
    bad = json.loads(json.dumps(default))
    bad["layout"]["nope"] = 1
    assert _put_error(client, f"{BASE}/label/label/html", bad)["code"] == "LAYOUT_UNKNOWN"
    bad = json.loads(json.dumps(default))
    bad["layout"] = "x"
    assert _put_error(client, f"{BASE}/label/label/html", bad)["code"] == "LAYOUT_INVALID"

    # 非标签模板不允许 layout
    pdf_body = _body_for(client, "sales_order", "a4", "pdf")["body"]
    pdf_body["layout"] = dict(default["layout"])
    assert _put_error(client, f"{BASE}/sales_order/a4/pdf", pdf_body)["code"] == "LAYOUT_NOT_ALLOWED"


def test_template_settings_defaults_validation_and_legacy_hydrate(client):
    default = _body_for(client, "sales_order", "a4", "pdf")["body"]
    assert default["settings"] == {"copies": 1, "hide_empty_blocks": False}
    label = _body_for(client, "label", "label", "html")["body"]
    assert label["settings"] == {"copies": 1, "hide_empty_blocks": False}

    body = json.loads(json.dumps(default))
    body["settings"] = {"copies": 3, "hide_empty_blocks": True}
    res = client.put(f"{BASE}/sales_order/a4/pdf", json={"body": body, "activate": True})
    assert res.status_code == 200, res.text
    saved = _body_for(client, "sales_order", "a4", "pdf")["body"]
    assert saved["settings"] == {"copies": 3, "hide_empty_blocks": True}

    # 老模板没有 settings：读取时自动补齐默认值
    legacy = json.loads(json.dumps(default))
    legacy.pop("settings")
    res = client.put(f"{BASE}/sales_order/a4/pdf", json={"body": legacy, "activate": True})
    assert res.status_code == 200, res.text
    hydrated = _body_for(client, "sales_order", "a4", "pdf")["body"]
    assert hydrated["settings"] == {"copies": 1, "hide_empty_blocks": False}

    bad = json.loads(json.dumps(default))
    bad["settings"]["copies"] = 9
    assert _put_error(client, f"{BASE}/sales_order/a4/pdf", bad)["code"] == "OPTION_RANGE"
    bad = json.loads(json.dumps(default))
    bad["settings"]["nope"] = True
    assert _put_error(client, f"{BASE}/sales_order/a4/pdf", bad)["code"] == "SETTINGS_UNKNOWN"
    bad = json.loads(json.dumps(default))
    bad["settings"] = "x"
    assert _put_error(client, f"{BASE}/sales_order/a4/pdf", bad)["code"] == "SETTINGS_INVALID"


def test_table_columns_defaults_validation_and_legacy_hydrate(client):
    meta = client.get(f"{BASE}/meta").json()
    assert [c["key"] for c in meta["table_columns"]["sales_order"]] == [
        "item_no", "code", "desc", "unit_price", "qty", "total",
    ]
    assert [c["key"] for c in meta["table_columns"]["client_statement"]] == [
        "order_no", "date", "due_date", "days_overdue", "total", "paid", "pending",
    ]
    assert [c["key"] for c in meta["table_columns"]["payroll_slip"]] == [
        "concept", "asig_bs", "asig_usd", "ded_bs", "ded_usd",
    ]
    assert [c["key"] for c in meta["table_columns"]["control_interno"]] == [
        "code", "desc", "qty", "unit", "unit_price", "iva", "total_ref", "total_bs",
    ]

    body = svc.default_body("sales_order", "a4", "pdf")
    opts = {b["type"]: b for b in body["blocks"]}["items"]["options"]
    assert [c["key"] for c in opts["columns"]] == [
        "item_no", "code", "desc", "unit_price", "qty", "total",
    ]
    assert all(c["visible"] and c["width"] == 0 and c["align"] == "auto" and c["label"] == "" for c in opts["columns"])

    # 修改：隐藏序号、代码挪到第一、描述加宽、总价右对齐、自定义表头
    cols = opts["columns"]
    code = next(c for c in cols if c["key"] == "code")
    cols.remove(code)
    cols.insert(0, {**code, "label": "SKU"})
    next(c for c in cols if c["key"] == "item_no")["visible"] = False
    next(c for c in cols if c["key"] == "desc")["width"] = 40
    next(c for c in cols if c["key"] == "total")["align"] = "right"
    normalized = svc.validate_body(body, doc_type="sales_order", paper="a4", renderer="pdf")
    ncols = {b["type"]: b["options"] for b in normalized["blocks"]}["items"]["columns"]
    assert [c["key"] for c in ncols][0] == "code"
    assert ncols[0]["label"] == "SKU"
    assert next(c for c in ncols if c["key"] == "item_no")["visible"] is False

    # 旧模板（无 columns）按 show_* / label_* 迁移
    legacy = svc.default_body("sales_order", "a4", "pdf")
    lopts = {b["type"]: b for b in legacy["blocks"]}["items"]["options"]
    lopts.pop("columns")
    lopts["show_code"] = False
    lopts["label_item_no"] = "Ítem"
    hydrated = svc.hydrate_body("sales_order", "a4", "pdf", legacy)
    hcols = {b["type"]: b["options"] for b in hydrated["blocks"]}["items"]["columns"]
    assert next(c for c in hcols if c["key"] == "code")["visible"] is False
    assert next(c for c in hcols if c["key"] == "item_no")["label"] == "Ítem"

    # 校验错误码
    bad = svc.default_body("sales_order", "a4", "pdf")
    bopts = {b["type"]: b for b in bad["blocks"]}["items"]["options"]
    bopts["columns"][0]["key"] = "nope"
    try:
        svc.validate_body(bad, doc_type="sales_order", paper="a4", renderer="pdf")
        raise AssertionError("should fail")
    except svc.TemplateValidationError as exc:
        assert exc.code == "COLUMNS_UNKNOWN"

    bad = svc.default_body("sales_order", "a4", "pdf")
    bopts = {b["type"]: b for b in bad["blocks"]}["items"]["options"]
    bopts["columns"][0]["width"] = 99
    try:
        svc.validate_body(bad, doc_type="sales_order", paper="a4", renderer="pdf")
        raise AssertionError("should fail")
    except svc.TemplateValidationError as exc:
        assert exc.code == "COLUMNS_FIELD_RANGE"

    bad = svc.default_body("sales_order", "a4", "pdf")
    bopts = {b["type"]: b for b in bad["blocks"]}["items"]["options"]
    bopts["columns"] = "x"
    try:
        svc.validate_body(bad, doc_type="sales_order", paper="a4", renderer="pdf")
        raise AssertionError("should fail")
    except svc.TemplateValidationError as exc:
        assert exc.code == "COLUMNS_INVALID"


def test_preprint_offsets_accept_half_mm_and_validate_range():
    body = svc.default_body("control_interno", "preprint", "pdf")
    meta = next(b for b in body["blocks"] if b["type"] == "meta")
    assert meta["options"]["offset_x_mm"] == 0.0
    assert meta["options"]["offset_y_mm"] == 0.0
    meta["options"].update({"offset_x_mm": 0.5, "offset_y_mm": -2.5})
    validated = svc.validate_body(body, doc_type="control_interno", paper="preprint", renderer="pdf")
    opts = next(b for b in validated["blocks"] if b["type"] == "meta")["options"]
    assert opts["offset_x_mm"] == 0.5
    assert opts["offset_y_mm"] == -2.5
    meta["options"]["offset_x_mm"] = 10.5
    with pytest.raises(svc.TemplateValidationError) as exc:
        svc.validate_body(body, doc_type="control_interno", paper="preprint", renderer="pdf")
    assert exc.value.code == "OPTION_RANGE"


def test_positions_validate_for_a4_and_label():
    body = svc.default_body("sales_order", "a4", "pdf")
    assert "positions" not in body
    body["positions"] = {
        "header": {"x_mm": 12.5, "y_mm": 20, "w_mm": 120, "h_mm": 30},
        "items": {"x_mm": 6, "y_mm": 60, "w_mm": 170, "h_mm": 90},
        "payments": {"x_mm": 10, "y_mm": 190, "w_mm": 70, "h_mm": 30},
    }
    validated = svc.validate_body(body, doc_type="sales_order", paper="a4", renderer="pdf")
    assert validated["positions"] == {
        "header": {"x_mm": 12.5, "y_mm": 20.0, "w_mm": 120.0, "h_mm": 30.0},
        "items": {"x_mm": 6.0, "y_mm": 60.0, "w_mm": 170.0, "h_mm": 90.0},
        "payments": {"x_mm": 10.0, "y_mm": 190.0, "w_mm": 70.0, "h_mm": 30.0},
    }

    label = svc.default_body("label", "label", "html")
    label["positions"] = {
        "name": {"x_mm": 2, "y_mm": 3, "w_mm": 36, "h_mm": 14},
        "price": {"x_mm": 4.5, "y_mm": 40, "w_mm": 30, "h_mm": 9},
    }
    label_validated = svc.validate_body(label, doc_type="label", paper="label", renderer="html")
    assert label_validated["positions"]["name"] == {
        "x_mm": 2.0, "y_mm": 3.0, "w_mm": 36.0, "h_mm": 14.0,
    }

    bad = svc.default_body("sales_order", "a4", "pdf")
    bad["positions"] = {"meta": {"x_mm": 10}}
    with pytest.raises(svc.TemplateValidationError) as exc:
        svc.validate_body(bad, doc_type="sales_order", paper="a4", renderer="pdf")
    assert exc.value.code == "POSITION_UNKNOWN_BLOCK"

    bad = svc.default_body("sales_order", "a4", "pdf")
    bad["positions"] = {"header": {"z_mm": 10}}
    with pytest.raises(svc.TemplateValidationError) as exc:
        svc.validate_body(bad, doc_type="sales_order", paper="a4", renderer="pdf")
    assert exc.value.code == "POSITION_FIELD_UNKNOWN"

    bad = svc.default_body("sales_order", "a4", "pdf")
    bad["positions"] = {"header": "x"}
    with pytest.raises(svc.TemplateValidationError) as exc:
        svc.validate_body(bad, doc_type="sales_order", paper="a4", renderer="pdf")
    assert exc.value.code == "POSITION_INVALID"

    bad = svc.default_body("sales_order", "a4", "pdf")
    bad["positions"] = {"header": {"x_mm": 291}}
    with pytest.raises(svc.TemplateValidationError) as exc:
        svc.validate_body(bad, doc_type="sales_order", paper="a4", renderer="pdf")
    assert exc.value.code == "OPTION_RANGE"

    bad = svc.default_body("sales_order", "a4", "pdf")
    bad["positions"] = []
    with pytest.raises(svc.TemplateValidationError) as exc:
        svc.validate_body(bad, doc_type="sales_order", paper="a4", renderer="pdf")
    assert exc.value.code == "POSITIONS_INVALID"

    thermal = svc.default_body("sales_receipt", "thermal80", "html")
    thermal["positions"] = {"header": {"x_mm": 2}}
    with pytest.raises(svc.TemplateValidationError) as exc:
        svc.validate_body(thermal, doc_type="sales_receipt", paper="thermal80", renderer="html")
    assert exc.value.code == "POSITIONS_NOT_ALLOWED"


def test_positions_style_fields_validate():
    body = svc.default_body("sales_order", "a4", "pdf")
    body["positions"] = {
        "header": {
            "x_mm": 10, "y_mm": 12, "w_mm": 150, "h_mm": 30,
            "font_scale": 125, "align": "center", "padding_mm": 2.5,
            "border": True, "border_width_mm": 0.8,
            "border_color": "#CC0000", "background_color": "#FFF2CC",
        },
        "totals": {"x_mm": 100, "y_mm": 180, "w_mm": 70, "h_mm": 40, "align": "left"},
    }
    validated = svc.validate_body(body, doc_type="sales_order", paper="a4", renderer="pdf")
    assert validated["positions"]["header"] == {
        "x_mm": 10.0, "y_mm": 12.0, "w_mm": 150.0, "h_mm": 30.0,
        "font_scale": 125, "align": "center", "padding_mm": 2.5,
        "border": True, "border_width_mm": 0.8,
        "border_color": "#cc0000", "background_color": "#fff2cc",
    }
    assert validated["positions"]["totals"]["align"] == "left"

    label = svc.default_body("label", "label", "html")
    label["positions"] = {"name": {"x_mm": 2, "y_mm": 3, "w_mm": 36, "h_mm": 14, "font_scale": 120}}
    with pytest.raises(svc.TemplateValidationError) as exc:
        svc.validate_body(label, doc_type="label", paper="label", renderer="html")
    assert exc.value.code == "POSITION_FIELD_UNKNOWN"

    for field, value, code in [
        ("font_scale", 160, "OPTION_RANGE"),
        ("align", "justify", "OPTION_ENUM"),
        ("padding_mm", 12, "OPTION_RANGE"),
        ("border", "yes", "OPTION_TYPE"),
        ("border_color", "red", "OPTION_COLOR"),
        ("background_color", "#12", "OPTION_COLOR"),
    ]:
        bad = svc.default_body("sales_order", "a4", "pdf")
        bad["positions"] = {"header": {"x_mm": 0, "y_mm": 0, "w_mm": 100, "h_mm": 20, field: value}}
        with pytest.raises(svc.TemplateValidationError) as exc:
            svc.validate_body(bad, doc_type="sales_order", paper="a4", renderer="pdf")
        assert exc.value.code == code, field


def test_validate_body_missing_items_applies_overrides_and_columns():
    body = svc.default_body("sales_order", "a4", "pdf")
    body["blocks"] = [b for b in body["blocks"] if b["type"] != "items"]
    validated = svc.validate_body(body, doc_type="sales_order", paper="a4", renderer="pdf")
    items = next(b for b in validated["blocks"] if b["type"] == "items")
    assert items["enabled"] is False
    assert "columns" in items["options"]
    assert items["options"]["columns"] == svc._default_columns("sales_order", items["options"])


def test_validate_paper_size_rejects_non_finite():
    for bad_value in (float("nan"), float("inf"), float("-inf")):
        with pytest.raises(svc.TemplateValidationError) as exc:
            svc._validate_paper_size({"width_mm": bad_value, "height_mm": 40})
        assert exc.value.code == "PAPER_SIZE_INVALID"


def test_activate_and_reset_record_updated_by(session):
    v1 = svc.save_template(
        session, "sales_order", "a4", "pdf", svc.default_body("sales_order", "a4", "pdf"), username="alice"
    )
    v2 = svc.save_template(
        session, "sales_order", "a4", "pdf", svc.default_body("sales_order", "a4", "pdf"), username="bob"
    )
    svc.activate_version(session, "sales_order", "a4", "pdf", v1.version, username="carol")
    svc.activate_version(session, "sales_order", "a4", "pdf", v2.version, username="dave")
    session.refresh(v1)
    session.refresh(v2)
    assert v1.updated_by == "dave"
    assert v2.updated_by == "dave"

    deactivated = svc.reset_template(session, "sales_order", "a4", "pdf", username="erin")
    assert deactivated == 1
    session.refresh(v2)
    assert v2.updated_by == "erin"


def test_print_template_errors_follow_accept_language(client):
    body = _body_for(client, "sales_order", "a4", "pdf")["body"]
    for b in body["blocks"]:
        if b["type"] == "items":
            b["options"]["rows_per_page"] = 61

    expected = {
        "es": "debe estar entre",
        "zh": "须在",
        "en": "must be between",
    }
    for lang, needle in expected.items():
        res = client.put(
            f"{BASE}/sales_order/a4/pdf",
            json={"body": body},
            headers={"Accept-Language": lang},
        )
        assert res.status_code == 400
        detail = res.json()["detail"]
        assert detail["code"] == "OPTION_RANGE"
        assert needle in detail["message"], (lang, detail["message"])

    missing = {
        "es": "no existe",
        "zh": "不存在",
        "en": "does not exist",
    }
    for lang, needle in missing.items():
        res = client.get(
            f"{BASE}/nope/a4/pdf",
            headers={"Accept-Language": lang},
        )
        assert res.status_code == 404
        assert needle in res.json()["detail"], (lang, res.json())

    label_body = _body_for(client, "label", "label", "html")["body"]
    label_body["paper_size"] = "bad"
    for lang in ("es", "zh", "en"):
        res = client.put(
            f"{BASE}/label/label/html",
            json={"body": label_body},
            headers={"Accept-Language": lang},
        )
        assert res.status_code == 400
        message = res.json()["detail"]["message"]
        assert "{width_mm, height_mm}" in message, (lang, message)

def test_meta_exposes_a4_elements_catalog(client):
    meta = client.get(f"{BASE}/meta").json()
    elements = meta["elements"]
    assert elements["doc_types"] == ["sales_order", "quotation", "purchase_order"]
    assert {item["key"] for item in elements["types"]} == {"text", "field", "line", "rect", "shape", "group"}
    assert {item["key"] for item in elements["shapes"]} == {
        "rectangle", "rounded_rect", "circle", "ellipse", "triangle", "diamond", "check", "cross", "arrow_right",
    }
    assert "company_name" in {item["key"] for item in elements["fields"]}
    assert "qr_code" in {item["key"] for item in elements["fields"]}
    assert [item["key"] for item in elements["qr_contents"]] == ["summary", "doc_no", "items", "company", "client", "totals", "payment", "custom"]
    assert {item["key"]: item["max_bytes"] for item in elements["qr_ec_levels"]} == {"L": 2953, "M": 2331, "Q": 1663, "H": 1273}
    assert [item["key"] for item in elements["page_scopes"]] == ["first", "all", "last"]
    assert elements["defaults"]["locked"] is False
    assert elements["defaults"]["page_scope"] == "first"
    assert elements["defaults"]["font_size"] == 10
    assert elements["defaults"]["group_layout"] == "free"
    assert elements["defaults"]["shape"] == "rectangle"
    assert elements["defaults"]["flip_h"] is False
    assert elements["defaults"]["flip_v"] is False
    assert elements["defaults"]["qr_content"] == "summary"
    assert elements["defaults"]["qr_ec"] == "M"


def test_elements_validate_for_order_pdf_with_containers():
    body = svc.default_body("sales_order", "a4", "pdf")
    body["elements"] = [
        {"id": "titulo", "type": "text", "text": "Pedido especial", "x_mm": 10, "y_mm": 8, "w_mm": 70, "h_mm": 8, "font_weight": "bold", "align": "center"},
        {"id": "num_doc", "type": "field", "field": "doc_no", "x_mm": 90, "y_mm": 8, "w_mm": 50, "h_mm": 7},
        {"id": "sep", "type": "line", "line_style": "dashed", "x_mm": 10, "y_mm": 18, "w_mm": 150, "h_mm": 3},
        {"id": "fondo", "type": "rect", "x_mm": 10, "y_mm": 24, "w_mm": 60, "h_mm": 18, "background_color": "#fef3c7", "border": True},
        {"id": "caja", "type": "group", "group_layout": "row", "gap_mm": 2, "x_mm": 10, "y_mm": 48, "w_mm": 150, "h_mm": 16, "border": True, "padding_mm": 1},
        {"id": "caja_empresa", "type": "field", "field": "company_name", "parent_id": "caja", "w_mm": 0, "h_mm": 0},
        {"id": "caja_texto", "type": "text", "text": "Bloque interno", "parent_id": "caja", "w_mm": 0, "h_mm": 0},
        {"id": "sello", "type": "shape", "shape": "rounded_rect", "corner_radius_mm": 3, "flip_h": True, "locked": True, "page_scope": "last", "x_mm": 120, "y_mm": 24, "w_mm": 30, "h_mm": 14},
        {"id": "qr", "type": "field", "field": "qr_code", "qr_content": "custom", "qr_text": "https://example.com/q/1", "qr_ec": "H", "page_scope": "all", "x_mm": 150, "y_mm": 60, "w_mm": 26, "h_mm": 26},
    ]
    validated = svc.validate_body(body, doc_type="sales_order", paper="a4", renderer="pdf")
    assert [el["id"] for el in validated["elements"]] == [
        "titulo", "num_doc", "sep", "fondo", "caja", "caja_empresa", "caja_texto", "sello", "qr",
    ]
    assert validated["elements"][7]["shape"] == "rounded_rect"
    assert validated["elements"][7]["corner_radius_mm"] == 3.0
    assert validated["elements"][7]["flip_h"] is True
    assert validated["elements"][7]["locked"] is True
    assert validated["elements"][7]["page_scope"] == "last"
    assert validated["elements"][8]["page_scope"] == "all"
    assert validated["elements"][8]["field"] == "qr_code"
    assert validated["elements"][8]["qr_content"] == "custom"
    assert validated["elements"][8]["qr_text"] == "https://example.com/q/1"
    assert validated["elements"][8]["qr_ec"] == "H"
    assert validated["elements"][0]["font_size"] == 10.0
    assert validated["elements"][0]["font_weight"] == "bold"
    assert validated["elements"][5]["parent_id"] == "caja"
    assert validated["elements"][5]["w_mm"] == 0.0


def test_elements_validation_rejects_invalid_shapes_and_docs():
    body = svc.default_body("sales_order", "a4", "pdf")
    invalid_cases = [
        ([{"id": "a", "type": "text"}, {"id": "a", "type": "line"}], "ELEMENT_ID_DUPLICATE"),
        ([{"id": "a", "type": "nope"}], "ELEMENT_TYPE_INVALID"),
        ([{"id": "a", "type": "shape", "shape": "hexagon"}], "OPTION_ENUM"),
        ([{"id": "a", "type": "shape", "shape": "circle", "corner_radius_mm": 99}], "OPTION_RANGE"),
        ([{"id": "a", "type": "field", "field": "hack"}], "ELEMENT_FIELD_INVALID"),
        ([{"id": "a", "type": "field", "field": "qr_code", "qr_content": "nope"}], "OPTION_ENUM"),
        ([{"id": "a", "type": "field", "field": "qr_code", "qr_ec": "X"}], "OPTION_ENUM"),
        ([{"id": "a", "type": "text", "page_scope": "middle"}], "OPTION_ENUM"),
        ([{"id": "a", "type": "field", "field": "qr_code", "qr_content": "custom", "qr_text": "中" * 500, "qr_ec": "H"}], "QR_TEXT_TOO_LONG"),
        ([{"id": "a", "type": "text", "bad_key": 1}], "ELEMENT_FIELD_UNKNOWN"),
        ([{"id": "a", "type": "text", "parent_id": "missing"}], "ELEMENT_PARENT_INVALID"),
        (
            [
                {"id": "g1", "type": "group"},
                {"id": "g2", "type": "group", "parent_id": "g1"},
            ],
            "ELEMENT_NESTING",
        ),
        ([{"id": "a", "type": "field", "field": "doc_no", "font_size": 999}], None),
        ("not-a-list", "ELEMENTS_INVALID"),
    ]
    for elements, code in invalid_cases:
        bad = json.loads(json.dumps(body))
        bad["elements"] = elements
        with pytest.raises(svc.TemplateValidationError) as exc:
            svc.validate_body(bad, doc_type="sales_order", paper="a4", renderer="pdf")
        if code:
            assert exc.value.code == code

    label_body = svc.default_body("label", "label", "html")
    label_body["elements"] = [{"id": "a", "type": "text"}]
    with pytest.raises(svc.TemplateValidationError) as exc:
        svc.validate_body(label_body, doc_type="label", paper="label", renderer="html")
    assert exc.value.code == "ELEMENTS_NOT_ALLOWED"



def test_orientation_defaults_validation_and_hydrate():
    meta = svc.get_meta()
    assert meta["orientation"]["choices"] == [
        {"key": "portrait", "label": "Vertical"},
        {"key": "landscape", "label": "Horizontal"},
    ]
    assert meta["orientation"]["defaults"]["sales_order"] == "portrait"
    assert meta["orientation"]["defaults"]["client_statement"] == "landscape"
    assert set(meta["orientation"]["supported_families"]) == {"pdf", "statement", "report", "payslip"}

    for doc_type, paper in (
        ("sales_order", "a4"),
        ("client_statement", "a4"),
        ("shift_close", "a4"),
        ("daily_close", "a4"),
        ("payroll_slip", "a4"),
    ):
        body = svc.default_body(doc_type, paper, "pdf")
        expected = "landscape" if doc_type == "client_statement" else "portrait"
        assert body["orientation"] == expected

    body = svc.default_body("sales_order", "a4", "pdf")
    body["orientation"] = "landscape"
    validated = svc.validate_body(body, doc_type="sales_order", paper="a4", renderer="pdf")
    assert validated["orientation"] == "landscape"

    bad = json.loads(json.dumps(body))
    bad["orientation"] = "diagonal"
    with pytest.raises(svc.TemplateValidationError) as exc:
        svc.validate_body(bad, doc_type="sales_order", paper="a4", renderer="pdf")
    assert exc.value.code == "ORIENTATION_INVALID"

    # 固定纸型（预印纸 / 热敏纸）不接受页面方向字段。
    for doc_type, paper, renderer in (
        ("control_interno", "preprint", "pdf"),
        ("sales_receipt", "thermal80", "html"),
        ("label", "label", "html"),
    ):
        fixed = svc.default_body(doc_type, paper, renderer)
        fixed["orientation"] = "landscape"
        with pytest.raises(svc.TemplateValidationError) as exc:
            svc.validate_body(fixed, doc_type=doc_type, paper=paper, renderer=renderer)
        assert exc.value.code == "ORIENTATION_NOT_ALLOWED"

    # 老版本保存的 body 缺少 orientation 时，hydrate 补齐为单据默认方向。
    legacy = svc.default_body("client_statement", "a4", "pdf")
    legacy.pop("orientation")
    hydrated = svc.hydrate_body("client_statement", "a4", "pdf", legacy)
    assert hydrated["orientation"] == "landscape"
    legacy_order = svc.default_body("sales_order", "a4", "pdf")
    legacy_order.pop("orientation")
    assert svc.hydrate_body("sales_order", "a4", "pdf", legacy_order)["orientation"] == "portrait"
