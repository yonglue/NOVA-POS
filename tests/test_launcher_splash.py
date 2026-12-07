"""启动页版本号：跟 app.__version__ 同源，不手写。"""
from pathlib import Path

import launcher


def _svg(tmp_path: Path) -> Path:
    p = tmp_path / "splash.svg"
    p.write_text('<svg xmlns="http://www.w3.org/2000/svg"></svg>', encoding="utf-8")
    return p


def test_svg_splash_shows_version(tmp_path):
    html = launcher._build_splash_html(_svg(tmp_path), "4.12.0")
    assert "v4.12.0" in html
    assert 'class="v"' in html


def test_fallback_splash_shows_version():
    html = launcher._fallback_splash_html("4.12.0")
    assert "v4.12.0" in html
    assert "Punto de Venta + ERP" in html


def test_no_version_no_badge(tmp_path):
    assert 'class="v"' not in launcher._build_splash_html(_svg(tmp_path))
    assert 'class="v"' not in launcher._fallback_splash_html()


def test_app_version_matches_package():
    assert launcher._app_version() == __import__("app").__version__
