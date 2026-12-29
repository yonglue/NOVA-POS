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
import random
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


def _stable_install_id(base_dir: Path) -> str:
    """每台机器一个稳定的安装实例 ID，落盘持久化。

    pywebview 默认 private_mode=True，WebView2 不持久化 localStorage；
    不注入固定 install_id 的话，每次重开窗口都会被服务端当成一台新设备，
    收银员就得反复做「绑定设备」。写盘后由启动器通过 ?install_id= 注入，
    退出登录、重开程序都还是同一台设备。
    """
    import uuid

    path = base_dir / "instance" / "install_id"
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            saved = path.read_text(encoding="utf-8").strip()
            if 8 <= len(saved) <= 128:
                return saved
        value = "inst-" + uuid.uuid4().hex
        path.write_text(value, encoding="utf-8")
        return value
    except OSError as exc:
        # 写盘失败不能阻断启动：退回随机值（这台机器会重新注册一次设备）
        logging.getLogger("tos.launcher").warning("写入 install_id 失败: %s", exc)
        return "inst-" + uuid.uuid4().hex


def _windows_save_dialog(default_name: str) -> str:
    """Win32 另存为对话框。

    不用 pywebview 的 create_file_dialog：JS API 跑在普通工作线程上，
    WinForms 的 SaveFileDialog 需要 STA，容易抛跨线程异常。
    这里直接调 comdlg32，任何线程都能弹。
    返回路径；用户取消返回空串；对话框不可用返回 None。
    """
    import ctypes
    from ctypes import wintypes

    class OPENFILENAMEW(ctypes.Structure):
        _fields_ = [
            ("lStructSize", wintypes.DWORD),
            ("hwndOwner", wintypes.HWND),
            ("hInstance", wintypes.HINSTANCE),
            ("lpstrFilter", wintypes.LPCWSTR),
            ("lpstrCustomFilter", wintypes.LPWSTR),
            ("nMaxCustFilter", wintypes.DWORD),
            ("nFilterIndex", wintypes.DWORD),
            ("lpstrFile", wintypes.LPWSTR),
            ("nMaxFile", wintypes.DWORD),
            ("lpstrFileTitle", wintypes.LPWSTR),
            ("nMaxFileTitle", wintypes.DWORD),
            ("lpstrInitialDir", wintypes.LPCWSTR),
            ("lpstrTitle", wintypes.LPCWSTR),
            ("Flags", wintypes.DWORD),
            ("nFileOffset", wintypes.WORD),
            ("nFileExtension", wintypes.WORD),
            ("lpstrDefExt", wintypes.LPCWSTR),
            ("lCustData", wintypes.LPARAM),
            ("lpfnHook", wintypes.LPVOID),
            ("lpTemplateName", wintypes.LPCWSTR),
            ("pvReserved", wintypes.LPVOID),
            ("dwReserved", wintypes.DWORD),
            ("FlagsEx", wintypes.DWORD),
        ]

    ofn = OPENFILENAMEW()
    ofn.lStructSize = ctypes.sizeof(OPENFILENAMEW)
    try:
        ofn.hwndOwner = ctypes.windll.user32.FindWindowW(None, WINDOW_TITLE)
    except Exception:
        ofn.hwndOwner = None
    ofn.lpstrFilter = ctypes.cast(
        ctypes.create_unicode_buffer(
            "Documento PDF (*.pdf)\0*.pdf\0Todos los archivos (*.*)\0*.*\0\0", 256
        ),
        wintypes.LPCWSTR,
    )
    buffer = ctypes.create_unicode_buffer(default_name, 1024)
    ofn.lpstrFile = ctypes.cast(buffer, wintypes.LPWSTR)
    ofn.nMaxFile = 1024
    ofn.lpstrTitle = "Guardar documento"
    ofn.lpstrDefExt = "pdf"
    # OVERWRITEPROMPT | PATHMUSTEXIST | NOCHANGEDIR | EXPLORER
    ofn.Flags = 0x00000002 | 0x00000800 | 0x00000008 | 0x00080000
    ok = ctypes.windll.comdlg32.GetSaveFileNameW(ctypes.byref(ofn))
    if ok:
        return buffer.value
    # 取消时 CommDlgExtendedError 返回 0；非 0 才是对话框本身失败
    try:
        if ctypes.windll.comdlg32.CommDlgExtendedError():
            return None
    except Exception:
        return None
    return ""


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
        except Exception as exc:
            logging.getLogger("tos.launcher").debug("健康检查暂未就绪 (%s): %s", url, exc)
        time.sleep(0.5)
    return False


