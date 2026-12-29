"""BCV / 官方汇率获取。"""
import logging

logger = logging.getLogger(__name__)
import re
from decimal import Decimal, ROUND_HALF_UP
import requests
from bs4 import BeautifulSoup
from curl_cffi import requests as crequests
from app.config import (
    BCV_API_TIMEOUT, BCV_API_URL, BCV_SCRAPE_TIMEOUT, BCV_SCRAPE_URL, DEFAULT_BCV_RATE,
)

def _rate4(value) -> float:
    """BCV 官网给到 8 位小数；业务统一保留 4 位，四舍五入。"""
    return float(Decimal(str(value)).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP))

def fetch_official_rate() -> float | None:
    """官方官网优先；失败再试 dolarapi；都失败返回 None。"""
    # 1) 先抓 bcv.org.ve 本体，避免 dolarapi 的旧值/缓存值覆盖官网。
    try:
        scraped = scrape_bcv_rate()
        if scraped.get("source") != "Fallback Cache":
            parsed = _rate4(scraped.get("rate") or 0)
            if parsed > 0:
                return parsed
    except Exception as e:
        logger.warning(f"BCV 官网抓取异常: {e}")

    # 2) 官网抓不到才退回 dolarapi（它可能只有 2 位，仅作兜底）。
    try:
        res = requests.get(BCV_API_URL, timeout=BCV_API_TIMEOUT)
        if res.status_code == 200:
            value = res.json().get("promedio")
            if value is not None:
                parsed = _rate4(value)
                if parsed > 0:
                    return parsed
    except Exception as e:
        logger.warning(f"官方汇率接口异常: {e}")
    return None


def get_official_rate(default: float = DEFAULT_BCV_RATE) -> float:
    """兼容旧调用：拿不到真实值时返回 default（仅用于非计价场景）。"""
    value = fetch_official_rate()
    return _rate4(default) if value is None else value


def scrape_bcv_rate() -> dict:
    """实时抓取 BCV 官网汇率。"""
    try:
        response = crequests.get(
            BCV_SCRAPE_URL, timeout=BCV_SCRAPE_TIMEOUT, impersonate="chrome110", verify=False,
        )
        if response.status_code == 200:
            soup = BeautifulSoup(response.text, "html.parser")
            usd_div = soup.find("div", id="dolar")
            if usd_div:
                strong_tag = usd_div.find("strong")
                if strong_tag:
                    rate_text = strong_tag.text.strip().replace(",", ".")
                    return {
                        "rate": _rate4(rate_text), # 🌟 保留 4 位小数
                        "source": "BCV Live Official (curl_cffi)",
                    }
            match = re.search(r"USD.*?([0-9]+[.,][0-9]+)", response.text)
            if match:
                return {
                    "rate": _rate4(match.group(1).replace(",", ".")), # 🌟 保留 4 位小数
                    "source": "BCV Regex Match",
                }
    except Exception as e:
        logger.warning(f"BCV 自动抓取异常: {e}")
    return {"rate": _rate4(DEFAULT_BCV_RATE), "source": "Fallback Cache"}