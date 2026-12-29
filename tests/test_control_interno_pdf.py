from __future__ import annotations

from datetime import datetime
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import fitz
from fastapi.testclient import TestClient
from sqlmodel import Session

from app.models import Client, Order, OrderItem, Product
from app.services.control_interno_pdf import build_control_interno_pdf

VE_TZ = ZoneInfo("America/Caracas")


def _order(**extra):
    base = dict(
        order_no="M-CI-077",
        client_name="COMERCIAL DIEGO LUCKY C.A.",
        client_rif="J409316932",
        bcv_rate=947.4028,
        base_amount_usd=15001.73,
        tax_amount_usd=2400.27,
        total_usd=17402.00,
        total_bs=16486703.53,
        operator="admin",
        salesperson="Luis Pérez",
        sale_mode="mayor",
        sales_channel="mayor",
    )
    base.update(extra)
    return SimpleNamespace(**base)


def _client(**extra):
    base = dict(
        name="COMERCIAL DIEGO LUCKY C.A.",
        rif_or_cedula="J409316932",
        phone="04126772879",
        address="AV 29 ENTRE CALLES 29 Y 30, CENTRO ACARIGUA EDO PORTUGUESA",
    )
    base.update(extra)
    return SimpleNamespace(**base)


def _items(count: int):
    return [
        SimpleNamespace(
            code=f"SKU-{i:03d}",
            name=f"Producto de prueba {i:02d}",
            quantity=1,
            unit_label="Caja",
            price=100.0 + i,
            subtotal=100.0 + i,
            tax_rate=0.16,
        )
        for i in range(1, count + 1)
    ]


def _texts(pdf_path: str) -> list[str]:
    doc = fitz.open(pdf_path)
    try:
        return [page.get_text() for page in doc]
    finally:
        doc.close()


def test_control_interno_18_rows_single_page_only_variable_layer(tmp_path):
    out = tmp_path / "ci-18.pdf"
    build_control_interno_pdf(
        pdf_path=str(out),
        order=_order(),
        items=_items(18),
        client_obj=_client(),
        printed_at=datetime(2026, 12, 21, 22, 40, tzinfo=VE_TZ),
        include_client_pii=True,
    )

    doc = fitz.open(str(out))
    try:
        assert doc.page_count == 1
        text = doc[0].get_text()
    finally:
        doc.close()

    # 可变数据完整输出
    assert "M-CI-077" in text
    assert "21/12/2026 22:40" in text
    assert "VENDEDOR:" in text
    assert "Luis Pérez" in text
    assert "CLIENTE:" in text
    assert "COMERCIAL DIEGO LUCKY C.A." in text
    assert "RIF / C.I.:" in text
    assert "J409316932" in text
    assert "TELÉFONO:" in text
    assert "04126772879" in text
    assert "DIRECCIÓN:" in text
    assert "AV 29 ENTRE CALLES 29 Y 30, CENTRO ACARIGUA EDO PORTUGUESA" in text

    for header in ("CÓDIGO", "DESCRIPCIÓN", "CANT.", "UNIDAD", "REF.", "IVA %", "TOTAL", "REF.", "BS"):
        assert header in text
    assert "SKU-001" in text
    assert "Producto de prueba 18" in text
    assert "Caja" in text
    assert "16%" in text
    assert "OBSERVACIONES:" in text
    assert "Subtotal USD" in text
    assert "USD 15,001.73" in text
    assert "IVA 16%" in text
    assert "USD 2,400.27" in text
    assert "Total USD" in text
    assert "USD 17,402.00" in text
    assert "Tasa de cambio BCV" in text
    assert "947.4028 Bs/USD" in text
    assert "Total Bs" in text
    assert "Bs 16,486,703.53" in text

    # 预印层/旧字段一律不打印
    for forbidden in (
        "COMERCIAL 88BQTO",
        "CONTROL INTERNO",
        "N° 000",
        "Impreso",
        "IGTF",
        "FORMA LIBRE",
        "Dir. Entrega",
        "Forma Pago",
        "Vence",
        "RECIBIDO POR",
        "DESPACHADO POR",
    ):
        assert forbidden not in text


