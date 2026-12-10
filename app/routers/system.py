"""系统信息端点：供 PWA / 前端检查服务器版本号，触发"有新版本"提示。

发版时更新 __version__（app/__init__.py）和 BUILD_DATE 即可。

另外提供多电脑接入的两个端点：
- /api/system/lan-info        主机内网 IP（界面上显示，供客户在路由器绑固定 IP）
- /api/system/client-shortcut 生成"本店桌面图标"脚本，客户端双击即装出 Edge 应用模式快捷方式
"""
import socket

from fastapi import APIRouter, Request
from fastapi.responses import Response

from app import __version__

router = APIRouter()

# 发版时同步修改：与 app/__init__.py 的 __version__ 一起
BUILD_DATE = "2026-12-10"

LAN_PORT_DEFAULT = 8000


def _detect_lan_ip() -> str:
    """取本机在局域网里的 IPv4。UDP connect 不发包，只让内核选出口网卡。"""
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            sock.connect(("8.8.8.8", 80))
            return sock.getsockname()[0]
        finally:
            sock.close()
    except OSError:
        pass
    try:
        return socket.gethostbyname(socket.gethostname())
    except OSError:
        return "127.0.0.1"


def _public_base_url(request: Request) -> str:
    """客户端该用的地址：优先用请求里的主机名，本机回环则换成本机内网 IP。"""
    host = (request.headers.get("host") or "").strip().replace("[", "").replace("]", "")
    hostname, _, port = host.partition(":")
    if not port:
        port = str(request.url.port or LAN_PORT_DEFAULT)
    if not hostname or hostname in {"localhost", "127.0.0.1", "::1"}:
        hostname = _detect_lan_ip()
    return f"http://{hostname}:{port}"


@router.get("/api/system/version")
def get_version():
    return {
        "version": __version__,
        "build_date": BUILD_DATE,
    }


@router.get("/api/system/lan-info")
def get_lan_info(request: Request):
    return {
        "ip": _detect_lan_ip(),
        "port": request.url.port or LAN_PORT_DEFAULT,
        "url": _public_base_url(request),
        "version": __version__,
    }


_CLIENT_SHORTCUT_BAT = r"""@echo off
chcp 65001 >nul 2>&1
setlocal
title NOVA POS - Acceso directo

set "BASEURL=@@BASEURL@@"
set "APPNAME=NOVA POS"

echo ============================================================
echo   NOVA POS - Crear icono en esta computadora
echo ============================================================
echo.
echo   Servidor : %BASEURL%
echo.

set "EDGE="
if not defined EDGE if exist "%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe" set "EDGE=%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe"
if not defined EDGE if exist "%ProgramFiles%\Microsoft\Edge\Application\msedge.exe" set "EDGE=%ProgramFiles%\Microsoft\Edge\Application\msedge.exe"
if not defined EDGE if exist "%LocalAppData%\Microsoft\Edge\Application\msedge.exe" set "EDGE=%LocalAppData%\Microsoft\Edge\Application\msedge.exe"
if not defined EDGE (
  for /f "tokens=2,*" %%A in ('reg query "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\msedge.exe" /ve 2^>nul ^| findstr /i "REG_SZ"') do set "EDGE=%%B"
)
if not defined EDGE (
  echo [ERROR] Microsoft Edge no esta instalado en esta computadora.
  echo         Instale Edge y vuelva a ejecutar este archivo.
  pause
  exit /b 1
)

set "ICODIR=%LOCALAPPDATA%\NOVA POS"
set "ICO=%ICODIR%\nova-desktop.ico"
if not exist "%ICODIR%" mkdir "%ICODIR%"
if not exist "%ICO%" (
  powershell -NoProfile -ExecutionPolicy Bypass -Command "try { Invoke-WebRequest -UseBasicParsing -Uri '%BASEURL%/brand/windows/nova-desktop.ico' -OutFile '%ICO%' } catch { }" >nul 2>&1
)

set "LNK=%USERPROFILE%\Desktop\%APPNAME%.lnk"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ws=New-Object -ComObject WScript.Shell; $s=$ws.CreateShortcut('%LNK%'); $s.TargetPath='%EDGE%'; $s.Arguments='--app=%BASEURL%'; $s.WorkingDirectory='%USERPROFILE%'; $s.Description='NOVA POS'; if (Test-Path '%ICO%') { $s.IconLocation='%ICO%' }; $s.Save()"
if errorlevel 1 (
  echo [ERROR] No se pudo crear el acceso directo.
  echo         Verifique que puede escribir en el escritorio.
  pause
  exit /b 1
)

echo [OK] Icono creado en el escritorio: %APPNAME%
echo      Doble clic para abrir NOVA POS en modo aplicacion.
echo.
pause
exit /b 0
"""


@router.get("/api/system/client-shortcut")
def download_client_shortcut(request: Request):
    """下载即用：脚本里已写好本机地址，客户端双击就能生成桌面图标。"""
    script = _CLIENT_SHORTCUT_BAT.replace("@@BASEURL@@", _public_base_url(request))
    # Windows 的 .bat 需要 CRLF，否则 cmd 解析偶发异常
    script = script.replace("\r\n", "\n").replace("\n", "\r\n")
    return Response(
        content=script.encode("utf-8"),
        media_type="application/octet-stream",
        headers={
            "Content-Disposition": 'attachment; filename="NOVA-POS-acceso-directo.bat"',
            "Cache-Control": "no-store",
        },
    )