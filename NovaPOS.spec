# -*- mode: python ; coding: utf-8 -*-
import os
from PyInstaller.utils.hooks import collect_submodules

datas_list = [
    # assets 由安装器复制到 exe 同级的 assets/，这里不再重复打包
    ('frontend/dist', 'frontend/dist'),
    ('alembic', 'alembic'),
    ('alembic.ini', '.'),
    ('keys/license_public.pem', 'keys'),
    ('keys/license_public_legacy.pem', 'keys'),
    # 代码内资源（如 Control Interno 复刻预印底图）：必须随包进 _internal，
    # 由 app/services 里的 Path(__file__).parent / "assets" 读取。
    ('app/services/assets', 'app/services/assets'),
]
# 不打包 .env：安装器会为每台客户机生成独立数据库密码/JWT/管理员密码。

a = Analysis(
    ['launcher.py'],
    pathex=[],
    binaries=[],
    datas=datas_list,
    hiddenimports=['app.main', 'xlrd'] + collect_submodules('reportlab.graphics.barcode'),
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        # 仅开发/测试或未使用的模块：避免 PyInstaller hook 误收集
        'tkinter', '_pytest', 'pytest', 'pytest_cov',
        'matplotlib', 'pandas', 'IPython', 'jupyter', 'notebook',
    ],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='NovaPOS',
    icon='frontend/public/brand/windows/nova-desktop.ico',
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
    name='NovaPOS',
)