def _show_error(msg: str):
    """不依赖 tkinter（spec excludes 中已排除）。"""
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(0, msg, "NOVA POS - Error", 0x10)
            return
        except Exception as exc:
            logging.getLogger("tos.launcher").warning("Win32 错误弹窗显示失败: %s", exc)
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


SPLASH_MIN_SECONDS = 1.2   # 兜底：任何情况下启动页至少留这么久
SPLASH_HOLD_RANGE = (2.0, 3.0)  # 启动动画随机停留 2–3 秒，然后再弹登录框
SPLASH_MAX_SECONDS = 15.0  # 页面一直没就绪也别让启动页挡着
SPLASH_WIDTH = 520         # 与登录卡片同宽；高度按图片比例算
WINDOW_TITLE = "NOVA POS - Punto de Venta"
LOGIN_WIDTH, LOGIN_HEIGHT = 520, 760


def _resource_root(base_dir: Path) -> Path:
    """静态素材的实际位置。

    PyInstaller onedir 把 datas 收进 _internal/，onefile 放进 sys._MEIPASS；
    源码运行时就在项目根目录下。
    """
    if getattr(sys, "frozen", False):
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            return Path(meipass)
        internal = base_dir / "_internal"
        if internal.is_dir():
            return internal
    return base_dir


def _pick_splash_file(base_dir: Path):
    """按屏幕分辨率选启动图；一张都没有就返回 None（启动页只是装饰，不能挡启动）。"""
    brand_dir = _resource_root(base_dir) / "frontend" / "dist" / "brand"
    wide = brand_dir / "novapos_splash_1920x1080.svg"
    narrow = brand_dir / "novapos_splash_1280x760.svg"

    # 一张都没有就别去碰 GUI 屏幕接口
    if not wide.exists() and not narrow.exists():
        return None

    screen_width = 0
    try:
        # 不能用 webview.screens：它在 webview.start() 之前会把 GUI 提前初始化。
        if sys.platform == "win32":
            import ctypes
            screen_width = int(ctypes.windll.user32.GetSystemMetrics(0))
    except Exception:
        screen_width = 0

    if screen_width >= 1600 and wide.exists():
        return wide
    if narrow.exists():
        return narrow
    if wide.exists():
        return wide
    return None


def _app_version() -> str:
    """启动页显示的版本号，跟 app.__version__ 同源，不手写。"""
    try:
        from app import __version__

        return str(__version__)
    except Exception:
        return ""


WEBVIEW2_CLIENT_GUID = "{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"
WEBVIEW2_DOWNLOAD_URL = "https://go.microsoft.com/fwlink/p/?LinkId=2124703"
WEBVIEW2_BOOTSTRAPPER_NAME = "MicrosoftEdgeWebview2Setup.exe"


def _webview2_reg_locations():
    return (
        ("HKLM", "SOFTWARE\\WOW6432Node\\Microsoft\\EdgeUpdate\\Clients\\" + WEBVIEW2_CLIENT_GUID),
        ("HKLM", "SOFTWARE\\Microsoft\\EdgeUpdate\\Clients\\" + WEBVIEW2_CLIENT_GUID),
        ("HKCU", "Software\\Microsoft\\EdgeUpdate\\Clients\\" + WEBVIEW2_CLIENT_GUID),
    )


