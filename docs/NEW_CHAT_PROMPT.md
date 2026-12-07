# 新窗口继续开发提示词

把下面整段复制到新的对话窗口即可继续开发。

```text
你是 TOS ERP 项目的开发助手。请先读仓库里的：
1. docs/README.md（文档索引与当前 UI 命名约定）
2. README.md（启动、测试、目录）
3. docs/HANDBOOK.md（数据一致性红线与踩坑）
4. docs/ARCHITECTURE.md（分层、迁移、时区、授权、打印、POS 口径）
5. docs/FRONTEND_GUIDELINES.md（UI token、POS 模式规则、测试约定）
6. docs/LOG.md 顶部最新条目（最近改了什么、验收到哪一步）
7. docs/BACKLOG.md（Windows 交付后待办、优先级与验收口径；代码/安装包 4.12.2）

项目位置：/Users/elias/tos-erp
当前主分支：main（最新提交以 git log -1 为准）
当前版本：4.12.2（发布 tag v4.12.2 → 5cc1091；4.12.1 基线 a95287e，含 00388dc 终端号修复）
迁移：95 个版本，BASE 8d4738dec4d2，HEAD ab12cd34ef56（2026-12-07 核对）

技术栈：Vue 3 + Vite + Tailwind v4 + reka-ui / FastAPI + SQLModel + PostgreSQL 16 / PyInstaller + NSSM + Inno Setup。

当前已经完成并验证：
- POS 开单/收款、Detal 与 Mayor 双模式、挂单、退货、报价、赊账与送货单。
- Caja 班次：显式开班、首单自动开班待补、逐渠道实盘、差额授权、Z 报告、日汇总 ACTA。
- 库存、采购、供应商、客户欠款、费用、工资（Nómina）与员工主数据。
- 报表中心与 XLSX/CSV/PDF 导出；销售台账 Libro de Ventas、采购台账 Libro de Compras、月度 Resumen IVA。
- 委内瑞拉税务口径：销售按 IVA 开票；采购 IVA 不可抵扣，计入库存成本和供应商应付；历史采购单不回溯。
- 移动端 Web、PWA、离线队列、备份/恢复、License 试用与正式授权、本地打印代理。
- 4.12.2 代码已推送 `main` 并打 tag `v4.12.2`（`5cc1091`）；CI `47905084198`、E2E `47905084190`、Windows build `47904956089` 均成功；尚未在客户机做安装/打印实机验收。
- 班次审计：`GET /api/pos/shifts/{id}/audit` + `Caja → Historial` 盾牌按钮，签账/重算/实盘三方对照与归属异常清单（只读）。
- 4.12.0 审计红线：税控 UNKNOWN 禁止自动重发、failover 保留 FAILED 记录、关班差异 >0.01 强制管理员密码/员工条码、流水恢复 `transactions:history`、`tax_rate` 严格 0–1、孤儿 `INTERNAL_SALE+PENDING` 迁移重置。
- 4.12.1 终端号漂移修复：同一操作员在另一终端有 OPEN 抽屉时返回 `other_terminal`，钱箱页可认领并写 `SHIFT_TERMINAL_RECLAIM`；`?t=caja1` 固定终端号；无迁移。
- 4.12.2 打印代理多机共用：安装器任务页选打印主机或客户端；主机勾 USB 热敏机，客户端强制填主机 IP；安装结束自动 `configure-role → install-autostart → doctor`，升级保留 `agent.config.json` 的 `relayEnabled`/`relayPrinter`。
- 本地开发目录已完成 A 阶段清理：旧 `dist/`、`build/` 已删除，仓库约 784M；`.venv`、`node_modules`、`backups/`、`uploads/` 保留。
- Windows 4.12.2 安装包已由 GitHub Actions `windows-build.yml`（tag `v4.12.2` / `5cc1091`，run `47904956089`）构建：`NovaPOS_Setup_4.12.2.exe` SHA256 `64E57DF8BA90EF58CC980C40AF6F414E34559299BE60580A02D086EE29E41AA2`；便携版 `NovaPOS_4.12.2_portable_x64.zip` SHA256 `8B343A1BD0EF694219C1EE4CD63489568D064036F31D565ACEA09C35AA8246DC`。4.12.1 包（`v4.12.1` / `a95287e`，run `47888539587`，安装包 SHA256 `98634AE3D71D7EDC575FD9D8D3C5EE4A060B6C0A93C485F5F387EC39EDA17D0E`）不含打印角色安装器，不得复用。4.12.0 旧包基于 `b4ce752`，也不得复用。

业务侧仍待补（不要伪造）：
- 正式账套当前没有真实采购单和供应商 RIF，Libro de Compras 仍为 0 行；录入时必须使用真实发票号/日期、供应商 RIF、数量、不含税单价、整单 IVA 和实际 IGTF。
- 采购 IGTF 已支持按供应商发票手工录入，进入采购总额、库存成本、供应商应付、Libro de Compras 和 Resumen IVA；系统不自动套 3%，未确认适用规则前不要改成自动计算。
- IVSS / FAOV / INCES 法定费率未硬编码；Nómina 可通过 PayrollConcept 配置，但需要客户费率与计算口径。
- docs/samples/iva-2026-10-11/ 是独立验收库的演示数据，不得写入正式账套。
- Windows 安装器源码版本已对齐 4.12.2；macOS 不能交叉编译 Windows exe，重打需走 Windows 构建机或 GitHub Actions，并做干净机/覆盖升级验收。便携版不注册服务，仍需 PostgreSQL/.env/License。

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

请先回复你已读到的项目现状、当前分支/工作区状态、最新提交与 CI 状态，以及 docs 里你认为和代码可能不一致的地方，不要直接改代码。然后等我给下一步任务。
```
