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