def _read_webview2_version(reg_module=None) -> str:
    """读取已安装的 WebView2 Runtime 版本号；未安装或读取失败返回空串。

    reg_module 可注入（测试用）；Windows 上默认用 winreg。
    """
    if reg_module is None:
        try:
            import winreg as reg_module
        except ImportError:
            return ""
    for hive_name, path in _webview2_reg_locations():
        hive = getattr(
            reg_module,
            "HKEY_LOCAL_MACHINE" if hive_name == "HKLM" else "HKEY_CURRENT_USER",
            None,
        )
        key = None
        try:
            key = reg_module.OpenKey(hive, path)
            pv, _ = reg_module.QueryValueEx(key, "pv")
        except OSError:
            continue
        finally:
            if key is not None:
                try:
                    reg_module.CloseKey(key)
                except Exception as exc:
                    logging.getLogger("tos.launcher").debug("关闭 WebView2 注册表句柄失败: %s", exc)
        pv = str(pv or "").strip()
        if pv and pv != "0.0.0.0":
            return pv
    return ""


def _webview2_available(platform_name=None, reg_module=None) -> bool:
    """WebView2 Runtime 是否可用。非 Windows 平台一律视为可用。"""
    plat = sys.platform if platform_name is None else platform_name
    if plat != "win32":
        return True
    return bool(_read_webview2_version(reg_module))


def _find_webview2_bootstrapper(base_dir: Path):
    candidates = (
        base_dir / "deploy" / "redist" / WEBVIEW2_BOOTSTRAPPER_NAME,
        base_dir / "redist" / WEBVIEW2_BOOTSTRAPPER_NAME,
        _resource_root(base_dir) / "deploy" / "redist" / WEBVIEW2_BOOTSTRAPPER_NAME,
    )
    for path in candidates:
        if path.is_file():
            return path
    return None


def _install_webview2_runtime(base_dir: Path, logger) -> bool:
    """静默运行安装器附带的 Evergreen Bootstrapper；成功返回 True。"""
    exe = _find_webview2_bootstrapper(base_dir)
    if exe is None:
        logger.warning("未找到 WebView2 引导安装程序（deploy\\redist\\%s）", WEBVIEW2_BOOTSTRAPPER_NAME)
        return False
    import subprocess

    try:
        logger.info("检测到 WebView2 Runtime 缺失，正在静默安装：%s", exe)
        proc = subprocess.run([str(exe), "/silent", "/install"], timeout=180)
        return proc.returncode == 0
    except Exception as exc:
        logger.error("WebView2 Runtime 安装失败: %s", exc)
        return False


def _ensure_webview2_runtime(base_dir: Path, logger) -> bool:
    """Windows 缺 WebView2 Runtime 时：先试安装器自带的引导程序，失败再弹窗指引。"""
    if _webview2_available():
        return True
    logger.warning("WebView2 Runtime 未安装，尝试自动安装")
    if _install_webview2_runtime(base_dir, logger) and _webview2_available():
        logger.info("WebView2 Runtime 安装成功")
        return True
    logger.error("WebView2 Runtime 不可用，无法创建窗口")
    _show_error(
        "NOVA POS 需要 Microsoft Edge WebView2 Runtime 才能显示窗口。\n\n"
        "请运行安装目录下 deploy\\redist\\MicrosoftEdgeWebview2Setup.exe，"
        f"或从以下地址下载安装后重新打开 NOVA POS：\n{WEBVIEW2_DOWNLOAD_URL}"
    )
    return False


_VER_CSS = (
    ".v{position:fixed;right:16px;bottom:12px;font-size:11px;letter-spacing:1.5px;"
    "color:#8FA3C8;font-family:'Segoe UI',Arial,sans-serif}"
)


def _ver_html(version: str) -> str:
    return f'<div class="v">v{version}</div>' if version else ""


