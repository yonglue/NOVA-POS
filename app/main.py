import logging
import sys
if sys.stdout: sys.stdout.reconfigure(encoding="utf-8")

if not logging.getLogger().handlers:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)
"""FastAPI 应用装配。"""

from contextlib import asynccontextmanager
import os
from pathlib import Path
import mimetypes
from app.config import API_DOCS_ENABLED, AUTO_CREATE_TABLES, STRICT_MIGRATION

from app.routers import backup, categories, units, inventory, master_data_import
from app.services.backup import auto_backup_task
from app.services.housekeeping import cleanup_old_backups
import asyncio

from fastapi import FastAPI, Header, Depends, HTTPException, Request, status
from datetime import date
from fastapi.responses import JSONResponse, FileResponse
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.gzip import GZipMiddleware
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
    IS_MIRROR,
    SUPERADMIN_PASSWORD,
    SUPERADMIN_USERNAME,
    UPLOAD_DIR,
)
from app.mirror import include_router as include_mirror_router
from app.mirror import is_mirror_path_allowed
from app.paths import setup_marker
from app.database import get_session, init_db
from app.auth_database import get_auth_session
from app.db_migrate import make_alembic_config, upgrade_to_head
from app.deps import get_current_actor, has_permission
from app.models import AdminUser, Product
from app.routers import (
    accounting,
    audit_logs,
    auth,
    branches as branches_router,
    staff_stores as staff_stores_router,
    store_prices as store_prices_router,
    stock_transfers as stock_transfers_router,
    consolidated_reports as consolidated_reports_router,
    capabilities as capabilities_router,
    clients,
    exports,
    fiscal,
    mobile_payments,
    parts,
    pos,
    devices as devices_router,
    purchase_orders,
    quotations,
    reports,
    report_center,
    report_exports,
    transactions,
    settings,
    aging,
    license as license_router,
    payment_methods as payment_methods_router,
)
from app.security import hash_password, verify_password
from app.startup_checks import config_advisories, config_warnings, report
from app.services import license_state
from app.routers import employees
from app.routers import expenses
from app.routers import payroll
from app.routers import printer
from app.routers import print_templates
from app.routers import system as system_router


# 出厂重建标记：`db_data clear --scope hard` 后写这个文件。
# 存在时启动不再按 .env 自动建管理员，让首次 Setup 真正出现；Setup 成功后由接口删除。
# 打包后 instance/ 在 exe 同级，不能按 __file__ 推算（那是 _internal）。
SETUP_REQUIRED_MARKER = setup_marker()


