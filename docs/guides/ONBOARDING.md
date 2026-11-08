# 🚀 TOS ERP 开发者接手与 AI 协作指南

> **当前状态**：全量测试通过（后端 55 passed, 2 skipped；前端 E2E 29 passed）。
> **用途**：供新接手的开发者，或在新的 AI 对话窗口中快速恢复上下文。

## 1. 项目背景
面向委内瑞拉市场的多行业进销存 + POS 收银系统（汽配 / FMCG 快消品等插件化扩展），支持中/英/西三语。
- **技术栈**：FastAPI + SQLModel + SQLite + Alembic；Vue 3 + Vite + Tailwind；Pytest；Playwright。
- **目录规范**：根目录极简，日志在 `logs/`，字体在 `assets/STHeiti Light.ttc`；文档全在 `docs/`。

## 2. 最近完成的史诗级重构
1. **全局 UI 组件化**：新建 `PageHeader.vue`（4 变体），统一全站 15+ 页面的标题图标与排版。
2. **应付账款闭环**：供应商付款后弹窗展示 FIFO 核销明细，Dashboard 新增应付概览卡片。
3. **PWA 局域网版本感知**：新增 `/api/system/version` 端点与顶部黄条，解决局域网 PWA 客户端无法感知服务器更新的痛点。
4. **Emoji 深度清理**：全站清理 233 处 emoji，UI 前缀改用 Lucide 矢量图标或直接移除，代码全面专业级化。
1. **财务账龄闭环 (AR/AP)**：客户和供应商新增 `payment_terms`（账期）；销售单和采购单自动算 `due_date`；还款/付款自动按 FIFO 核销；新增账龄报表 CSV 导出。
2. **跨组件业务联动**：“智能补货”移至库存管理，勾选补货商品后一键生成采购单（自动跳转采购页并弹窗预填）。
3. **菜单与 UI 规范**：移除左侧独立“库存盘点”，合并为库存页顶部按钮；三大模块统一分页为 20条/页并带双日期过滤；清理硬编码 Emoji，统一 Lucide 图标；修复 ESC 键关闭弹窗误触退出。

## 3. 核心开发铁律（敲黑板）
- **数据一致性**：库存/欠款扣减必须用 SQL 级别的原子更新（如 `update(...).where(...)`），**绝不能用** `with_for_update()`。多步写操作只能有**一次** `commit()`。
- **脚本修改与原子性**：用 Python 脚本批量改代码时，一旦中途 `raise SystemExit`，所有未执行的 `replace` 都不会落盘。**必须保证所有替换成功后再 `write_text()`**。
- **锚点定位**：修改代码优先用**行号定位**（如 `for i, ln in enumerate(lines)`）而不是精确字符串匹配，缩进差 1 个空格就会导致 MISS。
- **测试标准**：E2E 29 条全绿仅仅代表**旧功能没坏**，财务等核心模块的新功能，**必须手动在 UI 验证一遍**。
- **多语言与 UI**：切 UI 组件时必须严格对齐 `ClientView` 等现有弹窗的视觉（`rounded-3xl`、`divide-y`、深色模式）。
- **数据一致性**：库存/欠款扣减必须用 SQL 级别的原子更新（如 `update(...).where(...)`），**绝不能用** `with_for_update()`。多步写操作（如开单扣库存）只能有**一次** `commit()`。
- **字体路径**：PDF 字体已移至 `assets/STHeiti Light.ttc`，配置文件 `app/config.py` 已指向该路径。
- **文档更新**：每次做完小功能提交 Git；每天收工或发版时，需将当天的更新总结追加到 `docs/DEVLOG.md` 或 `CHANGELOG.md`。

## 4. 发版发布流程（必读）
PWA 局域网部署，发版时**必须同步修改以下 3 处版本号**：
1. `app/__init__.py:14` 的 `__version__`（如 4.4.0 → 4.5.0）
2. `app/routers/system.py:9` 的 `BUILD_DATE`（如 2026-10-31）
3. `frontend/public/sw.js` 的 `CACHE_VERSION`
修改后，客户端打开 App 会自动在顶部弹出黄条提示更新。

## 5. 下一步计划（待办）
- [x] 多级定价与客户等级选价（A1-A4 已完成，见 DEVLOG §十五）
- [ ] 移动端看板优化
- [x] 移动端扫码 EAN-13（已用 @zxing，2026-11 完成）
- [ ] B4 标签打印（需对接打印代理，独立迭代）
- [ ] 供应商应付账单进阶

> **架构说明**：FMCG 钱包模型位于 `app/plugins/fmcg/models.py`，通过插件机制加载。`Wallet` (`fmcg_wallet`) 按手机号+币种开户，`balance` 为冗余列，真相源在 `WalletLedger` (`fmcg_wallet_ledger`)，对账以 Ledger 为准。POS 开单依赖 `app.plugins.fmcg.services.unit`。


## 6. 本地开发端口与后台进程说明（2026-11-04 更新）
由于本机 Docker 容器占用了默认的 8000 端口，本地开发联调的环境配置如下：
- **后端端口**：启动时需指定 8001 端口。后台挂起命令：`nohup uvicorn app.main:app --port 8001 > /tmp/uvicorn.log 2>&1 &`
- **前端代理**：`frontend/vite.config.js` 的 proxy 已全部指向 8001。
- **本地数据库**：使用 Docker 跑 PG：`docker run -d --name tos-pg -e POSTGRES_USER=tos -e POSTGRES_PASSWORD=tos_dev_pw -e POSTGRES_DB=tos_erp -p 5434:5432 postgres:16`，连接串写在 `.env` 中。
- **关闭后台进程**：今天不玩了可以执行 `kill $(lsof -t -i:8001)` 和 `kill $(lsof -t -i:5173)` 安全关闭。
