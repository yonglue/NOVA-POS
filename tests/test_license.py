import pytest
import sys
from unittest.mock import patch

import app.license.verifier  # 显式加载子模块，保证 patch 目标存在
from app.license import verify_license_or_skip, LicenseError

def test_verify_license_skip_when_not_frozen():
    """开发/测试环境（非 frozen）应该静默跳过，不报错。"""
    verify_license_or_skip()

def test_verify_license_raises_when_frozen():
    """打包环境（frozen）且校验失败时，必须抛出 LicenseError 阻止启动。"""
    with patch.object(sys, "frozen", True, create=True):
        with patch("app.license.verifier.strict_verify", side_effect=LicenseError("Mock Error")):
            with pytest.raises(LicenseError):
                verify_license_or_skip()
