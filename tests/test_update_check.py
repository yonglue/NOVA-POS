"""版本更新检查：解析、比较、缓存、失败静默与禁用开关。"""
from __future__ import annotations

import pytest

from app import __version__
from app.services import update_check as uc


@pytest.fixture(autouse=True)
def _reset(monkeypatch):
    uc.reset_cache()
    monkeypatch.delenv("TK_UPDATE_CHECK_DISABLED", raising=False)
    monkeypatch.delenv("TK_UPDATE_CHECK_URL", raising=False)
    monkeypatch.delenv("TK_UPDATE_CHECK_TOKEN", raising=False)
    yield
    uc.reset_cache()


def test_parse_version_handles_prefix_and_build_suffix():
    assert uc.parse_version("v4.12.8-build.32") == (4, 12, 8)
    assert uc.parse_version("4.13.0") == (4, 13, 0)
    assert uc.parse_version("") == ()
    assert uc.is_newer("4.12.10", "4.12.9") is True
    assert uc.is_newer("4.12.8", "4.12.8") is False
    assert uc.is_newer("4.12.8-build.99", "4.12.8") is False
    assert uc.is_newer("", "4.12.8") is False


def test_parse_feed_supports_github_release_payload():
    feed = uc.parse_feed({
        "tag_name": "v4.13.0-build.7",
        "name": "NOVA POS 4.13.0 build 7",
        "html_url": "https://github.com/yonglue/NOVA-POS/releases/tag/v4.13.0-build.7",
        "published_at": "2026-12-27T00:00:00Z",
        "body": "notas",
    })
    assert feed["latest_version"] == "4.13.0"
    assert feed["release_url"].endswith("v4.13.0-build.7")
    assert feed["release_name"].startswith("NOVA POS 4.13.0")
    assert feed["published_at"] == "2026-12-27T00:00:00Z"


def test_parse_feed_supports_simple_feed_payload():
    feed = uc.parse_feed({
        "version": "v4.14.1",
        "url": "https://example.com/nova/NovaPOS_Setup_4.14.1.exe",
        "notes": "fixes",
    })
    assert feed["latest_version"] == "4.14.1"
    assert feed["release_url"].endswith("NovaPOS_Setup_4.14.1.exe")
    assert feed["notes"] == "fixes"


def test_check_reports_newer_release_and_caches():
    calls = []

    def fetcher(url, token):
        calls.append((url, token))
        return {"tag_name": "v9.9.9", "html_url": "https://example.com/r"}

    first = uc.check_for_update("4.12.8", fetcher=fetcher, now=1000)
    assert first["has_update"] is True
    assert first["latest_version"] == "9.9.9"
    assert first["release_url"] == "https://example.com/r"
    assert first["cached"] is False
    assert first["error"] == ""

    # 10 分钟内第二次走缓存，不再发请求
    second = uc.check_for_update("4.12.8", fetcher=fetcher, now=1000 + 60)
    assert second["cached"] is True
    assert len(calls) == 1

    # force 强制刷新
    third = uc.check_for_update("4.12.8", force=True, fetcher=fetcher, now=1000 + 61)
    assert third["cached"] is False
    assert len(calls) == 2


def test_same_version_is_not_an_update():
    result = uc.check_for_update(
        "4.12.8",
        fetcher=lambda url, token: {"tag_name": "v4.12.8-build.32", "html_url": "https://x"},
    )
    assert result["has_update"] is False
    assert result["latest_version"] == "4.12.8"


def test_fetch_failure_is_silent_and_not_cached():
    calls = []

    def boom(url, token):
        calls.append(1)
        raise OSError("network unreachable")

    res = uc.check_for_update("4.12.8", fetcher=boom, now=100)
    assert res["enabled"] is True
    assert res["has_update"] is False
    assert res["error"] == "unavailable"
    assert res["latest_version"] == ""

    uc.check_for_update("4.12.8", fetcher=boom, now=101)
    assert len(calls) == 2  # 失败不缓存，下次还会重试


def test_bad_feed_counts_as_unavailable():
    res = uc.check_for_update("4.12.8", fetcher=lambda url, token: {"foo": "bar"})
    assert res["error"] == "unavailable"


def test_disabled_by_env_never_fetches(monkeypatch):
    monkeypatch.setenv("TK_UPDATE_CHECK_DISABLED", "1")

    def fail(url, token):
        raise AssertionError("should not fetch when disabled")

    res = uc.check_for_update("4.12.8", fetcher=fail)
    assert res["enabled"] is False
    assert res["has_update"] is False
    assert res["error"] == ""


def test_custom_feed_url_is_used_and_token_only_sent_to_github(monkeypatch):
    seen = []

    def fetcher(url, token):
        seen.append((url, token))
        return {"version": "4.13.0", "url": "https://mirror.example/nova"}

    monkeypatch.setenv("TK_UPDATE_CHECK_URL", "https://mirror.example/latest.json")
    monkeypatch.setenv("TK_UPDATE_CHECK_TOKEN", "ghp_secret")
    res = uc.check_for_update("4.12.8", fetcher=fetcher)
    assert res["has_update"] is True
    assert res["release_url"] == "https://mirror.example/nova"
    assert seen == [("https://mirror.example/latest.json", "")]

    uc.reset_cache()
    monkeypatch.delenv("TK_UPDATE_CHECK_URL", raising=False)
    uc.check_for_update(__version__, fetcher=fetcher)
    assert seen[-1] == (uc.DEFAULT_FEED_URL, "ghp_secret")


def test_endpoint_returns_service_payload(client, monkeypatch):
    monkeypatch.setattr(
        uc,
        "check_for_update",
        lambda force=False: {
            "enabled": True, "current_version": __version__, "latest_version": "4.13.0",
            "has_update": True, "release_url": "https://example.com/r", "release_name": "",
            "published_at": "", "notes": "", "checked_at": "2026-12-27T00:00:00+00:00",
            "cached": False, "error": "",
        },
    )
    res = client.get("/api/system/update-check?force=true")
    assert res.status_code == 200
    body = res.json()
    assert body["has_update"] is True
    assert body["latest_version"] == "4.13.0"