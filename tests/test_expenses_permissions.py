from app.deps import Actor, get_current_actor


def test_financial_viewer_cannot_create_expense(client):
    def get_financial_viewer():
        return Actor(
            username="financial_viewer",
            role="staff",
            permissions=["financial:view"],
        )

    client.app.dependency_overrides[get_current_actor] = get_financial_viewer

    response = client.post(
        "/api/expenses",
        json={"category": "Utilities", "amount": 10.0},
    )

    assert response.status_code == 403


def test_salary_category_is_rejected_in_daily_expenses(client):
    def get_financial_manager():
        return Actor(
            username="financial_manager",
            role="manager",
            permissions=["financial:manage"],
        )

    client.app.dependency_overrides[get_current_actor] = get_financial_manager

    for category in ("Nómina", "Salarios", "Sueldo", "工资"):
        response = client.post(
            "/api/expenses",
            json={"category": category, "amount": 10.0, "description": "Prueba"},
        )
        assert response.status_code == 400, response.text
        assert "nómina" in response.json()["detail"].lower()

    response = client.post(
        "/api/expenses",
        json={"category": "Servicios", "amount": 10.0, "description": "Prueba"},
    )
    assert response.status_code == 200, response.text


def test_expenses_filter_by_range_and_paginate(client):
    """财务页兜底按区间逐页拉取，接口必须真的按日期过滤并支持 offset。"""
    for day, amount in (("2026-01-01", 10), ("2026-01-02", 20), ("2026-01-03", 30)):
        created = client.post(
            "/api/expenses",
            json={
                "category": "Servicios",
                "amount": amount,
                "description": f"Paginación {day}",
                "expense_date": day,
            },
        )
        assert created.status_code == 200, created.text

    page1 = client.get(
        "/api/expenses?start_date=2026-01-01&end_date=2026-01-03&limit=1&offset=0"
    )
    page2 = client.get(
        "/api/expenses?start_date=2026-01-01&end_date=2026-01-03&limit=1&offset=1"
    )
    page3 = client.get(
        "/api/expenses?start_date=2026-01-01&end_date=2026-01-03&limit=1&offset=2"
    )
    assert [r.status_code for r in (page1, page2, page3)] == [200, 200, 200]
    assert page1.json()[0]["expense_date"] == "2026-01-03"
    assert page2.json()[0]["expense_date"] == "2026-01-02"
    assert page3.json()[0]["expense_date"] == "2026-01-01"

    outside = client.get(
        "/api/expenses?start_date=2026-01-02&end_date=2026-01-02&limit=500&offset=0"
    )
    assert outside.status_code == 200
    assert [row["expense_date"] for row in outside.json()] == ["2026-01-02"]
