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
