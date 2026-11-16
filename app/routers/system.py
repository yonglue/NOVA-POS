"""系统信息端点：供 PWA / 前端检查服务器版本号，触发"有新版本"提示。

发版时更新 __version__（app/__init__.py）和 BUILD_DATE 即可。
"""
from fastapi import APIRouter
from app import __version__

router = APIRouter()

# 发版时同步修改：与 app/__init__.py 的 __version__ 一起
BUILD_DATE = "2026-11-03"


@router.get("/api/system/version")
def get_version():
    return {
        "version": __version__,
        "build_date": BUILD_DATE,
    }
