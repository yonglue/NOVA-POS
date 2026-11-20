"""商品搜索：归一化、词前缀匹配、精确优先与自动索引维护。"""

from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.models import Product
from app.services.search import search_products
from app.utils.search_text import build_search_words, query_tokens


def test_build_search_words_splits_digits_and_letters():
    assert build_search_words("Coca Cola Lata 350ml") == "coca cola lata 350 ml"
    assert build_search_words("ABC-12345") == "abc 12345"
    assert build_search_words("Amortiguador  Delantero") == "amortiguador delantero"


def test_query_tokens_drops_accents_and_duplicates():
    assert query_tokens("co la 35ml") == ["co", "la", "35", "ml"]
    assert query_tokens("CÓCA   cola cóca") == ["coca", "cola"]
    assert query_tokens("") == []


def _seed(session: Session):
    session.add(Product(oem="CC-350", name="Coca Cola Lata 350ml", brand="Coca", stock=5))
    session.add(Product(oem="HIL-D", name="Amortiguador Delantero Derecho Hilux 2008", brand="Toyota", stock=2))
    session.add(Product(oem="HIL-I", name="Amortiguador Delantero Izquierdo Hilux 2008", brand="Toyota", stock=0))
    session.commit()


def test_search_words_auto_filled_on_commit(session: Session):
    product = Product(oem="AUTO-1", name="Filtro de Aceite Premium", brand="Bosch")
    session.add(product)
    session.commit()
    session.refresh(product)
    assert product.search_words == "auto 1 filtro de aceite premium bosch"


def test_search_by_abbreviated_prefixes(session: Session):
    _seed(session)

    assert [p.oem for p in search_products(session, "co la 35ml")] == ["CC-350"]
    assert search_products(session, "amor de hi 2008")[0].oem == "HIL-D"
    assert search_products(session, "amo delan hi 2008")[0].oem == "HIL-D"


def test_search_in_stock_ranks_first(session: Session):
    _seed(session)
    rows = search_products(session, "amortiguador delantero hilux 2008")
    assert rows[0].oem == "HIL-D"


def test_search_exact_barcode_wins(session: Session):
    session.add(Product(oem="X-1", name="Producto Genérico", barcode="7591234567890", stock=0))
    session.add(Product(oem="X-2", name="Producto con barcode parecido", barcode="7591234567891", stock=3))
    session.commit()
    rows = search_products(session, "7591234567890")
    assert rows[0].oem == "X-1"


def test_search_api_endpoint(client: TestClient, session: Session):
    _seed(session)
    res = client.get("/api/parts/search", params={"q": "co la 35ml"})
    assert res.status_code == 200, res.text
    payload = res.json()
    assert [row["oem"] for row in payload] == ["CC-350"]


def test_client_search_words_and_endpoint(client: TestClient, session: Session):
    from app.models import Client

    session.add(
        Client(
            name="José Pérez",
            store_name="Bodega La Esquina",
            phone="0412-1234567",
            rif_or_cedula="J-12345678",
            client_code="CLI-045",
        )
    )
    session.add(Client(name="María González", phone="0424-9876543", rif_or_cedula="V-20123456"))
    session.commit()

    row = session.exec(select(Client).where(Client.name == "José Pérez")).one()
    assert "jose" in row.search_words and "12345678" in row.search_words

    # 去横杠、词序无关、只打前缀
    for q in ("jo pe 12345678", "jose perez", "j12345678", "la esq 0412"):
        res = client.get("/api/clients", params={"q": q})
        assert res.status_code == 200, res.text
        names = [item["name"] for item in res.json()]
        assert "José Pérez" in names, f"{q} -> {names}"


def test_supplier_search_endpoint(client: TestClient, session: Session):
    from app.models import Supplier

    session.add(Supplier(name="Distribuidora Central C.A.", contact_person="Luis Rondón", phone="0212-5551234"))
    session.add(Supplier(name="Repuestos del Sur", contact_person="Ana Díaz", phone="0261-4445566"))
    session.commit()

    res = client.get("/api/suppliers", params={"q": "dist central"})
    assert res.status_code == 200, res.text
    names = [item["name"] for item in res.json()]
    assert names == ["Distribuidora Central C.A."]


def test_order_search_matches_number_client_and_items(session: Session):
    from app.models import Order, OrderItem
    from app.services.search import order_search_clauses

    order = Order(
        order_no="A-000123",
        client_name="Bodega La Esquina",
        total_usd=10.0,
        status="COMPLETED",
        operator="admin",
        total_bs=10.0,
        bcv_rate=1.0,
        payment_method="Cash_USD",
    )
    session.add(order)
    session.commit()
    session.add(
        OrderItem(
            order_id=order.id,
            oem="HIL-D",
            name="Amortiguador Delantero Hilux 2008",
            quantity=1,
            price_usd=10.0,
            subtotal_usd=10.0,
        )
    )
    session.commit()

    def hits(query: str) -> list[str]:
        stmt = select(Order).where(*order_search_clauses(Order, OrderItem, query, regexp=False))
        return [row.order_no for row in session.exec(stmt).all()]

    assert hits("a 000123") == ["A-000123"]      # 单号：横杠忽略、数字分段
    assert hits("la esq") == ["A-000123"]        # 客户名：词序无关 + 前缀
    assert hits("amo delan 2008") == ["A-000123"]  # 明细商品名
    assert hits("hil d") == ["A-000123"]         # 明细 OEM
    assert hits("zzz") == []
