from datetime import datetime

from app.models import Client, ClientPaymentRecord


def test_clients_paginated_sorts_debt_and_returns_last_payment(client, session):
    low = Client(name="Low Debt", client_code="C-LOW", debt=10)
    high = Client(name="High Debt", client_code="C-HIGH", debt=90)
    clean = Client(name="Clean Client", client_code="C-CLEAN", debt=0)
    session.add_all([low, high, clean])
    session.flush()

    session.add(
        ClientPaymentRecord(
            client_id=high.id,
            client_name=high.name,
            amount_usd=5,
            payment_method="CASH",
            timestamp=datetime(2026, 2, 10, 9, 0),
        )
    )
    session.commit()

    res = client.get("/api/clients/paginated?page=1&page_size=20&status=ALL")
    assert res.status_code == 200, res.text
    body = res.json()
    items = body["items"]

    assert [item["client_code"] for item in items[:3]] == ["C-HIGH", "C-LOW", "C-CLEAN"]
    assert items[0]["last_payment_date"] == "2026-02-10"
    assert items[1]["last_payment_date"] is None
    assert body["client_count"] == 3
    assert body["debt_client_count"] == 2
    assert body["clean_client_count"] == 1

    filtered = client.get("/api/clients/paginated?page=1&page_size=20&status=DEBT")
    assert filtered.status_code == 200, filtered.text
    assert filtered.json()["client_count"] == 3
