"""系统信息端点：供 PWA / 前端检查服务器版本号，触发"有新版本"提示。

发版时更新 __version__（app/__init__.py）和 BUILD_DATE 即可。

另外提供多电脑接入的两个端点：
- /api/system/lan-info        主机内网 IP（界面上显示，供客户在路由器绑固定 IP）
- /api/system/client-shortcut 生成"本店桌面图标"脚本，客户端双击即装出 Edge 应用模式快捷方式
"""
import os
import re
import socket
import tempfile

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import FileResponse, Response
from starlette.background import BackgroundTask
from sqlmodel import Session

from app import __version__
from app.database import get_session
from app.deps import Actor, RequirePermission, get_current_actor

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


_SAFE_HOST_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9.-]{0,251}[A-Za-z0-9])?$")


def _public_base_url(request: Request) -> str:
    """客户端该用的地址：优先用请求里的主机名，本机回环则换成本机内网 IP。"""
    host = (request.headers.get("host") or "").strip().replace("[", "").replace("]", "")
    hostname, _, port = host.partition(":")
    if not port or not port.isdigit() or not (1 <= int(port) <= 65535):
        port = str(request.url.port or LAN_PORT_DEFAULT)
    if (
        not hostname
        or hostname in {"localhost", "127.0.0.1", "::1"}
        or ".." in hostname
        or not _SAFE_HOST_RE.match(hostname)
    ):
        hostname = _detect_lan_ip()
    return f"http://{hostname}:{port}"


@router.get("/api/system/version")
def get_version():
    return {
        "version": __version__,
        "build_date": BUILD_DATE,
    }


@router.get("/api/system/update-check")
def update_check(
    force: bool = Query(False),
    _actor: Actor = Depends(get_current_actor),
):
    """查询最新发布版本（只提示，不自动下载/安装）。需登录。"""
    from app.services.update_check import check_for_update

    return check_for_update(force=force)


@router.get("/api/system/lan-info")
def get_lan_info(request: Request):
    return {
        "ip": _detect_lan_ip(),
        "port": request.url.port or LAN_PORT_DEFAULT,
        "url": _public_base_url(request),
        "version": __version__,
    }


@router.get("/api/system/integrity-check")
def integrity_check(
    limit: int = Query(20, ge=1, le=100),
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("financial:view")),
):
    """只读全库账实核对：客户应收、供应商应付、库存、订单总额、订单已付。

    不修改任何业务数据；供「Sistema → 账实核对」卡片手动触发。
    """
    from app.services.integrity_check import run_integrity_check

    return run_integrity_check(session, limit=limit)


@router.get("/api/system/integrity-check/details")
def integrity_check_details(
    category: str = Query(..., min_length=1),
    skip: int = Query(0, ge=0),
    limit: int = Query(200, ge=1, le=200),
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("financial:view")),
):
    """只读分页读取某一类账实差异的全部明细。"""
    from app.services.integrity_check import run_integrity_check_detail

    try:
        return run_integrity_check_detail(
            session, category=category, skip=skip, limit=limit
        )
    except ValueError:
        raise HTTPException(status_code=400, detail="Categoría de verificación no válida")


@router.get("/api/system/diagnostics")
def download_diagnostics(
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("db:maintenance")),
):
    """一键诊断包：脱敏配置 + 最近日志 + 打印机清单，供远程排查。"""
    from app import config as app_config
    from app.services.audit import log_action
    from app.services.diagnostics import build_diagnostics_zip

    data, filename = build_diagnostics_zip(
        base_dir=app_config.BASE_DIR,
        build_date=BUILD_DATE,
    )
    log_action(
        session=session,
        username=actor.username,
        role=actor.role,
        action="DIAGNOSTICS_EXPORT",
        details=f"Descargó paquete de diagnóstico ({filename})",
    )
    session.commit()
    return Response(
        content=data,
        media_type="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-store",
        },
    )


@router.get("/api/system/print-test-a4")
def print_test_a4(
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("pos:access")),
):
    """生成一张样例 A4，用来验证 A4 队列（和订单走同一个渲染器）。

    热敏测试票只覆盖 80mm；这张纸能一次看出纸型、页底安全区、PAGOS 位置、
    单位列和合计色带是否正常，避免装完机才发现 A4 打不全。
    """
    from app.services.config_service import read_system_settings
    from app.services.doc_pdf import build_a4_document, company_from_settings, money

    settings = read_system_settings(session)
    company = company_from_settings(settings)
    rate = 939.56
    items = [
        ["10000", "Producto de prueba A", money(10), "1 Caja", money(10)],
        ["20001", "Producto de prueba B", money(5), "2 Unidad", money(10)],
    ]
    totals = [
        ("Subtotal USD", money(17.24), False),
        ("Subtotal Bs", money(17.24 * rate, "Bs."), False),
        ("IVA USD", money(2.76), False),
        ("IVA Bs", money(2.76 * rate, "Bs."), False),
        ("Tasa BCV", f"{rate:,.2f} Bs/USD", False),
    ]
    fd, path = tempfile.mkstemp(prefix="nova_print_test_a4_", suffix=".pdf")
    os.close(fd)
    try:
        build_a4_document(
            pdf_path=path,
            title="PRUEBA DE IMPRESIÓN A4",
            doc_no="Nro: TEST-A4-001",
            meta_lines=["Fecha: prueba de configuración"],
            company=company,
            left_title="EMPRESA",
            left_lines=[
                f"RIF: {company['rif'] or '-'}",
                f"Dirección: {company['address'] or '-'}",
                f"Teléfono: {company['phone'] or '-'}",
                "Vendedor: Agente",
            ],
            right_title="CLIENTE",
            right_lines=[
                "Código: 00000",
                "Nombre: Cliente de prueba",
                "RIF: V-00000000",
                "Dirección: -",
                "Teléfono: -",
            ],
            columns=(
                ("Código", 0.12, "left"),
                ("Descripción", 0.40, "left"),
                ("P. Unit.", 0.14, "right"),
                ("Cant.", 0.19, "center"),
                ("Total", 0.15, "right"),
            ),
            rows=items,
            totals=totals,
            currency_totals=(
                ("TOTAL USD:", money(20)),
                ("TOTAL BS:", money(20 * rate, "Bs.")),
            ),
            footer_note="Si lee esta línea completa, el área imprimible de A4 está bien.",
            show_page_numbers=True,
            pin_currency_totals=True,
            pinned_payments=[("Punto de Venta", money(20 * rate, "Bs."))],
            rows_per_page=12,
        )
    except Exception:
        try:
            os.remove(path)
        except OSError:
            pass
        raise

    def _cleanup_temp(target: str) -> None:
        try:
            os.remove(target)
        except OSError:
            pass

    return FileResponse(
        path,
        media_type="application/pdf",
        filename="prueba_a4.pdf",
        background=BackgroundTask(_cleanup_temp, path),
    )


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