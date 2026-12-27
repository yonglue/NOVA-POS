"""内置模板预设库：全部组合可通过校验、字段生效且不影响默认模板。"""

import json

from app.services import print_templates as svc
from app.services.print_template_presets import template_presets

BASE = "/api/print-templates"


def _blocks(body):
    return {block["type"]: block for block in body["blocks"]}


def test_all_combos_have_four_valid_distinct_presets():
    for combo in svc.iterate_combos():
        items = template_presets(*combo)
        assert [item["id"] for item in items] == ["classic", "compact", "minimal", "detailed"]
        # 经典预设必须与内置默认模板完全一致（默认打印行为不变）
        assert items[0]["body"] == svc.default_body(*combo)
        signatures = {json.dumps(item["body"], sort_keys=True) for item in items}
        assert len(signatures) == 4, combo
        for item in items:
            assert item["label"]
            assert item["description"]
            assert isinstance(item["body"], dict)


def test_pdf_presets_adjust_layout_and_blocks():
    items = {item["id"]: item["body"] for item in template_presets("sales_order", "a4", "pdf")}
    compact = _blocks(items["compact"])
    minimal = _blocks(items["minimal"])
    detailed = _blocks(items["detailed"])

    assert compact["header"]["options"]["page_margin_mm"] == 8
    assert compact["items"]["options"]["compact"] is True
    assert compact["items"]["options"]["font_size"] == "small"
    col_by_key = {col["key"]: col for col in compact["items"]["options"]["columns"]}
    assert col_by_key["item_no"]["visible"] is False

    assert minimal["meta"]["enabled"] is False
    assert minimal["payments"]["enabled"] is False
    assert minimal["notes"]["enabled"] is False
    assert minimal["signatures"]["enabled"] is False
    assert minimal["items"]["options"]["compact"] is True

    assert detailed["signatures"]["enabled"] is True
    assert detailed["items"]["options"]["compact"] is False
    assert all(col["visible"] for col in detailed["items"]["options"]["columns"])
    assert detailed["footer"]["options"]["show_page_numbers"] is True


def test_thermal_presets_adjust_fonts_fields_and_footer():
    items = {item["id"]: item["body"] for item in template_presets("sales_receipt", "thermal80", "html")}
    compact = _blocks(items["compact"])
    minimal = _blocks(items["minimal"])
    detailed = _blocks(items["detailed"])

    assert compact["header"]["options"]["font_scale"] == "small"
    assert compact["header"]["options"]["show_address"] is False
    assert compact["items"]["options"]["name_lines"] == 1
    assert compact["totals"]["options"]["show_subtotal"] is False
    # 精简版式也不能隐藏折扣行（折扣行只在有折扣时输出）
    assert compact["totals"]["options"]["show_discount"] is True
    assert minimal["totals"]["options"]["show_discount"] is True

    assert minimal["header"]["options"]["show_copy_label"] is False
    assert minimal["meta"]["options"]["show_cashier"] is False
    assert minimal["items"]["options"]["show_unit_price"] is False

    assert detailed["items"]["options"]["name_lines"] == 3
    assert detailed["items"]["options"]["show_code"] is True
    assert detailed["footer"]["options"]["show_qr"] is True


def test_label_and_other_family_presets():
    label = {item["id"]: item["body"] for item in template_presets("label", "label", "html")}
    compact = _blocks(label["compact"])
    minimal = _blocks(label["minimal"])
    detailed = _blocks(label["detailed"])
    assert compact["type"]["enabled"] is False
    assert compact["name"]["options"]["lines"] == 1
    assert label["compact"]["layout"]["font_scale"] == 85
    assert minimal["product_code"]["enabled"] is False
    assert minimal["type"]["enabled"] is False
    assert label["minimal"]["layout"]["border_style"] == "none"
    assert all(block["enabled"] for block in detailed.values())
    assert label["detailed"]["layout"]["border_style"] == "solid"

    # 其余家族每个组合都必须拥有可校验的完整预设
    for combo in (
        ("control_interno", "preprint", "pdf"),
        ("client_statement", "a4", "pdf"),
        ("shift_close", "a4", "pdf"),
        ("payroll_slip", "a4", "pdf"),
    ):
        items = {item["id"]: item["body"] for item in template_presets(*combo)}
        assert len(items) == 4
        assert all("blocks" in body for body in items.values())


def test_presets_endpoint_lists_items_and_rejects_unknown_combo(client):
    res = client.get(f"{BASE}/presets/sales_order/a4/pdf")
    assert res.status_code == 200, res.text
    data = res.json()
    assert [item["id"] for item in data["items"]] == ["classic", "compact", "minimal", "detailed"]
    assert data["items"][0]["body"] == client.get(f"{BASE}/sales_order/a4/pdf").json()["default_body"]
    assert client.get(f"{BASE}/presets/nope/a4/pdf").status_code == 404