def _fallback_splash_html(version: str = "") -> str:
    return (
        "<!doctype html><html><head><meta charset=\"utf-8\"><style>"
        "html,body{margin:0;padding:0;height:100%;background:#14264A;color:#fff;"
        "font-family:'Segoe UI',Arial,sans-serif;overflow:hidden}"
        ".w{height:100%;display:flex;flex-direction:column;align-items:center;justify-content:center}"
        ".n{font-size:30px;letter-spacing:10px;font-weight:600}"
        ".s{font-size:12px;letter-spacing:9px;color:#00E0FF;margin-top:8px}"
        ".t{margin-top:26px;font-size:11px;color:#8FA3C8;letter-spacing:2px}"
        + _VER_CSS
        + "</style></head><body><div class=\"w\">"
        "<div class=\"n\">NOVA</div><div class=\"s\">POS</div>"
        "<div class=\"t\">Punto de Venta + ERP</div>"
        "</div>"
        + _ver_html(version)
        + "</body></html>"
    )


def _build_splash_html(svg_path: Path, version: str = "") -> str:
    """把 SVG 直接嵌进 HTML，免得启动页还要依赖本地 HTTP 服务。"""
    import base64
    payload = base64.b64encode(svg_path.read_bytes()).decode("ascii")
    return (
        "<!doctype html><html><head><meta charset=\"utf-8\"><style>"
        "html,body{margin:0;padding:0;height:100%;background:#14264A;overflow:hidden}"
        "img{display:block;width:100vw;height:100vh;object-fit:contain}"
        + _VER_CSS
        + "</style></head><body>"
        f"<img src=\"data:image/svg+xml;base64,{payload}\" alt=\"NOVA POS\">"
        + _ver_html(version)
        + "</body></html>"
    )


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


def _desktop_token(win, timeout: float = 1.0) -> str:
    """在关闭前的窗口里读当前登录 token（桌面端存在 sessionStorage）。

    evaluate_js 在 WebView 事件循环异常时会一直等信号量，所以放到子线程里
    最多等 timeout 秒；读不到就返回空串，绝不阻塞关窗。
    """
    holder: dict[str, str] = {}

    def _read():
        try:
            value = win.evaluate_js(
                "(function(){try{return sessionStorage.getItem('tostiyk_token')"
                "||localStorage.getItem('tostiyk_token')||'';}catch(e){return '';}})()"
            )
            holder["token"] = str(value or "").strip()
        except Exception as exc:
            logging.getLogger("tos.launcher").debug("读取桌面端登录态 token 失败: %s", exc)

    t = threading.Thread(target=_read, daemon=True)
    t.start()
    t.join(timeout)
    token = holder.get("token", "")
    return "" if token in ("", "null", "undefined") else token


def _post_desktop_logout(host: str, port: int, token: str, logger) -> None:
    """关窗即退时给后端补一条 LOGOUT 审计（桌面端登录态在 sessionStorage，关窗即清）。"""
    if not token:
        return
    import urllib.request

    req = urllib.request.Request(
        f"http://{host}:{port}/api/auth/logout",
        data=b"",
        method="POST",
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=1.5) as resp:
            resp.read()
        logger.info("关窗已写入退出登录审计")
    except Exception as exc:
        logger.warning("关窗退出审计请求失败: %s", exc)


def main_service():
    """无界面服务模式：仅跑 uvicorn（供 NSSM 使用）。"""
    _base_dir, log_file, logger = _bootstrap(service_mode=True)
    host = _resolve_bind_host()
    port = _resolve_port()
    logger.info("服务模式绑定 %s:%s", host, port)
    _start_uvicorn(host, port, log_file)


