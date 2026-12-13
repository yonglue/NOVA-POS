"""NOVA POS License 授权子系统。

设计要点：
- 非打包环境（Mac 开发 / CI / pytest）静默跳过，不干扰 173+ 测试；
- 打包环境（PyInstaller frozen exe）强制校验，无任何 bypass 开关；
- 校验失败 raise LicenseError，由 lifespan 冒泡至 uvicorn，服务拒绝启动。
"""
from __future__ import annotations
import logging
import sys

logger = logging.getLogger("tos.license")

class LicenseError(RuntimeError):
    """License 校验失败。抛出即代表服务不允许启动。"""

def is_frozen() -> bool:
    """是否运行在 PyInstaller 打包环境。"""
    return bool(getattr(sys, "frozen", False))

def verify_license_or_skip() -> None:
    """启动时调用的入口。

    - 非 frozen：直接返回，打 INFO 日志；
    - frozen：委托给 verifier 做严格校验，失败 raise LicenseError。
    """
    if not is_frozen():
        logger.info("未打包环境，跳过 License 校验（开发/测试模式）")
        return
    # 延迟导入，避免测试环境因缺文件而 import 失败
    from app.license.verifier import strict_verify
    strict_verify()  # 失败将 raise LicenseError

__all__ = ["LicenseError", "is_frozen", "verify_license_or_skip"]
