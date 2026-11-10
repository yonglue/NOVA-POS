import sys
if sys.stdout: sys.stdout.reconfigure(encoding="utf-8")
"""FastAPI 应用装配。

重构要点：
* 原先 `@app.on_event("startup")` 注册了两遍，现在合并为唯一一个 lifespan 处理器。
* 建表统一走 `init_db()`。
* 原先模块内先后创建了两个引擎并互相覆盖，现在只从 `app.database` 取唯一引擎。
* 🌟 引入 Alembic，自动处理数据库迁移。
"""

from contextlib import asynccontextmanager
import os  # 🌟 引入 os 用于路径处理
from app.config import AUTO_CREATE_TABLES, STRICT_MIGRATION

from app.routers import backup  # 🌟 导入备份路由
from app.services.backup import auto_backup_task  # 🌟 导入自动备份定时任务
from app.services.housekeeping import cleanup_old_backups
import asyncio # 如果没导入的话

from fastapi import FastAPI, Request
from datetime import date
from fastapi.responses import JSONResponse, FileResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlmodel import Session, select

# 🌟 引入 Alembic 的配置和命令模块

from app import __version__
from app import database
from app.config import (
    ADMIN_PASSWORD_IS_EXPLICIT,
    CORS_ORIGINS,
    DEFAULT_ADMIN_PASSWORD,
    DEFAULT_ADMIN_USERNAME,
    UPLOAD_DIR,
)
from app.database import init_db
from app.db_migrate import make_alembic_config, upgrade_to_head
from app.models import AdminUser, AutoPart
from app.routers import (
    audit_logs,
    auth,
    clients,
    exports,
    parts,
    pos,
    purchase_orders,
    quotations,
    reports,
    transactions,
    settings,
)
from app.security import hash_password, verify_password
from app.startup_checks import config_warnings, report
from app.routers import expenses
from app.routers import printer
from app.routers import system as system_router





def bootstrap() -> None:
    from alembic.config import Config
    from alembic import command
    """建表 + 首次启动的账号与演示数据播种 + 安全自检。"""

    # 🌟 插件模型注册：必须在 Alembic 之前完成，保证 autogenerate 能看到插件表
    from app import plugins  # noqa: F401  触发所有插件注册
    plugins.install_models()

    # 🌟 核心修改 1：自动执行 Alembic 迁移
    """建表 + 首次启动的账号与演示数据播种 + 安全自检。"""
    
    # 🌟 核心修改 1：自动执行 Alembic 迁移
    try:
        print("⏳ 正在检查并应用数据库迁移 (Alembic)...")
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        alembic_cfg = make_alembic_config(base_dir)
        upgrade_to_head(alembic_cfg, database.engine)
        print("数据库迁移检查完成。")
    except Exception as e:
        print(f"数据库迁移执行失败: {e}")
        # 无 create_all 兜底，或显式要求严格 → 必须拒绝启动，防止带着残缺 schema 上线
        if not AUTO_CREATE_TABLES or STRICT_MIGRATION:
            raise RuntimeError(
                f"Alembic 迁移失败，且当前不允许静默兜底"
                f"（TK_AUTO_CREATE_TABLES={AUTO_CREATE_TABLES}, "
                f"TK_STRICT_MIGRATION={STRICT_MIGRATION}）。"
                f"请先修复迁移，再启动应用。原始错误: {e}"
            ) from e
        print("⚠️  继续启动，依赖 create_all 兜底。生产环境请勿如此。")

    # 兜底建表（如果 Alembic 还没接管，或者全新数据库）
    init_db()
    print(f"🎯 数据库: {database.engine.url.render_as_string(hide_password=True)}")

    warnings = config_warnings()
    weak_admin_pwd = ""

    with Session(database.engine) as session:
        admin_user = session.exec(
            select(AdminUser).where(AdminUser.username == DEFAULT_ADMIN_USERNAME)
        ).first()

        # 首启：无任何管理员且 .env 显式配置 TK_ADMIN_PASSWORD → 按 .env 创建 super_admin
        # （安装器写入的密码此前被静默丢弃，见扫描报告 P0-8）
        if admin_user is None:
            any_admin = session.exec(select(AdminUser)).first()
            if (
                any_admin is None
                and ADMIN_PASSWORD_IS_EXPLICIT
                and DEFAULT_ADMIN_PASSWORD
            ):
                admin_user = AdminUser(
                    username=DEFAULT_ADMIN_USERNAME,
                    password_hash=hash_password(DEFAULT_ADMIN_PASSWORD),
                    role="super_admin",
                )
                session.add(admin_user)
                session.commit()
                print(f"已按 .env 创建超级管理员 {DEFAULT_ADMIN_USERNAME!r}。")

        if admin_user is not None:
            if (
                ADMIN_PASSWORD_IS_EXPLICIT
                and DEFAULT_ADMIN_PASSWORD != weak_admin_pwd
                and verify_password(weak_admin_pwd, admin_user.password_hash)
            ):
                admin_user.password_hash = hash_password(DEFAULT_ADMIN_PASSWORD)
                session.add(admin_user)
                session.commit()
                print("管理员密码已从出厂默认值替换为 TK_ADMIN_PASSWORD 所设的值。")

            if verify_password(weak_admin_pwd, admin_user.password_hash):
                warnings.append(
                    f"管理员账号 {DEFAULT_ADMIN_USERNAME!r} 仍在使用出厂默认密码 {weak_admin_pwd!r}。"
                    "请在 .env 设置 TK_ADMIN_PASSWORD 后重启，或执行 "
                    ".venv/bin/python scripts/set_admin_password.py"
                )

    # 🌟 每次启动时，自动清理一次旧备份
    cleanup_old_backups(retention_days=30)
    
    report(warnings)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 启动强校验（非 frozen 环境自动跳过）
    from app.license import verify_license_or_skip
    verify_license_or_skip()

    bootstrap()
    backup_task = asyncio.create_task(auto_backup_task())

    # License 心跳（非 frozen 环境返回 None）
    from app.license.heartbeat import start_heartbeat
    heartbeat_task = start_heartbeat()

    try:
        yield
    finally:
        backup_task.cancel()
        if heartbeat_task is not None:
            heartbeat_task.cancel()


