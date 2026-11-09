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
try:
    from PyInstaller.utils.hooks import collect_all
    wv_datas, wv_binaries, wv_hidden = collect_all('webview')
    pn_datas, pn_binaries, pn_hidden = collect_all('pythonnet')
    datas += wv_datas + pn_datas
    binaries += wv_binaries + pn_binaries
    hiddenimports += wv_hidden + pn_hidden
    hiddenimports += [
        'webview.platforms.edgechromium',
        'webview.platforms.winforms',
        'clr_loader',
    ]
except Exception as _e:
    print(f"⚠️ pywebview collect_all 失败: {_e}")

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
