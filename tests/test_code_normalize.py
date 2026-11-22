"""编码归一 helper 和历史 JSON 快照归一规则。"""

from app.services.code_normalize import normalize_brand, normalize_product_code
from scripts.normalize_product_codes import _normalize_json_value


def test_product_code_trims_and_uppercases():
    assert normalize_product_code(" abc ") == "ABC"
    assert normalize_product_code(None) == ""


def test_brand_defaults_to_general():
    assert normalize_brand("toyota") == "TOYOTA"
    assert normalize_brand("") == "GENERAL"


def test_json_snapshot_only_normalizes_code_fields():
    data = [{"oem": " abc ", "brand": "Toyota", "name": "Martillo", "notes": "texto"}]
    normalized, changed = _normalize_json_value(data)
    assert changed is True
    assert normalized[0]["oem"] == "ABC"
    assert normalized[0]["brand"] == "TOYOTA"
    assert normalized[0]["name"] == "Martillo"
    assert normalized[0]["notes"] == "texto"
