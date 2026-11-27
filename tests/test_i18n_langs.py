"""i18n 西语生产文案回归测试。

覆盖两层：
1. 单元层：normalize_lang 固定西语、t() 回退链
2. API 层：不同 Accept-Language 下错误提示均保持西语
"""
from sqlmodel import Session

from app.i18n import (DEFAULT_LANG, MESSAGES, SUPPORTED_LANGS, normalize_lang,
                      reset_lang, set_lang, t)
from app.models import Product


# ---------- 单元层 ----------

def test_supported_langs_and_default():
    assert SUPPORTED_LANGS == ("es",)
    assert DEFAULT_LANG == "es"


def test_all_keys_have_three_langs():
    """每个 key 三种语言都必须有非空文案，缺一个就是漏翻。"""
    missing = []
    for key, entry in MESSAGES.items():
        for lang in ("es", "zh", "en"):
            if not entry.get(lang):
                missing.append(f"{key}.{lang}")
    assert not missing, f"缺失翻译: {missing[:10]}（共 {len(missing)} 条）"


def test_normalize_lang_parsing():
    assert normalize_lang("zh-CN") == "es"
    assert normalize_lang("zh-CN,zh;q=0.9,en;q=0.8") == "es"
    assert normalize_lang("en-US,en;q=0.9") == "es"
    assert normalize_lang("es-VE") == "es"
    assert normalize_lang("fr-FR") == "es"
    assert normalize_lang("de,fr;q=0.5") == "es"
    assert normalize_lang("") == "es"
    assert normalize_lang(None) == "es"


def test_t_unsupported_langs_fall_back_to_es():
    for lang in ("zh", "en", "xx"):
        tok = set_lang(lang)
        try:
            assert "Stock insuficiente" in t(
                "INSUFFICIENT_STOCK", part_name="X", available=5
            )
        finally:
            reset_lang(tok)


def test_t_spanish():
    tok = set_lang("es")
    try:
        assert "Stock insuficiente" in t("INSUFFICIENT_STOCK", part_name="X", available=5)
    finally:
        reset_lang(tok)


def test_t_unknown_key_returns_key():
    assert t("NOT_A_REAL_KEY_XYZ") == "NOT_A_REAL_KEY_XYZ"


def test_t_unknown_lang_falls_back_to_es():
    tok = set_lang("xx")  # 不支持的语言
    try:
        assert "Stock insuficiente" in t("INSUFFICIENT_STOCK", part_name="X", available=5)
    finally:
        reset_lang(tok)


# ---------- API 层 ----------

def _mk_part(session: Session, oem: str) -> None:
    session.add(Product(oem=oem, name="i18n", brand="GENERAL", stock=10,
                         price=10.0, cost_price=5.0, tax_rate=0.0))
    session.commit()


def _debt_payload(oem: str) -> dict:
    """挂账给不存在的客户，触发 POS_DEBT_CLIENT_MISSING。"""
    return {
        "client_name": "I18N-NO-SUCH-CLIENT",
        "payment_method": "Fiado",
        "sale_mode": "mayor",
        "bcv_rate": 900.0,
        "items": [{"oem": oem, "name": "i18n", "brand": "GENERAL",
                   "quantity": 1, "price": "10"}],
    }


def test_accept_language_zh_still_returns_spanish(client, session: Session):
    _mk_part(session, "I18N-ZH")
    r = client.post("/api/pos/orders", json=_debt_payload("I18N-ZH"),
                    headers={"Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8"})
    assert r.status_code == 400, r.text
    assert "Cliente a crédito no existe" in r.json().get("detail", ""), r.json()


def test_accept_language_en_still_returns_spanish(client, session: Session):
    _mk_part(session, "I18N-EN")
    r = client.post("/api/pos/orders", json=_debt_payload("I18N-EN"),
                    headers={"Accept-Language": "en-US,en;q=0.9"})
    assert r.status_code == 400, r.text
    assert "Cliente a crédito no existe" in r.json().get("detail", ""), r.json()


def test_accept_language_unsupported_falls_back_to_es(client, session: Session):
    _mk_part(session, "I18N-ES")
    r = client.post("/api/pos/orders", json=_debt_payload("I18N-ES"),
                    headers={"Accept-Language": "fr-FR,de;q=0.5"})
    assert r.status_code == 400, r.text
    assert "Cliente a crédito no existe" in r.json().get("detail", ""), r.json()


def test_accept_language_es_explicit(client, session: Session):
    _mk_part(session, "I18N-ES2")
    r = client.post("/api/pos/orders", json=_debt_payload("I18N-ES2"),
                    headers={"Accept-Language": "es-VE"})
    assert r.status_code == 400, r.text
    assert "Cliente a crédito no existe" in r.json().get("detail", ""), r.json()