def bootstrap() -> None:
    from alembic.config import Config
    from alembic import command
    """建表 + 首次启动的账号与演示数据播种 + 安全自检。"""

    from app import plugins  # noqa: F401  触发所有插件注册
    plugins.install_models()

    try:
        logger.info("⏳ 正在检查并应用数据库迁移 (Alembic)...")
        # 兼容 PyInstaller 打包后的路径
        if getattr(sys, 'frozen', False):
            base_dir = sys._MEIPASS
        else:
            base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            
        alembic_cfg = make_alembic_config(base_dir)
        upgrade_to_head(alembic_cfg, database.engine)
        logger.info("数据库迁移检查完成。")
    except Exception as e:
        logger.error(f"数据库迁移执行失败: {e}")
        if not AUTO_CREATE_TABLES or STRICT_MIGRATION:
            raise RuntimeError(
                f"Alembic 迁移失败，且当前不允许静默兜底"
                f"（TK_AUTO_CREATE_TABLES={AUTO_CREATE_TABLES}, "
                f"TK_STRICT_MIGRATION={STRICT_MIGRATION}）。"
                f"请先修复迁移，再启动应用。原始错误: {e}"
            ) from e
        logger.warning("⚠️  继续启动，依赖 create_all 兜底。生产环境请勿如此。")

    init_db()

    # 老库升级后自动重建历史核销明细；失败不阻塞启动，但必须留日志。
    try:
        from app.services.aging import backfill_allocations
        with Session(database.engine) as session:
            result = backfill_allocations(session)
        if result.get("created"):
            logger.info(f"✅ 已重建应收应付核销明细 {result['created']} 行")
    except Exception as exc:
        logger.warning(f"⚠️  应收应付核销明细重建失败，将在下次启动重试: {exc}")

    logger.info(f"🎯 数据库: {database.engine.url.render_as_string(hide_password=True)}")

    warnings = config_warnings()
    advisories = config_advisories()

    with Session(database.engine) as session:
        # 安装器随机下发的救场账号。只在缺失时创建，已存在不覆盖——
        # 否则用户在界面改过密码后，每次重启都会被打回 .env 的旧密码。
        if SUPERADMIN_PASSWORD:
            rescue_user = session.exec(
                select(AdminUser).where(AdminUser.username == SUPERADMIN_USERNAME)
            ).first()
            if rescue_user is None:
                session.add(
                    AdminUser(
                        username=SUPERADMIN_USERNAME,
                        password_hash=hash_password(SUPERADMIN_PASSWORD),
                        role="super_admin",
                    )
                )
                session.commit()
                logger.info(
                    f"🔑 已创建救场账号 {SUPERADMIN_USERNAME!r}（随机密码见安装目录 superadmin.txt）；"
                    "客户端首次打开仍会进入 Setup，由客户设置自己的账号。"
                )

        admin_user = session.exec(
            select(AdminUser).where(AdminUser.username == DEFAULT_ADMIN_USERNAME)
        ).first()

        if admin_user is None:
            any_admin = session.exec(select(AdminUser)).first()
            if any_admin is None and SETUP_REQUIRED_MARKER.exists():
                logger.info(
                    "🔐 检测到出厂重建标记：跳过按 .env 自动建管理员，"
                    "请在浏览器完成首次 Setup。"
                )
            elif (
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
                logger.info(f"已按 .env 创建超级管理员 {DEFAULT_ADMIN_USERNAME!r}。")

    cleanup_old_backups(retention_days=30)
    report(warnings, advisories)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 镜像端：不跑迁移、不建表、不初始化管理员、不启动备份、不校验 License。
    # 业务库由同步脚本整库替换，启动阶段绝不能被本地初始化逻辑写入。
    if IS_MIRROR:
        from app.auth_database import ensure_mirror_owner, init_auth_db

        init_auth_db()
        owner = ensure_mirror_owner()
        # 业务库刚随快照切库；把门店新建/改密的员工同步到独立 auth 库。
        # 同步失败不能阻止只读服务启动，但必须留下明确日志。
        try:
            from app.mirror_auth_sync import sync_accounts_from_business_db

            stats = sync_accounts_from_business_db(owner_username=owner)
            logger.info(f"☁️ 云端镜像模式启动：readonly=true，老板账号={owner}，账号同步={stats}")
        except Exception as exc:
            logger.warning(f"⚠️ 云端镜像账号同步失败（服务继续启动）：{exc}")
            traceback.print_exc()
        yield
        return

    # 有 License：过期可启动为只读；缺失则自动进入 30 天试用；签名错误/机器码不符仍 fail-fast。
    license_state.initialize()
    bootstrap()

    backup_task = asyncio.create_task(auto_backup_task())
    try:
        yield
    finally:
        backup_task.cancel()


app = FastAPI(
    title="NOVA POS API",
    version=__version__,
    lifespan=lifespan,
    docs_url="/docs" if API_DOCS_ENABLED else None,
    redoc_url="/redoc" if API_DOCS_ENABLED else None,
    openapi_url="/openapi.json" if API_DOCS_ENABLED else None,
)

if not API_DOCS_ENABLED:
    @app.get("/docs", include_in_schema=False)
    @app.get("/redoc", include_in_schema=False)
    @app.get("/openapi.json", include_in_schema=False)
    async def api_docs_disabled():
        return JSONResponse(status_code=404, content={"detail": "Not Found"})


@app.middleware("http")
async def bind_terminal_identity(request: Request, call_next):
    """把设备号/终端号绑定到请求上下文，班次服务据此按终端隔离钱箱。

    设备解析要查 pos_device，但中间件不能依赖 FastAPI 的 get_session；
    这里用 app.state.device_session_factory（测试会替换成测试库引擎）。
    没有 X-Device-Id 的旧客户端完全不查库，继续走 X-Terminal-Id。
    """
    from app import terminal as terminal_ctx
    from app.services import devices as device_service
    from app.services.config_service import get_cash_control_mode
    from app.database import engine
    from sqlmodel import Session

    raw_device = request.headers.get("x-device-id")
    raw_terminal = request.headers.get("x-terminal-id")
    raw_label = request.headers.get("x-terminal-label")
    resolution = None
    cash_mode = "strict"
    if raw_device:
        factory = getattr(request.app.state, "device_session_factory", None)
        try:
            session = factory() if factory else Session(engine)
            try:
                resolution = device_service.resolve_identity(
                    session,
                    device_id=raw_device,
                    terminal_id=raw_terminal,
                    label=raw_label,
                    install_id=request.headers.get("x-install-id"),
                    terminal_override=request.headers.get("x-terminal-override") == "1",
                )
                # 极简模式不因设备未绑定拦截；模式读取失败回退 strict。
                cash_mode = get_cash_control_mode(session)
            finally:
                session.close()
        except Exception:
            # 迁移未完成/临时数据库错误时退回旧终端头，不能把整站打成 500。
            resolution = None
            cash_mode = "strict"

    if resolution is None:
        terminal_ctx.set_terminal(raw_terminal, raw_label)
        terminal_ctx.set_cash_control_mode("strict")
        return await call_next(request)

    terminal_ctx.set_terminal(
        resolution["terminal_id"],
        resolution["label"],
        device_id=resolution["device_id"],
        device_status=resolution["status"],
        device_register_code=resolution["register_code"],
        override=resolution["override"],
    )
    terminal_ctx.set_cash_control_mode(cash_mode)

    path = request.url.path
    allowed = path == "/api/pos/device/enroll" or path.startswith("/api/pos/devices")
    if cash_mode != "simple" and resolution["block_code"] and path.startswith("/api/pos/") and not allowed:
        return JSONResponse(
            status_code=403,
            content={
                "detail": {
                    "code": resolution["block_code"],
                    "message": device_service.block_message(resolution["status"]),
                }
            },
        )
    return await call_next(request)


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

@app.middleware("http")
async def catch_exceptions_middleware(request: Request, call_next):
    try:
        return await call_next(request)
    except Exception:
        logger.exception("=== 后端捕获到未处理异常 ===")
        headers = {}
        origin = request.headers.get("origin")
        if origin and origin in CORS_ORIGINS:
            headers["Access-Control-Allow-Origin"] = origin
            headers["Access-Control-Allow-Credentials"] = "true"
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": t("INTERNAL_ERROR"), "code": "INTERNAL_ERROR"},
            headers=headers,
        )

