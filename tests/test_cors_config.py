import pytest

from app.config import validate_cors_origins


def test_exact_http_origins_are_accepted():
    assert validate_cors_origins(
        ["http://localhost:5173", "https://erp.example.com"]
    ) == ["http://localhost:5173", "https://erp.example.com"]


@pytest.mark.parametrize(
    "bad",
    [
        "*",
        "http://*.example.com",
        "https://erp.example.com/app",
        "https://erp.example.com?x=1",
        "ftp://erp.example.com",
        "null",
    ],
)
def test_wildcard_and_non_origin_cors_values_are_rejected(bad):
    with pytest.raises(ValueError):
        validate_cors_origins([bad])
