from decimal import Decimal

from app.services.doc_pdf import _qty_label


def _item(**overrides):
    data = {
        "unit_label": "Bulto",
        "base_unit_label": "Unidad",
        "base_quantity": 12,
        "is_packaging": True,
    }
    data.update(overrides)
    return data


def test_packaging_qty_label_only_shows_sold_unit():
    assert _qty_label(_item(), Decimal("1")) == "1 Bulto"


def test_base_qty_label_shows_base_unit():
    assert (
        _qty_label(
            _item(unit_label="Unidad", base_unit_label="Unidad", is_packaging=False),
            Decimal("12"),
        )
        == "12 Unidad"
    )