@app.middleware("http")
async def security_headers(request: Request, call_next):
    """给页面和 API 补基础安全响应头。

    CSP 只作用于非 API 的 HTML/资源；打印代理是固定本机 ws 地址，单独放行。
    """
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault(
        "Permissions-Policy", "camera=(), microphone=(), geolocation=()"
    )
    if request.url.scheme == "https" or request.headers.get("x-forwarded-proto") == "https":
        response.headers.setdefault(
            "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
        )
    if not request.url.path.startswith("/api/"):
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; "
            "img-src 'self' data: blob: http: https:; "
            "style-src 'self' 'unsafe-inline'; "
            "script-src 'self'; "
            "font-src 'self' data:; "
            "connect-src 'self' ws://127.0.0.1:8899 ws://localhost:8899; "
            "frame-src 'self' blob:; "
            "object-src 'none'; base-uri 'self'; form-action 'self'; "
            "frame-ancestors 'self'; worker-src 'self' blob:",
        )
    return response

# 前端来源白名单由 TK_CORS_ORIGINS 控制
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
# 桌面前端静态资源与 JSON 响应统一 gzip，弱网下首开懒加载弹层和接口明显更快
app.add_middleware(GZipMiddleware, minimum_size=1024)

# ====== 镜像端只读闸门 ======
@app.middleware("http")
async def mirror_read_only_guard(request: Request, call_next):
    """镜像端连未注册的写路径也返回 JSON 404，避免落到 SPA 首页。"""
    if not IS_MIRROR:
        return await call_next(request)
    path = request.url.path
    if path.startswith("/api/") and not is_mirror_path_allowed(path, request.method):
        return JSONResponse(
            status_code=404,
            content={
                "detail": "Not Found",
                "code": "MIRROR_READ_ONLY",
                "message": "El espejo en la nube es de solo lectura.",
            },
        )
    return await call_next(request)


# ====== License 到期只读闸门 ======
READ_ONLY_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
READ_ONLY_ALLOWLIST = {
    "/api/auth/login",
    "/api/auth/logout",
    "/api/auth/password",
    "/api/auth/reset-admin",  # 忘记密码是恢复入口，只读期也必须可用
    "/api/license/activate",
    "/api/backup/trigger",  # 备份是数据安全动作，不算业务写入
}


