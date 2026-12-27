"""桌面锁定开关（NOVA POS 桌面版）。

用途：POS 收银机上把"能乱点"的入口关掉——右键菜单、开发者工具、浏览器翻译弹窗。
复制必须保留（收银员要复制单号/金额），所以复制默认放行，只有显式关掉才拦。

开关文件：exe 同目录的 desktop_lock.json，首次运行自动生成。技术员改文件即可
开/关，不需要重装；文件读坏或缺失时一律回落到默认值（全锁、放行复制）。

注意：这里只控制桌面窗口（pywebview）。分店电脑用 Edge 快捷方式打开时，
翻译弹窗靠 index.html 里的 translate="no" 与 notranslate 元标记压住，
右键与快捷键则由浏览器自身决定，不在本模块管辖范围。
"""
import json
import logging
from pathlib import Path

DEFAULTS = {
    "block_context_menu": True,   # 禁右键菜单
    "block_devtools": True,       # 禁 F12 / Ctrl+Shift+I 等调试入口
    "block_translate": True,      # 禁翻译弹窗
    "allow_copy": True,           # 允许 Ctrl+C 复制
    "block_shortcuts": True,      # 禁 Ctrl+U 看源码 / Ctrl+S 存网页
    "block_zoom": True,           # 禁页面缩放：Ctrl+滚轮 / 触控板捏合 / Ctrl + + - 0
}

CONFIG_FILENAME = "desktop_lock.json"


def load_config(base_dir: Path) -> dict:
    """读桌面锁定开关；不存在就落一份默认配置，读坏就用默认值。"""
    cfg = dict(DEFAULTS)
    path = Path(base_dir) / CONFIG_FILENAME
    logger = logging.getLogger("tos.desktop_lock")
    try:
        if path.exists():
            raw = path.read_text(encoding="utf-8") or "{}"
            data = json.loads(raw)
            if isinstance(data, dict):
                for key in cfg:
                    if key in data:
                        cfg[key] = bool(data[key])
            else:
                logger.warning("%s 内容不是对象，改用默认值", path)
        else:
            path.write_text(
                json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            logger.info("已生成默认桌面锁定配置: %s", path)
    except Exception as exc:
        logger.warning("桌面锁定配置读取失败，改用默认值: %s", exc)
    logger.info("桌面锁定开关: %s", cfg)
    return cfg


_HEAD = "(function () {"
_TAIL = "})();"


def build_js(cfg: dict) -> str:
    """按开关拼注入脚本；全关时返回空串，调用方直接跳过注入。"""
    body = []

    if cfg.get("block_translate"):
        body.append(
            """
  document.documentElement.setAttribute('translate', 'no');
  document.documentElement.classList.add('notranslate');
  if (!document.querySelector('meta[name="google"][content="notranslate"]')) {
    var m = document.createElement('meta');
    m.setAttribute('name', 'google');
    m.setAttribute('content', 'notranslate');
    document.head.appendChild(m);
  }"""
        )

    if cfg.get("block_context_menu"):
        body.append(
            """
  document.addEventListener('contextmenu', function (e) {
    e.preventDefault();
  }, true);"""
        )

    block_devtools = bool(cfg.get("block_devtools"))
    block_shortcuts = bool(cfg.get("block_shortcuts"))
    if block_devtools or block_shortcuts:
        body.append(
            """
  document.addEventListener('keydown', function (e) {
    var k = (e.key || '').toLowerCase();
    var ctrl = e.ctrlKey || e.metaKey;
    var block = false;
    if (%s && k === 'f12') block = true;
    if (%s && ctrl && e.shiftKey && ['i', 'j', 'c', 'k'].indexOf(k) !== -1) block = true;
    if (%s && ctrl && !e.shiftKey && ['u', 's'].indexOf(k) !== -1) block = true;
    if (block) { e.preventDefault(); e.stopPropagation(); }
  }, true);"""
            % (
                "true" if block_devtools else "false",
                "true" if block_devtools else "false",
                "true" if block_shortcuts else "false",
            )
        )

    if cfg.get("block_zoom"):
        body.append(
            """
  // 禁页面缩放：Ctrl+滚轮、触控板捏合（Chromium 里捏合也发 ctrl+wheel）、
  // Ctrl/Cmd + + - = _ 0，以及 WebKit 的 gesture 事件。
  window.addEventListener('wheel', function (e) {
    if (e.ctrlKey || e.metaKey) { e.preventDefault(); e.stopPropagation(); }
  }, { passive: false, capture: true });
  document.addEventListener('keydown', function (e) {
    var ctrl = e.ctrlKey || e.metaKey;
    var k = e.key || '';
    if (ctrl && ['+', '-', '=', '_', '0', 'Add', 'Subtract'].indexOf(k) !== -1) {
      e.preventDefault(); e.stopPropagation();
    }
  }, true);
  ['gesturestart', 'gesturechange', 'gestureend'].forEach(function (ev) {
    document.addEventListener(ev, function (e) { e.preventDefault(); }, true);
  });"""
        )

    if not cfg.get("allow_copy"):
        body.append(
            """
  ['copy', 'cut'].forEach(function (ev) {
    document.addEventListener(ev, function (e) { e.preventDefault(); }, true);
  });"""
        )

    if not body:
        return ""

    joined = "".join(body)
    return (
        _HEAD
        + "\n  if (window.__novaDesktopLock) return;\n  window.__novaDesktopLock = true;"
        + joined
        + "\n"
        + _TAIL
    )