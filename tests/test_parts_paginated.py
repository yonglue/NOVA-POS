from sqlmodel import Session
from app.models import Product


def test_parts_paginated(concurrent_client, concurrent_engine):
    with Session(concurrent_engine) as s:
        p1 = Product(code="PAG-001", name="Alpha Bear", brand="B1",
                      category="Tools", stock=10, price=50.0, cost_price=20.0)
        p2 = Product(code="PAG-002", name="Beta Kit", brand="B2",
                      stock=2, price=80.0, cost_price=40.0)
        p3 = Product(code="PAG-003", name="Gamma Cap", brand="B3",
                      stock=50, price=30.0, cost_price=10.0)
        p4 = Product(code="PAG-004", name="Delta Empty", brand="B4",
                      stock=0, price=25.0, cost_price=12.0)
        s.add_all([p1, p2, p3, p4])
        s.commit()

    # 1. 默认分页：3 条
    res = concurrent_client.get("/api/parts/paginated")
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["total"] >= 3

    # 1b. in_stock=true：只留有库存的（stock > 0）
    res = concurrent_client.get("/api/parts/paginated?in_stock=true")
    assert res.status_code == 200
    data = res.json()
    codes = {item["code"] for item in data["items"]}
    assert {"PAG-001", "PAG-002", "PAG-003"} <= codes
    assert "PAG-004" not in codes
    assert data["stats"]["in_stock_count"] >= 3

    # 2. low_stock=true：有库存但 <= 5 的（仅 p2）；售罄的 p4 只在 Agotados
    res = concurrent_client.get("/api/parts/paginated?low_stock=true")
    assert res.status_code == 200
    data = res.json()
    codes = {item["code"] for item in data["items"]}
    assert "PAG-002" in codes
    assert "PAG-004" not in codes
    assert "PAG-001" not in codes
    assert "PAG-003" not in codes
    assert data["stats"]["low_stock_count"] == 1
    assert data["stats"]["out_of_stock_count"] == 1
    assert data["stats"]["in_stock_count"] == 3

    # 2b. out_of_stock=true：只留 stock <= 0 的
    res = concurrent_client.get("/api/parts/paginated?out_of_stock=true")
    assert res.status_code == 200
    data = res.json()
    codes = {item["code"] for item in data["items"]}
    assert codes == {"PAG-004"}
    assert data["stats"]["out_of_stock_count"] >= 1

    # 3. q 搜索：按 编码 模糊匹配
    res = concurrent_client.get("/api/parts/paginated?q=PAG-001")
    assert res.status_code == 200
    data = res.json()
    codes = {item["code"] for item in data["items"]}
    assert "PAG-001" in codes
    assert "PAG-002" not in codes

    # 4. q 按名称搜索：搜 "Alpha"
    res = concurrent_client.get("/api/parts/paginated?q=Alpha")
    assert res.status_code == 200
    data = res.json()
    assert any(item["name"] == "Alpha Bear" for item in data["items"])

    # 5. 分页限制：page_size=1
    res = concurrent_client.get("/api/parts/paginated?page_size=1")
    assert res.status_code == 200
    data = res.json()
    assert len(data["items"]) == 1

    # 6. 分类过滤：返回分类商品总数，供移动端批量调价显示受影响数量
    res = concurrent_client.get("/api/parts/paginated?category=Tools&page_size=1")
    assert res.status_code == 200
    data = res.json()
    assert data["total"] == 1
    assert [item["code"] for item in data["items"]] == ["PAG-001"]