def _font_sizes_for(pdf_path: str, needle: str) -> list[float]:
    doc = fitz.open(pdf_path)
    try:
        sizes: list[float] = []
        for page in doc:
            for block in page.get_text("dict").get("blocks", []):
                for line in block.get("lines", []):
                    for span in line.get("spans", []):
                        if needle in (span.get("text") or ""):
                            sizes.append(float(span.get("size", 0) or 0))
        return sizes
    finally:
        doc.close()


def test_control_interno_table_header_body_font_sizes(tmp_path):
    def build(name: str, header_size: str, body_size: str) -> str:
        path = tmp_path / name
        layout = {
            "schema": 1,
            "blocks": [
                {
                    "type": "items",
                    "enabled": True,
                    "options": {"header_font_size": header_size, "body_font_size": body_size},
                }
            ],
        }
        build_control_interno_pdf(
            pdf_path=str(path),
            order=_order(),
            items=_items(3),
            client_obj=_client(),
            printed_at=datetime(2026, 12, 21, 22, 40, tzinfo=VE_TZ),
            layout=layout,
        )
        return str(path)

    small_pdf = build("ci-font-small.pdf", "small", "small")
    large_pdf = build("ci-font-large.pdf", "large", "large")
    small_head = max(_font_sizes_for(small_pdf, "TOTAL") or [0])
    large_head = max(_font_sizes_for(large_pdf, "TOTAL") or [0])
    small_body = max(_font_sizes_for(small_pdf, "Producto de prueba 01") or [0])
    large_body = max(_font_sizes_for(large_pdf, "Producto de prueba 01") or [0])
    assert small_head > 0 and large_head > small_head * 1.15
    assert small_body > 0 and large_body > small_body * 1.15


def test_control_interno_19_rows_paginates_and_totals_only_on_last_page(tmp_path):
    out = tmp_path / "ci-19.pdf"
    build_control_interno_pdf(
        pdf_path=str(out),
        order=_order(order_no="M-CI-019"),
        items=_items(19),
        client_obj=_client(),
        printed_at=datetime(2026, 12, 21, 22, 40, tzinfo=VE_TZ),
    )
    doc = fitz.open(str(out))
    try:
        assert doc.page_count == 2
        pages = [page.get_text() for page in doc]
    finally:
        doc.close()

    assert "M-CI-019" in pages[0]
    assert "SKU-001" in pages[0]
    assert "SKU-018" in pages[0]
    assert "SKU-019" not in pages[0]
    assert "Subtotal USD" not in pages[0]
    assert "OBSERVACIONES:" in pages[0]

    assert "M-CI-019" in pages[1]
    assert "SKU-019" in pages[1]
    assert "SKU-001" not in pages[1]
    assert "OBSERVACIONES:" in pages[1]
    assert "Subtotal USD" in pages[1]
    assert "Total Bs" in pages[1]


def test_control_interno_masks_pii_when_no_permission(tmp_path):
    out = tmp_path / "ci-masked.pdf"
    build_control_interno_pdf(
        pdf_path=str(out),
        order=_order(order_no="M-CI-MASK"),
        items=_items(1),
        client_obj=_client(),
        include_client_pii=False,
        printed_at=datetime(2026, 12, 21, 22, 40, tzinfo=VE_TZ),
    )
    text = _texts(str(out))[0]
    assert "M-CI-MASK" in text
    assert "COMERCIAL DIEGO LUCKY C.A." in text
    assert "J409316932" not in text
    assert "04126772879" not in text
    assert "AV 29 ENTRE CALLES 29 Y 30" not in text
    assert "***" in text


