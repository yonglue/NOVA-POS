from decimal import Decimal
import json

import pytest
from fastapi import HTTPException

from app.services.purchase_receiving_math import parse_po_items


def test_parse_po_items_calculates_and_normalizes():
    raw = json.dumps([
        {"code": " ab-01 ", "name": "", "brand": "marca", "quantity": "2.5", "unit_price": "10.00"},
        {"code": "CD-02", "name": "Filtro", "quantity": "3", "unit_price": "3.333"},
    ])
    items, total = parse_po_items(raw)
    assert len(items) == 2
    assert items[0]["code"] == "AB-01"
    assert items[0]["name"] == "AB-01"
    assert items[0]["quantity"] == Decimal("2.5000")
    assert items[0]["line_total"] == 25.00
    assert items[1]["line_total"] == 10.00
    assert total == Decimal("35.00")


def test_parse_po_items_invalid_json():
    with pytest.raises(HTTPException) as exc:
        parse_po_items("{not-json")
    assert exc.value.status_code == 500


@pytest.mark.parametrize(
    "row",
    [
        {"code": "", "quantity": 1, "unit_price": 5},
        {"code": "A1", "quantity": "abc", "unit_price": 5},
        {"code": "A1", "quantity": 0, "unit_price": 5},
        {"code": "A1", "quantity": 1, "unit_price": -1},
    ],
)
def test_parse_po_items_rejects_invalid_rows(row):
    with pytest.raises(HTTPException) as exc:
        parse_po_items(json.dumps([row]))
    assert exc.value.status_code == 400
