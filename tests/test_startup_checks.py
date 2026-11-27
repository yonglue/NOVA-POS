import pytest
import app.startup_checks as sc

def test_config_warnings_all(monkeypatch):
    monkeypatch.setattr(sc, "ADMIN_PASSWORD_IS_EXPLICIT", True)
    monkeypatch.setattr(sc, "MASTER_PIN_IS_EXPLICIT", True)
    monkeypatch.setattr(sc, "DEFAULT_ADMIN_PASSWORD", "change-me")
    monkeypatch.setattr(sc, "MASTER_SECURITY_PIN", "change-me")
    monkeypatch.setattr(sc, "JWT_SECRET_SOURCE", "新生成并写入")
    warnings = sc.config_warnings()
    assert len(warnings) == 3
    assert any("TK_ADMIN_PASSWORD" in w for w in warnings)
    assert any("TK_MASTER_PIN" in w for w in warnings)
    assert any("访问令牌密钥" in w for w in warnings)

def test_explicit_weak_value_is_still_flagged(monkeypatch):
    """显式写 .env 也不能把弱默认值洗白。"""
    monkeypatch.setattr(sc, "ADMIN_PASSWORD_IS_EXPLICIT", True)
    monkeypatch.setattr(sc, "MASTER_PIN_IS_EXPLICIT", True)
    monkeypatch.setattr(sc, "DEFAULT_ADMIN_PASSWORD", "change-me")
    monkeypatch.setattr(sc, "MASTER_SECURITY_PIN", "change-me")
    warnings = sc.config_warnings()
    assert any("TK_MASTER_PIN" in w for w in warnings)
    assert any("TK_ADMIN_PASSWORD" in w for w in warnings)

def test_strong_values_pass(monkeypatch):
    monkeypatch.setattr(sc, "DEFAULT_ADMIN_PASSWORD", "X9f!strong-admin-pass")
    monkeypatch.setattr(sc, "MASTER_SECURITY_PIN", "A1B2C3D4E5F6")
    monkeypatch.setattr(sc, "JWT_SECRET_SOURCE", "环境变量")
    assert sc.config_warnings() == []

def test_report_strict_raises(monkeypatch):
    monkeypatch.setattr(sc, "STRICT_SECURITY", True)
    with pytest.raises(RuntimeError, match="拒绝启动"):
        sc.report(["dummy warning"])

def test_report_passes_normal(monkeypatch):
    monkeypatch.setattr(sc, "STRICT_SECURITY", False)
    sc.report(["dummy warning"])