def _make_mayor_order(session: Session, item_count: int = 1) -> Order:
    client_obj = Client(
        name="COMERCIAL DIEGO LUCKY C.A.",
        rif_or_cedula="J409316932",
        phone="04126772879",
        address="AV 29 ENTRE CALLES 29 Y 30, CENTRO ACARIGUA EDO PORTUGUESA",
        client_type="Mayorista",
    )
    part = Product(
        code="CI-063",
        name="LAPIZ MONGOL 1X240PCS",
        stock=100,
        price=1500.0,
        base_unit="Unidad",
        packaging_unit="Caja",
        packaging_qty=240,
        tax_rate=0.16,
    )
    session.add(client_obj)
    session.add(part)
    session.commit()
    session.refresh(client_obj)

    order = Order(
        order_no="M-CI-ENDPOINT",
        client_id=client_obj.id,
        client_name=client_obj.name,
        bcv_rate=947.4028,
        base_amount_usd=1075.86,
        tax_amount_usd=172.14,
        total_usd=1248.0,
        total_bs=1182358.69,
        payment_method="Transferencia",
        sales_channel="mayor",
        sale_mode="mayor",
        document_kind="INTERNAL_SALE",
        status="COMPLETED",
        operator="admin",
    )
    session.add(order)
    session.commit()
    session.refresh(order)
    for idx in range(item_count):
        session.add(
            OrderItem(
                order_id=order.id,
                part_id=part.id,
                code=f"CI-{idx:03d}",
                name=f"LAPIZ MONGOL 1X240PCS {idx + 1:02d}",
                quantity=1,
                unit_code="box",
                base_quantity=240,
                price_usd=1248.0,
                subtotal_usd=1248.0,
                tax_rate=0.16,
                base_subtotal_usd=1075.86,
                tax_subtotal_usd=172.14,
            )
        )
    session.commit()
    return order


def test_mayor_download_uses_control_interno_and_ignores_copies(client: TestClient, session: Session):
    order = _make_mayor_order(session)

    res = client.get(f"/api/quotations/download/{order.id}?source=order&copies=3")
    assert res.status_code == 200, res.text
    assert res.headers["content-type"].startswith("application/pdf")

    doc = fitz.open(stream=res.content, filetype="pdf")
    try:
        # 单张预印纸无复写联：copies 参数不能把 PDF 变成 3 份
        assert doc.page_count == 1
        text = doc[0].get_text()
    finally:
        doc.close()

    assert "M-CI-ENDPOINT" in text
    assert "CLIENTE:" in text
    assert "COMERCIAL DIEGO LUCKY C.A." in text
    assert "J409316932" in text
    assert "04126772879" in text
    assert "DIRECCIÓN:" in text
    assert "Caja" in text
    assert "1,248.00" in text
    assert "IVA 16%" in text
    assert "Total USD" in text
    assert "Tasa de cambio BCV" in text
    assert "Total Bs" in text
    assert "FORMA LIBRE" not in text
    assert "CONTROL INTERNO" not in text
    assert "COMERCIAL 88BQTO" not in text


def test_legacy_order_pdf_endpoint_also_uses_control_interno_for_mayor(client: TestClient, session: Session):
    order = _make_mayor_order(session)
    res = client.get(f"/api/quotation/pdf/download?order_no={order.order_no}")
    assert res.status_code == 200, res.text
    doc = fitz.open(stream=res.content, filetype="pdf")
    try:
        text = doc[0].get_text()
    finally:
        doc.close()
    assert "M-CI-ENDPOINT" in text
    assert "DESCRIPCIÓN" in text
    assert "Total Bs" in text
    assert "FORMA LIBRE" not in text
    assert "CONTROL INTERNO" not in text


