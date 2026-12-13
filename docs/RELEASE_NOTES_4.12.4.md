# NOVA POS 4.12.4 — Release Notes (draft)

状态：**发布候选，安装包待构建**。本文件用于 4.12.4 的 GitHub Release 和客户交付；在 Windows 实机验收、旧库升级演练和构建哈希补齐前，不得标记为正式发布。

本地验证（2026-12-13 收口）：后端 `1457 passed / 11 skipped`；PostgreSQL 真实库 `1465 passed / 3 skipped`；前端 `vitest` 43 passed、`npm run build`、`i18n:check`、`ui:check` 通过；Playwright 主 121 / Smoke 18 / Reportes 4，合计 143 passed。Windows 脚本和安装包尚未在 Windows 实机验证。

## 这版包含什么

- **报价单结果提示**：Mayor `Cotizar` 成功后显示报价号、PDF/打印状态，并明确 `No es una factura fiscal. No descuenta stock ni genera IVA.`；打印失败时报价单仍保留，可重试打印。
- **店铺 Logo**：`Sistema → Empresa` 可上传/替换/删除 PNG/JPG/WebP（最大 2MB）；POS 和 Mayor 空购物车显示 Logo，没有 Logo 时回退到店名、RIF、地址和扫码提示。
- **盘点更清爽**：`Conteo físico` 空行显示 `—`，初始 12 行，手动 `Agregar filas`，上限 50 行；移除触底自动补行。
- **库存导航收口**：`Cargar y descargar`、`Conteo físico`、`Ajustes de precios`、`Movimientos`、`Configuración` 顺序统一；`Historial de inventario` 改名 `Movimientos`，历史页去掉重复的新建入口。
- **收款面板**：`Recibido` 只在美元金额大于 0 时显示 `· USD x,xx`，不再出现重复的 `Bs. 0,00 / 0,00`。
- **Cierre Z 历史**：`Cierre → Fiscal` 只保留 `Último cierre Z` 摘要；完整最近 50 条 X/Z 历史移到 `Sistema → Terminal Fiscal` 的 `Historial de reportes X/Z`。

## 内部质量与结构（不改变使用方式）

这一阶段做了大规模内部重构，**前端界面、接口 URL、权限码不变**；数据库结构只在 2026-12-13 的去汽配化 C 阶段改了一列（`products.oem` → `code`，见下）：

- **工资模块**：主路由 2833 → 38 行，拆为档案/期间/付款/结算/工资条/导出/预支/福利 8 个子路由 + 1 个共享 service；下单算钱、成本过账、导出留痕都有独立单测。
- **收银模块**：主路由 2896 → 57 行，拆为下单/历史/退款/挂单/班次/班次报表 6 个子路由；下单算钱下沉为纯函数，原 492 行函数现在可脱库测试。
- **税控模块**：主路由 1842 → 42 行，拆为终端/单据/报表三个子路由。
- **商品模块**：主路由 1244 → 141 行，CRUD、图片、期初库存、批量调价、标签解析、补货建议分别独立。
- **权限矩阵修复**：FastAPI 0.143 的 `_IncludedRouter` 曾让拆到子路由的接口静默退出权限矩阵；同时发现并修复了**云端只读镜像整段丢路由**的问题。只读守卫路由仍为 114 条。
- **其他收敛**：报表列定义与 PDF 导出一致性守卫、税务 `_money` 统一、备份页接口集中到 `api/` 模块、Z 报表导入支持 `dry_run` 预览、客户回款拆分计划/应用两层、供应商付款规则出路由、商品导入解析下沉、列表分页统一到 `usePagedList`。
- **i18n**：词条表去重（68 个重复 key / 73 条冗余定义）与 3 个中文死键清理，语义零变化。
- **seed 脚本**：金额舍入收敛到 `scripts/seed_money.py`，与后端 `money.py` 同口径。

本阶段**未新增数据库迁移**（当时总数 106）。2026-12-13 去汽配化 C 阶段追加 1 个迁移 `e1d2c3b4a596`（`products.oem` → `code`，索引同步改名，可升级/降级），总数变为 **107**；升级演练必须覆盖这个迁移。URL 与权限码未变。

## 升级与备份

- 版本号统一为 `4.12.4`；前端 PWA 缓存键同步更新，局域网客户端会收到新版本提示。
- 覆盖升级前，安装器用旧 `.env` 的数据库凭据自动生成 `C:\NovaPOS\backups\pre-upgrade-*\database.sql` 和 `uploads/`；快照失败会停止安装，不执行 Alembic 迁移。
- 每日 03:00 备份改为 `database.sql + uploads/` 的 zip，可直接在应用内“Respaldos”恢复；旧版 `.dump` zip 不再生成，历史 `.dump` 需用 `pg_restore` 手工恢复。
- 升级后运行 `deploy\verify_upgrade.ps1 -Phase After -AdminPassword "..."`，核对订单明细、商品、库存流水、税票、uploads 文件数和 pre-upgrade SQL 快照。

## 已知限制

- 用户明确暂缓的 1（挂单/直接结账模型）、2（`Unidades decimales` 选择 UI）、3（设备绑定提示体验）不在本版范围内。
- Windows 安装包尚未构建；代码签名仍未接入，SmartScreen 可能提示未知发布者。
- 旧版每日 `.dump` zip 不含 `database.sql`，应用内恢复不支持，只能用 `pg_restore` 手工恢复。

## 构建后必须补齐

- 4.12.4 安装包和便携版文件名、SHA256、构建 run、CI/E2E run。
- 旧 4.12.3 数据库升级到 4.12.4 的实机验收记录。
- Windows 干净安装、覆盖升级、License、打印代理、USB 热敏机、A4/80mm、税控终端和 X/Z 验收记录。
