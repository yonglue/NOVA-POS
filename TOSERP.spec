# -*- mode: python ; coding: utf-8 -*-
import os
from PyInstaller.utils.hooks import collect_all, collect_submodules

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

# 强制收集 app 包所有子模块
try:
    hiddenimports += collect_submodules('app')
except Exception:
    pass

# 应用资源文件
datas += [
    ('frontend/dist', 'frontend/dist'),
    ('keys/license_public.pem', 'keys'),
    ('assets', 'assets'),
    ('alembic.ini', '.'),
    ('alembic', 'alembic'),
    ('scripts/get_machine_id.ps1', 'scripts'),
]

# 补核心 hidden imports
hiddenimports += [
    'ctypes', 'ctypes.wintypes', 'logging.config', 'zoneinfo',
    'annotated_doc', 'app.main', 'app.database', 'app.models',
    'app.routers', 'app.services', 'app.plugins.fmcg', 'app.plugins.fmcg.models',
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
    console=True,
)

coll = COLLECT(
    exe, a.binaries, a.datas,
    strip=False,
    upx=False,
    name='TOSERP',
)