def main():
    _base_dir, log_file, logger = _bootstrap(service_mode=False)

    # Windows 上先确认 WebView2 Runtime 可用；缺失时尝试装安装包自带的引导程序，
    # 否则直接弹窗指引并退出，避免 pywebview 抛一段看不懂的异常。
    if not _ensure_webview2_runtime(_base_dir, logger):
        sys.exit(1)

    HOST, PORT = "127.0.0.1", 8000
    # 固定安装实例 ID：注入到 URL，前端会存进 localStorage 并随请求带上，
    # 服务端据此识别「还是这台机器」，避免每次重开都要重新绑定设备。
    install_id = _stable_install_id(_base_dir)
    import webview

    lock = _load_lock_config(_base_dir)
    # 桌面锁定总开关：技术员在 desktop_lock.json 里把 block_devtools 设 false，
    # 窗口就按调试模式起（右键和开发者工具都放开），方便现场排查；正式包默认 true。
    debug_mode = not bool(lock.get("block_devtools"))
    # 不管哪种模式都不自动弹开发者工具面板；debug_mode 只决定 WebView2
    # 是否允许右键和手动按 F12（pywebview 用 _state['debug'] 控制这两个）。
    webview.settings["OPEN_DEVTOOLS_IN_DEBUG"] = False
    if not debug_mode:
        webview.settings["REMOTE_DEBUGGING_PORT"] = None
    logger.info("窗口调试模式: %s (block_devtools=%s)", debug_mode, lock.get("block_devtools"))

    # 翻译弹窗：除了页面里的 translate="no"，再从 WebView2 启动参数上压一道。
    # 必须在 webview 初始化前设，后面再改就无效了。
    if lock.get("block_translate"):
        extra = "--disable-features=Translate,TranslateUI"
        existing = (os.environ.get("WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS") or "").strip()
        if extra not in existing:
            os.environ["WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"] = (existing + " " + extra).strip()

    version = _app_version()

    # 启动页先铺上：后端冷启动那几秒由它挡着，而不是等后端就绪了才出现
    splash = None
    splash_started_at = time.time()
    splash_hold = random.uniform(*SPLASH_HOLD_RANGE)
    logger.info("启动页计划停留 %.2f 秒", splash_hold)
    splash_file = _pick_splash_file(_base_dir)
    if splash_file is not None:
        ratio = (1080 / 1920) if "1920x1080" in splash_file.name else (760 / 1280)
        splash_html = _build_splash_html(splash_file, version)
    else:
        # 素材缺失也必须有一张启动页：webview.start() 在没有任何窗口时会直接抛异常
        logger.warning("未找到启动图，使用内置启动页")
        ratio = 760 / 1280
        splash_html = _fallback_splash_html(version)

    try:
        splash = webview.create_window(
            "",
            html=splash_html,
            width=SPLASH_WIDTH,
            height=max(240, round(SPLASH_WIDTH * ratio)),
            frameless=True,
            easy_drag=False,
            on_top=True,
            focus=False,
            resizable=False,
            background_color="#14264A",
        )
        logger.info("启动页已创建：%s", splash_file.name if splash_file else "(内置)")
    except Exception as exc:
        logger.error("启动页创建失败: %s", exc)
        _show_error(f"启动页创建失败：{exc}\n\n请查看日志：{log_file}")
        sys.exit(1)

    splash_closed = {"done": False}

    def _close_splash():
        if splash is None or splash_closed["done"]:
            return
        # 主窗口还没建好就销毁启动页，pywebview 会变成"零窗口"状态，
        # 之后再建窗口会取不到 master 实例。等主窗口出现再关。
        if _holders.get("window") is None:
            return
        splash_closed["done"] = True
        try:
            splash.destroy()
            logger.info("启动页已关闭")
        except Exception as exc:
            logger.warning("关闭启动页失败: %s", exc)

    revealed = {"done": False}

    if splash is not None:
        def _force_close():
            # 主窗还没亮就别销毁启动页，否则会有一段时间一个窗口都没有；
            # 真卡死由 _boot 里的 60 秒超时负责报错退出。
            if revealed["done"]:
                _close_splash()
            else:
                logger.warning("启动页超时，但登录窗仍未显示，保留启动页")

        threading.Timer(SPLASH_MAX_SECONDS, _force_close).start()

    # 前端"退出软件"走这里：只销毁窗口，不停后端服务
    _holders = {}
    state = {"started_local": False}

    class _DesktopBridge:
        def drag_window(self):
            """登录窗无边框，靠拖动顶部条移动窗口。

            Win32 的 WM_NCLBUTTONDOWN + HTCAPTION 交给系统自己去拖，比在前端
            算鼠标位移稳得多（不丢帧、不跟手差）。
            """
            if os.name != "nt":
                return False
            try:
                import ctypes

                user32 = ctypes.windll.user32
                hwnd = user32.FindWindowW(None, WINDOW_TITLE)
                if not hwnd:
                    return False
                user32.ReleaseCapture()
                user32.SendMessageW(hwnd, 0x00A1, 0x0002, 0)  # WM_NCLBUTTONDOWN, HTCAPTION
                return True
            except Exception as exc:
                logger.warning("拖动窗口失败: %s", exc)
                return False

        def maximize_window(self):
            """登录成功后由前端调用：铺满屏幕工作区。

            无边框窗口用 win.maximize() 在 Windows 上会盖住任务栏，所以直接
            按工作区（SystemParametersInfo SPI_GETWORKAREA）改尺寸和位置。
            """
            win = _holders.get("window")
            if win is None:
                return False
            try:
                if os.name == "nt":
                    import ctypes

                    class _RECT(ctypes.Structure):
                        _fields_ = [
                            ("left", ctypes.c_long),
                            ("top", ctypes.c_long),
                            ("right", ctypes.c_long),
                            ("bottom", ctypes.c_long),
                        ]

                    rect = _RECT()
                    if ctypes.windll.user32.SystemParametersInfoW(
                        0x0030, 0, ctypes.byref(rect), 0
                    ):
                        win.resize(rect.right - rect.left, rect.bottom - rect.top)
                        # SPI_GETWORKAREA 是物理像素；pywebview 的 move() 会自己乘
                        # scale_factor，这里先除回去，避免高 DPI 下窗口偏移。
                        sf = 1.0
                        try:
                            sf = float(getattr(getattr(win, "native", None), "scale_factor", 1) or 1)
                        except Exception:
                            sf = 1.0
                        win.move(int(round(rect.left / sf)), int(round(rect.top / sf)))
                    else:
                        win.maximize()
                else:
                    win.maximize()
                logger.info("主窗口已铺满屏幕")
                return True
            except Exception as exc:
                logger.warning("铺满窗口失败: %s", exc)
                return False

        def restore_login_window(self):
            """退出登录时回到登录卡片大小并重新居中。"""
            win = _holders.get("window")
            if win is None:
                return False
            try:
                win.resize(LOGIN_WIDTH, LOGIN_HEIGHT)
                if os.name == "nt":
                    import ctypes

                    sw = ctypes.windll.user32.GetSystemMetrics(0)
                    sh = ctypes.windll.user32.GetSystemMetrics(1)
                    sf = 1.0
                    try:
                        sf = float(getattr(getattr(win, "native", None), "scale_factor", 1) or 1)
                    except Exception:
                        sf = 1.0
                    x = max(0, (sw - LOGIN_WIDTH) // 2)
                    y = max(0, (sh - LOGIN_HEIGHT) // 2)
                    win.move(int(round(x / sf)), int(round(y / sf)))
                logger.info("已回到登录卡片尺寸")
                return True
            except Exception as exc:
                logger.warning("还原登录窗失败: %s", exc)
                return False

        def open_customer_display(self):
            """把客显开到第二块屏（HDMI 扩展屏）。

            pywebview 里 window.open 会被 WebView2 拦掉，所以必须由桌面桥
            自己建窗口。有第二块屏就铺满它；只有一块屏就开一个右半屏的
            可移动窗口，收银员自己拖走也能用。
            """
            try:
                exists = _holders.get("display_window")
                if exists is not None:
                    try:
                        exists.show()
                        exists.restore()
                    except Exception as exc:
                        logger.debug("激活已有客显窗口失败: %s", exc)
                    return True

                url = f"http://{HOST}:{PORT}/?display=1"
                screen = None
                try:
                    screens = list(webview.screens or [])
                    if len(screens) >= 2:
                        screen = screens[1]
                except Exception:
                    screen = None

                if screen is not None:
                    win = webview.create_window(
                        "NOVA POS · Pantalla del cliente",
                        url,
                        x=int(screen.x),
                        y=int(screen.y),
                        width=int(screen.width),
                        height=int(screen.height),
                        fullscreen=True,
                        frameless=True,
                        easy_drag=False,
                        background_color="#0b1220",
                    )
                else:
                    win = webview.create_window(
                        "NOVA POS · Pantalla del cliente",
                        url,
                        width=1024,
                        height=768,
                        frameless=True,
                        background_color="#0b1220",
                    )
                _holders["display_window"] = win
                logger.info("客显窗口已打开（第二屏: %s）", bool(screen))
                return True
            except Exception as exc:
                logger.warning("打开客显失败: %s", exc)
                return False

        def quit_app(self):
            logger.info("收到前端退出软件请求，只关窗口")
            win = _holders.get("window")
            try:
                if win is not None:
                    win.destroy()
            except Exception as exc:
                logger.warning("关闭窗口失败: %s", exc)
            return True

        def save_file(self, filename: str, data_base64: str):
            """把前端生成的 PDF 落盘。

            桌面壳（WebView2）不支持浏览器下载，<a download> 点了毫无反应；
            所以单据的「下载」必须走系统另存为对话框。
            """
            import base64

            if _holders.get("window") is None:
                return False
            safe = "".join(
                ch for ch in (filename or "documento.pdf") if ch.isalnum() or ch in "._-"
            ) or "documento.pdf"
            try:
                path = _windows_save_dialog(safe)
                if path is None:
                    # 对话框不可用：退回 Downloads，保证单据一定能存下来
                    downloads = Path(os.environ.get("USERPROFILE", str(Path.home()))) / "Downloads"
                    downloads.mkdir(parents=True, exist_ok=True)
                    path = str(downloads / safe)
                elif path == "":
                    return False  # 用户取消
                with open(path, "wb") as fh:
                    fh.write(base64.b64decode(data_base64 or ""))
                logger.info("PDF 已保存: %s", path)
                return True
            except Exception as exc:
                logger.warning("保存 PDF 失败: %s", exc)
                return False

    lock_js = _build_lock_js(lock)

    def _reveal_main():
        """把建好但藏着的登录窗亮出来，然后再收启动页。

        顺序不能反：先销毁启动页会短暂一个窗口都没有，pywebview 会退化成
        无窗口状态；先 show 再 destroy 才能无缝交接，用户看不到白屏。
        """
        win = _holders.get("window")
        try:
            if win is not None:
                win.show()
                logger.info("登录窗已显示")
        except Exception as exc:
            logger.warning("显示登录窗失败: %s", exc)
        _close_splash()

    def _on_main_loaded(*_args):
        """页面 loaded 后先等启动动画走完随机时长，再露登录窗。

        不在这里 sleep：loaded 的处理器是串行调用的，睡几秒会把后面的
        桌面锁定脚本一起拖慢。
        """
        revealed["done"] = True
        remaining = max(splash_hold, SPLASH_MIN_SECONDS) - (time.time() - splash_started_at)
        if remaining > 0:
            threading.Timer(remaining, _reveal_main).start()
        else:
            _reveal_main()

    def _apply_lock():
        try:
            _holders["window"].evaluate_js(lock_js)
            logger.info("桌面锁定脚本已注入")
        except Exception as exc:
            logger.warning("桌面锁定脚本注入失败: %s", exc)

    def _hide_window_border(*_args):
        """关掉 DWM 给无边框窗口画的那一圈 1px 边框。

        Windows 10/11 即使 FormBorderStyle=None，DWM 仍会在客户区外描一条
        1px 的边框（浅色主题下就是白线），登录窗小、底色浅，看起来像
        "卡片外面又套了一个框"。pywebview 只在全屏时关它，这里提前关掉。
        DWMWA_BORDER_COLOR (34) = DWMWA_COLOR_NONE (0xFFFFFFFE)。
        """
        if os.name != "nt":
            return
        win = _holders.get("window")
        native = getattr(win, "native", None) if win is not None else None
        if native is None:
            return

        def _apply():
            try:
                import ctypes

                hwnd = native.FindForm().Handle.ToInt32()
                ctypes.windll.dwmapi.DwmSetWindowAttribute(
                    hwnd, 34, ctypes.byref(ctypes.c_uint32(0xFFFFFFFE)), 4
                )
                logger.info("已隐藏登录窗边框")
            except Exception as exc:  # 老系统不支持这个属性，忽略即可
                logger.debug("隐藏窗口边框失败: %s", exc)

        try:
            from System import Action

            native.Invoke(Action(_apply))
        except Exception:
            _apply()

    # 关窗即退：桌面端登录态存在 sessionStorage（关窗自动清空），
    # 但后端需要一条 LOGOUT 审计。closing 事件是同步的，先取消这次关闭，
    # 后台线程读 token → POST /api/auth/logout（最多等 1 秒）→ 再真正销毁窗口。
    close_state = {"logging_out": False, "done": False}

    def _on_main_closing():
        if close_state["done"]:
            return None
        if close_state["logging_out"]:
            # 二次触发（后台线程收尾时的 destroy）才放行
            close_state["done"] = True
            return None
        close_state["logging_out"] = True
        win = _holders.get("window")

        def _worker():
            try:
                token = _desktop_token(win) if win is not None else ""
                _post_desktop_logout(HOST, PORT, token, logger)
            except Exception as exc:
                logger.warning("关窗退出登录处理失败: %s", exc)
            finally:
                close_state["done"] = True
                try:
                    if win is not None:
                        win.destroy()
                except Exception as exc:
                    logger.warning("关窗收尾失败: %s", exc)

        threading.Thread(target=_worker, daemon=True).start()
        return False

    def _boot():
        # 如果端口已经有后台服务在跑（比如安装器注册的 Windows 服务），直接跳过启动
        started_local = False
        if _wait_server_ready(HOST, PORT, timeout=2):
            logger.info("检测到后台服务已在运行，跳过内置启动。")
        else:
            threading.Thread(
                target=_start_uvicorn, args=(HOST, PORT, log_file), daemon=True
            ).start()
            started_local = True
        state["started_local"] = started_local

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
            _close_splash()
            os._exit(1)

        logger.info("后端就绪，正在打开窗口...")
        try:
            window = webview.create_window(
                WINDOW_TITLE,
                f"http://{HOST}:{PORT}/?install_id={install_id}",
                # 登录页只有一张卡片那么大，且无边框：没有标题栏和 X，
                # 按 ESC 退出（前端 LoginView 绑定）。建好先藏着，等
                # _reveal_main() 把启动页换下去，避免先白屏后出内容。
                width=520, height=760, min_size=(480, 680), resizable=False,
                hidden=True, frameless=True, easy_drag=False, shadow=False,
                background_color="#F7F9FC",
                js_api=_DesktopBridge(),
            )
        except Exception as exc:
            logger.error("主窗口创建失败: %s", exc)
            _show_error(f"窗口创建失败：{exc}\n\n请查看日志：{log_file}")
            _close_splash()
            os._exit(1)

        _holders["window"] = window
        if splash is not None:
            window.events.loaded += _on_main_loaded
        window.events.loaded += _hide_window_border
        window.events.closing += _on_main_closing
        if lock_js:
            window.events.loaded += _apply_lock

    webview.start(func=_boot, debug=debug_mode)

    if state["started_local"]:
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
