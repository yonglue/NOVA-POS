"""桌面锁定开关：默认全锁、读坏回落、注入脚本按开关生成。"""
import json

from desktop_lock import CONFIG_FILENAME, DEFAULTS, build_js, load_config


def test_missing_file_creates_defaults(tmp_path):
    cfg = load_config(tmp_path)
    assert cfg == DEFAULTS
    written = json.loads((tmp_path / CONFIG_FILENAME).read_text(encoding="utf-8"))
    assert written == DEFAULTS


def test_broken_file_falls_back(tmp_path):
    (tmp_path / CONFIG_FILENAME).write_text("{ not json", encoding="utf-8")
    assert load_config(tmp_path) == DEFAULTS


def test_partial_override(tmp_path):
    (tmp_path / CONFIG_FILENAME).write_text(
        json.dumps({"block_devtools": False}), encoding="utf-8"
    )
    cfg = load_config(tmp_path)
    assert cfg["block_devtools"] is False
    assert cfg["block_context_menu"] is True  # 没写的沿用默认


def test_js_blocks_context_menu_and_translate():
    js = build_js(dict(DEFAULTS))
    assert "contextmenu" in js
    assert "translate" in js
    assert "f12" in js
    # 复制默认放行，不能出现 copy 拦截
    assert "['copy', 'cut']" not in js


def test_js_keeps_copy_when_disallowed():
    cfg = dict(DEFAULTS, allow_copy=False)
    js = build_js(cfg)
    assert "['copy', 'cut']" in js


def test_js_empty_when_everything_off():
    cfg = {
        "block_context_menu": False,
        "block_devtools": False,
        "block_translate": False,
        "allow_copy": True,
        "block_shortcuts": False,
        "block_zoom": False,
    }
    assert build_js(cfg) == ""


def test_js_blocks_zoom_by_default():
    js = build_js(dict(DEFAULTS))
    assert "wheel" in js and "ctrlKey" in js
    assert "gesturestart" in js
    assert "'0'" in js
    # 显式关闭后不再注入缩放拦截
    js_off = build_js(dict(DEFAULTS, block_zoom=False))
    assert "gesturestart" not in js_off
    assert "e.ctrlKey || e.metaKey) { e.preventDefault(); e.stopPropagation(); }" not in js_off


def test_devtools_off_but_shortcuts_on():
    cfg = dict(DEFAULTS, block_devtools=False, block_shortcuts=True)
    js = build_js(cfg)
    assert "false && k === 'f12'" in js or "if (false && k === 'f12')" in js
    assert "'u', 's'" in js
