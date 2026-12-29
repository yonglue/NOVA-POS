"""多门店 P2：门店抬头覆盖与分店单号前缀。"""

from types import SimpleNamespace

from sqlalchemy import create_engine
from sqlmodel import Session

from app.models import OrderNumberCounter
from app.services.doc_pdf import company_from_settings
from app.services.numbering import make_order_no
from app.services.store_header import apply_store_header, store_company_overrides


def _settings():
    return SimpleNamespace(
        company_name="Casa Matriz C.A.",
        rif="J-10000000-0",
        address="Av. Principal, Caracas",
        phone="0212-1111111",
        issuer_phone="0414-1111111",
        email="hola@casa.com",
        logo_url="/logo-global.png",
    )


def _store(**kw):
    data = dict(
        name="Sucursal Valencia",
        rif="J-20000000-1",
        address="Av. Bolívar, Valencia",
        phone="0241-2222222",
        logo="/logo-valencia.png",
    )
    data.update(kw)
    return SimpleNamespace(**data)


def test_store_header_overrides_global_settings():
    company = company_from_settings(_settings(), store=_store())
    assert company["name"] == "Sucursal Valencia"
    assert company["rif"] == "J-20000000-1"
    assert "Valencia" in company["meta"]
    assert company["logo_url"] == "/logo-valencia.png"


def test_store_header_falls_back_to_settings_when_fields_blank():
    store = _store(rif="", phone="", logo="")
    company = company_from_settings(_settings(), store=store)
    assert company["rif"] == "J-10000000-0"
    assert company["phone"] == "0212-1111111"
    assert company["logo_url"] == "/logo-global.png"
    assert apply_store_header({"x": 1}, _settings(), None) == {"x": 1}
    assert store_company_overrides(_settings(), None)["name"] == "Casa Matriz C.A."


def test_order_no_per_store_prefix_keeps_default_store_legacy():
    engine = create_engine("sqlite://")
    OrderNumberCounter.metadata.create_all(engine, tables=[OrderNumberCounter.__table__])
    with Session(engine) as session:
        assert make_order_no(session, "detal", "pos", False) == "D-00001"
        assert make_order_no(session, "detal", "pos", False, store_code="S01") == "D-00002"
        assert make_order_no(session, "detal", "pos", False, store_code="S02") == "D-S02-00001"
        assert make_order_no(session, "mayor", "mayor", False, store_code="S02") == "M-S02-00001"
        assert make_order_no(session, None, "fiscal", True, store_code="S02") == "FAC-S02-00001"
        assert make_order_no(session, None, "fiscal", True) == "FAC-00001"