def test_detal_order_still_uses_formal_order_pdf(client: TestClient, session: Session):
    order = Order(
        order_no="D-CI-001",
        client_name="Cliente Detal",
        bcv_rate=40.0,
        base_amount_usd=100.0,
        tax_amount_usd=16.0,
        total_usd=116.0,
        total_bs=4640.0,
        payment_method="Cash_USD",
        sales_channel="detal",
        sale_mode="detal",
        document_kind="INTERNAL_SALE",
        status="COMPLETED",
        operator="admin",
    )
    session.add(order)
    session.commit()
    session.refresh(order)
    session.add(
        OrderItem(
            order_id=order.id,
            code="D-001",
            name="Producto Detal",
            quantity=1,
            price_usd=116.0,
            subtotal_usd=116.0,
            tax_rate=0.16,
        )
    )
    session.commit()

    res = client.get(f"/api/quotations/download/{order.id}?source=order")
    assert res.status_code == 200, res.text
    doc = fitz.open(stream=res.content, filetype="pdf")
    try:
        text = doc[0].get_text()
    finally:
        doc.close()
    assert "FORMA LIBRE" in text
    assert "D-CI-001" in text


def test_control_interno_include_preprint_embeds_image_on_each_page(tmp_path):
    out = tmp_path / "ci-preprint.pdf"
    build_control_interno_pdf(
        pdf_path=str(out),
        order=_order(order_no="M-CI-BG"),
        items=_items(19),
        client_obj=_client(),
        printed_at=datetime(2026, 12, 21, 22, 40, tzinfo=VE_TZ),
        include_preprint=True,
    )
    doc = fitz.open(str(out))
    try:
        assert doc.page_count == 2
        for page in doc:
            images = page.get_images(full=True)
            assert len(images) == 1
            assert images[0][2] > 1000 and images[0][3] > 1000
            # 可变层文字仍然可见（矢量文字叠在底图上方）
            text = page.get_text()
            assert "M-CI-BG" in text
    finally:
        doc.close()


def test_control_interno_print_pdf_never_embeds_preprint_image(client: TestClient, session: Session):
    order = _make_mayor_order(session)
    res = client.get(f"/api/quotations/download/{order.id}?source=order")
    assert res.status_code == 200, res.text
    doc = fitz.open(stream=res.content, filetype="pdf")
    try:
        assert doc.page_count == 1
        assert doc[0].get_images(full=True) == []
    finally:
        doc.close()


