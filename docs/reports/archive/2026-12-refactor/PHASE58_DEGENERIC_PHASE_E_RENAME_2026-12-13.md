# 阶段报告：去汽配化 E 阶段（仓库与目录改名）

核对时间：2026-12-13

> **2026-12-13 追加**：本文「未完成」的本地目录改名已在新窗口完成，
> 目录为 `/Users/elias/NOVA-POS`，venv 已按 Python 3.12.12 重建。
> 后续 F 阶段（插件码、`/api/products` 别名）见交接说明 §4.1。

## 已完成：GitHub 仓库改名

- 旧：`yonglue/TOS-ERP`
- 新：`yonglue/NOVA-POS`（GitHub 自动保留旧地址重定向）
- 本地 remote 已改为 `git@github.com:yonglue/NOVA-POS.git`
- `git ls-remote` 验证可访问

## 未完成：本地目录改名（需要安全窗口）

现目录 `/Users/elias/tos-erp` → 目标 `/Users/elias/NOVA-POS`（或 `nova-pos`）。

**为什么没有直接做**：

1. 当前会话的工作目录就是该路径，改名会让会话内所有相对路径命令立即失效；
2. `.venv` 里 100+ 个脚本的 shebang 写死了绝对路径（`#!/Users/elias/tos-erp/.venv/bin/python3`），
   改名后必须重建 venv，否则 `pytest`/`uvicorn`/`alembic` 全部不可用；
3. 重建 venv 需要联网安装依赖，期间项目处于不可用状态。

**安全操作步骤**（在新窗口执行，且不要在本会话内做）：

```bash
cd /Users/elias
mv tos-erp NOVA-POS
cd NOVA-POS
rm -rf .venv
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m pytest -q          # 预期 1455 passed / 11 skipped
cd frontend && npm ci && npx vitest run
git remote -v                          # 应为 NOVA-POS
```

## 品牌字符串的处理原则

- **不改**：`app/license/trial.py` 的 `_TRIAL_SECRET`、`fingerprint.py` 的 `FALLBACK_SALT`
  （改了会让已发放的授权/指纹失效）；
- **不改**：`useI18n.js` 的 `BRAND_OLD` 兼容层、`sw.js` 的 `tos-erp-*` 旧缓存前缀
  （用于清理历史缓存）；
- 已改：`app/__init__.py`、`app/license/__init__.py` 的包说明；
- 未改：Playwright 的 `/tmp/tos-erp-*` 临时文件名（纯本地路径，无用户可见影响）。
