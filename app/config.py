import sys
import os
import secrets
from pathlib import Path
from urllib.parse import urlsplit

# 判断是否为 PyInstaller 打包后的运行环境
if getattr(sys, 'frozen', False):
    # 打包后：数据存在 exe 旁边；assets 由安装器放到 exe 同级（不在 _internal 里），
    # 优先用同级 assets，缺失时再回退到 PyInstaller 的 _MEIPASS（兼容把 assets 打进包的构建）。
    TK_BASE_DIR = Path(sys.executable).parent
    if (TK_BASE_DIR / "assets" / "fonts" / "NotoSans-Regular.ttf").is_file():
        TK_RESOURCE_DIR = TK_BASE_DIR
    else:
        TK_RESOURCE_DIR = Path(sys._MEIPASS)
else:
    # 开发环境：全部在项目根目录
    TK_BASE_DIR = Path(os.getenv('TK_DESKTOP_DATA_DIR', Path(__file__).resolve().parent.parent))
    TK_RESOURCE_DIR = TK_BASE_DIR

BASE_DIR: Path = TK_BASE_DIR


"""集中式配置：所有路径均基于项目根目录的绝对路径，与启动时的工作目录无关。"""


# ──────────────────────────── 路径 ────────────────────────────
# config.py 位于 <项目根>/app/config.py，因此上溯两级即项目根

UPLOAD_DIR: Path = Path(os.getenv("TK_UPLOAD_DIR", str(BASE_DIR / "uploads")))
FONT_PATH: Path = TK_RESOURCE_DIR / "assets" / "fonts" / "NotoSans-Regular.ttf"
FONT_PATH_BOLD: Path = TK_RESOURCE_DIR / "assets" / "fonts" / "NotoSans-Bold.ttf"
BACKUP_DIR: Path = BASE_DIR / "backups"


DOTENV_PATH: Path = BASE_DIR / ".env"


def load_dotenv(path: Path = DOTENV_PATH) -> None:
    """极简 .env 加载器。

    用标准库自解析，避免为了读一个文件而引入 python-dotenv
    （注意：uvicorn 的 --env-file 参数正是依赖 python-dotenv 才能工作）。

    已存在的真实环境变量优先，不会被文件里的值覆盖；
    支持 # 注释、空行、以及值两端的引号。
    """
    if not path.is_file():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


# 必须在下面任何 os.getenv 之前执行：真实环境变量 > .env > 代码默认值
load_dotenv()

# 数据库地址：环境变量优先，缺省回退到本地 SQLite
DATABASE_URL: str = os.getenv("TK_DATABASE_URL", "").strip()
if not DATABASE_URL:
    raise RuntimeError(
        "必须设置环境变量 TK_DATABASE_URL（如 postgresql+psycopg://...）；"
        "SQLite 静默回退已移除，避免部署时误建空库"
    )

# ─────────────────────── 部署形态 ───────────────────────
# local  = 门店本地完整写入端（默认）
# mirror = 云端只读镜像端：不跑迁移/初始化/备份/License，只注册读路由（认证接口除外）
DEPLOY_MODE: str = os.getenv("TK_DEPLOY_MODE", "local").strip().lower()
if DEPLOY_MODE not in {"local", "mirror"}:
    raise ValueError("TK_DEPLOY_MODE 只能是 local 或 mirror")
IS_MIRROR: bool = DEPLOY_MODE == "mirror"

# 镜像端登录、会话、审计走独立库，绝不能被 5 分钟一次的快照覆盖。
AUTH_DATABASE_URL: str = os.getenv("TK_AUTH_DATABASE_URL", "").strip()
if not AUTH_DATABASE_URL:
    AUTH_DATABASE_URL = f"sqlite:///{BASE_DIR / 'instance' / 'auth.db'}"

# 同步状态文件由云端接收脚本原子写入；API 只读它，不从镜像库猜时间。
SYNC_STATE_FILE: Path = Path(
    os.getenv("TK_SYNC_STATE_FILE", str(BASE_DIR / "instance" / "sync_state.json"))
)
MIRROR_STALE_AFTER_MINUTES: int = int(
    os.getenv("TK_MIRROR_STALE_MINUTES", "120")
)
if MIRROR_STALE_AFTER_MINUTES < 1:
    raise ValueError("TK_MIRROR_STALE_MINUTES 必须大于 0")

# ──────────────────────── 运行期常量 ────────────────────────
DEFAULT_BCV_RATE: float = 876.7976
BCV_API_URL: str = "https://ve.dolarapi.com/v1/dolares/oficial"
BCV_SCRAPE_URL: str = "https://www.bcv.org.ve/"
BCV_SCRAPE_TIMEOUT: int = 10
BCV_API_TIMEOUT: int = 2

