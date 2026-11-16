# -*- mode: python ; coding: utf-8 -*-
import os

datas_list = [
    ('assets', 'assets'), 
    ('frontend/dist', 'frontend/dist'),
    ('alembic', 'alembic'),
    ('alembic.ini', '.'),
    ('keys/license_public.pem', 'keys')
]

if os.path.exists('.env'):
    datas_list.append(('.env', '.'))

a = Analysis(
    ['app/main.py'],
    pathex=[],
    binaries=[],
    datas=datas_list,
    hiddenimports=[],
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
    a.binaries,
    a.datas,
    [],
    name='TOSERP',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)