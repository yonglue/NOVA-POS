# -*- mode: python ; coding: utf-8 -*-
import os
from PyInstaller.utils.hooks import collect_all, copy_metadata

# 收集所有第三方原生/动态包
NATIVE_PKGS = [
    'uvicorn', 'fastapi', 'starlette', 'pydantic', 'sqlmodel', 'sqlalchemy',
    'psycopg', 'passlib', 'jose', 'curl_cffi', 'pymupdf', 'fitz', 'reportlab',
    'bcrypt', 'alembic', 'h11', 'click', 'anyio', 'sniffio', 'tzdata',
]
datas, binaries, hiddenimports = [], [], []
for pkg in NATIVE_PKGS:
    try:
        d, b, h = collect_all(pkg)
        datas += d
        binaries += b
        hiddenimports += h
    except Exception:
        pass

# 关键：拷贝 psycopg 的元数据，让 sqlalchemy 能读到真实版本号
for meta_pkg in ['psycopg', 'psycopg-binary', 'sqlalchemy', 'fastapi', 'uvicorn', 'pydantic', 'sqlmodel', 'alembic']:
    try:
        datas += copy_metadata(meta_pkg)
    except Exception:
        pass

# 应用资源文件
import os
if not os.path.exists('frontend/dist'):
    raise SystemExit(
        "\n[BUILD ERROR] 缺少前端静态文件 'frontend/dist'。\n"
        "  请先执行 `cd frontend && npm run build` 生成产物，\n"
        "  或将已编译的 dist 目录放置于源码根目录下。\n"
    )

datas += [
    ('frontend/dist', 'frontend/dist'),
    ('keys/license_public.pem', 'keys'),
    ('assets', 'assets'),
    ('alembic.ini', '.'),
    ('alembic', 'alembic'),
    # ('scripts/get_machine_id.ps1', 'scripts'),  # 客户取机器码时单独发 .ps1 文件
    ('app', 'app'),  # app 走磁盘，可热改，不进 PYZ
]

# 补核心 hidden imports
hiddenimports += [
    'ctypes', 'ctypes.wintypes', 'logging.config', 'zoneinfo',
    'annotated_doc',
]

# 注意：不 collect_submodules('app')！让 app 从 _internal/app/ 磁盘加载

# 收集 pywebview 及 Windows backend 依赖（含 pythonnet/WebView2 DLL）
# 缺少任一构建依赖时硬失败，避免“构建成功但运行时缺 DLL”
for _pkg in ('webview', 'pythonnet', 'clr_loader'):
    try:
        _d, _b, _h = collect_all(_pkg)
        datas += _d
        binaries += _b
        hiddenimports += _h
    except Exception as _e:
        raise SystemExit(
            f"[BUILD ERROR] 缺少构建依赖 {_pkg!r}: {_e}\n"
            "  安装: pip install -r requirements.txt"
        )
hiddenimports += [
    'webview.platforms.edgechromium',
    'webview.platforms.winforms',
]

a = Analysis(
    ['launcher.py'],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        'pytest', '_pytest', 'pytest_cov', 'coverage',
        'httpx', 'httpx2', 'tests',
        'notebook', 'jupyter', 'IPython',
        'matplotlib', 'tkinter', 'PIL.ImageQt',
    ],
    noarchive=False,
    optimize=0,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name='TOSERP',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    icon='assets/icon.ico',
)

coll = COLLECT(
    exe, a.binaries, a.datas,
    strip=False,
    upx=False,
    name='TOSERP',
)
