"""Token 版本化与吊销单元测试（不依赖数据库）。"""

from app.security import create_access_token, decode_access_token


def test_default_token_version_is_zero():
    tok = create_access_token("alice", "staff")
    payload = decode_access_token(tok)
    assert payload is not None
    assert payload["tv"] == 0
    assert payload["sub"] == "alice"
    assert payload["role"] == "staff"


def test_custom_token_version_roundtrip():
    tok = create_access_token("bob", "admin", token_version=7)
    payload = decode_access_token(tok)
    assert payload["tv"] == 7


def test_token_version_coerced_to_int():
    tok = create_access_token("carol", "staff", token_version="3")
    payload = decode_access_token(tok)
    assert payload["tv"] == 3
    assert isinstance(payload["tv"], int)


def test_tampered_token_rejected():
    tok = create_access_token("dave", "staff", token_version=1)
    body, sig = tok.split(".")
    assert decode_access_token(f"{body}x.{sig}") is None


def test_expired_token_rejected():
    tok = create_access_token("eve", "staff", ttl_minutes=-1)
    assert decode_access_token(tok) is None


def test_ttl_minutes_kwarg_still_works():
    """兼容性：老调用 create_access_token(u, r, ttl_minutes=5) 不破。"""
    tok = create_access_token("frank", "staff", ttl_minutes=5)
    payload = decode_access_token(tok)
    assert payload is not None
    assert payload["sub"] == "frank"
    assert payload["tv"] == 0
