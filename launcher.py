"""TOS ERP 打包后入口。"""
import os
import sys
import logging
from pathlib import Path

# 🚨 关键：强行把 exe 旁边和 _internal 目录加进 sys.path
if getattr(sys, "frozen", False):
    exe_dir = Path(sys.executable).parent
    internal_dir = exe_dir / "_internal"
    sys.path.insert(0, str(exe_dir))
    sys.path.insert(0, str(internal_dir))

import uvicorn
from app.main import app as fastapi_app

os.environ['PYTHONUTF8'] = '1'
os.environ['PYTHONIOENCODING'] = 'utf-8'

def _setup_logging() -> Path:
    from app.config import BASE_DIR
    log_dir = Path(BASE_DIR) / "logs"
    try:
        log_dir.mkdir(parents=True, exist_ok=True)
    except OSError:
        log_dir = Path(os.getenv("TEMP", ".")) / "TOS-ERP-logs"
        log_dir.mkdir(parents=True, exist_ok=True)

    log_file = log_dir / "backend.log"
    fmt = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    logging.basicConfig(
        level=logging.INFO,
        format=fmt,
        handlers=[
            logging.FileHandler(log_file, encoding="utf-8"),
            logging.StreamHandler(sys.stdout),
        ],
    )
    return log_file

def main() -> None:
    if getattr(sys, "frozen", False):
        os.chdir(Path(sys.executable).parent)

    log_file = _setup_logging()
    logger = logging.getLogger("tos.launcher")
    logger.info("=" * 60)
    logger.info("TOS ERP 启动（frozen=%s, log=%s）", getattr(sys, "frozen", False), log_file)

    try:
        uvicorn.run(
            fastapi_app,
            host="0.0.0.0",
            port=8000,
            workers=1,
            reload=False,
            log_config=None,
            access_log=False,
        )
    except Exception:
        logger.exception("uvicorn 异常退出")
        sys.exit(1)

if __name__ == "__main__":
    main()