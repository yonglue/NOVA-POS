"""NOVA POS - 自包含桌面窗口入口。

- 启动 uvicorn 到 daemon 线程
- 等待 8000 就绪
- 打开 pywebview 独立窗口（无浏览器地址栏）
- 关窗 = 程序退出
"""
import os
import sys
if sys.stdout is None:
    sys.stdout = open(os.devnull, 'w', encoding='utf-8')
if sys.stderr is None:
    sys.stderr = open(os.devnull, 'w', encoding='utf-8')
import logging
import threading
import time
from pathlib import Path

from desktop_lock import build_js as _build_lock_js
from desktop_lock import load_config as _load_lock_config


def _get_base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent


def _setup_logging(base_dir: Path) -> Path:
    log_dir = base_dir / "logs"
    try:
        log_dir.mkdir(parents=True, exist_ok=True)
    except OSError:
        import tempfile
        log_dir = Path(tempfile.gettempdir()) / "TOS-ERP-logs"
        log_dir.mkdir(parents=True, exist_ok=True)

    log_file = log_dir / "backend.log"
    fmt = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    logging.basicConfig(
        level=logging.INFO,
        format=fmt,
        handlers=[logging.FileHandler(log_file, encoding="utf-8")],
    )
    return log_file


def _start_uvicorn(host: str, port: int, log_file: Path):
    import uvicorn
    from app.main import app as fastapi_app
    uvicorn.run(
        fastapi_app, host=host, port=port,
        log_config=None, access_log=False,
    )


def _wait_server_ready(host: str, port: int, timeout: int = 60) -> bool:
    import urllib.request
    url = f"http://{host}:{port}/api/health"
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2) as resp:
                if resp.status == 200:
                    return True
        except Exception:
            pass
        time.sleep(0.5)
    return False


def _show_error(msg: str):
    """不依赖 tkinter（spec excludes 中已排除）。"""
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(0, msg, "NOVA POS - Error", 0x10)
            return
        except Exception:
            pass
    print(f"[TOS ERP] {msg}", file=sys.stderr)


def _resolve_bind_host() -> str:
    return os.getenv("TK_BIND_HOST", "").strip() or "0.0.0.0"


def _resolve_port() -> int:
    raw = os.getenv("TK_PORT", "").strip()
    if not raw:
        return 8000
    try:
        return int(raw)
    except ValueError:
        return 8000


def _bootstrap(service_mode: bool):
    base_dir = _get_base_dir()
    os.chdir(base_dir)
    log_file = _setup_logging(base_dir)
    logger = logging.getLogger("tos.launcher")
    logger.info("=" * 60)
    logger.info(
        "NOVA POS 启动 (mode=%s, frozen=%s, base=%s)",
        "service" if service_mode else "desktop",
        getattr(sys, "frozen", False),
        base_dir,
    )
    return base_dir, log_file, logger


def main_service():
    """无界面服务模式：仅跑 uvicorn（供 NSSM 使用）。"""
    _base_dir, log_file, logger = _bootstrap(service_mode=True)
    host = _resolve_bind_host()
    port = _resolve_port()
    logger.info("服务模式绑定 %s:%s", host, port)
    _start_uvicorn(host, port, log_file)


