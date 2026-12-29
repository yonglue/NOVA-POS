# 新窗口继续开发提示词

把下面整段复制到新的对话窗口即可继续开发。

```text
你是 NOVA POS 项目的开发助手。请先读仓库里的：
1. docs/README.md（文档索引与当前 UI 命名约定）
2. README.md（启动、测试、目录）
3. docs/HANDBOOK.md（数据一致性红线与踩坑）
4. docs/ARCHITECTURE.md（分层、迁移、时区、授权、打印、POS 口径）
5. docs/FRONTEND_GUIDELINES.md（UI token、POS 模式规则、测试约定）
6. docs/LOG.md 顶部最新条目（最近改了什么、验收到哪一步）
7. docs/BACKLOG.md（Windows 交付后待办、优先级与验收口径）
8. docs/RELEASE_NOTES_4.12.9.md 与 docs/WINDOWS_INSTALL_ACCEPTANCE.md（4.12.9 待验收项）

项目位置：/Users/elias/NOVA-POS
当前开发分支：main（与 origin/main 同步，最新 fe81f758，CI/E2E 全绿；草稿构建目标 ea5fef6f = v4.12.9-build.48；feat/unify-record-modals 已合入）
当前提交：以 git log -1 为准（2026-12-28 文档同步时：88d1f1d5）
当前版本：4.12.9（未正式发布；最新草稿 v4.12.9-build.48，目标 ea5fef6f；4.12.8 正式版 v4.12.8-build.32 仍是当前最新正式 Release）
迁移：117 个版本，BASE 8d4738dec4d2，HEAD c8e4f0a2d3b5（2026-12-28 核对）

技术栈：Vue 3 + Vite + Tailwind v4 + reka-ui / FastAPI + SQLModel + PostgreSQL 16 / PyInstaller + NSSM + Inno Setup。

当前已经完成并验证：
- POS 开单/收款、Detal 与 Mayor 双模式、挂单、退货、报价、赊账与送货单。
- Caja 班次：显式开班、首单自动开班待补、逐渠道实盘、差额授权、Z 报告、日汇总 ACTA。
- 库存、采购、供应商、客户欠款、费用、工资（Nómina）与员工主数据。
- 报表中心与 XLSX/CSV/PDF 导出；销售台账 Libro de Ventas、采购台账 Libro de Compras、月度 Resumen IVA。
- 委内瑞拉税务口径：销售按 IVA 开票；采购 IVA 不可抵扣，计入库存成本和供应商应付；历史采购单不回溯。
- 移动端 Web、PWA、离线队列、备份/恢复、License 试用与正式授权、本地打印代理。
- 4.12.8 已发布正式版 `v4.12.8-build.32`（Latest，2026-12-23T02:27:53Z，目标提交 `b5949c5f`），Windows 虚拟机实测安装、使用与 License 激活通过；4.12.5 已 Windows 10 实机验证；4.12.6 / 4.12.7 无构建无发布。4.12.8 基线包含收银管控模式（simple / strict）、每日只读流水与单据详情、客户信用控制、移动端催收工作台 / 扫码库存作业 / 离线 PWA、Control Interno 套打；云端只读镜像代码完成、待部署验证。
- 4.12.9 系列（2026-12-24~12-28，尚未正式发布）：行业通用化迁移 `c8e4f0a2d3b5`（`taller_price`→`mayor2_price`、`oem`→`code` 等）；打印格式模板编辑器全面重做（自由排版、多页分页、拖拽列宽、撤销重做、缩放平移、套打偏移、预设库、整店模板包导入导出）；应用内自动更新 / 无人值守安装 / `bump_version.py` + tag 发版闭环；Windows 虚拟机验收修复（WebView2 GUID、ACL SID、BOM、`/PRINTHOST=` 等）；ESLint / `@tanstack/vue-query` / TS 类型与 `typecheck` / 23 原生表格迁 `BaseTable` / 拆大文件；前端专项审计修复；PWA 预缓存瘦身与 `?tab=` 深链；Control Interno 套打底部内容上移。详见 `docs/LOG.md` 顶部 2026-12-24~12-28 条目。
- 4.12.9 构建状态：最新草稿 `v4.12.9-build.48`（2026-12-28，目标 `ea5fef6f`，`NovaPOS_Setup_4.12.9.exe` 431,815,172 bytes / SHA256 `3AFE4E354D67DE47D0E1D4399496C1BBA7C3EBA73174D139FE2CB0F33813A500`）；虚拟机静默升级与 host/client 打印角色保留已在 build.46 验收通过；正式发布前仍需真机交互式全新安装、真实热敏出纸与正式 Release 自动更新链路。`ea5fef6f` 之后推送的 4.12.9 修复（vue-query 迁移、后端日志收敛、CI 前端门禁、E2E 夹具、bundle 预算、schema drift、手机现金台账 PG 修复等，至 `fe81f758`）未进 build.48。
- 班次审计：`GET /api/pos/shifts/{id}/audit` + `Caja → Historial` 盾牌按钮，签账/重算/实盘三方对照与归属异常清单（只读）。
- 4.12.0 审计红线：税控 UNKNOWN 禁止自动重发、failover 保留 FAILED 记录、关班差异 >0.01 强制管理员密码/员工条码、流水恢复 `transactions:history`、`tax_rate` 严格 0–1、孤儿 `INTERNAL_SALE+PENDING` 迁移重置。
- 4.12.1 终端号漂移修复：同一操作员在另一终端有 OPEN 抽屉时返回 `other_terminal`，钱箱页可认领并写 `SHIFT_TERMINAL_RECLAIM`；`?t=caja1` 固定终端号；无迁移。
- 4.12.2 打印代理多机共用：安装器任务页选打印主机或客户端；主机勾 USB 热敏机，客户端强制填主机 IP；安装结束自动 `configure-role → install-autostart → doctor`，升级保留 `agent.config.json` 的 `relayEnabled`/`relayPrinter`。
- 本地开发目录已完成 A 阶段清理：旧 `dist/`、`build/` 已删除，仓库约 790M（2026-12-23）；`.venv`、`node_modules`、`backups/`、`uploads/` 保留。
- Windows 4.12.8 安装包是当前最新正式包（`v4.12.8-build.32` / `b5949c5f`）：`NovaPOS_Setup_4.12.8.exe` 429,582,799 bytes，SHA256 `08096d7ab15d91fe1ed6d6f740fee800031ae5cedbbeae7e4be0ffa18daeb4e2`（附 `SHA256SUMS.txt`，不再附带 portable zip）。4.12.9 只有 Draft（build.40/41/42/44/45/46/47/48，无 build.43），未转正式 Release，均不得当正式包交付：最新 build.48 基于 `ea5fef6f`，虚拟机验收用的是 build.46。旧版 4.12.2 / 4.12.3 / 4.12.1 包与 `v4.12.8-build.27`–`31` 都是历史包，不得复用；4.12.6 / 4.12.7 无构建。

业务侧仍待补（不要伪造）：
- 正式账套当前没有真实采购单和供应商 RIF，Libro de Compras 仍为 0 行；录入时必须使用真实发票号/日期、供应商 RIF、数量、不含税单价、整单 IVA 和实际 IGTF。
- 采购 IGTF 已支持按供应商发票手工录入，进入采购总额、库存成本、供应商应付、Libro de Compras 和 Resumen IVA；系统不自动套 3%，未确认适用规则前不要改成自动计算。
- IVSS / FAOV / INCES 法定费率未硬编码；Nómina 可通过 PayrollConcept 配置，但需要客户费率与计算口径。
- docs/samples/iva-2026-10-11/ 是独立验收库的演示数据，不得写入正式账套。
- Windows 安装器源码版本已对齐 4.12.9；macOS 不能交叉编译 Windows exe，重打需走 Windows 构建机或 GitHub Actions，并做干净机/覆盖升级验收。便携版不注册服务，仍需 PostgreSQL/.env/License。

当前待办（2026-12-28 核对）：
- 4.12.9 正式发布前：真机交互式全新安装、真实热敏出纸、正式 Release 后的应用内自动更新链路（`docs/WINDOWS_INSTALL_ACCEPTANCE.md`、`docs/RELEASE_NOTES_4.12.9.md`）。
- CI/E2E 已在 `fe81f758` 全绿（Backend 含 docs_lint、alembic check、SQLite 冒烟、PostgreSQL 全量、SQLite FK；Frontend 含 typecheck、lint、ui:check、test:unit、build、i18n、bundle size；Playwright E2E）。
- `main` 与 `origin/main` 同步；push 前先跑 `docs_lint.py`、前端 `lint / ui:check / typecheck / test:unit / build`；E2E 夹具已修复并通过 CI（本地验证：smoke 18/18、reportes 4/4、主套件 122 条通过）。

重要约束：
- 私钥 keys/license_private.pem 绝不进安装包、绝不提交 GitHub。
- 不要提交 license.json、release/、deploy/redist/*.exe、客户 License、.env、.jwt_secret、.backup_key。
- Windows 的 deploy/*.bat 必须保持 CRLF 换行和 ASCII 内容。
- 构建顺序：先 PyInstaller，再 deploy/build_setup.bat。
- 客户现场通常无网络，优先离线方案。
- 不要擅自改 License 私钥、机器指纹算法、数据库初始化流程。
- 不要全局把 Facturación 改成 Detal；入口保留 Facturación，只有 POS 页面用 Detal。
- 不要重新实现 Detal / Mayor 辨识：先读 docs/FRONTEND_GUIDELINES.md 9.1；共享摘要、模式徽标、价格标签、切模确认已经落地。
- 税控 v5 已落地：Detal / Mayor 结账不出税控票、也不请求 `/invoice`，开票只在 Facturación；内部单结账不落 `PENDING`，要开票走 `/api/fiscal/orders/{id}/request` 人工打标。不要再新增“结账自动开票”入口，也不要按旧行为回写文档。
- `fiscal:internal_sale` 是历史权限，已无判定点，不要拿它做结账拦截。
- 不要把 Mayor 的 wholesale 色改回 warning；两者语义不同。
- 不要改客户类型内部值 Mayorista；它被后端定价和客户数据依赖。
- 采购 IVA 不可抵扣是已确认口径，不要再加“采购 IVA 冲减销售 IVA”的抵扣逻辑。
- 行业通用：界面、打印模板、样张、演示种子、导入表头、文档与测试数据禁止出现汽车配件行业词（OEM、配件、适用车型、维修厂、轮胎/刹车/滤清器等），导入表头只用通用的 `Código` / `SKU` / `Código interno` / `Referencia`。
- 前端改动后至少跑 `npm run lint`、`npm run ui:check`、`npm run typecheck`、`npm run test:unit -- --run`、`npm run build`；ESLint 已把 `vue/no-undef-properties`、`vue/no-mutating-props`、`no-new-func` 设为 error。

请先回复你已读到的项目现状、当前分支/工作区状态、最新提交与 CI 状态，以及 docs 里你认为和代码可能不一致的地方，不要直接改代码。然后等我给下一步任务。
```
