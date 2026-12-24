"""编码归一 helper 和历史 JSON 快照归一规则。"""

from app.services.code_normalize import normalize_brand, normalize_product_code
from scripts.normalize_product_codes import _normalize_json_value


def test_product_code_trims_and_uppercases():
    assert normalize_product_code(" abc ") == "ABC"
    assert normalize_product_code(None) == ""


def test_brand_defaults_to_general():
    assert normalize_brand("marca") == "MARCA"
    assert normalize_brand("") == "GENERAL"


def test_json_snapshot_only_normalizes_code_fields():
    data = [{"code": " abc ", "brand": "Marca", "name": "Martillo", "notes": "texto"}]
    normalized, changed = _normalize_json_value(data)
    assert changed is True
    assert normalized[0]["code"] == "ABC"
    assert normalized[0]["brand"] == "MARCA"
    assert normalized[0]["name"] == "Martillo"
    assert normalized[0]["notes"] == "texto"