# 生成报价单后回传给前端的下载地址前缀
PUBLIC_BASE_URL: str = os.getenv("TK_PUBLIC_BASE_URL", "").strip()

def validate_cors_origins(origins: list[str]) -> list[str]:
    """只接受精确 http(s) 来源；拒绝通配符、路径、查询和用户信息。

    main.py 固定使用 allow_credentials=True；此时 ``*`` 不是“方便”，而是
    让任意站点带凭据跨域的风险配置，必须在启动阶段拒绝。
    """
    validated: list[str] = []
    for raw in origins:
        origin = raw.strip().rstrip("/")
        if not origin:
            continue
        if origin == "*" or "*" in origin:
            raise ValueError("TK_CORS_ORIGINS 不允许通配符 '*'；请填写精确前端来源")
        parsed = urlsplit(origin)
        try:
            host = parsed.hostname
            parsed.port  # 触发非法端口校验
        except ValueError as exc:
            raise ValueError(f"TK_CORS_ORIGINS 来源端口非法: {origin}") from exc
        if (
            parsed.scheme not in {"http", "https"}
            or not host
            or parsed.username
            or parsed.password
            or parsed.path not in {"", "/"}
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError(f"TK_CORS_ORIGINS 来源不合法（只允许 http(s)://host[:port]）: {origin}")
        if origin not in validated:
            validated.append(origin)
    return validated


# 允许跨站访问的前端来源（逗号分隔）
# 单独配置以避免 allow_origins=["*"] 与 allow_credentials=True 共存的非法/不安全组合
CORS_ORIGINS: list[str] = validate_cors_origins([
    origin.strip()
    for origin in os.getenv(
        "TK_CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    ).split(",")
    if origin.strip()
])

# ─────────────────────── 安全凭据 ───────────────────────
# 🛡️ 安全加固：废弃所有硬编码弱默认值。如果未显式配置环境变量，系统将自动生成随机高熵密钥。
_rand_jwt = secrets.token_hex(32)
_rand_pin = secrets.token_hex(4).upper()  # 例如 A1B2C3D4
_rand_admin_pass = secrets.token_urlsafe(16)

DEV_JWT_SECRET: str = os.getenv("TK_JWT_SECRET", _rand_jwt)

MASTER_SECURITY_PIN: str = os.getenv("TK_MASTER_PIN", _rand_pin)
DEFAULT_ADMIN_USERNAME: str = os.getenv("TK_ADMIN_USER", "admin")
DEFAULT_ADMIN_PASSWORD: str = os.getenv("TK_ADMIN_PASSWORD", _rand_admin_pass)

ADMIN_PASSWORD_IS_EXPLICIT: bool = "TK_ADMIN_PASSWORD" in os.environ
MASTER_PIN_IS_EXPLICIT: bool = "TK_MASTER_PIN" in os.environ

# 安装器下发的救场账号：密码由安装程序随机生成，写在安装目录 superadmin.txt，
# 不写死在代码或打包物里。为空表示不创建该账号。
SUPERADMIN_USERNAME: str = os.getenv("TK_SUPERADMIN_USER", "superadmin")
SUPERADMIN_PASSWORD: str = os.getenv("TK_SUPERADMIN_PASSWORD", "")

# 严格模式：检测到仍在使用弱默认值就拒绝启动（公网部署建议开启）
# IGTF：委内瑞拉对以 divisa 支付的交易征收 3%。税率可能随 Gaceta 调整，
# 因此用部署配置而不是写死在代码里；只允许 0–20%，避免误配成 300%。
IGTF_RATE: float = float(os.getenv("TK_IGTF_RATE", "0.03"))
if not 0.0 <= IGTF_RATE <= 0.20:
    raise ValueError("TK_IGTF_RATE 必须在 0.00–0.20 之间（0.03 = 3%）")

STRICT_SECURITY: bool = os.getenv("TK_STRICT_SECURITY", "").strip().lower() in (
    "1", "true", "yes", "on",
)

# API 文档（/docs、/redoc、/openapi.json）。严格模式默认关闭，避免公网暴露接口结构；
# 本地开发或受控内网可显式设 TK_ENABLE_API_DOCS=1 打开。
API_DOCS_ENABLED: bool = os.getenv(
    "TK_ENABLE_API_DOCS", "0" if STRICT_SECURITY else "1"
).strip().lower() in ("1", "true", "yes", "on")

# 是否允许 SQLModel.metadata.create_all() 在启动时兜底建表。
# 默认 True（保持现状）；设为 0 后由 Alembic 独立管理表结构。
# SQLite 是否强制外键约束。默认开启；需要临时绕过约束时显式设 TK_SQLITE_FK=0。
# 删除路径应先删子表再删主档，否则会被外键拒绝。
SQLITE_ENFORCE_FK: bool = os.getenv("TK_SQLITE_FK", "1").strip().lower() in (
    "1", "true", "yes", "on",
)


AUTO_CREATE_TABLES: bool = os.getenv("TK_AUTO_CREATE_TABLES", "0").strip().lower() in (
    "1", "true", "yes", "on",
)


# 迁移失败时是否拒绝启动。默认 False（保持 warn 行为）；
# 设为 1，或 AUTO_CREATE_TABLES=0 时，迁移失败将强制 raise。
STRICT_MIGRATION: bool = os.getenv("TK_STRICT_MIGRATION", "").strip().lower() in (
    "1", "true", "yes", "on",
)

# ─────────────────────── JWT 签名密钥 ───────────────────────
# 不再保留可预测的默认密钥：未配置时自动生成一份随机密钥并持久化到
# <项目根>/.jwt_secret（0600，已 gitignore），这样即使运维忘了配环境变量，
# 也不会出现"所有人都知道密钥、可任意伪造令牌"的情况。
JWT_SECRET_FILE: Path = BASE_DIR / ".jwt_secret"


# 已知占位值：显式写成这些等同于没配
_JWT_SECRET_PLACEHOLDERS = frozenset({
    "", "change-me", "changeme", "dev-only-change-me",
    "dev-secret", "your-secret-here", "secret",
})


def _resolve_jwt_secret() -> tuple[str, str]:
    """返回 (密钥, 来源说明)。优先级：环境变量 > 本地密钥文件 > 新生成并落盘。"""
    from_env = os.getenv("TK_JWT_SECRET", "").strip()
    # 只排除已知占位值，其他任何非空值视为运维显式配置
    if from_env and from_env.lower() not in _JWT_SECRET_PLACEHOLDERS:
        return from_env, "环境变量 TK_JWT_SECRET"

    if JWT_SECRET_FILE.is_file():
        saved = JWT_SECRET_FILE.read_text(encoding="utf-8").strip()
        if saved:
            return saved, f"本地密钥文件 {JWT_SECRET_FILE.name}"

    generated = secrets.token_urlsafe(48)
    JWT_SECRET_FILE.write_text(generated + "\n", encoding="utf-8")
    try:
        JWT_SECRET_FILE.chmod(0o600)
    except OSError:
        pass  # Windows 等不支持 POSIX 权限时忽略
    return generated, f"新生成并写入 {JWT_SECRET_FILE.name}（请妥善保管）"


JWT_SECRET: str
JWT_SECRET_SOURCE: str
JWT_SECRET, JWT_SECRET_SOURCE = _resolve_jwt_secret()
# 同步回环境变量，便于其它模块或子进程读取到最终生效值
os.environ["TK_JWT_SECRET"] = JWT_SECRET

# ─────────────────────── 登录防爆破 ───────────────────────
# 滑动窗口 + 锁定：同一 (账号, IP) 在 WINDOW 秒内失败超过 MAX 次，
# 则锁定 LOCKOUT 秒。详细实现见 app/services/ratelimit.py。
LOGIN_MAX_ATTEMPTS: int = int(os.getenv("TK_LOGIN_MAX_ATTEMPTS", "5"))
LOGIN_WINDOW_SECONDS: int = int(os.getenv("TK_LOGIN_WINDOW_SECONDS", "300"))
LOGIN_LOCKOUT_SECONDS: int = int(os.getenv("TK_LOGIN_LOCKOUT_SECONDS", "900"))

# ── 限流后端 ──
# memory = 进程内存（默认，单 worker）；redis = 共享存储（多 worker / 多副本必选）
RATELIMIT_BACKEND: str = os.getenv("TK_RATELIMIT_BACKEND", "memory").strip().lower()
REDIS_URL: str = os.getenv("TK_REDIS_URL", "redis://localhost:6379/0")
RATELIMIT_KEY_PREFIX: str = os.getenv("TK_RATELIMIT_KEY_PREFIX", "tos:rl:")

# 部署在反向代理后面时，客户端 IP 需从 X-Forwarded-For 取；
# 直连暴露时保持 False，否则攻击者可伪造该头绕过限流。
TRUST_PROXY: bool = os.getenv("TK_TRUST_PROXY", "").strip().lower() in (
    "1", "true", "yes", "on",
)

# ───────────────────────── 启动时初始化 ─────────────────────────
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