@app.middleware("http")
async def license_read_only_guard(request: Request, call_next):
    path = request.url.path
    if (
        request.method in READ_ONLY_METHODS
        and path.startswith("/api/")
        and path not in READ_ONLY_ALLOWLIST
        and license_state.is_read_only()
    ):
        return JSONResponse(
            status_code=423,
            content={
                "detail": "LICENSE_READ_ONLY",
                "code": "LICENSE_READ_ONLY",
                "message": "La licencia venció. El sistema está en modo de solo lectura.",
            },
        )
    return await call_next(request)


@app.middleware("http")
async def generic_products_path_alias(request: Request, call_next):
    """通用命名别名：/api/products 与历史路径 /api/parts 等价。

    只改 ASGI 的 path/raw_path，路由表、权限矩阵与 OpenAPI 完全不变；
    旧路径继续可用，外部集成迁移期间不会断。
    """
    path = request.scope.get("path", "")
    if path == "/api/products" or path.startswith("/api/products/"):
        rewritten = "/api/parts" + path[len("/api/products"):]
        request.scope["path"] = rewritten
        request.scope["raw_path"] = rewritten.encode()
    return await call_next(request)


@app.middleware("http")
async def sensitive_api_no_store(request: Request, call_next):
    """所有 API 响应禁止浏览器缓存，避免共享设备/离线缓存跨账号残留敏感数据。"""
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store, private"
        response.headers["Pragma"] = "no-cache"
    return response

# 确保上传目录存在
os.makedirs(UPLOAD_DIR, exist_ok=True)

# 商品图片需要能被 <img> 直接加载，保持公开；PDF/备份等文档必须带 Bearer token。
PUBLIC_UPLOAD_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}

# 已知敏感 PDF：光有登录态不够，必须拥有对应业务权限。
SENSITIVE_UPLOAD_PERMISSIONS = (
    ("payslip80", ("payroll:view",)),
    ("payslip", ("payroll:view",)),
    ("payroll", ("payroll:view",)),
    ("quotation", ("quotations:export",)),
    ("order", ("sales:history_all",)),
    ("cierre_diario", ("shift:report", "shift:manage")),
    ("cierre_z", ("shift:report", "shift:manage")),
    ("flujo_z", ("shift:report", "shift:manage")),
    ("resumen_caja", ("shift:report", "shift:manage")),
    ("supplier_payment", ("procurement:pay",)),
)


def _required_upload_permissions(filename: str) -> tuple[str, ...] | None:
    """返回访问该非图片文件所需权限；未知前缀返回 None（默认拒绝）。"""
    stem = Path(filename).stem.lower()
    for prefix, permissions in SENSITIVE_UPLOAD_PERMISSIONS:
        if stem == prefix or stem.startswith(f"{prefix}_"):
            return permissions
    return None


@app.get("/uploads/{filename}")
def serve_upload(
    filename: str,
    authorization: str = Header(default=""),
    session: Session = Depends(get_session),
    auth_session: Session | None = Depends(get_auth_session),
):
    """上传文件读取：图片公开，其余（PDF/压缩包等）必须登录后访问。"""
    if not filename or Path(filename).name != filename:
        raise HTTPException(status_code=404, detail="Not Found")
    extension = Path(filename).suffix.lower()
    if extension not in PUBLIC_UPLOAD_EXTENSIONS:
        actor = get_current_actor(
            authorization=authorization,
            session=session,
            auth_session=auth_session,
        )
        required = _required_upload_permissions(filename)
        if not required:
            # 默认拒绝：未登记前缀的非图片文件不因“已登录”就放行。
            raise HTTPException(status_code=403, detail="FORBIDDEN_UPLOAD")
        if not any(has_permission(actor, permission) for permission in required):
            raise HTTPException(status_code=403, detail="FORBIDDEN_UPLOAD")
        # resumen_caja_<shift_id>.pdf 还包含收银班次的现金汇总；仅有功能权限
        # 不够，必须按 can_read_shift 的 owner/数据范围规则再校验一次。
        stem = Path(filename).stem.lower()
        if stem.startswith("resumen_caja_"):
            raw_shift_id = stem[len("resumen_caja_"):]
            if not raw_shift_id.isdigit():
                raise HTTPException(status_code=404, detail="Not Found")
            from app.models import CashRegisterSession
            from app.services.pos_shift_view import can_read_shift

            record = session.get(CashRegisterSession, int(raw_shift_id))
            if record is None:
                raise HTTPException(status_code=404, detail="Not Found")
            if not can_read_shift(actor, record):
                raise HTTPException(status_code=403, detail="FORBIDDEN_UPLOAD")

    upload_root = Path(UPLOAD_DIR).resolve()
    file_path = (upload_root / filename).resolve()
    if file_path.parent != upload_root or not file_path.is_file():
        raise HTTPException(status_code=404, detail="Not Found")

    media_type = mimetypes.guess_type(file_path.name)[0] or "application/octet-stream"
    response = FileResponse(file_path, media_type=media_type)
    if extension not in PUBLIC_UPLOAD_EXTENSIONS:
        response.headers["Cache-Control"] = "no-store, private"
        response.headers["Pragma"] = "no-cache"
    return response

