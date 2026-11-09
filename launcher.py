"""TOS ERP - 自包含桌面窗口入口。

- 启动 uvicorn 到 daemon 线程
- 等待 8000 就绪
- 打开 pywebview 独立窗口（无浏览器地址栏）
- 关窗 = 程序退出
"""
import os
import sys
import logging
import threading
import time
from pathlib import Path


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
    try:
        import tkinter as tk
        from tkinter import messagebox
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror("TOS ERP 启动失败", msg)
        root.destroy()
    except Exception:
        pass


def main():
    base_dir = _get_base_dir()
    os.chdir(base_dir)
    log_file = _setup_logging(base_dir)
    logger = logging.getLogger("tos.launcher")
    logger.info("=" * 60)
    logger.info("TOS ERP 启动 (frozen=%s, base=%s)",
                getattr(sys, "frozen", False), base_dir)

    HOST, PORT = "127.0.0.1", 8000

    t = threading.Thread(target=_start_uvicorn, args=(HOST, PORT, log_file), daemon=True)
    t.start()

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
    webview.create_window(
        "TOS ERP - Punto de Venta",
        f"http://{HOST}:{PORT}",
        width=1440, height=900, min_size=(1024, 700), resizable=True,
    )
    webview.start()
    logger.info("窗口已关闭，退出")
    os._exit(0)


if __name__ == "__main__":
    main()
