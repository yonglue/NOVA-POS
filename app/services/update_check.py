"""版本更新检查：查询最新发布版本，告诉前端「有没有新版本、去哪下载」。

默认查询 GitHub Releases（yonglue/NOVA-POS 的最新正式 Release），也支持用环境变量
换成任意返回 JSON 的地址（客户网络访问不了 GitHub 时用）：

- `TK_UPDATE_CHECK_DISABLED=1`           关闭检查（返回 enabled=false，前端不提示）
- `TK_UPDATE_CHECK_TOKEN=...`            GitHub 私有仓库只读令牌（可选）
- `TK_UPDATE_CHECK_URL=https://...`      自定义地址，返回以下任一格式：
  GitHub Release 原始 JSON（tag_name / html_url / published_at）
  或简化 JSON：{"version": "4.12.9", "url": "https://...", "notes": "..."}

只查询、不下载、不自动安装；下载与安装由用户从发布页手动完成。
全程静默失败：网络慢、被墙、超时都只返回 error，不影响业务。
"""
from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

from app import __version__

DEFAULT_FEED_URL = "https://api.github.com/repos/yonglue/NOVA-POS/releases/latest"
REQUEST_TIMEOUT_SECONDS = 4
CACHE_TTL_SECONDS = 10 * 60

_cache: dict = {"key": None, "at": 0.0, "feed": None}


def reset_cache() -> None:
    _cache.update({"key": None, "at": 0.0, "feed": None})


def is_enabled() -> bool:
    return os.getenv("TK_UPDATE_CHECK_DISABLED", "").strip().lower() not in {
        "1", "true", "yes", "on",
    }


def feed_url() -> str:
    return os.getenv("TK_UPDATE_CHECK_URL", "").strip() or DEFAULT_FEED_URL


def parse_version(text: str) -> tuple[int, ...]:
    """'v4.12.8-build.32' → (4, 12, 8)；解析不出来返回 ()。"""
    m = re.search(r"(\d+)\.(\d+)\.(\d+)", str(text or ""))
    if not m:
        return ()
    return tuple(int(part) for part in m.groups())


def is_newer(latest: str, current: str) -> bool:
    latest_t, current_t = parse_version(latest), parse_version(current)
    return bool(latest_t) and bool(current_t) and latest_t > current_t


def _normalize_assets(raw_assets) -> list[dict]:
    """只保留安装器需要的字段（name/url/size），避免把整份 GitHub 资源 JSON 传给前端。"""
    items: list[dict] = []
    for item in raw_assets if isinstance(raw_assets, list) else []:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or "").strip()[:200]
        url = str(item.get("browser_download_url") or item.get("url") or "").strip()
        if not name or not url or not url.startswith(("https://", "http://")):
            continue
        try:
            size = max(int(item.get("size") or 0), 0)
        except (TypeError, ValueError):
            size = 0
        items.append({"name": name, "url": url, "size": size})
    return items[:20]


def parse_feed(data: dict) -> dict:
    """把 GitHub Release 或简化 JSON 统一成同一种结构。"""
    data = data if isinstance(data, dict) else {}
    version = (
        _extract(data.get("version"))
        or _extract(data.get("tag_name"))
        or _extract(data.get("latest_version"))
    )
    return {
        "latest_version": version,
        "release_url": str(data.get("html_url") or data.get("url") or "").strip(),
        "release_name": str(data.get("name") or data.get("title") or "").strip()[:200],
        "published_at": str(data.get("published_at") or "").strip()[:40],
        "notes": str(data.get("notes") or data.get("body") or "").strip()[:1000],
        "assets": _normalize_assets(data.get("assets")),
    }


def _extract(raw) -> str:
    m = re.search(r"(\d+)\.(\d+)\.(\d+)", str(raw or ""))
    return m.group(0) if m else ""


def _default_fetcher(url: str, token: str) -> dict:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "NOVA-POS-UpdateCheck",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT_SECONDS) as resp:
        return json.loads(resp.read(256 * 1024).decode("utf-8", errors="replace"))


def check_for_update(
    current_version: str | None = None,
    *,
    force: bool = False,
    fetcher=None,
    now: float | None = None,
) -> dict:
    current = str(current_version or __version__)
    checked_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    result = {
        "enabled": is_enabled(),
        "current_version": current,
        "latest_version": "",
        "has_update": False,
        "release_url": "",
        "release_name": "",
        "published_at": "",
        "notes": "",
        "assets": [],
        "checked_at": checked_at,
        "cached": False,
        "error": "",
    }
    if not result["enabled"]:
        return result

    url = feed_url()
    now_ts = time.time() if now is None else float(now)
    feed = None
    if not force and _cache["key"] == url and _cache["feed"] and (now_ts - _cache["at"]) < CACHE_TTL_SECONDS:
        feed = _cache["feed"]
        result["cached"] = True
    else:
        try:
            token = os.getenv("TK_UPDATE_CHECK_TOKEN", "").strip() if "api.github.com" in url else ""
            raw = (fetcher or _default_fetcher)(url, token)
            feed = parse_feed(raw)
            if not feed["latest_version"]:
                raise ValueError("feed has no version")
            _cache.update({"key": url, "at": now_ts, "feed": feed})
        except Exception:
            result["error"] = "unavailable"
            return result

    result.update(feed)
    result["has_update"] = is_newer(feed["latest_version"], current)
    return result