def main():
    _base_dir, log_file, logger = _bootstrap(service_mode=False)

    HOST, PORT = "127.0.0.1", 8000

    # 如果端口已经有后台服务在跑（比如安装器注册的 Windows 服务），直接跳过启动
    started_local = False
    if _wait_server_ready(HOST, PORT, timeout=2):
        logger.info("检测到后台服务已在运行，跳过内置启动。")
    else:
        t = threading.Thread(target=_start_uvicorn, args=(HOST, PORT, log_file), daemon=True)
        t.start()
        started_local = True

    logger.info("等待后端就绪...")
    if not _wait_server_ready(HOST, PORT, timeout=60):
        _show_error(
            f"后台服务 60 秒内未就绪。\n\n"
            f"可能原因：\n"
            f"  1. License 无效或已过期\n"
            f"  2. PostgreSQL 未运行\n"
            f"  3. 端口 8000 被占用\n\n"
            f"请查看日志：{log_file}"
        )
        sys.exit(1)

    logger.info("后端就绪，正在打开窗口...")
    import webview

    lock = _load_lock_config(_base_dir)
    if lock.get("block_devtools"):
        # pywebview 5.x：devtools 与远程调试端口都在这个全局设置里
        webview.settings["OPEN_DEVTOOLS_IN_DEBUG"] = False
        webview.settings["REMOTE_DEBUGGING_PORT"] = None

    # 前端"退出软件"走这里：只销毁窗口，不停后端服务
    _holders = {}

    class _DesktopBridge:
        def quit_app(self):
            logger.info("收到前端退出软件请求，只关窗口")
            win = _holders.get("window")
            try:
                if win is not None:
                    win.destroy()
            except Exception as exc:
                logger.warning("关闭窗口失败: %s", exc)
            return True

    window = webview.create_window(
        "NOVA POS - Punto de Venta",
        f"http://{HOST}:{PORT}",
        width=1440, height=900, min_size=(1024, 700), resizable=True,
        js_api=_DesktopBridge(),
    )

    _holders["window"] = window

    lock_js = _build_lock_js(lock)
    if lock_js:
        def _apply_lock():
            try:
                window.evaluate_js(lock_js)
                logger.info("桌面锁定脚本已注入")
            except Exception as exc:
                logger.warning("桌面锁定脚本注入失败: %s", exc)

        window.events.loaded += _apply_lock

    webview.start(debug=False)

    if started_local:
        # 服务是本进程起的：窗口关掉后继续托管 uvicorn，做到"只关窗口不停服务"。
        # 再次双击 exe 会探测到 8000 已就绪，直接接管已有服务开窗，不会再起一个。
        logger.info("窗口已关闭；本进程继续托管后端服务，服务不会中断")
        while True:
            time.sleep(3600)

    logger.info("窗口已关闭；后端由独立服务托管，本进程退出")
    os._exit(0)



def init_database():
    import psycopg
    from psycopg import sql
    from app.config import DATABASE_URL
    import urllib.parse
    import logging
    from pathlib import Path

    base_dir = _get_base_dir()
    log_dir = base_dir / "logs"
    log_dir.mkdir(exist_ok=True)
    log_file = log_dir / "init_db.log"

    logging.basicConfig(filename=log_file, level=logging.INFO, format='%(asctime)s %(message)s')

    def log_print(msg):
        print(msg)
        logging.info(msg)

    pg_pass = os.environ.get("PG_SUPER_PASS")
    if not pg_pass:
        log_print("[ERROR] PG_SUPER_PASS not provided.")
        sys.exit(1)

    parsed = urllib.parse.urlparse(DATABASE_URL)
    db_pass = urllib.parse.unquote(parsed.password or "")
    db_name = parsed.path.lstrip("/")
    db_user = parsed.username

    try:
        log_print(f"[INFO] Connecting to PG to create user {db_user} and db {db_name}")
        conn = psycopg.connect(host="localhost", port=5432, user="postgres", password=pg_pass, autocommit=True)
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM pg_roles WHERE rolname=%s", (db_user,))
            if not cur.fetchone():
                cur.execute(
                    sql.SQL("CREATE USER {} WITH PASSWORD {}").format(
                        sql.Identifier(db_user), sql.Literal(db_pass)
                    )
                )
            else:
                cur.execute(
                    sql.SQL("ALTER USER {} WITH PASSWORD {}").format(
                        sql.Identifier(db_user), sql.Literal(db_pass)
                    )
                )

            cur.execute("SELECT 1 FROM pg_database WHERE datname=%s", (db_name,))
            if not cur.fetchone():
                cur.execute(
                    sql.SQL("CREATE DATABASE {} OWNER {} ENCODING 'UTF8'").format(
                        sql.Identifier(db_name), sql.Identifier(db_user)
                    )
                )

            cur.execute(
                sql.SQL("GRANT ALL PRIVILEGES ON DATABASE {} TO {}").format(
                    sql.Identifier(db_name), sql.Identifier(db_user)
                )
            )
        log_print("[OK] Database initialized successfully via Python.")
    except Exception as e:
        log_print(f"[ERROR] DB init failed: {e}")
        sys.exit(1)

if __name__ == "__main__":
    if "--init-db" in sys.argv:
        init_database()
    elif "--service" in sys.argv:
        main_service()
    else:
        main()
