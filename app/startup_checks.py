"""启动安全自检。

目标：把"仍在用出厂弱默认值"这件事**显式喊出来**，而不是静默带病上线。

* 默认只告警（不打断开发/Migration 场景）
* 设置 `TK_STRICT_SECURITY=1` 后改为拒绝启动，适合公网部署
"""
import logging

logger = logging.getLogger(__name__)

from app.config import (
    ADMIN_PASSWORD_IS_EXPLICIT,
    DEFAULT_ADMIN_PASSWORD,
    JWT_SECRET_SOURCE,
    MASTER_PIN_IS_EXPLICIT,
    MASTER_SECURITY_PIN,
    STRICT_SECURITY,
)

_BANNER = "=" * 68

# 已知弱默认值。注意：不能从当前配置反推，否则配置成 change-me 时
# “弱值 == 当前值”永远成立，反而检测不出来。
WEAK_MASTER_PINS = {"change-me", "CHANGE_ME", "changeme", "change_me"}
WEAK_ADMIN_PASSWORDS = {"change-me", "CHANGE_ME", "changeme", "change_me"}


def _source_label(is_explicit: bool) -> str:
    return ".env / 环境变量显式设置" if is_explicit else "代码默认值"


def config_warnings() -> list[str]:
    """仅依赖配置（不查库）的弱凭据检查。

    关键：按“实际值”判断，而不是按“是否设置过环境变量”判断。
    否则 `.env` 里显式写 change-me 会被误判为安全。
    """
    warnings: list[str] = []

    if MASTER_SECURITY_PIN in WEAK_MASTER_PINS:
        warnings.append(
            f"管理员密码重置密钥仍是出厂值 "
            f"{MASTER_SECURITY_PIN!r}（来源：{_source_label(MASTER_PIN_IS_EXPLICIT)}）。"
            "任何人拿到它都能把 admin 密码重置掉 → 请设置 TK_MASTER_PIN。"
        )

    if DEFAULT_ADMIN_PASSWORD in WEAK_ADMIN_PASSWORDS:
        warnings.append(
            f"管理员初始密码仍是出厂值 {DEFAULT_ADMIN_PASSWORD!r}"
            f"（来源：{_source_label(ADMIN_PASSWORD_IS_EXPLICIT)}）。"
            "新建库或调用 reset-admin 后会使用该密码 → 请设置 TK_ADMIN_PASSWORD。"
        )

    return warnings


def config_advisories() -> list[str]:
    """不构成启动阻断的部署提示。

    JWT 本地密钥/新生成密钥对**单实例**是安全的；只有多实例共享同一数据库、
    却各自生成不同密钥时才出问题。把它混进“弱默认凭据”会让严格模式误伤正常
    部署，因此只提示、不阻断。多实例部署仍应显式配置 TK_JWT_SECRET。
    """
    advisories: list[str] = []
    if JWT_SECRET_SOURCE.startswith("新生成") or JWT_SECRET_SOURCE.startswith("本地密钥文件"):
        advisories.append(
            f"访问令牌密钥来自 {JWT_SECRET_SOURCE} —— 当前实例自身是安全的；"
            "若未来做多实例/负载均衡，必须共享同一个 TK_JWT_SECRET，否则令牌互相不认。"
        )
    return advisories


def report(warnings: list[str], advisories: list[str] | None = None) -> None:
    """打印自检结果；严格模式只对**弱默认凭据**拒绝启动，部署提示不阻断。"""
    advisories = advisories or []
    if not warnings and not advisories:
        logger.info("🔒 安全自检通过：未检测到弱默认凭据。")
        return

    if warnings:
        lines = [
            _BANNER,
            f"⚠️  安全自检发现 {len(warnings)} 项需要处理：",
            *(f"  {i}. {w}" for i, w in enumerate(warnings, 1)),
            "",
            "  参考：cp .env.example .env 后填入强随机值；",
            "       改管理员密码：.venv/bin/python scripts/set_admin_password.py",
            _BANNER,
        ]
        logger.warning("\n%s", "\n".join(lines))

    if advisories:
        lines = [
            "ℹ️  部署提示（不影响单实例启动）：",
            *(f"  {i}. {a}" for i, a in enumerate(advisories, 1)),
        ]
        logger.info("\n%s", "\n".join(lines))

    if STRICT_SECURITY and warnings:
        raise RuntimeError(
            "TK_STRICT_SECURITY=1 且存在弱默认凭据，已拒绝启动。"
            "请先处理上述告警，或关闭严格模式。"
        )
