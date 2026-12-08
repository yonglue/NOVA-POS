"""商品字段 + 图片同事务接口的回归测试。

覆盖：
- 新建成功时商品和图片一起落库；
- 新建失败（OEM 重复）时商品不新增、已落盘图片被清理；
- 编辑失败（条码重复）时旧图保持不变、新上传图片被清理。
"""

import json
from pathlib import Path

from sqlmodel import select

from app.models import Product
from app.routers import parts as parts_router


PNG_BYTES = b"\x89PNG\r\n\x1a\n"


def _payload(**overrides):
    data = {
        "oem": "ATOMIC-001",
        "name": "Producto atómico",
        "brand": "GENERAL",
        "category": "General",
        "stock": 3,
        "price": "10.00",
        "cost_price": "5.00",
        "taller_price": "0.00",
        "mayorista_price": "0.00",
        "mayor3_price": "0.00",
        "tax_rate": "0.16",
        "barcode": "",
        "bin_location": "A-01",
        "cross_references": "",
    }
    data.update(overrides)
    return data


def _upload_dir(tmp_path):
    path = tmp_path / "uploads"
    path.mkdir()
    return path


def test_create_with_images_commits_product_and_file(client, session, tmp_path, monkeypatch):
    upload_dir = _upload_dir(tmp_path)
    monkeypatch.setattr(parts_router, "UPLOAD_DIR", upload_dir)

    res = client.post(
        "/api/parts/with-images",
        data={"payload": json.dumps(_payload())},
        files=[("files", ("pic.png", PNG_BYTES, "image/png"))],
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["id"] > 0
    assert body["image_url"]

    part = session.get(Product, body["id"])
    assert part is not None
    paths = json.loads(part.image_url)
    assert paths == json.loads(body["image_url"])
    assert (upload_dir / Path(paths[0]).name).exists()


def test_create_with_images_rolls_back_when_oem_conflicts(client, session, tmp_path, monkeypatch):
    upload_dir = _upload_dir(tmp_path)
    monkeypatch.setattr(parts_router, "UPLOAD_DIR", upload_dir)

    first = client.post("/api/parts/json", json=_payload())
    assert first.status_code == 200, first.text

    res = client.post(
        "/api/parts/with-images",
        data={"payload": json.dumps(_payload(name="Duplicado"))},
        files=[("files", ("pic.png", PNG_BYTES, "image/png"))],
    )
    assert res.status_code == 409, res.text
    assert list(upload_dir.iterdir()) == []

    session.expire_all()
    matches = session.exec(select(Product).where(Product.oem == "ATOMIC-001")).all()
    assert len(matches) == 1


def test_update_with_images_rolls_back_and_keeps_old_image(client, session, tmp_path, monkeypatch):
    upload_dir = _upload_dir(tmp_path)
    monkeypatch.setattr(parts_router, "UPLOAD_DIR", upload_dir)

    created = client.post(
        "/api/parts/with-images",
        data={"payload": json.dumps(_payload(oem="ATOMIC-UPD"))},
        files=[("files", ("old.png", PNG_BYTES, "image/png"))],
    )
    assert created.status_code == 200, created.text
    created_body = created.json()
    part_id = created_body["id"]
    old_paths = json.loads(created_body["image_url"])
    old_file = upload_dir / Path(old_paths[0]).name
    assert old_file.exists()

    other = client.post(
        "/api/parts/json",
        json=_payload(oem="ATOMIC-OTHER", barcode="DUP-ATOMIC"),
    )
    assert other.status_code == 200, other.text

    update_payload = _payload(
        oem="ATOMIC-UPD",
        name="Producto actualizado",
        barcode="DUP-ATOMIC",
        expected_stock=3,
    )
    res = client.put(
        f"/api/parts/{part_id}/with-images",
        data={
            "payload": json.dumps(update_payload),
            "keep_paths": json.dumps(old_paths),
        },
        files=[("files", ("new.png", PNG_BYTES, "image/png"))],
    )
    assert res.status_code == 409, res.text

    session.expire_all()
    part = session.get(Product, part_id)
    assert part is not None
    assert part.image_url == created_body["image_url"]
    assert old_file.exists()
    assert len(list(upload_dir.iterdir())) == 1


def test_create_with_images_without_files_still_works(client, session):
    res = client.post(
        "/api/parts/with-images",
        data={"payload": json.dumps(_payload(oem="ATOMIC-NOIMG"))},
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["image_url"] == ""
    assert session.get(Product, body["id"]) is not None


def test_update_with_images_keeps_old_and_adds_new(client, session, tmp_path, monkeypatch):
    upload_dir = _upload_dir(tmp_path)
    monkeypatch.setattr(parts_router, "UPLOAD_DIR", upload_dir)

    created = client.post(
        "/api/parts/with-images",
        data={"payload": json.dumps(_payload(oem="ATOMIC-ADD"))},
        files=[("files", ("old.png", PNG_BYTES, "image/png"))],
    )
    assert created.status_code == 200, created.text
    created_body = created.json()
    part_id = created_body["id"]
    old_paths = json.loads(created_body["image_url"])
    old_file = upload_dir / Path(old_paths[0]).name

    res = client.put(
        f"/api/parts/{part_id}/with-images",
        data={
            "payload": json.dumps(_payload(oem="ATOMIC-ADD", name="Con dos imágenes", expected_stock=3)),
            "keep_paths": json.dumps(old_paths),
        },
        files=[("files", ("new.png", PNG_BYTES, "image/png"))],
    )
    assert res.status_code == 200, res.text
    body = res.json()
    paths = json.loads(body["image_url"])
    assert len(paths) == 2
    assert paths[0] == old_paths[0]
    assert old_file.exists()
    assert all((upload_dir / Path(p).name).exists() for p in paths)