def test_control_interno_preview_endpoint_returns_preprint_images(client: TestClient, session: Session):
    order = _make_mayor_order(session)
    res = client.get(f"/api/quotations/control-interno/preview/{order.id}")
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["order_no"] == "M-CI-ENDPOINT"
    assert len(data["pages"]) == 1
    page = data["pages"][0]
    assert page["data_url"].startswith("data:image/png;base64,")
    assert page["width"] > 800 and page["height"] > 1000

    # 预览图是带底图的渲染结果：像素检查不是纯白
    import base64

    raw = base64.b64decode(page["data_url"].split(",", 1)[1])
    pix = fitz.Pixmap(raw)
    assert pix.n > 0
    assert len({pix.pixel(20, 20), pix.pixel(pix.width // 2, pix.height // 2)}) >= 1
    # 左上角抬头区域存在深色像素（动态公司抬头可见；实际预印纸抬头在 y≈33-118）
    corner_dark = any(
        sum(pix.pixel(x, y)) < 600
        for y in range(20, min(180, pix.height), 4)
        for x in range(10, min(300, pix.width), 4)
    )
    assert corner_dark


def test_control_interno_preview_endpoint_paginates_multi_page_orders(client: TestClient, session: Session):
    order = _make_mayor_order(session, item_count=19)
    res = client.get(f"/api/quotations/control-interno/preview/{order.id}")
    assert res.status_code == 200, res.text
    data = res.json()
    assert len(data["pages"]) == 2
    for page in data["pages"]:
        assert page["data_url"].startswith("data:image/png;base64,")


def test_control_interno_preprint_uses_company_settings_instead_of_fixed_header(tmp_path):
    settings = SimpleNamespace(
        company_name="DISTRIBUIDORA EL PROGRESO, C.A.",
        rif="J-99887766-5",
        address="AV. PRINCIPAL LOCAL 12, SECTOR CENTRO, VALENCIA, EDO. CARABOBO, ZONA POSTAL 2001",
    )
    out = tmp_path / "ci-dynamic-settings.pdf"
    build_control_interno_pdf(
        pdf_path=str(out),
        order=_order(order_no="M-CI-SETTINGS"),
        items=_items(2),
        client_obj=_client(),
        printed_at=datetime(2026, 12, 21, 22, 40, tzinfo=VE_TZ),
        include_preprint=True,
        preprint_settings=settings,
    )
    text = _texts(str(out))[0]
    assert "DISTRIBUIDORA EL PROGRESO, C.A." in text
    assert "RIF.: J-99887766-5" in text
    assert "AV. PRINCIPAL LOCAL 12, SECTOR CENTRO, VALENCIA, EDO." in text
    assert "CARABOBO, ZONA POSTAL 2001" in text
    assert "COMERCIAL 88BQTO" not in text
    assert "J-41054164-4" not in text


def test_control_interno_preview_endpoint_follows_settings_changes(client: TestClient, session: Session):
    from app.models import SystemSettings

    order = _make_mayor_order(session)
    settings = SystemSettings(
        id=1,
        company_name="MI EMPRESA PRUEBA, C.A.",
        rif="J-55555555-5",
        address="AV. TEST 123, VALENCIA",
    )
    session.add(settings)
    session.commit()

    res1 = client.get(f"/api/quotations/control-interno/preview/{order.id}")
    assert res1.status_code == 200, res1.text
    image1 = res1.json()["pages"][0]["data_url"]

    settings.company_name = "OTRA EMPRESA DISTINTA, C.A."
    settings.rif = "J-77777777-7"
    settings.address = "CALLE NUEVA 456, BARQUISIMETO"
    session.add(settings)
    session.commit()

    res2 = client.get(f"/api/quotations/control-interno/preview/{order.id}")
    assert res2.status_code == 200, res2.text
    image2 = res2.json()["pages"][0]["data_url"]
    assert image1 != image2


def test_control_interno_preview_endpoint_rejects_non_mayor(client: TestClient, session: Session):
    order = Order(
        order_no="D-CI-PREVIEW",
        client_name="Cliente Detal",
        bcv_rate=40.0,
        base_amount_usd=100.0,
        tax_amount_usd=16.0,
        total_usd=116.0,
        total_bs=4640.0,
        payment_method="Cash_USD",
        sales_channel="detal",
        sale_mode="detal",
        document_kind="INTERNAL_SALE",
        status="COMPLETED",
        operator="admin",
    )
    session.add(order)
    session.commit()
    session.refresh(order)
    res = client.get(f"/api/quotations/control-interno/preview/{order.id}")
    assert res.status_code == 400

def test_control_interno_bottom_content_clears_preprinted_footer(tmp_path):
    """套打层最低墨迹必须停在预印红字/底栏（约 design y=968/988）上方。"""
    out = tmp_path / "ci-margin.pdf"
    build_control_interno_pdf(
        pdf_path=str(out),
        order=_order(),
        items=_items(18),
        client_obj=_client(),
        printed_at=datetime(2026, 12, 21, 22, 40, tzinfo=VE_TZ),
        include_client_pii=True,
    )
    doc = fitz.open(str(out))
    try:
        page = doc[0]
        limit = 950.0 * page.rect.height / 1123.0
        max_text_bottom = max(
            span["bbox"][3]
            for block in page.get_text("dict")["blocks"]
            for line in block.get("lines", [])
            for span in line["spans"]
        )
        max_draw_bottom = max(
            (d["rect"].y1 for d in page.get_drawings() if d.get("rect") is not None),
            default=0.0,
        )
        assert max_text_bottom <= limit, max_text_bottom
        assert max_draw_bottom <= limit, max_draw_bottom
    finally:
        doc.close()

    preview = tmp_path / "ci-margin-preview.pdf"
    build_control_interno_pdf(
        pdf_path=str(preview),
        order=_order(),
        items=_items(1),
        client_obj=_client(),
        include_preprint=True,
        printed_at=datetime(2026, 12, 21, 22, 40, tzinfo=VE_TZ),
    )
    assert "Sin derecho a Crédito Fiscal" in _texts(str(preview))[0]

def test_control_interno_header_meta_clears_preprinted_serial_and_client_block(tmp_path):
    """客户预印纸红色流水号在 design y≈60-79；单号/日期/售货员要排在下方且不压客户区。"""
    out = tmp_path / "ci-header-meta.pdf"
    build_control_interno_pdf(
        pdf_path=str(out),
        order=_order(order_no="M-CI-077"),
        items=_items(1),
        client_obj=_client(),
        printed_at=datetime(2026, 12, 21, 22, 40, tzinfo=VE_TZ),
        include_client_pii=True,
    )
    doc = fitz.open(str(out))
    try:
        page = doc[0]
        scale = 1123.0 / page.rect.height
        boxes = {}
        for block in page.get_text("dict")["blocks"]:
            for line in block.get("lines", []):
                text = "".join(span["text"] for span in line["spans"])
                for needle in ("M-CI-077", "21/12/2026 22:40", "Luis Pérez", "CLIENTE:"):
                    if needle in text:
                        boxes[needle] = [v * scale for v in line["bbox"]]
        for needle in ("M-CI-077", "21/12/2026 22:40", "Luis Pérez", "CLIENTE:"):
            assert needle in boxes, needle
        # 红色流水号底边约 y=79，单号顶部必须在其下方
        assert boxes["M-CI-077"][1] >= 80.0, boxes["M-CI-077"]
        # 日期/售货员行跟随单号向下排，且不压到左侧客户信息行（y≈129）
        assert boxes["21/12/2026 22:40"][1] >= boxes["M-CI-077"][3] - 0.5
        assert boxes["Luis Pérez"][3] <= 128.0, boxes["Luis Pérez"]
        assert boxes["CLIENTE:"][1] >= boxes["Luis Pérez"][3] - 0.5
    finally:
        doc.close()

def test_control_interno_prints_bare_total_above_observaciones_on_last_page(tmp_path):
    """客户要求：OBSERVACIONES 上方只打印含 IVA 的 Total USD 数字（不带 USD 标签），仅末页。"""
    out = tmp_path / "ci-notes-subtotal.pdf"
    build_control_interno_pdf(
        pdf_path=str(out),
        order=_order(),
        items=_items(19),
        client_obj=_client(),
        printed_at=datetime(2026, 12, 21, 22, 40, tzinfo=VE_TZ),
        include_client_pii=True,
    )
    doc = fitz.open(str(out))
    try:
        assert doc.page_count == 2
        scale = 1123.0 / doc[0].rect.height

        def spans(page):
            result = []
            for block in page.get_text("dict")["blocks"]:
                for line in block.get("lines", []):
                    for span in line["spans"]:
                        result.append(((span.get("text") or "").strip(), span["bbox"]))
            return result

        page0_spans = spans(doc[0])
        page1_spans = spans(doc[1])
        assert not any(t == "17,402.00" for t, _ in page0_spans)

        bare = [bbox for t, bbox in page1_spans if t == "17,402.00"]
        assert len(bare) == 1
        obs = [bbox for t, bbox in page1_spans if t == "OBSERVACIONES:"]
        assert len(obs) == 1
        bare_bottom = bare[0][3] * scale
        obs_top = obs[0][1] * scale
        assert bare_bottom < obs_top, (bare_bottom, obs_top)
        # 在左侧 OBSERVACIONES 区域，且不带头部 USD 文本
        assert bare[0][0] * scale < 80.0
        assert any(t == "USD 17,402.00" for t, _ in page1_spans)
        assert not any(t == "15,001.73" for t, _ in page1_spans)
    finally:
        doc.close()

