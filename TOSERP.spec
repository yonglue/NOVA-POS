# -*- mode: python ; coding: utf-8 -*-
import os

datas_list = [
    ('assets', 'assets'),
    ('frontend/dist', 'frontend/dist'),
    ('alembic', 'alembic'),
    ('alembic.ini', '.'),
    ('keys/license_public.pem', 'keys'),
]
# 不打包 .env：安装器会为每台客户机生成独立数据库密码/JWT/管理员密码。

a = Analysis(
    ['launcher.py'],
    pathex=[],
    binaries=[],
    datas=datas_list,
    hiddenimports=['app.main'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='TOSERP',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name='TOSERP',
)