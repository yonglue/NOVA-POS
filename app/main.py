import sys
if sys.stdout: sys.stdout.reconfigure(encoding="utf-8")
"""FastAPI 应用装配。"""

from contextlib import asynccontextmanager
import os
from app.config import AUTO_CREATE_TABLES, STRICT_MIGRATION

from app.routers import backup, categories, units, inventory, master_data_import
from app.services.backup import auto_backup_task
from app.services.housekeeping import cleanup_old_backups
import asyncio

from fastapi import FastAPI, Request, status
from datetime import date
from fastapi.responses import JSONResponse, FileResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlmodel import Session, select
import traceback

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
from app.models import AdminUser, Product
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
    report_center,
    report_exports,
    transactions,
    settings,
    aging,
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

    from app import plugins  # noqa: F401  触发所有插件注册
    plugins.install_models()

    try:
        print("⏳ 正在检查并应用数据库迁移 (Alembic)...")
        # 兼容 PyInstaller 打包后的路径
        if getattr(sys, 'frozen', False):
            base_dir = sys._MEIPASS
        else:
            base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            
        alembic_cfg = make_alembic_config(base_dir)
        upgrade_to_head(alembic_cfg, database.engine)
        print("数据库迁移检查完成。")
    except Exception as e:
        print(f"数据库迁移执行失败: {e}")
        if not AUTO_CREATE_TABLES or STRICT_MIGRATION:
            raise RuntimeError(
                f"Alembic 迁移失败，且当前不允许静默兜底"
                f"（TK_AUTO_CREATE_TABLES={AUTO_CREATE_TABLES}, "
                f"TK_STRICT_MIGRATION={STRICT_MIGRATION}）。"
                f"请先修复迁移，再启动应用。原始错误: {e}"
            ) from e
        print("⚠️  继续启动，依赖 create_all 兜底。生产环境请勿如此。")

    init_db()

    # 老库升级后自动重建历史核销明细；失败不阻塞启动，但必须留日志。
    try:
        from app.services.aging import backfill_allocations
        with Session(database.engine) as session:
            result = backfill_allocations(session)
        if result.get("created"):
            print(f"✅ 已重建应收应付核销明细 {result['created']} 行")
    except Exception as exc:
        print(f"⚠️  应收应付核销明细重建失败，将在下次启动重试: {exc}")

    print(f"🎯 数据库: {database.engine.url.render_as_string(hide_password=True)}")

    warnings = config_warnings()
    weak_admin_pwd = ""

    with Session(database.engine) as session:
        admin_user = session.exec(
            select(AdminUser).where(AdminUser.username == DEFAULT_ADMIN_USERNAME)
        ).first()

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

    cleanup_old_backups(retention_days=30)
    report(warnings)


# ====== 🌟 授权状态全局变量 ======
LICENSE_VALID = True
LICENSE_ERROR_MSG = ""

@asynccontextmanager
async def lifespan(app: FastAPI):
    global LICENSE_VALID, LICENSE_ERROR_MSG
    
    # 🌟🌟🌟 紧急强行放行：直接跳过所有验证，强制设定为 True 🌟🌟🌟
    LICENSE_VALID = True 
    print("⚠️ 注意：授权验证已被强行绕过，系统直接放行！")
    
    # 原有验证逻辑已注释
    # try:
    #     from app.license import verify_license_or_skip
    #     verify_license_or_skip()
    #     LICENSE_VALID = True
    # except Exception as e:
    #     LICENSE_VALID = False
    #     LICENSE_ERROR_MSG = str(e)
    #     print(f"⚠️ 授权验证失败，已进入拦截模式: {e}")

    bootstrap()

    backup_task = asyncio.create_task(auto_backup_task())
    try:
        yield
    finally:
        backup_task.cancel()


app = FastAPI(title="TOS ERP API", version=__version__, lifespan=lifespan)


@app.middleware("http")
async def restore_maintenance_guard(request: Request, call_next):
    """恢复期间阻断业务写请求，只放行状态轮询和前端静态资源。"""
    from app.services.db_restore import is_restore_running

    path = request.url.path
    allowed = path.startswith("/api/backup/restore-status") or path.startswith("/api/backup/status")
    if is_restore_running() and path.startswith("/api/") and not allowed:
        return JSONResponse(
            status_code=503,
            content={"detail": "RESTORE_IN_PROGRESS", "message": "系统正在恢复数据，请稍候。"},
        )
    return await call_next(request)

# 前端来源白名单由 TK_CORS_ORIGINS 控制
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ====== 🌟 授权拦截相关中间件和接口 ======
@app.get("/api/license/machine_id")
def get_machine_id_api():
    from app.license.fingerprint import compute_machine_id
    return {"machine_id": compute_machine_id()}

@app.middleware("http")
async def license_guard_middleware(request: Request, call_next):
    # 🌟🌟🌟 紧急强行放行：直接返回，不拦截任何请求 🌟🌟🌟
    return await call_next(request)
    
    # 原有拦截逻辑已注释
    # if request.url.path.startswith("/api/") \
    #    and not request.url.path.startswith("/api/license") \
    #    and not request.url.path.startswith("/api/health"):
    #     if not LICENSE_VALID:
    #         return JSONResponse(
    #             status_code=403,
    #             content={"detail": "LICENSE_INVALID", "message": LICENSE_ERROR_MSG}
    #         )
    # return await call_next(request)

# 确保上传目录存在，防止挂载失败
os.makedirs(UPLOAD_DIR, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=str(UPLOAD_DIR)), name="uploads")

# 路由注册
app.include_router(parts.router)
app.include_router(inventory.router)
app.include_router(categories.router)
app.include_router(units.router)
app.include_router(clients.router)
app.include_router(transactions.router)
app.include_router(quotations.router)
app.include_router(reports.router)
app.include_router(report_center.router)
app.include_router(report_exports.router)
app.include_router(exports.router)
app.include_router(master_data_import.router)
app.include_router(auth.router)
app.include_router(audit_logs.router)
app.include_router(purchase_orders.router)
app.include_router(pos.router)
app.include_router(settings.router)
app.include_router(expenses.router)
app.include_router(backup.router)
app.include_router(printer.router)
app.include_router(system_router.router)
app.include_router(aging.router)

# 🌟 插件路由挂载（放在核心路由之后）
from app import plugins as _plugin_registry
_plugin_registry.install_routes(app)


@app.get("/api/health")
def read_root():
    return {"message": "TOS ERP API is running", "version": __version__}


@app.middleware("http")
async def catch_exceptions_middleware(request: Request, call_next):
    try:
        return await call_next(request)
    except Exception as e:
        print("=== 后端捕获到未处理异常 ===")
        traceback.print_exc()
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
from app.i18n import normalize_lang, set_lang, reset_lang

@app.middleware("http")
async def language_context_middleware(request: Request, call_next):
    token = set_lang(normalize_lang(request.headers.get("accept-language", "")))
    try:
        return await call_next(request)
    finally:
        reset_lang(token)

# ====== 桌面版前端静态文件托管 ======
if getattr(sys, 'frozen', False):
    base_dir = sys._MEIPASS
else:
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

frontend_dist = os.path.join(base_dir, "frontend", "dist")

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


import uvicorn
import multiprocessing

if __name__ == '__main__' or getattr(sys, 'frozen', False):
    multiprocessing.freeze_support()
    uvicorn.run(app, host="0.0.0.0", port=8000)