app = FastAPI(title="TOS ERP API", version=__version__, lifespan=lifespan)

# 前端来源白名单由 TK_CORS_ORIGINS 控制
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 确保上传目录存在，防止挂载失败
os.makedirs(UPLOAD_DIR, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=str(UPLOAD_DIR)), name="uploads")

# 路由注册
app.include_router(parts.router)
app.include_router(clients.router)
app.include_router(transactions.router)
app.include_router(quotations.router)
app.include_router(reports.router)
app.include_router(exports.router)
app.include_router(auth.router)
app.include_router(audit_logs.router)
app.include_router(purchase_orders.router)
app.include_router(pos.router)
app.include_router(settings.router)
app.include_router(expenses.router)
app.include_router(backup.router)
app.include_router(printer.router)  # 🌟 注册备份路由
app.include_router(system_router.router)

# 🌟 插件路由挂载（放在核心路由之后）
from app import plugins as _plugin_registry
_plugin_registry.install_routes(app)
  # 🌟 注册备份路由



@app.get("/api/health")
def read_root():
    return {"message": "TOS ERP API is running", "version": __version__}



from fastapi import Request, status
import traceback


@app.middleware("http")
async def catch_exceptions_middleware(request: Request, call_next):
    try:
        return await call_next(request)
    except Exception as e:
        # 打印完整的报错堆栈到后端终端
        print("=== 后端捕获到未处理异常 ===")
        traceback.print_exc()
        # 只对白名单 origin 回显 CORS 头，避免 "*" + credentials 的非法组合
        headers = {}
        origin = request.headers.get("origin")
        if origin and origin in CORS_ORIGINS:
            headers["Access-Control-Allow-Origin"] = origin
            headers["Access-Control-Allow-Credentials"] = "true"
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": str(e)},
            headers=headers,
        )

# ====== 🌟 Phase 2.1 语言上下文中间件 ======
# 从 Accept-Language 头解析语言，注入 ContextVar。
# 所有路由通过 app.i18n.t(key, ...) 获取三语文本。
# 注册在最后 → 最外层中间件 → 请求时最先执行 → 保证 lang 在 handler 前设置。
from app.i18n import normalize_lang, set_lang, reset_lang

@app.middleware("http")
async def language_context_middleware(request: Request, call_next):
    token = set_lang(normalize_lang(request.headers.get("accept-language", "")))
    try:
        return await call_next(request)
    finally:
        reset_lang(token)

# ====== 桌面版前端静态文件托管 ======
frontend_dist = os.path.join(os.path.dirname(os.path.dirname(__file__)), "frontend", "dist")
if os.path.exists(os.path.join(frontend_dist, "assets")):
    app.mount("/assets", StaticFiles(directory=os.path.join(frontend_dist, "assets")), name="assets")

    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str):
        if full_path.startswith("api/") or full_path.startswith("uploads/"):
            return {"error": "Not Found"}
        file_path = os.path.join(frontend_dist, full_path)
        if os.path.exists(file_path) and os.path.isfile(file_path):
            return FileResponse(file_path)
        return FileResponse(os.path.join(frontend_dist, "index.html"))
