"""设置页 PDF 试打样张：全部 PDF 家族单据都能出样例，草稿 body 生效且不落库。"""

import fitz

from app.models import PrintTemplate
from app.services import print_templates as svc
from app.services.print_samples import SAMPLE_DOCS, build_sample_pdf

BASE = "/api/print-templates"


def _text(data: bytes) -> str:
    with fitz.open(stream=data, filetype="pdf") as doc:
        return "\n".join(page.get_text() for page in doc)


def test_sample_pdf_covers_all_pdf_family_combos():
    count = 0
    for doc_type in SAMPLE_DOCS:
        for paper in svc.DOC_TYPES[doc_type]["papers"]:
            for renderer in svc.DOC_TYPES[doc_type]["renderers"]:
                if renderer != "pdf":
                    continue
                data = build_sample_pdf(doc_type, paper, renderer)
                assert data[:4] == b"%PDF", (doc_type, paper)
                count += 1
    assert count == 14


def test_sample_pdf_uses_draft_body():
    body = svc.default_body("sales_order", "a5", "pdf")
    for block in body["blocks"]:
        if block["type"] == "footer":
            block["enabled"] = True
            block["options"]["text"] = "BORRADOR DE MUESTRA"
    data = build_sample_pdf("sales_order", "a5", "pdf", body)
    text = _text(data)
    assert "BORRADOR DE MUESTRA" in text
    # A5 尺寸：约 419 × 595 pt
    with fitz.open(stream=data, filetype="pdf") as doc:
        rect = doc[0].rect
        assert abs(rect.width - 419.53) < 2 and abs(rect.height - 595.28) < 2


def test_sample_endpoint_returns_pdf_and_does_not_persist(client, session):
    res = client.post(f"{BASE}/sample/sales_order/a4/pdf", json={})
    assert res.status_code == 200, res.text
    assert res.headers["content-type"].startswith("application/pdf")
    assert res.content[:4] == b"%PDF"
    assert session.exec(__import__("sqlmodel").select(PrintTemplate)).all() == []


def test_sample_endpoint_rejects_unknown_or_invalid(client):
    bad = client.post(f"{BASE}/sample/sales_receipt/thermal80/html", json={})
    assert bad.status_code == 404
    broken = client.post(
        f"{BASE}/sample/sales_order/a4/pdf", json={"body": {"schema": 1, "blocks": "x"}}
    )
    assert broken.status_code == 400
