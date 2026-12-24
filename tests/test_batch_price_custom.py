from app.deps import Actor
from app.models import Product
from app.routers.parts_batch import BatchPricePayload, update_batch_price


def test_custom_prices_only_update_selected_products(session):
    p1 = Product(code="BP-1", name="Uno", price=10.0, cost_price=5.0)
    p2 = Product(code="BP-2", name="Dos", price=20.0, cost_price=8.0)
    session.add(p1)
    session.add(p2)
    session.commit()
    session.refresh(p1)
    session.refresh(p2)

    actor = Actor(username="admin", role="super_admin", permissions=["*"])
    payload = BatchPricePayload(
        custom_prices={str(p1.id): 12.5},
        type="custom",
        value=0,
    )
    result = update_batch_price(payload, session=session, actor=actor)

    assert result["updated"] == 1
    session.refresh(p1)
    session.refresh(p2)
    assert p1.price == 12.5
    assert p2.price == 20.0