# 路由注册
include_mirror_router(app, parts.router)
include_mirror_router(app, inventory.router)
include_mirror_router(app, categories.router)
include_mirror_router(app, payment_methods_router.router)
include_mirror_router(app, payment_methods_router.pos_router)
include_mirror_router(app, units.router)
include_mirror_router(app, clients.router)
include_mirror_router(app, mobile_payments.router)
include_mirror_router(app, transactions.router)
include_mirror_router(app, quotations.router)
include_mirror_router(app, reports.router)
include_mirror_router(app, report_center.router)
include_mirror_router(app, report_exports.router)
include_mirror_router(app, accounting.router)
include_mirror_router(app, exports.router)
include_mirror_router(app, master_data_import.router)
include_mirror_router(app, auth.router)
include_mirror_router(app, audit_logs.router)
include_mirror_router(app, purchase_orders.router)
include_mirror_router(app, devices_router.router)
include_mirror_router(app, branches_router.router)
include_mirror_router(app, staff_stores_router.router)
include_mirror_router(app, store_prices_router.router)
include_mirror_router(app, stock_transfers_router.router)
include_mirror_router(app, consolidated_reports_router.router)
include_mirror_router(app, pos.router)
include_mirror_router(app, fiscal.router)
include_mirror_router(app, settings.router)
include_mirror_router(app, employees.router)
include_mirror_router(app, expenses.router)
include_mirror_router(app, payroll.router)
include_mirror_router(app, backup.router)
include_mirror_router(app, printer.router)
include_mirror_router(app, print_templates.router)
include_mirror_router(app, system_router.router)
include_mirror_router(app, aging.router)
include_mirror_router(app, license_router.router)
include_mirror_router(app, capabilities_router.router)

# 🌟 插件路由挂载（放在核心路由之后）
from app import plugins as _plugin_registry
if not IS_MIRROR:
    _plugin_registry.install_routes(app)


@app.get("/api/health")
def read_root():
    return {"message": "NOVA POS API is running", "version": __version__}


# ====== 🌟 Phase 2.1 语言上下文中间件 ======
from app.i18n import normalize_lang, set_lang, reset_lang, t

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


def _safe_spa_file(full_path: str, root_dir: str | Path | None = None) -> Path | None:
    """只允许读取 frontend_dist 内的真实文件，编码后的 ../ 或前导 / 一律拒绝。"""
    root = Path(root_dir or frontend_dist).resolve()
    try:
        candidate = (root / full_path.lstrip("/")).resolve()
    except (OSError, ValueError):
        return None
    if candidate.is_relative_to(root) and candidate.is_file():
        return candidate
    return None


if os.path.exists(os.path.join(frontend_dist, "assets")):
    app.mount("/assets", StaticFiles(directory=os.path.join(frontend_dist, "assets")), name="assets")

    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str):
        normalized = full_path.lstrip("/")
        if normalized.startswith("api/") or normalized.startswith("uploads/"):
            # 未注册的 API 路径必须真 404；返回 200+JSON 会被前端当成 PDF 打开
            raise HTTPException(status_code=404, detail="Not Found")

        file_path = _safe_spa_file(full_path)
        if file_path is not None:
            return FileResponse(file_path)
            
        return FileResponse(
            os.path.join(frontend_dist, "index.html"),
            # 升级后 index.html 必须重新拉取，否则浏览器会继续用缓存里的旧入口，
            # 指向已经被 InstallDelete 清掉的旧 hash 资源，页面直接白屏或跑旧版本。
            headers={"Cache-Control": "no-store, must-revalidate"},
        )


import uvicorn
import multiprocessing

if __name__ == '__main__':
    multiprocessing.freeze_support()
    uvicorn.run(app, host="0.0.0.0", port=8000)
