# LOG — 版本、变更、flaky

最后核对：2026-12-13

## 当前版本
- 后端 `4.12.4`（`app/__init__.py` 的 `__version__`，也是 `/api/health` 返回值）
- 前端 `frontend/package.json`、`sw.js` 与 Windows 安装器版本均为 `4.12.4`；`manifest.json` 无 `version` 字段，PWA 缓存版本以 `sw.js` 的 `CACHE_VERSION` 为准
- `BUILD_DATE` 为 `2026-12-10`；4.12.4 安装包待构建验收
- Alembic HEAD `c2e4f6a8b9d1`，共 110 个迁移
- **版本号以代码为准**，本文只记变更；旧条目里出现过的 `v3.1` 与 `v4.5.0` 编号冲突，已按日期归位，不再改动内容

## 变更流水（按日期倒序）

### 2026-12-18 · 收银管控模式（极简 simple / 内控 strict）

- **设置项**：`system_settings.cash_control_mode`（默认 `strict`，老库升级行为不变）；`GET/POST /api/settings` 读写并校验，变更写入审计（记录 `strict -> simple`）；`GET /api/capabilities` 返回当前模式（只读，镜像端不写库）。
- **后端放行（simple）**：设备中间件与 `assert_device_ready` 不再 403；POS 下单、客户回款、现金退款在无 OPEN 班次时允许 `shift_id=None`，只挂当日本人的 OPEN 班次，跨日遗留班次不再 409。
- **前端**：新增 `useCashControlMode`；极简模式隐藏侧栏「Cierre de caja」、设置页「Dispositivos」页签与 POS/关班页设备绑定弹窗；「Empresa」新增模式单选。
- **迁移**：新增 `c2e4f6a8b9d1`（revises `d4f1a7c9b2e3`），迁移总数 109 → **110**。


### 2026-12-13 · 去汽配化收口（PHASE54–58）与仓库改名

- **A 用户可见文案**：词条与表头去掉 OEM，统一为 `Código` / `编码`；`Código/OEM`、`Buscar OEM...` 等旧 key 仅保留翻译映射。
- **B API 兼容**：入参同时接受 `code` 与 `oem`，响应同时返回 `code` / `oem`；`/api/products` 成为正式路径，`/api/parts` 由中间件保留为别名（路由表不变）。
- **C 数据库**：新增迁移 `e1d2c3b4a596`，`products.oem` 改名 `code`，索引同步改名；旧库可升级/降级。迁移总数 106 → **107**。
- **D 命名约定**：`Product.oem` 属性、`part_oem` 审计列、`taller_price`、`/api/parts`、授权密钥 `TOS-ERP-*` 与 SW 旧缓存前缀有意保留，已写入 `ARCHITECTURE.md`。
- **E 仓库/目录**：GitHub `yonglue/TOS-ERP` → `yonglue/NOVA-POS`（旧地址重定向）；本地 `/Users/elias/tos-erp` → `/Users/elias/NOVA-POS`，`.venv` 按 Python 3.12.12 重建。
- **F 插件码**：`auto_parts` → `products`，插件码不落库，无迁移。
- **验收**：SQLite `1457 passed / 11 skipped`；PostgreSQL `1465 passed / 3 skipped`；前端 43 passed；Playwright 121 + 18 + 4。详见 `reports/HANDOFF_2026-12-12.md` §4.1 与 PHASE54–58。

### 2026-12-12 · 4.12.4 重构收口（PHASE22–53）

- **路由拆分**：工资 2833 → 38 行（8 子路由 + 1 service）、收银 2896 → 57 行（6 子路由）、税控 1842 → 42 行（3 子路由）、商品 1244 → 141 行（CRUD/期初/调价/标签/建议）。
- **规则下沉**：下单算钱纯函数化；Z 报表导入 `plan/apply + dry_run`；客户回款 `plan/apply`；供应商付款规则出路由；商品导入解析下沉。
- **权限与镜像**：修复 FastAPI 0.143 `_IncludedRouter` 导致子路由退出权限矩阵；修复云端镜像整段丢路由（会计 API 曾 404）。只读守卫 114 条不变。
- **前端**：9 个列表页分页统一到 `usePagedList`；i18n 清理 68 重复 key / 73 冗余定义 / 3 中文死键；报表列守卫与 PDF 导出一致性守卫。
- **seed**：金额舍入收敛到 `scripts/seed_money.py`。
- **验收**：PostgreSQL 真实库全量通过（PHASE46）；验收矩阵见 `reports/ACCEPTANCE_2026-12-12_MORNING.md`。

### 2026-12-11 · 4.12.4 云端只读镜像（代码完成，待部署）

- **镜像模式**：新增 `TK_DEPLOY_MODE=local|mirror`。镜像启动跳过 Alembic、建表、管理员初始化、回填、备份与 License；路由只注册 GET/HEAD/OPTIONS，额外只放行 `POST /api/auth/login` 与 `PUT /api/auth/password`，未注册写路径由中间件返回 `404 MIRROR_READ_ONLY`。
- **能力接口**：新增 `GET /api/capabilities`，镜像返回 `readonly=true`、`data_as_of`、`stale`、`stale_after_minutes`、`last_error`、`can_export=false`；本地返回 `readonly=false`。
- **独立认证/审计**：新增 `app/auth_database.py`，认证与审计改用独立 SQLite（`TK_AUTH_DATABASE_URL`），不放进每 5 分钟被覆盖的镜像库；镜像首次启动用 `TK_MIRROR_OWNER_USER/PASSWORD` 建老板账号，已有不覆盖密码。
- **前端只读**：新增全局 `useCapabilities` 与 `ReadOnlyBanner`；只读时桌面/移动端都显示数据截止时间，过期标红；侧栏与底部 Tab 只保留看板/财务/报表/商品/客户/流水/应收，设置页签隐藏，写页面切换统一拦截。
- **同步与切库**：新增 `deploy/cloud/receive_snapshot.sh`（SHA256 → 恢复 `tos_mirror_next` → Alembic/订单/表数校验 → 原子改名切库 → 重启 API → 保留 3 份 → 失败重试 3 次）与 Windows `sync_push.ps1`（`pg_dump -Fc` + manifest + scp 重试）。
- **部署资料**：新增 `deploy/cloud/README.md`、`sync.env.example`、`mirror.env.example`、systemd 服务/定时器、Nginx HTTPS 反代与 Ubuntu 初始化脚本；目标为腾讯云香港 2C4G/70GB + 子域名 + Let's Encrypt。
- **验证**：镜像路由 123 条全为读；`/api/capabilities` 200、老板登录/`/api/auth/me` 200、`POST /api/parts` 返回 404、导出 404、health 200；重启后 auth 库账号仍可登录；手机视口实测只读横幅与设置页签隐藏；`pytest tests/test_cloud_mirror.py` 4 passed，认证回归 32 passed，`npm run build` / `ui:check` / `i18n:check` 通过。
- **未完成**：真实云服务器、域名 DNS、HTTPS 与真实 PostgreSQL 快照恢复演练需等服务器到位；告警按确认暂缓。

### 2026-12-10 · 4.12.4 Mayor 报价权限、客显与 Detal/Mayor 切换

- **Cotizar 只有 admin 能看到**：前端把按钮挂在 `quotations:export` 上，而生成报价的后端接口只要求 `pos:access`；收银员/员工模板没有导出权限，所以整类账号都看不到按钮。改为创建用 `pos:access`（`canCreateQuotations`），历史/删除仍保留 `quotations:export`。
- **Mayor 的 Pantalla 无反应**：`WholesaleOrderView` 的头像按钮只 `$emit('open-display')`，既没有本地处理，父级 `PosView` 也只给 Detal 的头绑定了事件。现在由子组件上报 `display-state` 购物车快照并触发父级开窗，父级广播 `displayPayload()` 时优先使用 Mayor 的快照；切回 Detal 会清空该快照。
- **Detal / Mayor 切换尺寸**：选中项改为 `h-9 / text-12 / px-3` 并加阴影，未选中收成 `h-7 / text-10 / px-2.5`，当前页面一眼可见更大。
- **验证**：现金收银员账号（pos:access，无 quotations:export）在 Mayor 可见 `Cotizar`；点 `Pantalla` 成功打开 `/pos?display=1` 弹窗且无控制台错误；切换按钮实测选中 36px、未选中 28px，Detal/Mayor 双向一致；报价后端测试 10 passed。

### 2026-12-10 · 4.12.4 关账弹窗可读性重做（第二轮）

- **只留一个主按钮**：POS 弹窗内面板不再自带底栏（`show-footer=false`），`Cerrar con autorización` 只出现一次；`Historial` / `Fiscal` 页签底栏只留 `Cerrar`。
- **汇总改内联**：四块等权 KPI 换成一行小字（`Ventas netas del día / Gastos / Devoluciones`），`Diferencia` 单独右对齐放大；盲点模式下 `Esperado / Diferencia` 两列整列隐藏，避免一排“—”。
- **点钞表收紧**：`Diferencia` 独立列取消，差额改为输入框下方 11px 小字；行高压缩到 36px 输入框；空值占位改 `—`，不再用 `0,00` 冒充已填。
- **无流水渠道彻底免操作**：`N Canales sin movimiento · se cuentan como 0` 只做说明，删掉 `Registrar 0` 按钮；没填的渠道直接按 0 参与差额计算，两个 E2E 里对应的点击步骤同步移除。
- **页签与选择器同一行**：班次选择器移到页签右侧，省掉一整行 `CAJERO / CAJA` 容器。
- **历史详情重排**：6 张大卡改为 6 列内联指标条；头部收成 `Turno #N + 状态 +  Cajero + 时间 + Tasa + Imprimir`，重复的 `Ocultar flujo` 改为图标 X；行内入口改成带箭头的文字按钮。
- **验证**：`npm run build` / `i18n:check` / `ui:check` 通过，22 个关账后端测试仍 passed；1366×768 实测空态、平账态与历史详情。对比图 `docs/reports/2026-12-10-cierre/pos-v2-*.png`。

### 2026-12-10 · 4.12.4 日结：关班瘦身、无流水渠道与日结页签

- **关班页瘦身**：`Caja del día` 只留身份条、四个数（当日净销售 / 支出 / 退货 / 差额）、点钞表和固定底栏；删除右栏 `Resumen del cierre`（6 行 Bs/USD 与大字差额重复）、模块卡移入 `Ver detalle del día`，`Guía de cierre` 改为标题旁 `?`。
- **无流水渠道**：后端 `cash-close` 每个渠道补 `has_movement`（只暴露 0/非 0，盲点模式下不泄露金额）；前端把没动过的渠道折成一行 `N Canales sin movimiento` + `Registrar 0` 一键补零，收银员不再固定抄 5 个数。
- **备注条件化**：`Motivo` 只在有差额时出现；`Observaciones` 收进 `+ Agregar nota`；关账成功后不再自动弹 PDF，改由结果态手动打印。
- **X/Z 移出 Caja**：删除 Caja 页常驻的 `Reportes fiscales` 表，完整 X/Z 历史统一在 `Sistema → Terminal Fiscal`（`BackupView` 挂载的 `FiscalReportHistory`）。
- **日结页签**：新增 `Cierre del día`（仅 `shift:manage`），显示未关班次 / 已关班次数 / 当日销售 / 差额，列出当日班次，一键调用 `/api/pos/day-close` 生成合并 ACTA（`/pdf`）；有 OPEN 班次时按 409 文案提示。
- **统一实现**：抽出 `ShiftClosePanel.vue`，钱箱页与 POS `Cierre Z` 弹窗共用点钞、差额、授权入口和底栏；POS 弹窗移除重复的右栏与底部按钮组，弹窗高度放宽到 94vh。
- **验证**：`pytest tests/test_daily_cash_close.py tests/test_daily_close_financials.py tests/test_shift_terminal_and_counted_open.py` 22 passed；`npm run build` / `i18n:check` / `ui:check` 通过；1366×768 真实浏览器验证「一键记 0 → 数 3 个渠道 → Caja cuadrada → 按钮启用」。对比图见 `docs/reports/2026-12-10-cierre/`。

### 2026-12-10 · 4.12.4 UI 模态统一、设备恢复与 Saldos 逾期

- **弹层统一**：审计、费用、采购、供应商、批量导入/手工出入库、现金授权、税控队列、POS 结账与标签等轻量弹层收口到 `BaseModal` / `DialogShell`；删除 `SideDrawer.vue`，全库零引用。
- **表单结构**：统一并登记 `FormSection`；费用、员工、工资概念、供应商表单共用分组卡片；移除死代码客户弹窗。
- **客户详情**：改为 `DialogShell` 居中弹窗，客户名/编码/电话/RIF/欠款移到内容区摘要卡；底部 `Estado de cuenta / WhatsApp / Editar / Eliminar` 对齐商品详情按钮；右上角 X 关闭。
- **Gastos**：表格从 9 列压到 5 列（`Fecha / Descripción / Monto / Método de pago / Acciones`），分类、USD 等值、资金来源收进二级信息。
- **设备与 POS**：首次启动可由收银员领取空闲 caja；设备别名、管理员换机、旧设备 caja 恢复申请/批准/取消；禁用终端恢复与重试说明；`/pos` 深链登录直达 POS；Presupuestos / Facturación 静默快捷键。
- **Saldos 逾期**：客户列表新增 `Vencido` / `Días vencidos`，支持 `>30 días` / `>60 días` 筛选；默认按最老逾期、逾期金额、总欠款排序；客户详情的每张未付发票显示到期日与逾期天数。后端 `aging` entity 增加 `total_overdue` / `max_overdue_days`。
- **i18n 与验证**：补齐 phrasebook；前端 build 通过；`tests/test_aging_asof.py` 6 passed；Saldos 与详情用 mock 账龄数据在 1366×768 验证。
- **文档**：清理 55 个未引用设计稿/旧图/4.5.0 旧手册，归档完成计划与审计快照，补 `docs/README` / `docs/archive/README` 索引。

### 2026-12-10 · 4.12.4 发布准备：版本对齐与备份链路

- **版本统一**：`app/__init__.py`、`frontend/package.json` / `package-lock.json`、`deploy/NovaPOS.iss`、`sw.js` 全部改为 `4.12.4`；`manifest.json` 不参与版本号，PWA 缓存由 `sw.js` 的 `CACHE_VERSION` 控制；`BUILD_DATE` 改为 `2026-12-10`，避免局域网 PWA 继续命中 `v4.12.3` 缓存。
- **每日备份可恢复**：`deploy/backup_daily.bat` 从 `pg_dump -Fc` 改为 plain SQL，zip 内固定为 `database.sql` + `uploads/`，与 `app/services/db_restore.py` 的应用内恢复格式一致；旧 `.dump` zip 不再由每日任务生成。
- **升级前快照**：新增 `deploy/backup_pre_upgrade.ps1`，在 `.env` 轮换和 `--init-db` 之前用旧库凭据执行 `pg_dump`，把 `database.sql`、`uploads/`、`.env`、`license.json`、`.backup_key` 放进 `backups/pre-upgrade-*`；快照失败则安装器停止，不跑迁移。
- **覆盖升级验收**：`deploy/verify_upgrade.ps1` 增加订单明细、商品、库存流水、税票和 uploads 文件数检查，并校验 pre-upgrade 的 `database.sql` 存在且非空。
- **文档**：README、`docs/OPERATIONS.md`、`docs/README.md` 的版本和发布说明同步到 4.12.4；4.12.2/4.12.3 的历史包说明保留。
- **验证**：后端全量 `1356 passed / 11 skipped`（含新增备份归档测试）；`npm run build`、`i18n:check`、`ui:check`、`git diff --check` 通过。Windows 安装器、旧库实升和 PowerShell 脚本尚未在 Windows 实机执行。

### 2026-12-10 · 4.12.3 POS / 库存 / 设置：执行 12 条反馈中的 4–12

- **报价单结果提示**：Mayor `Cotizar` 成功后弹窗显示报价号、`No es una factura fiscal`、PDF/打印结果和 `Imprimir de nuevo`；打印失败也保留报价单并给出明确错误，避免误以为已经开了税票。
- **店铺 Logo**：`SystemSettings` 新增 `logo_url` + Alembic `e8b7c6d5a4f3`；`Sistema → Empresa` 支持上传/替换/删除 PNG/JPG/WebP（2MB 上限），POS 空购物车显示 Logo，未设置时回退到店铺名 + RIF + 地址。
- **盘点**：`Conteo físico` 的 Producto 列不再显示 `Esperando...`；初始 12 行、手动 `Agregar filas`，上限从 500 收到 50，移除触底自动补行。
- **库存导航**：`Entradas y salidas` 改名 `Cargar y descargar`；`Historial de inventario` 改名 `Movimientos` 并放到 `Ajustes de precios` 之后；历史页移除重复的 `Nuevo movimiento` 跳转。
- **收款面板**：底部 `Recibido` 只在 USD 金额大于 0 时追加 `· USD x,xx`，不再出现 `Bs 0,00 / 0,00` 的重复零。
- **Cierre Z 历史**：Cierre → Fiscal 只保留 `Último cierre Z` 摘要（Z 号、日期、最后发票、操作员）；完整 X/Z 历史移到 `Sistema → Terminal Fiscal` 的 `Historial de reportes X/Z`。
- **范围说明**：用户明确暂缓 1（挂单/直接结账模型）、2（单位小数选择）、3（设备绑定体验），本次未改。
- **验证**：`npm run build`、`i18n:check`、`ui:check` 通过；Alembic 在临时 SQLite 上升级到 `e8b7c6d5a4f3`；后端 settings/logo 测试通过；Inventory/Sistema/POS 相关 E2E 批量通过。

### 2026-12-10 · 4.12.3 Fiscal：终端配置收口到 Sistema

- **单一入口**：`Cierre → Fiscal` 的 `Caja y terminal fiscal` 绑定卡移出，改为 `FiscalBindingsCard` 组件，只挂在 `Sistema → Terminal Fiscal`；Cierre 保留 X/Z、`Últimos reportes` 和 Agent 监控，并在状态旁显示当前终端代码。
- **原因**：终端型号、端口、默认机和工位绑定属于安装/管理员配置，不应在收银员日结窗口里重复出现；避免两处配置不同步。
- **接口不变**：仍使用 `GET/POST/DELETE /api/fiscal/bindings` 与 `GET /api/fiscal/my-terminal`。
- **验证**：`npm run build`、`i18n:check`、`ui:check` 通过；POS/Facturación E2E **53 passed**；1366×768 截图确认 Cierre 无绑定卡、Sistema 的 Terminal fiscal 下有绑定卡。

### 2026-12-10 · 4.12.3 Fiscal：删除 Por facturar 前端入口

- **删除范围**：`FiscalInvoiceView` 移除第三个 `Por facturar` 页签、pending 加载/过滤/卡片、`Cierre → Fiscal` 的黄色 pending 提示和加载失败提示；`Facturas` 回到 `Facturas emitidas / Notas de crédito` 两个页签，标题副文案同步收口。
- **保留后端**：`GET /api/fiscal/pending-invoices` 和底层数据保留，不在本次删除范围内；Z 只受 `canPrintReports`（终端状态）控制。
- **文档与测试**：删除 pending 专用 E2E 用例与 phrasebook 文案；`MANUAL_CLIENTE`、`DATA_TOOLS` 移除 `Por facturar` 入口说明；历史日志中的旧入口说明保留为变更记录。
- **验证**：`npm run build`、`i18n:check`、`ui:check` 通过；POS/Facturación E2E 批量通过（用例数从 54 降为 53）。

### 2026-12-10 · 4.12.3 Fiscal：取消 pending 对 Z 的硬锁

- **法规边界**：SENIAT 要求使用税控机时每个营业日打印 `Reporte Z`，并要求销售按规定开票；公开条文没有“存在待开票订单就禁止 Z”的规定。原先的硬锁改为内部控制提示，不再阻止收银员日结。
- **Z 恢复终端状态控制**：`FiscalInvoiceView` 的 `Imprimir y cerrar el día` 只受 `canPrintReports` 控制，pending 不再参与禁用。
- **提示保留**：`Cierre → Fiscal` 仍显示待开票订单数量和黄色提示，文案明确“可以打 Z，但这些销售仍未开票”；pending 加载失败也只提示，不阻止 Z。
- **文案收口**：Z 确认弹窗不再要求“确认今天没有待开发票”，改为说明“Z 不会把 pending 变成已开票”；`Por facturar` 搜索框改为“pedido, cliente o RIF”。
- **验证**：`npm run build`、`i18n:check`、`ui:check` 通过；POS/Facturación E2E 批量通过，pending 用例改为断言“只读清单 + 提示可继续”，不再断言 Z 被锁。

### 2026-12-09 · 4.12.3 Facturación 历史化与 Cierre Z / Fiscal 页签

- **Facturas 历史化**：`FiscalInvoiceView` 的 `Facturas emitidas` 从表格改为搜索 + 日期范围 + 卡片历史；支持按税票号、控制号、订单号、客户搜索，日期默认显示全部（`Hoy` / `Todo` 快捷筛选）；卡片保留 `Anular`、`Reimprimir`、`Nota de crédito` 和原测试 id，客户、开票时间、Bs 总额、状态（`PRUEBA` / `Registrada`）同卡展示。
- **Por facturar 只读页签**：`Facturas emitidas / Notas de crédito` 同排增加第三个页签 `Por facturar`，读取 `GET /api/fiscal/pending-invoices`，列出 `PENDING / FAILED / UNKNOWN` 的税控订单；卡片显示订单号、客户、时间、Bs 总额、状态、失败原因与尝试次数，不提供 `Reintentar` 或开票按钮。
- **Z 日结守住未开票单（已于 2026-12-10 取消硬锁）**：`Cierre → Fiscal` 在存在待开票订单时显示红色 `Reporte Z bloqueado` 提示，并禁用 `Imprimir y cerrar el día`；pending 加载失败同样阻止 Z，没有异常时不占空间。不恢复旧的顶层 `Pendientes de facturar` 入口，`Cierre de caja` 弹窗标题不变。
- **Facturas 外壳**：`FiscalCashierView` 的 `Facturas` 弹层改为 1280px 历史式外壳，固定 header、可滚动 body，内容少时按内容高度居中，不再撑满整屏留大片空白。
- **Reporte X/Z 移入 Cierre**：`Facturas` 不再有 `Reporte` 页签；`PosShiftModal` 在 Facturación（`fiscalMode`）增加 `Fiscal` 页签，内嵌 `FiscalInvoiceView reports-only`，承载原 X/Z、终端绑定、Agent 监控和最近 Z 报表；X/Z 密码与独立操作逻辑不变。
- **顶栏改名**：`PosHeader` 的 `Cierre` 改为 `Cierre Z`，`Presupuestos` 与 `Facturación` 共用；弹窗标题和 tooltip 继续为 `Cierre de caja`，不随按钮改名。
- **文档与 i18n**：`MANUAL_CLIENTE.md` 更新 4.7 与 8.2 的入口说明和 `Cierre Z` / `Reporte Z` 区分；`DATA_TOOLS.md` 更新演示数据落点；`phrasebook.js` 补 `Cierre Z`、`Fiscal`、历史搜索/空态等文案。
- **验证**：`npm run build`、`i18n:check`、`ui:check`、`git diff --check` 通过；主 POS/Facturación E2E **54 passed**（新增 `Por facturar` 只读列表与 Z 禁用断言）；1366×768 截图检查 Facturas 历史卡、`Por facturar` 与 Cierre → Fiscal 的 Z 阻断提示。

### 2026-12-09 · 4.12.3 P1 收银价格口径、税票边界与批量标签闭环

- **挂单取回不再带回旧档位**：`PosView.repriceCartForClient()` 先把每行强制为 `Normal`、清掉 `tier_manual`，再按商品重算；`executeRecallOrder()` 在恢复购物车后调用它。旧挂单即使存了 `Mayor 1` 和旧价，Detal/Facturación 取回也按零售价显示，避免结算时才触发手工改价审批。
- **税票是比 `sale_mode` 更硬的口径**：`create_pos_order()` 对 `FISCAL_INVOICE` 强制局部 `sale_mode="detal"`，折扣、手工改价校验、明细快照、订单头、单号和渠道全部走零售口径；同时把 `FISCAL_CREDIT_NOT_ALLOWED` 门禁排到 Detal 未结清门禁之前，保留税票专属错误码。
- **批量标签真正吃 Excel/CSV**：后端新增 `POST /api/parts/labels/parse`，支持 `.xlsx/.xlsm` 与 CSV，表头别名兼容 OEM/Código/Cantidad/Marca，无表头按前三列，限制 2MB/2000 行并逐行返回错误；前端 `LabelListModal` 增加文件上传、回填、错误列表，并按 OEM 建索引区分唯一匹配、歧义（同 OEM 多商品）和未找到，支持品牌列消歧。
- **验证**：后端全量 `1036 passed / 11 skipped`（排除依赖 BCV 联网的 `test_bcv_rate_history`）；主 Playwright `100 passed`，独立报表套件 `4 passed`，独立 smoke 套件 `10 passed`；前端 `npm run build`、`ui:check`、`i18n:check`、`git diff --check` 通过。
- **未提交**：本轮改动仍在 working tree，未 commit / push / 开 PR。

### 2026-12-08 · 4.12.3 清单收口：整单作废、去手动刷新、屏幕字号、删除商品条码

- **第 5 项 整单作废**：`FiscalInvoiceView` 的待开票和已开票列表新增 `Anular`。已开票订单先走 `credit-note` 开全额红字，成功后再调 `POST /api/pos/orders/{id}/refund` 原路退款并回库；NC 失败不动物流和钱，NC 成功但退款失败只提示重试退款。`RefundPayload.reason` 只进 `POS_REFUND` 审计。`credit_note_status=SENDING/UNKNOWN` 禁止作废；`TEST_ISSUED` 父票不调 NC。
- **第 6 项 去手动刷新**：`FiscalInvoiceView` 删除 3 个 `Actualizar`，改为 20 秒 agent 自动轮询；`CashRegisterView` 的税控报表只在错误态显示 `Reintentar`；`BackupView` 删除汇率历史刷新，`Actualizar puertos` 改名 `Detectar puertos`；`UpdateBanner` 的 `Refrescar` 改 `Aplicar`。首次加载、路由/窗口聚焦、写后自动重取保留。
- **第 11 项 屏幕字号**：`style.css` 在 `@media screen` 内把 `--erp-*` 字号 token 和 `text-[9px]`–`text-[13px]` / `text-xs` 统一 +1px；打印/PDF 模板不受影响。
- **第 12 项 删除商品条码**：`Product.barcode`、唯一索引、schema、商品表单/详情、导入导出模板列、搜索字段、POS 扫码索引全部移除；标签条码改为用 OEM 生成（CODE128/EAN13 自动判断），员工登录条码保留。新增迁移 `d8e9f0a1b2c3`，升级 drop 列、降级恢复可空列；本地 `tos_erp` 已升级，备份 `backups/2026-12-08-products-barcode.csv` 为 0 行（本地库商品 0 条）。
- **清理**：删除 `tests/test_parts_import_barcode.py`，原 `pos-barcode-scan.spec.js` 改为 `pos-scan-oem.spec.js`，测试和脚本不再引用商品条码；`app/plugins/fmcg/models.py` 的包装单位条码保留，不属于商品主档字段。
- **测试**：SQLite 全量 `pytest -q` **980 passed / 11 skipped**；新增 `tests/test_product_barcode_migration.py` 单跑 **1 passed**；前端 `npm run build`、`i18n:check`、`ui:check`、`git diff --check` 通过。OEM 扫码 E2E 因本机 admin 密码与 `.env` 不一致未跑通登录，未记为通过。

### 2026-12-08 · 4.12.3 原清单：打印页脚去品牌、税控报表卡片归位、商品标签改名

- **打印页脚去品牌**：热敏小票、移动订单历史、报价 PDF、采购/收货/交班/日结/工资条 PDF、客户与供应商对账单、报表导出 PDF、财务导出 PDF 统一移除 `Generado por NOVA POS` 等营销落款；`ClientStatementModal` 标题改为 `Estado de Cuenta`。法定抬头、公司名、RIF、地址、票号、金额、税率保持原样。
- **Reportes fiscales 归位**：`CashRegisterView` 的税控报表卡片原来在页面根容器外，导致所有页签都出现且间距错位；现移入 `Cierre de caja` 页签，并补 `fiscalError`。`/api/fiscal/report-events` 非 2xx 不再静默清空，空表仍提示“尚未打印任何税控报表”。
- **商品标签**：`PartEditForm` 的 `Ref. Cruzada` 改为 `Referencia`，`Departamento` 改为 `Categoría`；`ConfiguracionView` 分类页签同步 `Categoría`。导出/模板跨参考表头改用 `Referencia cruzada`，避免与商品编码旧别名 `Referencia` 撞名；导入仍兼容 `Ref. Cruzada`、`Referencia cruzada`、`交叉参考`、`cross_references`。
- **商品图片置底**：`PartEditForm` 的识别信息改为整行，图片区从右上移到表单最底部并改为整行横向排列；图片格改为可换行，窄屏不再横向溢出。详情只读页未改，仍按原布局。
- **测试**：SQLite 全量 `pytest -q` **986 passed / 11 skipped**；新增 `Referencia cruzada` 表头导入用例；`parts-edit` E2E **2 passed**；`npm run build`、`ui:check`、`i18n:check`、`git diff --check` 通过。

### 2026-12-08 · 4.12.3 打印口径修正：Detal 只出 80mm，Mayor 只出 A4，A4 可静默打印

- **口径修正（取代同日 #41 的“结账双出”）**：`Presupuestos` 的 `Detal` 结账默认只出 80mm 内部小票，`Mayor` 结账默认只出 A4 订单/送货单 PDF；两边历史仍保留 80mm + A4 两种补发入口。`Facturación` 结账仍只走税控机，本地不出纸。
- **Facturación 已开票列表**：`FiscalInvoiceView` 的 `Facturas emitidas` 增加 `Reimprimir`，调用新接口 `POST /api/fiscal/documents/{document_id}/reprint`（权限 `pos:checkout`）；终端和票号由 `FiscalDocument` 自身决定，非管理员/非全店历史权限只能重打自己订单的票，仍只支持 PP9。`serialize_document` 补 `terminal_id`。历史弹窗文案改为“请到 Facturas emitidas 重打”。
- **Print Agent 1.2.0**：新增 `print_pdf`，A4 PDF 走本机系统队列，不再必须打开浏览器标签。macOS 用 `lp -d ... -o media=A4`；Windows 用 `pdf-to-printer`（内置 SumatraPDF）。新增 `pdfPrinterName` 配置和 `pdfPrinter` / `pdfPrinterState` / `pdfPrinterReady` 状态；`pdfPrinterName` 为空时只用系统默认非热敏/非虚拟队列或唯一非热敏/非虚拟队列，绝不回退 POS-80 或“打印到 PDF”虚拟队列。macOS 默认队列解析兼容中文本地化输出。安装器/doctor 增加 A4 队列与 Sumatra 依赖检查。
- **前端 A4 helper**：`printOrPreviewOrderA4()` 增加 `printViaAgent` / `previewOnly`；`pdfPrinterReady` 时先尝试 agent 静默打印，失败降级浏览器预览/下载；`previewOnly`（历史“Ver”）永不触发 agent。`usePrintAgent` 增加 `printPdf`，`usePosPrint` 增加 `printPdfViaAgent`。
- **测试**：后端 `tests/test_fiscal_pp9.py` + `tests/test_fiscal_semantics.py` **65 passed**（含新文档重打接口）；前端 `npm run build` 通过；`pos-quote` 2 + `pos-wholesale-print` 1 + `fiscal-entry-boundary` 4 = **7 passed**；`npm run e2e:smoke` **10 passed**；`ui:check`、`i18n:check`、`git diff --check` 通过。Print Agent 手工 smoke：本机 `pdfPrinter=EPSON_L3250_Series`、`pdfPrinterReady=true`；无 A4 队列时 `print_pdf` 返回明确错误，不崩溃。
- **文档**：`ARCHITECTURE.md`、`FISCAL_CONTRACT.md`、`FRONTEND_GUIDELINES.md`、`USER_GUIDE.md`、`WHOLESALE_LOGIC.md`、`MANUAL_CLIENTE.md`、`print-agent/README.md` 同步新口径；#41 条目保留为历史，以本条为准。

### 2026-12-08 · 4.12.3 #41 打印路由边界：Facturación 只走税控机，Presupuestos Detal/Mayor 热敏 + A4

- **口径（已被上方 2026-12-08 打印口径修正取代）**：启用税控时，`Facturación` 结账只由税控机出法律凭证，本地热敏/A4 不再重复出单；`Presupuestos` 下的 `Detal` 与 `Mayor` 结账同时出 80mm 内部小票和 A4 订单/送货单 PDF。
- **历史弹窗**：`PosHistoryModal` 新增 `fiscalCheckout`。非税控历史同时显示 `Ver A4`、`Imprimir A4`、`Ver ticket`、`Reimprimir`；税控历史只提示 `Factura fiscal: reimprima desde Facturación`。
- **A4 统一入口**：新增 `frontend/src/utils/print/orderA4.js::printOrPreviewOrderA4()`。桌面壳用隐藏 iframe 打印；浏览器优先复用结账前同步打开的窗口，避免 `await` 后弹窗被拦截；无窗口或被拦截时下载 PDF。`PosView` 历史 A4 也改走同一 helper。
- **批发**：`WholesaleOrderView` 成功提交后先构造并触发热敏小票，再走原有 A4；热敏失败只告警，不阻断订单。
- **文案**：新增 `Venta completada, pero no se pudo generar el A4.`、`Factura fiscal: reimprima desde Facturación`。
- **测试**：`npm run build` 通过；`pos-quote.spec.js` 2 passed（Detal 快速结账同时校验 A4 PDF 响应，历史断言 A4 + 热敏入口）；`pos-wholesale-print.spec.js` 1 passed（Mayor 历史四个入口）；`fiscal-entry-boundary.spec.js` 4 passed。
- **文档**：`FISCAL_CONTRACT.md`、`ARCHITECTURE.md`、`FRONTEND_GUIDELINES.md`、`USER_GUIDE.md`、`WHOLESALE_LOGIC.md`、`MANUAL_CLIENTE.md` 同步新口径；旧“按模式锁纸型”条目保留为历史。

### 2026-12-08 · SENIAT 税务账本 PR7-A 代扣凭证手工 / CSV-XLS-XLSX / 外部适配器骨架 + 幂等索引

- **范围**：先做不依赖 D8 外部接口的闭环；版本仍 `4.12.3`，新增代扣凭证外部幂等唯一索引迁移，未构建安装包。
- **服务层**：新增 `app/services/tax_withholding_service.py`。支持 `MANUAL` / `IMPORT` / `INTEGRATION` 三种来源，方向 `SALES` / `PURCHASES`、状态 `PENDING` / `RECEIVED` / `ISSUED` / `VOID` 及西语别名；业务唯一键 `certificate_no + agent_rif + subject_rif`，重复同数据返回 `created=False`，核心字段冲突抛 `WITHHOLDING_CONFLICT`；外部接入要求 `external_id`，应用层幂等 + 数据库部分唯一索引双保险。`retencion_bs` 默认按 `iva_bs × pct / 100`，显式传入允许 0.05 分差。CSV/XLS/XLSX 解析兼容西语/英语表头、`1.600,00` / `1,600.00`、`dd/mm/yyyy`、`75%` / `0.75`；导入先全量校验，坏行不写入。
- **API**：`app/routers/accounting.py` 新增 `GET/POST /api/accounting/withholdings`、`POST /withholdings/import`、`POST /withholdings/integration`，分别用 `accounting:view` / `accounting:manage`；审计 `RECORD_WITHHOLDING`、`IMPORT_WITHHOLDINGS`、`RECEIVE_WITHHOLDING_INTEGRATION`。`WITHHOLDING_CONFLICT` 返回 409，导入失败沿用 200 + `status="error"` + `errors`；数据库唯一冲突统一映射为 `WITHHOLDING_CONFLICT`。
- **前端**：`ContabilidadView.vue` 在 `Resumen de IVA` 下新增 `Retenciones de IVA`：期间加载、方向过滤、手工登记弹窗、CSV/XLS/XLSX 导入弹窗、逐行错误、采购/销售/净额合计；补三语文案，删除重复 Contabilidad 文案块。无新增权限码。
- **测试**：`tests/test_tax_withholding_service.py` 8 条（含 `.xls` 解析、唯一索引声明）；`tests/test_accounting_api.py` 补 2 条（共 6 条）；相关后端回归 46 条通过；SQLite 全量 `978 passed / 11 skipped`，PostgreSQL 专用库 `986 passed / 3 skipped`。
- **构建/检查**：`npm run build` 通过；`npm run ui:check` 通过（0 告警）；新增 Playwright `frontend/e2e/contabilidad-withholdings.spec.js` 并修掉 3 条旧选择器/金额格式漂移，smoke 全量 **10 passed**；截图 `docs/reports/2026-12-08-pr7/contabilidad_withholdings.png`；Alembic 新增 `c7d8e9f0a1b2`，HEAD `c7d8e9f0a1b2`；`NovaPOS.spec` 补 `xlrd` hidden import，避免打包后旧 `.xls` 导入缺模块。
- **边界**：D8 接口规范未定，`/integration` 只是骨架；Z 打印仍不自动写 `FiscalZReport`（PP9 `report_z()` 不返回 Z 合计，S1 `total_sales_bs` 口径未真机确认）；`NovaPOS_Setup_4.12.3.exe` 未构建。

### 2026-12-08 · SENIAT 税务账本 PR6 历史回填 + 双库测试 + 交付文档

- **范围**：PR6 收口；版本仍 `4.12.3`，未构建安装包。
- **历史字段回填**：新增 `app/services/tax_backfill_service.py` 与 `scripts/backfill_tax_data.py`。默认 dry-run，只补空值：`Order.client_rif` 用 `Client.rif_or_cedula` 当前值并标 `RIF_ESTIMADO`；`PurchaseOrder.supplier_name_snapshot` / `supplier_rif_snapshot` 用 `Supplier` 当前值，RIF 来源写 `RIF_ESTIMADO`。`FiscalDocument.client_rif` 只输出复核清单，不自动改已开票快照。`--apply` 前自动 `pg_dump`/SQLite 文件备份，失败中止；应用时重新检查空值，预检后被人工改过的记录跳过；审计 `BACKFILL_TAX_DATA`。
- **历史账本回填**：新增 `app/services/tax_book_backfill_service.py` 与 `scripts/backfill_tax_books.py`。只处理已结束期间；无 run 生成 `FIRST`（v1），已有 `LOCKED` 默认跳过，显式 `--reissue-existing` 才生成 `REISSUE`（v+1）。只生成 `DRAFT`，不自动锁版；当前未结束期间不生成。`TAX_BOOK_HISTORY_BACKFILL` 审计日志作为 single-use 开关，存在即拒绝再次执行；执行前自动备份。
- **测试**：新增 `tests/test_tax_backfill_service.py` 4 条、`tests/test_tax_book_backfill_service.py` 4 条，覆盖只补空值、不覆盖、预检后变更跳过、审计、完整期间、DRAFT 跳过、REISSUE、single-use、缺频率/起始日。SQLite 全量 `pytest -q` 为 **968 passed / 11 skipped**；PostgreSQL 全量用专用测试库 `tos_erp_pr6_test` 跑同一套，为 **976 passed / 3 skipped**。
- **构建/检查**：`npm run build` 通过；`npm run ui:check` 通过，PR6 无前端改动，未新增告警。
- **交付文档**：新增 `docs/fiscal/SENIAT_LIBRO_交付说明_4.12.3.md`，含升级步骤、首次配置、日常操作、权限、回填命令、验收矩阵与已知限制。
- **边界**：官方 PDF/TXT/XML 模板、D4 作废口径、Z 打印端点回写、PR7 外部代扣凭证对接仍未完成；历史回填的 RIF/供应商快照为当前档案估算值，必须逐户复核。

### 2026-12-08 · SENIAT 税务账本 PR5 Contabilidad API + UI

- **范围**：把 SENIAT 税账从 `Reportes` 拆到独立 `Contabilidad`，完成 PR5 后端 API、前端页面、侧栏/权限/i18n 接线；版本仍 `4.12.3`，未构建安装包。
- **后端**：`app/routers/accounting.py` 扩展为完整 API：`tax-profile` 读写、`tax-periods`、`tax-books` 列表/详情/生成/锁版/重出、`vat-summary`、`fiscal-terminals`、`z-reports` 查询/手工/导入、`tax-books/{id}/export`。`POST tax-books` 的 `Z_RECONCILIATION_FAILED` 返回 409 并带 `reconciliation`；`PUT tax-profile` 用 Pydantic 校验，SPE 强制双周；Z 导入全量校验失败返回 200 + `status="error"` + `errors`，不写入。`list_tax_periods()` 补月度/双周倒序并止于 `tax_start_date`；`entry_dates()` 批量回填 `source_date`。
- **前端**：新增 `frontend/src/components/ContabilidadView.vue`：税务身份摘要/空态、期间 `BaseSelect`、三页签 `Libro de Ventas` / `Libro de Compras` / `Resumen de IVA`、生成/锁版/重出/导出、六张汇总卡、销售 Z 对账卡与 Z 表、`BaseTable` 行表 + footer、Anuladas、版本历史、税务身份/锁版/重出/导出/手工 Z/导入 Z 弹窗、VAT 汇总。testid 按 v3 约定落地。
- **接线**：`App.vue` 注册 `accounting` 页面；`Sidebar.vue` 图标 `BookOpenCheck` / `LibraryBig`；`registry.js` core 组新增 `accounting`；`ReportsView.vue` 移除 `sales_book` / `purchases_book` / `vat_summary` 页签及 `TAX_BOOKS` / `isTaxBook` / `setFullMonth`；`staffPermissions.js`、`UsersView.vue`、`role_templates.py` 同步 `accounting:view/manage/reissue/export`；`useI18n.js`、`phrasebook.js`、`StatusBadge.vue` 补齐三语文案与状态映射。补了中文缺失的 `Alertas`、`Generado por`、`documentos`、VAT 卡、代扣 flags 等 29 个 key。
- **边界**：`SECTION_PERMISSIONS` / `actor_allowed` 未改，旧 `/api/reports/center/*` 税账 section 仍认 `financial:view`；Z 打印端点仍未写 `FiscalZReport`；官方 PDF/TXT/XML 样例未到，导出仍为 `BORRADOR` / `PROVISIONAL-2026-12-08`。
- **验证**：`npm run build` 通过；`npm run ui:check` 通过，新组件未新增告警；`pytest -q` 为 **960 passed / 11 skipped**（新增 `tests/test_accounting_api.py` 4 条、`list_tax_periods` 1 条）。Playwright 1440×1000 验收空期、含行账本、Z 对账、VAT、Z/导出弹窗、暗色、中文/西语，均无 console / pageerror。本地 PostgreSQL `alembic current` 为 `f6a7b8c9d0e1`，`alembic check` 无漂移。
- **未做**：PR6 历史回填/双库测试/交付文档；PR7 外部代扣凭证对接；`NovaPOS_Setup_4.12.3.exe` 未构建。

### 2026-12-08 · SENIAT 税务账本 PR4-A 工作版导出

- **范围**：PR4 先落工作版 PDF / TXT / XML 与导出 API；官方列序、golden sample、旧 API 下线均未动。
- **新增** `app/services/tax_book_export_service.py`：三格式共用同一套 `TaxBookEntry` 行和 `run` 合计，不重算金额。PDF 横向 A4，带 RIF、Razón social、期间、版本、页码和 `BORRADOR` 水印；TXT 为 Tab 分隔 UTF-8 + CRLF；XML 根节点 `<Libro>`，带 `estado="BORRADOR"`、`plantilla="PROVISIONAL-2026-12-08"`。空期保留 `NO HUBO ACTIVIDAD COMERCIAL`，XML 用 `sinActividad="true"`。
- **新增** `app/routers/accounting.py`：`GET /api/accounting/tax-books/{run_id}/export?format=pdf|txt|xml`，权限 `accounting:export`；返回 `Content-Disposition`、`X-Tax-Book-Template`、`X-Tax-Book-Provisional`。`ALL_PERMISSIONS` 补 `accounting:view/manage/reissue/export`。
- **文件名**：`Libro_Ventas_YYYYMMDD_YYYYMMDD_vN_BORRADOR.{pdf,txt,xml}`；采购为 `Libro_Compras_*`。
- **测试**：`tests/test_tax_book_export.py` 6 条覆盖三格式同源、空期、采购代扣列、未知格式、导出 API 与 404；全量 `pytest -q` 为 **955 passed / 11 skipped**。
- **限制**：列序和字段名是工作版；D2/D3 官方样例未到，不能当正式申报件。采购侧 `N° control` 暂为空，因为 `PurchaseOrder` 没有控制号字段。

### 2026-12-08 · 文档目录重整
- 活文档留 `docs/` 顶层；历史快照移入 `docs/archive/`（含 `archive/payroll/` 四篇工资试跑）
- 方案类移入 `docs/plans/`（终端身份清单、优化排期定稿）；一次性报告移入 `docs/reports/`
- `docs/README.md` 重写：目录分层 + 全量索引 + 单一事实源
- 本文件此前的旧路径引用保留原样，属历史记录，不再回改

## 2026-12-08（SENIAT 税务账本 PR1 + PR2-A / PR3-A / PR3-B 代扣）

- **范围**：数据层 + 服务层骨架，不接 API / UI / 导出；`4.12.3` 版本号保留。
- **新增表**：`tax_profile`、`tax_book_run`、`tax_book_entry`、`tax_withholding_record`。账本行用 `run_id + source_type + source_id` 唯一键，不再用多态 `doc_id`；头表带期间、版本、锁版和合计字段。
- **补字段**：`Client.tax_agent_type / spe_valid_until`；`FiscalDocument.client_tax_agent_type / retencion_* / additional_iva_* / invoice_channel`；`PurchaseOrder.supplier_*_snapshot / retencion_*`。
- **迁移**：`a9b8c7d6e5f4`（第 96 个）。SQLite 空库 `upgrade` / `downgrade` 往返通过；本地 PostgreSQL 已升级，`alembic check` 无漂移。后续 `f6a7b8c9d0e1`（第 97 个）给 `tax_book_run` 补 `notes` / `generated_at` / `generated_by`。
- **PR2-A 服务层**：新增 `app/services/tax_book_service.py`，实现 `resolve_period`（自然月 / 双周，首期锚定 `tax_start_date`）、`tax_profile` 读写（SPE 显式时强制双周，未确认不填默认频率）、期间对齐校验、run 创建 / 重复草稿拦截 / 锁版 / 重出、销售与采购快照、余额校验、空期标记、`run_hash`；重出会生成新版本并重新取当前源数据。服务层不 commit，事务由调用方控制。
- **PR3-A 非代扣骨架**：空期锁版写 `NO_HUBO_ACTIVIDAD`；`collect_voided_sales_documents` 输出内部 `Anuladas` 清单（票号、控制号、原因、金额），`VOIDED` 不进合计；贷项以负数行进入，`row_flags` 标 `CREDIT_NOTE` 与 `PARENT_DOCUMENT_ID:<id>`；`collect_z_reports` / `reconcile_z` 汇总有效且未标记差异的 Z（排除 FAILED/VOID/DIFF），`lock_tax_book_run` 在 `libro_total - z_total != 0` 时拒绝锁版（非空销售账本无 Z 也拒绝）。采购账本不要求 Z。
- **Z 报告录入/导入服务**：新增 `app/services/fiscal_z_report_service.py`。`record_z_report` 支持手工录入并做 `terminal_id + z_no` 幂等；`parse_z_report_file` / `import_z_reports` 支持 CSV / TXT / XLSX，兼容西语表头、`1.234,56` 金额、`dd/mm/yyyy` 日期和标题行；导入先全量校验，任何一行失败都不写入，全部通过后按终端 + 业务时间升序写入。`erp_total_bs` 默认按同一终端上一份 Z 到本份 Z 的有效税控单据汇总，首个 Z 优先按发票号区间；`diff_bs = erp_total_bs - total_bs`。税控 Z 打印端点、API、UI 仍未接。
- **PR3-B 销售/采购代扣、免税与 Z 例外**：`tax_book_service.py` 新增 `is_valid_rif`、销售侧 `_sales_withholding` / `_sales_withholding_for_entry`、采购侧 `_purchase_withholding`。销售侧按客户 `client_tax_agent_type`：SPE / STATE / PRECIOUS_METALS 且 RIF 有效 75%，客户 RIF 无效、本店 RIF 无效、缺控制号/发票号、IVA 未分列、汇率 0、金额不平 100%，普通客户 0。采购侧仅在本店 `profile.taxpayer_type` 为同类身份时算 75% / 100%，`UNKNOWN` 为 0。贷项按原票比例 × 贷项 IVA / 原票 IVA 反向冲回，原票缺失回退快照。`populate_tax_book_run` 的采购分支已加载并传入 `profile`；免税行标 `EXEMPT` / `EXEMPT_WITH_IVA`。`lock_tax_book_run` 支持 `allow_z_exception=True` + 原因放行 Z 差异，`status_flag=Z_DIFF_EXCEPTION`，原因与金额写 `notes`；重出可写原因。`TaxBookRun` 补 `notes` / `generated_at` / `generated_by`，迁移 `f6a7b8c9d0e1`（第 97 个）。
- **测试**：`tests/test_tax_books_models.py` 覆盖默认值、账本行唯一键、代扣凭证幂等；`tests/test_tax_book_service.py` 16 条覆盖期间、profile、期间对齐、销售快照 / 内部单隔离 / 锁版 / 重出、采购快照、重复与已锁期间拦截、空期、Anuladas、贷项父子标记、Z 汇总 / 缺失 / 差异拦截、Z 例外放行、销售 75/100/0、贷项冲回、本店 RIF 无效、采购 75/100；`tests/test_fiscal_z_report_service.py` 5 条覆盖手工幂等 / 冲突、CSV 边界与重复导入、XLSX 西语金额日期、坏行全批回滚、文件内重复。全量 `pytest -q` 为 **949 passed / 11 skipped**。
- **未做**：PR4 官方 PDF/TXT/XML 导出，PR5 `Contabilidad` UI / Z API 接线，PR6 回填与交付，PR7 外部对接均未开始；D4 作废口径、D2/D3 官方样例、D8 对接接口仍待补。

## 2026-12-08（开发机统一入口 + 全模块 demo seed）

- **统一入口**：新增 `scripts/dev`（start/stop/restart/status/open/gui/reset/seed/fresh）和根目录 `NOVA DEV.command`；只允许本地 `TK_DATABASE_URL`，避免误清远程客户库。
- **GUI**：新增 `scripts/dev_console.py`，标准库 HTTP + SSE，`127.0.0.1:8765`；状态卡、启停按钮、数据计数、确认弹窗、实时进度条和日志。底层脚本用 `@@STAGE@@` 上报阶段。
- **数据范围**：`db_data.py` 新增 `clear --scope dev`，清全部业务表 + 税控表，保留 `adminuser` / `staffuser` / `system_settings` / `categories` / `units`，不写首次 Setup 标记。
- **Profile 修正**：`demo`=4.500 销售 / 150 采购 / 600 SKU / 80 客户；`small`=120/30/60/60；`standard` 是 demo 别名；`huge`=30.000/600/1.200/200。旧的 `standard=450.000` 与 `huge` 倒置配置废弃。
- **补充 seed**：新增 `scripts/seed_demo_extras.py`，补现金日结、7 天 BCV 汇率、10 个 DEMO 员工、3 个工资周期（PAID/APPROVED/DRAFT）、30 张工资单、付款/预支/福利/结算/工资条/银行导出，以及 Mock 税控终端/绑定/Agent、2 张正票、1 张全额红字票、1 张失败票、4 条事件、1 张 Z 报表；退款记录补退款行，退款数量随销量缩放。
- **验证**：`pytest -q` 为 924 passed / 11 skipped。真实 Mac 开发库已备份到 `backups/pre-dev-reseed-20261208-002816.dump`，随后执行 `./scripts/dev seed demo`，得到 4.500 销售 / 600 SKU / 30 工资单 / 4 张税控文档；`./scripts/dev restart` 已通过，API 8000、Vite 5173、PostgreSQL 5432 全部在线。

## 2026-12-07（4.12.3：税控全额 Nota de crédito）

- **诉求**：ACLAS PP9 Plus 已激活并能在 `Facturación` 出 X；客户需要把一张已开出的税票退回/红冲。PP9 不支持作废原票，只能引用原票号、日期和税控机注册号开 `Nota de crédito`。
- **后端**：`POST /api/fiscal/documents/{document_id}/credit-note`（`fiscal:manage`），请求体 `{reason}`。按原发票的 `FiscalDocumentLine` 复制负数红字行，沿用原发票的付款拆分和 IGTF，生成独立 `FiscalDocument(document_type=CREDIT_NOTE, parent_document_id=原票)`；原票状态保持 `ISSUED`，另用 `credit_note_status` 标记是否已红冲。
- **PP9**：调用已有 `Pp9Driver.issue_credit_note()`；必须带 `affected_invoice_no`、`affected_invoice_date (DD/MM/YYYY)`、`affected_serial`。原票有 IGTF 时沿用 Flag 50 开关逻辑；成功以 S1 的贷项计数器递增确认，失败保留 `FAILED`/`UNKNOWN`，不自动重试 UNKNOWN。
- **库存/资金边界**：红字票只冲税控凭证和金额，**不自动回库存、不自动退款**；客户退货仍走 `Presupuestos → Devolver`。Mock 终端可完整跑通红字票数据链路。
- **前端**：`Facturación → Facturas (F6) → Facturas emitidas` 每张已开票行增加 `Nota de crédito`；新增 `Notas de crédito` 页签展示红字票及原票号。操作需 `fiscal:manage`，弹窗强制填写原因，明确提示“只能全额、不可撤销、不动物流”。
- **测试**：新增 `tests/test_fiscal_credit_note.py` 3 条（Mock 全额红冲与重复拦截、现金权限拒绝、PP9 payload 引用原票号/日期/注册号且付款合计一致）；本地 `pytest tests/ -q` 为 924 passed / 11 skipped，前端 `npm run build` 通过。无数据库迁移。
- **提交与构建**：功能提交 `f5a3ce4`（`feat/fiscal-credit-note`）；Windows 构建 run `47929289880` 成功，installer ProductVersion 核对为 `4.12.3`。`NovaPOS_Setup_4.12.3.exe` SHA256 `243EAAD573E610016BD16A5C7B22E7903C945B0D043E55EBAF4E04E59AC0D9B2`；便携版 `NovaPOS_4.12.3_portable_x64.zip` SHA256 `66136DAA15292EC373360B1FDC98CB08382BBA29E5A5C59ABB6F1564E6AAE75A`。
- **未验收**：尚未在真实 PP9 上打出一张红字票；真机验收需确认 S1 贷项计数器递增、票面引用原发票、红字金额和 IGTF 正确。UNKNOWN 状态没有人工回填入口，现场需先看机器是否已出票。

## 2026-12-07（4.12.2：打印代理多机共用与安装器角色配置）

- **版本与提交**：`5cc1091` 发布提交（主体 `02ffc72` + 安全修复 `1a78f7a` + Inno 修正 `5cc1091`），版本统一升到 `4.12.2`（后端、前端、安装器）；无数据库迁移，Alembic HEAD 仍为 `ab12cd34ef56`。本地分支 `4.12.0-branding` 以 fast-forward 推送到 `main`。
- **打印代理**：`7f64168` 增加 TCP 9100 RAW 中继（`relay.js`）与客户端队列脚本；主机只绑定本机 USB 队列，客户端仍各跑一份 `agent.js`，前端固定连 `ws://127.0.0.1:8899`。`8cb7f16` 把角色配置、自启动、自检接入安装器；`71d435c` 让向导页写主机 IP 文件时检查返回值。
- **安装器加固（`02ffc72`，7 文件 +69/−27）**：
  - `deploy/NovaPOS.iss`：`printerhost` 去掉 `checkedonce`，默认不勾选，避免新客户机默认被当成打印主机；客户端 `[Run]` 固定 `-Role client`，不再跑 `auto`；客户端 IP 页必填并校验 IPv4；写 `{tmp}\novapos-print-host.txt` 失败直接阻止安装；打印页文案改为“主机勾选后不出现，客户端必须填 IP”。
  - `print-agent/windows/configure-role.ps1`：`auto` 模式下显式 `HostAddress` 优先于旧配置；主机找不到热敏队列时优先复用已有 `relayPrinter`；`Find-ThermalQueue` 排除 `NOVA_RELAY_*` 与 `\\` 网络端口，避免中继回环；客户端同时写 `relayPort`。
  - `print-agent/windows/setup-network-printer.ps1`：新增 `Resolve-PrinterDriver`，依次尝试英文 `Generic / Text Only`、西语 `Genérico / Solo texto` 及 Generic/Text 驱动。
  - `print-agent/windows/doctor.ps1`：修复错误明细重复追加导致 `$script:Errors` 自增长。
  - 后续 `1a78f7a`（2 文件 +18/−7）：主机复用旧 `relayPrinter` 时也排除 `NOVA_RELAY_*`/`\\` 端口，避免中继指回自己；`doctor.ps1` 的汇总行改走独立 `Report-Summary`，不再把 summary 塞进 `Errors`。
  - `5cc1091`（1 文件 +2/−2）：修正 `GetDoctorIssues` 拼消息时行首 `#13#10` 被 ISPP 当成预处理指令的问题；首次 Windows 构建 `47903861554` 因此失败，修正后重建成功。
- **升级保护**：安装器升级前备份并在装完还原 `agent.config.json`；主机 `relayEnabled=true`、`relayPrinter` 不被覆盖；客户端必须重填主机 IP，避免旧队列指向旧主机。
- **边界**：4.12.2 尚未在 Windows PowerShell 5.1 实机执行，脚本只做静态审查；最终验收需新机安装后看主机 8899+9100 监听、客户端 `POS-80` 端口 `NOVA_RELAY_9100`、`instance\print_diag.json` 的 `doctor.passed=true`。三台现役机不重装，本包用于以后新机。
- **CI**：4.12.2 发布提交 `5cc1091` 的 CI `47905084198`、E2E `47905084190` 均成功；本地 `pytest tests/ -q` 为 917 passed / 11 skipped，前端 `npm run build` 通过。
- **Windows 包**：4.12.2 由 `windows-build.yml` 在 tag `v4.12.2` / `5cc1091` 构建，run `47904956089` 成功。`NovaPOS_Setup_4.12.2.exe` 约 404 MB，SHA256 `64E57DF8BA90EF58CC980C40AF6F414E34559299BE60580A02D086EE29E41AA2`；便携版 `NovaPOS_4.12.2_portable_x64.zip` 约 60 MB，SHA256 `8B343A1BD0EF694219C1EE4CD63489568D064036F31D565ACEA09C35AA8246DC`。安装器 ProductVersion 已核对为 `4.12.2`。

## 2026-12-07（4.12.1：终端号漂移导致「已开班却被要求开班」）

- **版本与提交**：`00388dc` 修复，版本统一升到 `4.12.1`（后端、前端、安装器）；无数据库迁移，Alembic HEAD 仍为 `ab12cd34ef56`。
- **根因**：终端号存在浏览器 `localStorage`，换源、换浏览器或清缓存后会生成新终端号（现场为 `caja-mjmg2x56zu`），POS 按新终端号找不到旧抽屉（`caja-63c4703b57`），而班次列表不按终端过滤，出现“POS 未开班、列表在班”。
- **自愈**：`GET /api/pos/cash-close`、`GET /api/pos/shifts/current` 返回同一操作员在另一终端的 OPEN 抽屉摘要 `other_terminal`；新增 `POST /api/pos/shifts/current/reclaim`（`pos:checkout`），把本人 OPEN 抽屉改绑到当前终端，写 `SHIFT_TERMINAL_RECLAIM` 审计；钱箱页显示红框和 **«Reclamar esta caja para este terminal»**。
- **防漂移**：前端支持 `?t=caja1` / `?caja=caja1` 固定终端号并写回 `localStorage["novapos_terminal_id"]`；每台收银机应使用固定快捷方式，一台机器只用一个终端号。
- **边界**：认领只允许同一操作员，不能跨收银员认领；但共用账号时仍可互相改绑，必须坚持一收银员一账号。POS 开班弹窗尚未显示认领入口，现场需到 `Cierre de Caja` 操作。
- **测试**：新增 `tests/test_shift_terminal_reclaim.py` 3 条（漂移提示→认领→恢复、无班 404、无终端头 400）；`tests/test_shift_lifecycle.py` 改为字段断言。`00388dc` 的 CI `47873393837`、E2E `47873394123` 均成功。
- **Windows 包**：4.12.1 由 `windows-build.yml` 在 tag `v4.12.1` / `a95287e` 构建，run `47888539587` 成功。`NovaPOS_Setup_4.12.1.exe` 约 404 MB，SHA256 `98634AE3D71D7EDC575FD9D8D3C5EE4A060B6C0A93C485F5F387EC39EDA17D0E`；便携版 `NovaPOS_4.12.1_portable_x64.zip` 约 60 MB，SHA256 `061EF15504EEA9A1998A888C08A101FECAB62905230208B78F1BEB5346DA10EA`。4.12.0 旧包基于 `b4ce752`，不含本次终端号修复。
- **CI**：4.12.1 发布提交 `a95287e` 的 CI `47885554209`、E2E `47885554262` 均成功；本地 `tests/test_shift_terminal_reclaim.py` 3 passed，前端 `npm run build` 通过。

## 2026-12-07（4.12.0：主页今日口径、退款冲正、审计红线与 Windows 交付包）

- **版本与提交**：`main` 基线 `b4ce752`；PR #18 合并提交 `9973471`，后续审计修复 `e664abe`、`b4ce752`。后端、前端、安装器统一 `4.12.0`。
- **主页**：`2cda251` 将 Dashboard KPI 改为 `America/Caracas` 当天（请求 `start_date=end_date=今天`），趋势图保留近 7 天并标注 `Últimos 7 días`。
- **退款**：`d3ba614` 修复整单退款在利润汇总与今日净销售中双重扣减；退款仍按实际渠道和班次落账。
- **CI/E2E**：修复 Alembic schema 漂移、PostgreSQL 测试 `TRUNCATE` 等锁、前端 ECharts 未使用特性导致 bundle 超限；6 个独立 spec 从主套件隔离，`global-setup` 统一开班，修复四档客户/报表导出/F8 角标/收银员 POS 模式选择器漂移，以及工资档案与员工页对 computed 直接 `.find` 的报错。最终本地主 E2E 83 passed、smoke 9 passed、reportes 7 passed；GitHub PR #18 的 Frontend、Backend、Playwright 全绿。
- **审计红线（`e664abe`）**：#1/#2 Agent 连接错误归 `UNKNOWN` 且 `retryable=False`，禁止自动重试/切机重打；#3 failover 新建第二张单据，主机 `FAILED` 记录保留并记 `FISCAL_FAILOVER`；#4 关班差异 >0.01 必须管理员密码/员工条码真实授权，自由文本 `authorized_by` 不再放行；#5 CAS 编辑目标库存非负；#6 `Activo=No` 不能归档有库存商品；#8 终端探测同步 `last_invoice_no` 前记 `FISCAL_SEQUENCE_GAP`；#11 同操作员同营业日 ≥3 终端开班写 `SHIFT_MULTI_TERMINAL_WARNING`；#15 Anular 反冲先 `FOR UPDATE` 锁行。
- **用户拍板（`b4ce752`）**：#10 旧 `INTERNAL_SALE + PENDING` 孤儿单重置为 `NOT_REQUIRED`；#17 `tax_rate` 严格只收 `0–1`，`>1` 直接 400（CSV 导入的 `IVA (%)` 列仍保留百分号换算）；#18 流水读取/导出恢复要求 `transactions:history`。
- **迁移**：`d9e0f1a2b3c4` 清理 schema 漂移；`a1b2c3d4e5f6`（revision `ab12cd34ef56`）只重置孤儿 `INTERNAL_SALE + PENDING`，不动 `FISCAL_INVOICE + PENDING`。当前 HEAD `ab12cd34ef56`，95 个迁移。本地业务库已从 `b8c9d0e1f2a3` 升到 `ab12cd34ef56`，`alembic check` 无漂移；升级前备份在 `DB_Backups/tos_erp_20261207_pre_ab12cd34ef56.dump`。
- **测试**：本地 SQLite 914 passed / 11 skipped；PostgreSQL 922 passed / 3 skipped；装机冒烟通过。
- **Windows 包**：`windows-build.yml` 在 `main@b4ce752` 构建，run `47848056076` 成功。`NovaPOS_Setup_4.12.0.exe` 约 404 MB，SHA256 `5B5DE81A5C431D929BA673CD03666EA923A93F94D6B11A3E490B5075C6FEF143`；便携版 `NovaPOS_4.12.0_portable_x64.zip` 约 60 MB。便携版不注册服务，仍需 PostgreSQL/.env/License，仅用于测试、排障和应急，不是客户正式部署。
- **客户机安装**：首次安装因 `postgres` 密码认证失败中断；根因是安装器需要现有 PostgreSQL 超级用户密码，不是安装包损坏。已在管理员 PowerShell 中临时将 `pg_hba.conf` 回环行改为 `trust`、重置 `postgres` 密码、恢复 `scram-sha-256`。客户机无真实业务/税控数据，确认后执行 `DROP DATABASE tos_erp WITH (FORCE)` 并由安装器重建；有真实税控发票时禁止此操作，必须走保留数据升级或备份恢复。
- **客户手册**：`docs/MANUAL_CLIENTE.md` 更新到 4.12.0 口径，补充先开班再销售、退货必须管理员密码、关班盲点/差异真实授权、五种收款渠道、商品归档边界和可选税控开票流程；生成西语客户版 PDF，供门店交付。

## 2026-12-05（4.11.4：客户机首装由客户自设账号 + 随机 superadmin 救场）

- **诉求**：客户机装好后第一次打开，不预设管理员密码，由客户自己设账号；同时供应商保留一个能进去救场的账号。固定密码写在安装包里等于公开，因此改成每次装机随机生成。
- **后端**：`config.py` 新增 `TK_SUPERADMIN_USER`（默认 `superadmin`）/ `TK_SUPERADMIN_PASSWORD`；`app/main.py` 启动时只在账号缺失时创建，已存在不覆盖（避免界面改过的密码被 `.env` 打回）。`setup-status` 判据改为**标记优先**：`instance/setup_required` 存在即 `setup_needed: true`，与库里已有账号无关；`POST /api/auth/setup` 在有标记时允许与 `superadmin` 并存建客户的号，无标记时保持「初始化过就 400」，并对重名（含 `superadmin`）返回 400。
- **安装器**：`deploy/TOSERP.iss` 删除管理员密码页、`post_install.bat` 的 `%2` 传空；`post_install.bat` 与手工 `install_all.bat` 都改为随机生成 `superadmin` 密码 → 写 `.env` + 安装目录 `superadmin.txt`（ACL 仅 Administrators/SYSTEM），并写 `instance\setup_required` 强制首启进 Setup。
- **验证**：新增 `tests/test_first_run_setup.py` 4 条（标记存在时 superadmin 不挡 Setup、无标记仍拒绝二次初始化、重名拒绝、密码长度）；鉴权回归 19 passed。
- **未做 / 边界**：Windows 安装包未重打（4.11.4 只在代码里）；`superadmin` 不出现在 `/api/staff`（只列 StaffUser），但用户名本身可被猜到，安全性只依赖「每台机器随机密码 + 登录限流」；要再加一层可在登录页不提示、或限制 `superadmin` 仅本机登录。

## 2026-12-05（hard reset：彻底清空 + 首次 Setup 标记）

- **问题**：`factory_reset` 按外键连通性保留税控及其关联行，一台演示机清完还剩 27 张订单、8 个商品、7 个班次；同时 `.env` 里显式 `TK_ADMIN_PASSWORD` 让后端每次启动都把删掉的管理员重建，Setup 永远出不来。
- **新增 `--scope hard`**（`scripts/db_data.py`、`scripts/factory_reset.py --hard`）：`TRUNCATE` 全部 54 张应用表（**含 5 张税控表**）`RESTART IDENTITY CASCADE`，只保留 `alembic_version`；SQLite 路径退化为逐表 `DELETE` + 清 `sqlite_sequence`。交互确认要求输入 `HARD RESET`。
- **首配标记**：hard 重置后写 `instance/setup_required`；`app/main.py` 启动时若存在该文件，跳过「按 .env 自动建管理员」；`POST /api/auth/setup` 成功后删除标记。`instance/` 已加入 `.gitignore`。
- **验证**：本机执行 `factory_reset.py --hard --yes --keep-files` → 全表 0 行、`alembic_version = a7c1e9f2b6d4`、标记已写；重启后端 `setup-status` 返回 `setup_needed: true`、`adminuser` 0 行。`tests/test_audit_fix_group1.py` 12 passed（不受标记影响）。
- **边界**：hard 会删 SENIAT 法定凭证，只允许开发机 / 出货前演示机使用；客户机沿用 `factory`。

## 2026-12-05（4.11.3：六批审计 39 项修复 + 契约文档同步）

- **性质**：外部模型（DeepSeek V4-Pro）分六批审前后端与测试，产出 39 项修复。完整清单、每项回滚命令、以及“只有构建验证”的 9 项，见 `docs/archive/audits/AUDIT_2026-12-05_FINDINGS.md`。
- **金额/账务（F1–F12）**：退款计入利润冲减、FIFO 按到期日、回款币种与渠道冲突拒绝、税率入口硬边界、缺成本不再伪装成毛利、部分退款后补开票按净额等。
- **库存（G1–G8）**：商品编辑改 `expected_stock` CAS（409 而不是静默覆盖）、库存变动一律写 `InventoryTransaction`、手工流水 `request_id` 幂等、删除流水改 `REVERSAL` 冲销、负库存无路径。
- **权限（P1–P4）**：`shift-handover` 收紧到 `shift:manage`；`GET /api/pos/cash-close` 去掉写副作用；分页接口 `client_id` 叠加范围；通配符 `"*"` 只对管理岗位生效且禁止写入员工档案。见 `docs/archive/audits/SECURITY_PERMISSIONS_AUDIT.md` 2026-12-05 一节。
- **税控（T1–T4）**：单据头与支付明细按退后净额、`FISCAL_SEQUENCE_GAP` 号段告警、Mock 序号取库内最大值 +1、终端探测改 `fiscal:manage`。见 `docs/FISCAL_CONTRACT.md` §19。
- **前端（W1–W11）**：批发单 `request_id` 组件级复用（W1，唯一 BLOCKER）、批发折扣与后端同口径、挂单保留 `unit_code/base_quantity`、离线队列失败单可导出追索、预览 TOTAL 不再为 0、`parseMoneyInput("1.000.000")` 不再变成 1000。
- **测试（批次 6 盲区）**：新增 27 条覆盖真实鉴权链、发票号查重、token 吊销、3% IGTF 恒等式的测试；`session.delete(tx)` 物理删除路径已不存在。
- **验证**：SQLite `762 passed / 9 skipped`；PostgreSQL `768 passed / 3 skipped`；装机冒烟通过；`npm run build` 838ms；**零迁移**（HEAD 仍 `a7c1e9f2b6d4`，84 个版本）。
- **F9 门禁修正（F9+，我方复核后的追加修复）**：`IGTF_CASH_CHANNEL_MISMATCH` 原判据只看 `"cash"` 子串，`Cash_Bs` 被当成外币现金，**玻利瓦尔现金开税控票直接 400、结不了账**。改为按声明语义分两支：声明外币现金（`usd`/`divisa`/`dolar`）要求净 `cashUsd > 0`；声明通用现金（`cash`/`efectivo`/`billete`）要求 `cashUsd` 或 `cashBs` 任一 > 0；不带 `payment_splits` 的旧客户端不跑门禁，保持「Cash_USD 即全额现金」历史口径。门禁只管通道矛盾，计税口径仍只由 `calculate_igtf` 决定（只认 `cashUsd`）。新增 4 条可证伪用例（Bs 现金放行 / USD 现金无美元现金仍拒 / 通用现金全卡仍拒 / 旧客户端无拆分仍计全额）；SQLite 全量复跑 **766 passed / 9 skipped**。
- **文档同步**：`docs/API.md` 新增「2026-12-05 契约变更」节；`docs/FISCAL_CONTRACT.md` 新增 §19；`docs/archive/audits/SECURITY_PERMISSIONS_AUDIT.md` 新增第五刀。
- **已知未修**：`IGTF_CASH_CHANNEL_MISMATCH` 会把 `Cash_Bs` 的税控票打回（含 `cash` 即命中），现场安装前必须处理，见 FINDINGS 第四节第 1 条。
- **未做**：安装包仍是 4.11.1/4.11.2，需 Windows 重打包并复跑升级验收；`docs/CLOUD_MIRROR.md` 两处设计缺口未改。

## 2026-12-04（Sistema 12 项验收改造：教程栏 / 默认页 / 全店挂单池）

- **S1 Empresa**：补 `email` 输入并接入 `/api/settings`；其余票面字段保持现状，避免为“更详细”堆没有业务消费方的字段。
- **S2 Seguridad operativa**：删除“退款金额 / 退款比例”两条死设置（前端 + API 响应/保存），保留采购价格两条；退款继续统一走管理员密码红线。数据库旧列保留，避免旧备份恢复失败，但不再暴露。
- **S3 Usuarios**：桌面右栏改为固定“Guía rápida”教程；账号详情移到 `SideDrawer` 抽屉，点行打开，编辑/删除在抽屉底部。
- **S4 Respaldos**：`Limpieza de base de datos` 更名为 `Compactación de base de datos`，明确说明 PostgreSQL `VACUUM` 只回收内部空间、不删除业务数据、也不保证文件变小；按钮改中性色。
- **S5 Exportación**：左栏保留导出/导入操作，右栏固定教程与“Buenas prácticas”，不再让导入卡冒充教程。
- **S6 Terminal fiscal**：`Terminales registrados` 移入左栏，与上方 `Terminal fiscal · ACLAS PP9 Plus` 同宽；窄屏仍单列堆叠。
- **N1 默认页**：权限矩阵全部勾满的 `staff`（以及 admin/super_admin、带 `*` 的账号）默认进主页，不再先按岗位落到 Inventario/POS。
- **N2 Facturación 标识**：`PosHeader` 在 `mode=fiscal` 时显示 `Facturación` 胶囊，和 Detal / Mayor 的模式标识一致。
- **N3 Resumen 空壳**：收银员退出 POS 仍回 `Resumen`，但无 `financial:view` 时显示“Resumen no disponible para esta cuenta”提示页，并提供 Presupuestos / Facturación / Inventario / Clientes 入口，不再只留大标题和空白。
- **P1 Biopago 快捷键**：新增 `Shift+F2` 聚焦 Biopago，收款面板与帮助面板都显示键帽；原有 F1~F8 不变。
- **P2 税务汇总字号**：`PosPaymentPanel` 的 RIF / Base imponible / IVA / IGTF 从 10px 提升到标签 13px、金额 17px，并改为黑体加粗。
- **P3 全店挂单池**：`GET /api/held-orders` 不再按 `sale_mode` 过滤，Detal / Mayor / Facturación 共用一个池；`HeldOrder` 新增 `sales_channel`、`created_by`，列表显示来源与操作员。迁移 `a7c1e9f2b6d4`（HEAD，84 个迁移）。
- **验证**：后端全量 `725 passed / 4 skipped`；主 E2E 全量 `81 passed`；`npm run build` 通过；`npm run ui:check` 仍只报既有 `PartLabelModal.vue` 2 处 `bg-white`。新增 `e2e/sistema-layout-and-landing.spec.js`、`tests/test_held_orders_pool.py`，并扩展 `pos-shortcuts.spec.js` 的 Biopago / 跨收银台挂单用例、`fiscal-entry-boundary.spec.js` 的税务汇总字号用例。

## 2026-12-04（POS 开票先校验客户/RIF，再显示中性处理中）

- **缺陷**：`Facturar` 点击后先弹绿色 `Emitiendo factura...` 遮罩，后端因缺建档客户拒绝后再弹红色错误，形成“先绿后红”。
- **修复**：`PosView.vue` 将客户/RIF 校验提前到 `confirmAndPrint` 的前置阶段；不通过时只在 `PosPaymentPanel` 内显示 `pos-checkout-error`，不发请求、不显示任何处理中遮罩。提交遮罩改为 accent 中性色，绿色只保留给后端成功后的成功对勾。
- **测试**：新增 `fiscal-entry-boundary.spec.js` 用例“缺建档客户时就地报错，不显示处理中遮罩”，并断言未发出 `/api/pos/orders` 请求。主 E2E `77 passed`，`npm run build` 通过。
- **未做**：`ui:check` 仍只报既有 `PartLabelModal.vue` 2 处 `bg-white` 提示，与本次无关。

## 2026-12-04（会话刷新不再强制回默认页）

- **缺陷**：`App.vue` 监听 `currentUserObj` 的 watcher 每次 `/api/auth/me` 刷新都执行 `activeTab = getDefaultAllowedTab()`。收银员默认页是 `pos`（税控模式下显示为 Presupuestos），停留 Facturación 约 60 秒或切回窗口就会被顶走；员工、仓库、经理、会计等默认页非 `dashboard` 的账号同样受影响。
- **修复**：删除“刷新即回默认页”的 watcher；保留 `canAccessTab(activeTab)` 守卫，只在当前页权限被收回时回落。登录落地、切换账号、税控模式关闭的跳转逻辑不变。
- **测试**：新增 `e2e/auth-refresh-navigation.spec.js`，收银员在 Facturación 主动触发 `validateSession()` 后仍停留原页；该用例在旧逻辑下先红、修复后转绿。主 E2E `76 passed`，`npm run build` 通过。
- **未做**：`ui:check` 仍只报既有 `PartLabelModal.vue` 2 处 `bg-white` 提示，与本次无关。

## 2026-12-04（班次审计：签账 / 重算 / 实盘三方对照）

- **接口**：`GET /api/pos/shifts/{id}/audit`，只读。把班次落库的 `system_*`（签账）、`build_shift_summary` 现在算出来的值（重算）、`actual_*`（实盘）三方并排，按渠道给出「重算−签账」「实盘−重算」两段差额。
- **归属分布**：销售 / 退款 / 回款 / 开支 / 工资付款五类，各自拆成「挂在本班」「未挂班次、只靠时间窗兜底」「落在关账时刻之后但仍挂本班」「其它班次」。最后一种正好是「签字后从账上消失」的形态，单独标 danger。
- **检查项**：渠道对不上、签账收入与重算净流水不一致、关账后仍挂本班的单据、无归属单据、CLOSING 卡住、开班备用金未登记，统一输出 `code + params`，前端按当前语言渲染。
- **界面**：`Caja → Historial` 每行新增盾牌按钮，打开 `ShiftAuditModal`（不是新页签）：渠道对照表、归属分布表、异常清单、关账后单据样例；弹层内没有任何写操作。收银员复用 `_authorized_shift_flow`，只能看本人班次。
- **测试**：`tests/test_shift_audit.py` 覆盖对得上的班次、关账后仍挂本班的单、只靠时间窗的无归属单、OPEN 班次无实盘；新增 `e2e/pos-shift-audit.spec.js` 用一次性收银员自建自关，重复跑与跨用例顺序都不互相污染。后端全量 721 passed / 4 skipped。
- **没做**：不做「已关班次直接回读 `system_*`」的展示切换（BACKLOG 里仍待定），审计只负责解释差额，不改既有口径。

## 2026-12-04（4.11.2 增补：税务单客户强制 + BCV 日锁定 + Biopago + 界面收敛）

- **税务单客户**：`FISCAL_INVOICE` 不再允许 `consumidor_final` 散客，POS 和 `/api/fiscal/orders/{id}/invoice` 都要求 `client_id`；前端 fiscal 结账隐藏散客按钮，无客户订单只显示只读阻断。`consumidor_final` 字段保留仅为旧客户端兼容。
- **BCV 每日锁定**：`daily_exchange_rate` 一天一行，当日首次取到官方值锁定；自动刷新只更新参考值，手工保存覆盖当日行并记录操作人。新增 `GET /api/settings/bcv-rate/history`；删除 paralelo 后端路由、前端录入卡和第三快捷值，Bs 折算只认每笔手输汇率。
- **Biopago 全链路**：新增 `cashregistersession.system_biopago / actual_biopago`；POS、Mayor、客户回款、班次交接/关账、Cierre Z、报表、税控开票均识别 Biopago（Bs，不计 IGTF，税控归 card 桶）。迁移 `d2f8a6b93c47`，当前单 head。
- **主页摘要**：Resumen del Periodo 只保留周期销售额、成交单数、回款、欠款/逾期四卡；利润/客单价不再占主页，欠款数据由 `dashboard-summary` 新增 `receivable_usd / overdue_usd / overdue_clients`。
- **Sistema 两栏**：Empresa、Respaldos 补右栏快速指南；Tasas 已按左操作/右指南重写；Caja del día 压缩主区纵向间距并补“Guía de cierre”；关账提示的渠道数改为按 `CHANNEL_DEFS` 动态生成（Biopago 加入后为 5，不再写死 4）；收款确认按钮加大（客户回款、税控开票）；Facturación 移除“Cómo imprimir la factura”帮助块及 phrasebook 条目；Clientes 旧 `activeTab=receivables` 重定向到 `Clientes → Cobros`；POS 班次选择框收窄到 `sm:max-w-[320px]`。
- **支付参考号**：所有电子支付（Card POS、Biopago、Pago Móvil、Transfer、Zelle、USDT）参考号改为选填，不再阻塞结账；填写时仍原样落库。留后续：缺参考号清单、支付 API 自动回填、退款无参考号主管授权。
- **Nómina**：只排查未改代码，问题清单见 `docs/NOMINA_ISSUES.md`（现金发薪不写钱箱、费率硬编码兜底、福利忽略美元工资、银行 TXT 重复出账等）。
- **验证**：后端全量 `723 passed / 4 skipped`；`npm run ui:check` 通过（仅既有 PartLabelModal 2 处 bg-white 提示）；`npm run build` 通过；主 E2E `75 passed`（含新增 Biopago 实盘字段后的关账授权回归）。迁移链 `e7f1a2b3c4d5 → c1e9d4a70b21 → d2f8a6b93c47`。
- **未做**：安装包仍是 4.11.1，需 Windows 重打包并复跑升级验收；版本号未升。

## 2026-12-04（4.11.2：打印回退不再吞键盘 + E2E 全绿）

- **缺陷**：没装打印代理时，结账走 `iframe + window.print()` 降级，`iframe.contentWindow.focus()` 把 `activeElement` 留在隐藏 iframe 里。之后 F1/F2/F3 等全局快捷键都打进 iframe，页面收不到，必须用鼠标点一下页面才恢复。装了代理的机器走 ESC/POS 直打，永远踩不到；所以本地（代理在跑）一直绿，CI 一直红。
- **修复**：`usePosPrint.js` 打印前记住焦点、打印后（含 `print()` 抛错）归还给页面；预览打印同样处理。
- **E2E**：`pos-shortcuts.spec.js` 新增「无打印代理时结账后快捷键仍可用」，用 `routeWebSocket` 掐断 `ws://127.0.0.1:8899`，让这条分支在本地也能被测到；主套件 74 passed。
- **连带修复**：主套件红时 `Run reportes and cashier E2E` 一直被 skipped，恢复后暴露两处陈旧——现金单仍按「现金美元计 IGTF」下单（10.3/0.3），而夹具已显式关掉 `fiscal_mode`，服务端 expected=0 直接 400，改为实收 10 不带 IGTF；应付单据弹层断言写 `Documentos Pendientes`，实际渲染 `Documentos pendientes`，改为不区分大小写。reportes 7 passed。
- **版本**：`4.11.1 → 4.11.2`（后端 `__version__` 与前端 `package.json` 同步）。

## 2026-12-04（关账两阶段：先占坑再算账，堵住并发成交）

- **问题**：关账从“读时钟”到“写库”之间成交的单，会被分到正在关闭的班次，却不在这一遍汇总里；签账数字和事后重算仍可能差一张票。
- **占坑**：`close_shift` / `close_cash_shift` 先做一次 CAS（`UPDATE ... SET status='CLOSING' WHERE id=? AND status='OPEN'`）并提交，同时把 `closed_at` 写成关账边界。别的收银会话 `get_open_shift` 立刻看不到这个钱箱，新单不再挂进来；两个关账请求只有一个能拿到 rowcount=1，另一个 409 `El turno se está cerrando`。
- **失败退回**：汇总或校验抛错时 `_abort_closing` 把班次退回 `OPEN`、清空 `closed_at`，收银员可以重来，不会卡死。
- **卡死回收**：进程被杀留下的 `CLOSING`，由 `release_stale_closing` 在 `ensure_daily_shift` 里回收（超过 2 分钟退回 `OPEN`）。因为关账只在算完并写完全部字段后才提交，卡住的班次一定没落过实盘数字。
- **结账复检**：`current_shift_for_sale` 在入库前按库里真实状态复检，撞上关账就换新钱箱，不再把单挂到已关的班次（POS 结账与现金退款两条路径）。
- **界面**：`CLOSING` 在钱箱列表与收银历史显示“Cerrando…”，不算已关班；`actual` 列只有 `CLOSED` 才显示数字。
- **测试**：`tests/test_shift_close_two_phase.py` 覆盖重复关账被拒、失败退回、卡死回收、结账不复用正在关的钱箱；全量 717 passed / 4 skipped。

## 2026-12-04（关账同秒漏单：改按归属统计，关账边界取整到秒）

- **症状**：关账与一笔销售落在同一秒时，签账金额和事后重算金额不一致，差异恰好等于那张票。根因是 `closed_at` 只存到秒，而 `close_shift` 汇总用带微秒的当前时刻，事后 `_daily_cash_payload` / 班次列表重算时解析的是截断值，`created_at < end_ve` 把同秒的单排除。
- **归属优先**：`compute_period_summary` 的销售 / 退款 / 回款 / 开支 / 工资付款，班次视图一律按 `shift_id` 取，不再卡时间窗下边界；时间窗只兜底 `shift_id` 为空的历史数据。`build_scope_summary` 同步改口径，关账分渠道小计与班次汇总不再可能对不上。
- **边界精确**：`shifts.close_boundary()` 把关账时刻向上取整到整秒，写库与汇总共用同一个值，`parse_ve(closed_at)` 重算必然等于签账那一遍。
- **测试**：`tests/test_shift_close_same_second.py` 用固定时刻复现同秒场景，断言关账响应与再读一次的 `expected_usd` / `difference_usd` 都一致；`tests/test_sales_channel.py` 两处改为把测试单挂到手工班次，符合新的归属口径。
- 验证：全量 `pytest tests` → 713 passed / 4 skipped。
- 仍未覆盖：关账读取时钟到写库之间的并发成交（真临界区），需要串行化关账，已记入 BACKLOG。

## 2026-12-04（状态底色统一：`bg-{token}/10`，`-soft` 全部清除）

- **问题**：`style.css` 的 `@theme` 里从未定义 `--color-*-soft`，全站 49 处 `bg-accent-soft` / `bg-success-soft` / `bg-warning-soft` / `bg-danger-soft`（10 个文件）构建后**不生成任何 CSS**，等于没有底色；同语义的 `bg-{token}/10` 已有 226 处且正常生效。
- **口径**：状态底色只用半透明叠加 `bg-{token}/10`（更弱用 `/5`）；禁止 `-soft`。唯一例外 `wholesale-soft`（`@theme` 亮暗两套都真实定义，3 处引用保留）。
- **代码**：49 处 `-soft` 全部替换为 `/10`，涉及 `PayrollView`、`UsersView`、`EmployeesView`、`ClientsView`、`ClientRepayModal`、`PayrollConceptsView`、`PayrollAdvancesView`、`PayrollSettlementsView`、`PayrollProfilesView`、`PayrollParametersView`。
- **护栏**：`scripts/ui-check.mjs` 新增 `undef-soft-token` 规则（只匹配 `bg-` 前缀，`AppButton` 的 `variant="danger-soft"` 不受影响）；已用临时文件验证能命中且不误伤。
- **文档**：`FRONTEND_GUIDELINES` §2 删除“用 `/10` 代替 `-soft`”的反向禁令，改写为“唯一写法 + 例外”；§14 记本条。
- 验证：`npm run build` 通过；`ui:check` 该项为 0，其余仅剩既有的 `PartLabelModal` 2 处 `bg-white`；构建产物已确认生成 `.bg-success\/10{background-color:color-mix(in oklab,var(--color-success) 10%,transparent)}`，暗色主题跟随 `--color-success` 自动生效。

## 2026-12-04（Terminal fiscal 重排：左操作 / 右说明）

- **布局**：`BackupView` 的 `fiscal_terminal` 页签由单栏长卡改为 `xl:grid-cols-[1.25fr_0.75fr]`——左栏是全部操作（型号、模式、串口、连接状态、错误提示、高级选项、保存）；右栏是三张说明卡（`Guía rápida` / `Modo de operación` / `Si no detecta la máquina`），与 `impresora` 页签同构。
- **抬头**：卡片标题右侧加状态徽标 `SIN PROBAR` / `LISTO` / `REVISAR`，与右栏「Estado de conexión」同源（`fiscalProbe` / `fiscalProbeOk`）。
- **终端列表**：`Terminales registrados` 移出主卡，横跨两栏并按 `md:grid-cols-2` 双列排布，`Restablecer Mock` 保留在卡头。
- **文案**：右栏新增 10 条西语文案已补 `phrasebook.js` 三语；顺手修 `Reporte D` 的 `es` 误写为 `Reporte d`（缩写不随句式变小写）。
- 验证：`npm run build` 通过；`ui:check` 无新增告警；Chrome 实机看过展开/收起高级选项与终端列表，无溢出。

## 2026-12-04（打印状态改为“队列就绪”，WS open 不再等于可打印）

- **代理 `print-agent/agent.js`**：`hello` 与新增的 `status` 消息都带 `printer / printerState / printerReady / checkedAt`；macOS 用 `lpstat -p` 判 `offline`、`disabled`、`printing`、`idle`。打印、位图、开钱箱前先校验队列，离线直接返回 `Impresora no disponible (offline)`，不再把任务塞进离线队列后干等超时。
- **前端 `usePrintAgent`**：消费 `hello/status`，新增 `printerReady / printerName / printerState`；`checkConnection()` 只表示代理可达，`refreshStatus()` 才拿队列真实状态。
- **界面**：`BackupView` 诊断卡与 POS 头部灯改为三态——`OFFLINE` / `SIN IMPRESORA`（代理在线但队列不可用）/ `ONLINE`（就绪）。只有 `printerReady` 才显示绿色；点击“Verificar Estado”时，未就绪会提示具体 `printerState`。
- **判定口径**：WebSocket `open` 只代表 8899 有进程，不再作为 `ONLINE` 依据；`lp` 接受任务也不等于出纸。
- 验证：`npm run build` 通过；`ui:check` 仅剩既有 `PartLabelModal` 的 2 处 `bg-white`。代理由 launchd 重启后，8899 实测返回 `printerState=offline / printerReady=false`。

## 2026-12-04（文档与代码对齐第二轮：审计脚本发现 7 处漂移）

- **HANDBOOK**：红线「`log_action()` 内部 commit」已失效。`app/services/audit.py` 早改为 `session.add` + `flush()`、不 commit，改为“放在业务写之后、commit 之前，审计与业务同生共死”。
- **TECH_BRIEF_FOR_GEMINI**：OpenAPI 路径/router 数由 148/25 更新为实测 195/27。
- **CLOUD_MIRROR**：文首加状态「待实施方案，尚未落地」，`DEPLOY_MODE` 与 `/api/capabilities` 均未实现，§6 措辞改为目标设计。
- **FISCAL_CONTRACT §0.4**：补落地状态——分池与跨班取回已生效；原子占位、作废审计、一次结清三项后端未实现（`HeldOrder` 无状态列，作废直接 delete 且不写审计）。
- **USER_GUIDE §4**：小票默认走 `print-agent` 静默打印，浏览器打印是降级路径（原文写成“走浏览器打印”）。
- **FISCAL_HANDOFF**：12-03 的「POS 自动开票待摘除」追加 12-04 已完成标注，不重写原条目。
- **BACKLOG**：第二个 P2-05（实为 logo 未显示）改为 P3-04；重复的 P2-06 License 项改为 P2-13 并移到 P2 段末，编号恢复单调。

## 2026-12-04（税控 v5 代码落地：开票只在 Facturación，Detal / Mayor 解绑）

- **前端拆分**：`PosView.vue` 不再直接调 `POST /api/fiscal/orders/{id}/invoice`，改为接收 Facturación 壳层注入的 `requestFiscalInvoice`；缺注入时明确报「No se pudo emitir la factura fiscal」，不静默留在 `PENDING`。
- **壳层承接**：`FiscalCashierView.vue` 新增 `requestFiscalInvoice`，失败仍保留订单 `PENDING`，由开票队列重试或人工回填。开票入口只剩 `Facturación` 一处。
- **后端解绑**：`app/routers/pos.py` 删除 `fiscal_mode_enabled` 对 `INTERNAL_SALE` 的 400 拦截。收银员在税控模式下也能正常开 Detal / Mayor 内部单，税控票仍只在 `document_kind=FISCAL_INVOICE` 时产生。
- **修一个真实白屏**：`PosPaymentPanel.vue` 模板 3 处 `formatBsAmount` 未导入，打开 Facturación 收款面板即 `_ctx.formatBsAmount is not a function` 整块渲染失败；补导入。与 2026-12-03 `WholesaleOrderView` 那次同类。
- **测试**：`tests/test_fiscal_semantics.py` 13 条通过，新增 `test_three_entries_fiscal_boundary`（Detal / Mayor 不产生 `FiscalDocument`，Facturación 开票后 `INVOICED`），旧的「fiscal 模式拒绝内部单」用例改写为「不拦截」。新增 `frontend/e2e/fiscal-entry-boundary.spec.js` 2 条通过；`pos-shortcuts` + `pos-quote` 26 条、`pos-wholesale-print` + `pos-tiered-pricing` 4 条全绿，`npm run build` 通过。
- **未做**：`fiscal:internal_sale` 权限码目前不参与结账判断，是否清理待定。

## 2026-12-04（结账不再自动进待开票队列；`fiscal:internal_sale` 降级为历史权限）

- **`billing_status` 收敛**：`app/routers/pos.py` 只在 `document_kind=FISCAL_INVOICE` 时落 `PENDING`，内部单结账一律 `NOT_REQUIRED`。此前 `invoice_requested=true` 会自动进队列，与 §0.2「`PENDING` 只作人工标记」冲突。
- **兼容**：`app/schemas.py` 保留 `invoice_requested` 字段但标注废弃、不再影响状态，旧客户端传了也不报错。人工打标仍走 `POST /api/fiscal/orders/{id}/request`，`Pendientes de factura` 队列不变。
- **权限降级**：`fiscal:internal_sale` 保留在 `ALL_PERMISSIONS`，`app/models.py` 加注「历史兼容、已无判定点」；`UsersView` 文案改为「Emitir recibos internos (histórico, sin efecto)」并补 phrasebook 中/英。员工页仍可勾选，只是不产生任何效果。
- **测试**：`tests/test_fiscal_semantics.py` 13 条通过；原「传 `invoice_requested` 即进队列」用例改写为「结账不落 `PENDING`、传旧字段也不落，`/request` 打标后才进队列」，失败/超时/赊销几条用例改为显式先打标。全量 712 passed, 4 skipped。

## 2026-12-04（Mayor 结账改出 A4 PDF，停用 80mm 热敏；后由 2026-12-08 #41 改为热敏 + A4）

- **出票口径**：`WholesaleOrderView.vue` 结账后不再调用 `usePosPrint` 打 80mm 热敏票，改为先开新窗口，再拉取 `GET /api/quotations/download/{orderId}?source=order` 的 A4 PDF 并内嵌预览/打印；服务端仍由 `app/services/doc_pdf.py` 出单，前端不自绘 A4。
- **降级**：弹窗被浏览器拦截时提示 `Habilite las ventanas emergentes para imprimir.`，订单已落库不重复提交。
- **参考号**：打印改到提交后异步拉取，`payment_reference` 直接用提交时的 `payReference.value`，不再依赖会被 `resetPayment()` 清空的快照。
- **测试**：仅完成代码改动与构建检查；客户端 A4 实印待有打印机的环境复验。旧的热敏条目保留为历史，不改写。

## 2026-12-03（税控口径 v5 文档对齐，未改代码）

> 2026-12-04 注：本节是**目标口径**，不是已实现状态。代码仍保留旧流程（POS 仍自动调开票接口、`fiscal_mode_enabled` 仍拦截内部单），按 §0 改造完成前以本节为准、不要回写旧行为。
- **税控票只在 Facturación 出**：Detal / Mayor 结账一律不出税控票，只打普通 80mm 小票（该打印口径已于 2026-12-08 #41 更新为 Presupuestos 热敏 + A4）；摘掉 `PosView.vue` 自动调 `/api/fiscal/orders/{id}/invoice` 的计划已定，代码待改。
- **`billing_status` 默认 `NOT_REQUIRED`**：结账不再自动进待开票队列；`PENDING` 保留但只作人工标记；事后补开走 Facturación 拉单，落 `INVOICED_LATER`。
- **Detal / Mayor 不计 IGTF**：不保留开关，现存代码只在 `document_kind=FISCAL` 时计 3%，与口径一致。
- **挂单池两池隔离**：Detal 池（POS / Cobros / Facturación）、Mayor 池（仅批发界面）；全店共享、任意当班收银员可取回改单、须一次结清、作废写审计、Facturación 结款需双权限 + 开盘钱箱。
- **文档落点**：`FISCAL_CONTRACT.md` 新增 §0（冲突时以 §0 为准），§2.1 / §2.2 / §10 / §17 就地标注；`FISCAL_PROTOCOLS.md` §6.5、`FISCAL_HANDOFF.md` 已定决策同步。
- `frontend/src/components/FiscalInvoiceView.vue`、`frontend/e2e/tmp-fiscal.spec.js` 的未提交改动不是本次产物，保持原样。

## 2026-12-03（客户选择按钮宽度自适应）
- 客户按钮从固定 `w-[200px] / 228px` 改为 `w-auto`：短名字自动收窄，长名字自动撑开；`min-w-[176px]` 保证空态不塌，`max-w-[240px]`（≥1600px 为 340px）防挤压顶栏，超出仍省略号截断。
- 1440/1536/1600 三档量过 `header.scrollWidth`，均不再溢出；长客户名实测从 176px 自适应到 240/340px。
- **测试**：构建、`ui:check`、`pos-shortcuts` + `pos-quote` 23 条全绿。

## 2026-12-03（应收弹窗二级键盘、F3 与 Ctrl+M 键帽移到角上）
- **Cuentas por cobrar 二级键盘**：↑↓ 在「客户 → 展开后的逾期发票」之间连续移动，Enter 在客户行展开/收起；展开时焦点留在原客户，不会跳行（`useListKeyboardNav` 新增 `keyOf`）。
- **F3 提示挪到客户按钮右上角**：去掉客户名后面的行内 F3，改为按钮 `top-1 right-1` 的角标；按钮加 `pr-7` 给角标让位，折角箭头不再被压。
- **Ctrl + M 跟随模式换位**：键帽对不再挂在开关外面，而是渲染在「要切过去的那个模式」按钮右上角——Detal 模式显示在 Mayor 右上，Mayor 模式显示在 Detal 右上；非激活按钮加右内边距，键帽不压字。
- **测试**：构建、`ui:check`、`pos-shortcuts` + `pos-quote` 23 条全绿；截图核对 Detal / Mayor 两个方向的键帽位置。

## 2026-12-03（收银弹窗键盘化、Ctrl+M 键帽对、收银底降白）
- **弹窗纯键盘**：新增 `useListKeyboardNav`（`imports` 于历史/报价/应收三个弹窗），口径对齐 Pendientes：↑↓ 循环选行并 `scrollIntoView`，Enter 触发主动作，F2 回到搜索框（搜索框内 ↑↓ 也翻列表）。
  - 销售历史：Enter = Ver recibo / 热敏预览，行高亮 `ring-accent`，底栏显示「Encontrados N · ↑↓ elegir · Enter abrir · F2 buscar」。
  - Cotizaciones：Enter = 打印当前报价。
  - Cuentas por cobrar：Enter = 展开/收起该客户的逾期发票。
- **扫码框上下键修复**：下拉结果高亮随 ↑↓ 滚动，不再越界后看不见；有残留字符但无匹配时，方向键归还购物车选行（原先方向键被吞）。
- **Ctrl + M 改键帽对**：原来一整块 `Ctrl + M` 文本拆成两个 `kbd` 键帽，和 F1/F6/F8 同款边框+阴影。
- **F3 提示对齐**：客户按钮里的 F3 由 `bg-surface-raised` 无阴影改为 `bg-surface` + `shadow-sm`，与绝对定位的 F 键帽一致。
- **收银台降白**：POS 根容器加 `.pos-soft`，局部覆盖 `--color-surface*` / `--color-line*`（仅亮色），大面积白底改浅蓝灰 #f1f5fa、栏底 #e8eef6，弹窗与全站其他页面不受影响。
- **测试**：`npm run build`、`ui:check` 通过；`pos-shortcuts` + `pos-quote` 23 条全绿；人工截图确认键盘高亮、键帽与底色。

## 2026-12-03（底栏 USD 副行放大、Facturar 按钮加高）
- **USD 金额放大**：底栏 `Base Imponible / IVA / TOTAL` 下的美元副行从 11~12px 提到 14px，收银员不用凑近看汇率换算。
- **按钮加高**：底栏高度 104 → 118px，`Facturar` 按钮随栏拉伸到约 100px，点击面积更大。
- **测试**：`pos-shortcuts` 21 条通过，构建与 `ui:check` 无新增问题。

## 2026-12-03（开单底栏选中商品只留名称）
- **只显示产品名称**：底栏左侧预览块去掉编码、`Stock N`、`Precio al detalle Bs… / $…`、`N línea · N unidad`、单位名，只留商品名（最多两行、19px）。名称是收银员确认「选中的是哪件」的唯一必要信息，其余和右侧合计、表格重复。
- **一处改全场景生效**：`PosGridFooter` 同时被 Detal（`PosView`）与 Mayor（`WholesaleOrderView`）复用，含 fiscal 收银，所以所有收款界面的底栏同步收敛。
- **测试**：`pos-shortcuts` 23 条 + `pos-quote` 2 条、构建与 `ui:check` 通过；截图核对 Detal / Mayor 底栏。

## 2026-12-03（Mayor 收款底栏去重、散客改「General」、开单按钮自适应高度）
- **去掉重复金额**：Mayor 收款面板底栏原来又写了一遍 `Total / Recibido / Saldo a crédito`，与左栏完全重复；底栏改为只放 `Cancelar / Facturar`，金额只保留左栏一处。
- **散客改名 General**：客户选择器的散客快捷项、页头客户名、相关提示语（选客户开票、新建客户）在西班牙语下统一显示「General」；数据侧仍写 `Consumidor final`，报表与 `consumidor_final` 标记不受影响。
- **Mayor 去掉赊账必填提示**：页头不再显示「Obligatorio para crédito · F3」，Detal 仍保留「Cliente opcional · F3」。
- **开单按钮自适应高度**：购物车底栏、Detal 收款面板、Mayor 收款面板的 `Facturar` 按钮改为随底栏高度拉伸（`self-stretch`，最小 52px），不再固定小高度悬在栏中间。
- **主页面文案回退**：fiscal 模式下 POS 入口与页面标题从「Por facturar」改回「Presupuestos」（中文「报价单」/ 英文「Quotes」）。
- **测试**：`pos-shortcuts` 23 条 + `pos-quote` 2 条、构建与 `ui:check` 通过；截图核对四处。

## 2026-12-03（Mayor 收款面板按 Detal 版式重做，补币种与参考号）
- **同一个壳**：`Cobro del pedido` 从原来 4 个输入框的小卡片，改成与 Detal `PosPaymentPanel` 同款两栏布局——顶部标题 + `F5` 币种切换 + 关闭，左栏大号总额/进度/Recibido/Falta·Vuelto 卡片，右栏四个渠道行，底栏左侧金额汇总、右侧大按钮。
- **视觉对齐、逻辑不动**：仍用 `paySplit / paidUsd / creditUsd / payChangeUsd / payValid` 那套结算，余额照旧挂到客户账上（面板内以「Saldo a crédito」实时显示）；折扣与 IGTF 不在 Mayor 面板出现，只做排版/字号/间距/按钮位置对齐。
- **快捷键一致**：`F1` Punto de venta、`F2` Pago Móvil、`F3` Efectivo Bs、`F4` Efectivo USD、`F5` 切显示币种、`F8` 跳参考号；面板内的功能键不冒到外层（不会误开帮助/挂单池）。
- **两个新增控件**：币种切换只改展示口径（`Bs 1.234,56` / `$ 1,234.56`，大数字不带币种前缀，与 Detal 一致）；参考号新增输入框，写入 `payment_reference` 并打进送货单。
- **修一个连带问题**：`resetPayment()` 在提交成功后先清空参考号，打印前会读不到——改为提交时先留 `saleReference`，打印与落库都用这份快照。
- **测试**：`pos-shortcuts` 增至 23 条，新增「Mayor 收款面板与 Detal 同版式」：四个渠道键逐个聚焦、`F5` 切币种、`F8` 跳参考号且失焦不丢、全额现金美元结账后回查 `/api/pos/orders` 断言 `payment_reference = PM-778899`；`pos-quote` 2 条、构建与 `ui:check` 通过。

## 2026-12-03（修 Mayor 收款弹层 formatBsAmount 未定义）
- **现象**：打开 Mayor 收款弹层整块渲染失败，控制台 `TypeError: _ctx.formatBsAmount is not a function`（`WholesaleOrderView.vue:873`）。
- **原因**：模板里用了 7 处 `formatBsAmount(...)` 显示 Bs 金额，但组件只 `import { formatMoney }`，函数在渲染期解析不到。由 `bcf4a97`（界面文案按委内瑞拉西语全量校准）引入，一直没被测到，因为用例从未打开过 Mayor 收款层。
- **修复**：补 `formatBsAmount` 导入。
- **测试**：临时探针打开 Mayor 收款层，控制台零错误、Bs/USD 双币金额正常；`pos-shortcuts` 20 条 + `pos-quote` 2 条 + `ui:check` 通过。

## 2026-12-03（挂单池去掉搜索，改纯键盘选单）
- **去掉搜索框**：池子只装当天现场那几张，搜索属于多余一层，还会抢焦点让键盘更绕；`filterBySmartSearch` 与相关空态一并移除。
- **键盘选单**：打开即高亮第一张，`↑ / ↓` 移动（自动滚动到可见），`Enter` 取回，`Supr` 丢弃，`Esc` 关闭；鼠标点行只改高亮，双击取回，右侧按钮保持不变。
- **替换确认**：车里有货时 `Enter` 仍先弹确认层，确认后才覆盖。
- **词条**：加 `↑↓ elegir · Enter recuperar · Supr descartar` 三语，写在弹层底部。
- **测试**：`pos-shortcuts` 增至 20 条（新增：挂单池无搜索框、打开有高亮、↑↓ 后 Enter 能取回）。

## 2026-12-03（Mayor 补挂单 / 取单）
- **Mayor 也有 F8 挂单**：`WholesaleOrderView` 走同一套 `/api/held-orders`，`sale_mode=mayor`；车里有货就挂起并清空（客户一并清掉），空车打开 Pendientes 池。
- **两个模式各看各的单**：列表都按 `sale_mode` 过滤，Detal 的池子里看不到 Mayor 的单，反之亦然。
- **顶栏 Pendientes**：`showHoldActions` 由写死 `false` 改为按 `pos:hold` 权限显示，角标接本地拉取的挂单数。
- **取单**：复用 `PosRecallModal`；车里有货时先弹替换确认，取回后按客户名回填客户、删除原挂单。
- **防重复**：`isHolding` 挡并发提交，`F\d+` 的 `e.repeat` 事件丢弃（与 Detal 同口径）。
- **测试**：`pos-shortcuts` 增至 19 条（点 Pendientes 只开列表不挂单；Mayor F8 挂单 + 取回）；`pos-quote` 2 条、构建与 `ui:check` 通过。

## 2026-12-03（Detal 下线 Vencidas，修 F8 长按误弹挂单池）
- **Detal 去掉逾期入口**：`PosView` 的 `PosHeader` 传 `:showOverdue="false"` 并解绑 `@open-overdue`，顶栏不再有 Vencidas 按钮；`F7` 分支从 `handleGlobalKeydown` 删除（原先注释说「Detal 与 Mayor 一致」，实际 Mayor 走 `WholesaleOrderView` 自己的 F7/按钮）。Mayor 的逾期看板与 `PosReceivablesModal` 保留不动。
- **F8 长按误弹窗**：根因是键盘自动重复——第一次 keydown 已把购物车清空，后续 `repeat` 的 keydown 落到「空车开池」分支，于是挂单成功却弹出 Pendientes 窗口，看起来像没挂上。现在 `handleGlobalKeydown` 对 `F\d+` 的 `e.repeat` 事件直接丢弃。
- **F8 连按重复挂单**：新增 `isHoldingOrder` 在请求期间挡并发提交（改动前连按两次会向 `/api/held-orders` 发两个 POST，生成两张一样的挂单）。
- **失败不再静默**：`holdCurrentOrder` 在 `!res.ok` 时弹新词条 `No se pudo pausar la venta. Intente de nuevo.`，`catch` 不再复用「请先添加商品」的文案。
- **测试**：`e2e/pos-shortcuts.spec.js` 增至 17 条（Detal 逾期按钮 `toHaveCount(0)` + F7 不弹窗；F8 重复事件不挂单不弹窗、正常挂单后只有一条记录）；`pos-quote` 2 条、构建与 `ui:check` 通过。

## 2026-12-03（POS 去掉 Pausar 按钮，挂单池改名 Pendientes）
- **移除 Pausar**：顶栏 `pos-hold-btn` 及 `hold-order` 事件、`PauseCircle` 图标、`hasItems` prop 一并清理。挂单动作仍由 `F8` 完成（有货挂单、空车开池），`/api/held-orders` 数据链路未动，故不影响任何既有挂单数据。
- **改名**：挂单池按钮 `En espera` → `Pendientes`；弹窗标题 `Ventas pendientes`、空态 `No hay ventas pendientes`、搜索空态同步；挂单成功提示改为「Puede recuperarla en Pendientes」；替换确认语改为「se cargará la venta pendiente」。
- **修一个连带 bug**：批量删除 `:hasItems` 时把 `PosGridFooter` 的同名绑定一起删掉，导致结账按钮变灰；已补回仅 footer 的绑定。
- **测试**：`pos-shortcuts` 16 条、`pos-quote` 2 条、构建与 `ui:check` 通过（挂单池用例文案改为 `Ventas pendientes`）。

## 2026-12-03（Facturación 税费报表卡文案统一）
- **X 卡**：标题改「Reporte X · Lectura」，说明改「Imprime el acumulado del día sin cerrar nada. Se puede repetir las veces que haga falta.」，按钮 `Imprimir Reporte X` 大小写统一。
- **Z 卡**：标题改「Reporte Z · Cierre del día」，说明补「Requiere PIN y no se puede deshacer」，按钮由 `Cerrar con Reporte Z` 改为 `Imprimir y cerrar el día`，与弹层按钮一致。
- **词条**：`locales/phrasebook.js` 补 4 条中西英词条。
- **测试**：`pos-shortcuts` 16 条、`pos-quote` 2 条、构建与 `ui:check` 通过。

## 2026-12-03（移除后台终端的 X 报告按钮）
- **移除**：Sistema → Terminal fiscal 的「Reporte X」按钮及 `printFiscalXReport`，该项原本错放在「Reimpresión de documentos」重印卡里。
- **原因**：X 报告统一由 Facturación 页面的 Cierre fiscal 区块出具（走 `/api/fiscal/reports/print`，写报告事件、Z 带编号）；后台那条走终端级 `/report-x`，无事件记录。
- **保留**：后端 `/api/fiscal/terminals/{id}/report-x` 未删，装机诊断仍可直接调用；「Probar conexión」不打印，用于验机。
- **测试**：`e2e/pos-shortcuts.spec.js` 增至 16 条（新增：Terminal fiscal 展开高级选项后无 Reporte X、重印按钮仍在）；`pos-quote` 2 条、构建与 `ui:check` 通过。

## 2026-12-03（Facturación 移除 F12 快结）
- **`F12`**：税控开票页停用一键现金快结，防止误出一张税控发票；POS 保持原样。
- **帮助面板**：税控页同步隐藏「快速现金 F12」一行。
- **测试**：`e2e/pos-shortcuts.spec.js` 增至 15 条（新增税控页 F12 不弹面板、不出成功遮罩、购物车不动）；`pos-quote` 2 条、构建与 `ui:check` 通过。

## 2026-12-03（Facturación 快捷键与 POS 对齐）
- **`Ctrl+M`**：税控开票页停用（该页只有一个口径，不再误切 Mayor）。
- **`F8`**：税控开票页静默，不挂单也不取单；顶栏本来就没有这两个按钮，现在按键也一致。
- **`F6`**：改为与顶栏按钮同一入口 `handleHistoryClick()`，POS 开销售历史，Facturación 开待开票/已开票队列。
- **开票队列弹层**：补 `Esc` 关闭（`FiscalCashierView` 挂 window 捕获，卸载即解绑）。
- **帮助面板**：`PosHelpModal` 增 `showModeSwitch` / `showHold`，税控页隐藏 `Ctrl + M` 与挂单 `F8` 两行，只列真能用的键。
- **不动**：`F12` 仍按含 IGTF 的实收口径，`F10` 重打已带 fiscal 控制号/序列号。
- **测试**：`e2e/pos-shortcuts.spec.js` 增至 14 条（新增 POS `F6`、Facturación `F6`+`Esc`、Facturación `Ctrl+M`/`F8` 静默加帮助面板过滤）；`pos-quote` 2 条、构建与 `ui:check` 通过。

## 2026-12-03（斜杠快捷键下线）
- **问题**：`/` 既会在输入框里被拦成快捷键（折扣、参考号、RIF 打不出斜杠），又和 `F2` 重复。
- **结果**：`/` 彻底不再触发搜索，只作为普通字符；聚焦搜索只保留 `F2`。输入框白名单同步去掉 `/`，帮助面板改回 `F2`。
- **测试**：`e2e/pos-shortcuts.spec.js` 11 条（斜杠用例改为「非输入区按 `/` 不抢焦点、输入框内照常输入」）。

## 2026-12-03（快捷键提示改为常驻可见）
- **口径**：所有快捷键提示不再依赖鼠标悬停，改为界面上常驻显示。
- **外层收银**：挂单 / 取单 `F8`、历史 `F6`、逾期 `F7`、帮助 `F1`、客户 `F3` 统一为按钮右上角小键帽（原来只有 `title` 悬停提示）；数量角标让位到左上角，避免与键帽重叠；模式切换旁常驻 `Ctrl + M`；购物车「Precio」列头常驻 `F4`。
- **收款面板**：去掉顶部 `F1…F4` 一行总提示，改为每个渠道行各自常驻 `F1 / F2 / F3 / F4`；币种 `F5`、折扣 `F6`、`Restaurar` `F7`、参考号 `F8` 均常驻。
- **样式**：统一 `pos-keycap` 小键帽（`border-line` + `bg-surface-raised` + `font-mono 9px`），与收款按钮原有的 `F9` 徽章同一范式。
- **测试**：`e2e/pos-shortcuts.spec.js` 增至 10 条（新增常驻可见用例，逐键断言外层 6 处与面板 7 处键帽 `toBeVisible`）；`pos-quote` 2 条、构建与 `ui:check` 均通过。

## 2026-12-03（POS 快捷键巡检与两处收口）
- **巡检**：外层 `F1~F12` 与面板 `F1~F8` 逐键实测，焦点与弹窗行为均正确；`Ctrl+M` 双向切换正常；`F10/F11` 因无打印代理与钱箱，留待真机。
- **结账成功遮罩**：绿色对勾遮罩期间，任意键只关闭遮罩、不再触发后续动作（原来 900ms 内按什么键都无反应或误触）。
- **`F8` 空挂单池**：不再只弹 `No hay ventas en espera` 提示，改为始终打开挂单池窗口（组件自带空态），避免提示消失后按 `Esc` 被当成「退出收银台」。
- **测试**：`e2e/pos-shortcuts.spec.js` 增至 9 条（新增遮罩吞键、`F8` 空池开窗）；`pos-quote` 2 条、构建与 `ui:check` 均通过。

## 2026-12-03（收款面板按键改为作用域隔离）
- **作用域**：收款面板（`checkoutModalVisible`）打开后，外层 POS 快捷键全部让位，只有面板自己的键生效；关闭即恢复。
- **面板键位**：`F1` Card POS / `F2` Pago móvil / `F3` Efectivo Bs / `F4` Efectivo USD / `F5` 切显示币种（USD↔Bs）/ `F6` 本单折扣 / `F7` 恢复客户折扣 / `F8` 参考号；`Ctrl+Enter` 确认、`Esc` 关闭、`Space` 补差额、`↑/↓` 上下跳。
- **删除**：`Alt+1~4` 渠道键下线，规避西语键盘 AltGr（AltGr+2 出 `@`、AltGr+3 出 `#`）误触。
- **实现**：`PosView.handleGlobalKeydown` 面板块置于弹窗早退之前；`PosPaymentPanel` 导出 `toggleCurrency` / `focusDiscount`，折扣框与参考号补 `data-testid`。
- **测试**：`e2e/pos-shortcuts.spec.js` 增至 7 条（新增面板作用域用例，验证 F1~F4 聚焦、F5 币种、F6 折扣、F8 参考号且外层不触发）；`pos-quote` 2 条、`npm run build`、`ui:check` 均正常。

## 2026-12-03（Detal / Mayor 用 Ctrl+M 双向切换）
- **快捷键**：`Ctrl+M` 双向切换，Detal 与 Mayor 都生效（键处理放在 Mayor 早退之前）。
- **有货时**：先弹确认框「¿Vaciar el carrito y cambiar a Mayor/Detal? …」，按钮 `Cancelar` / `Vaciar y cambiar`，提示可先 `F8` 挂单保存。确认后只清商品行，**客户与折扣保留**。
- **空车时**：直接切换，不弹框。
- **顶栏分段控件**：去掉 `hasItems` 禁用，与快捷键走同一入口；tooltip 标注 `Ctrl+M`。
- **帮助面板**：加 `Ctrl + M` 一行；新增 5 条三语词条（`Cambiar de modo`、`Cambiar de modo (Ctrl+M)`、`Vaciar y cambiar`、`Cambiar Detal / Mayor`、两条确认句）。
- **测试**：`e2e/pos-shortcuts.spec.js` 增至 6 条（空车直切、有货确认后清空切换），连同 4 条旧例全过；`pos-quote` 2 条通过；`npm run build` 与 `ui:check` 正常。

## 2026-12-03（POS 快捷键 F1–F12 重排）
- **新键位**：`F1` 帮助 / `F2` 商品搜索 / `F3` 客户 / `F4` 改价（聚焦本行单价并全选）/ `F5` 拦刷新 / `F6` 历史 / `F7` 逾期应收（Detal 与 Mayor 同权，顶栏 `Vencidos` 常驻）/ `F8` 挂单-取单双向 / `F9` 收款 / `F10` 重打上一张（查库，跨重启有效）/ `F11` 开钱箱 / `F12` 现金快结（只收刚好，不出找零）。
- **删除**：`F4` 与 `Shift+F4` 的挂单语义彻底下线，避免与改价撞键。
- **打印代理**：`print-agent/agent.js` 新增 `drawer` 指令（`1B 70 00 19 FA` 脉冲 + `1B 40` 收尾，走 `spoolRawBuffer`），复用 `print_result` 回执；前端 `usePrintAgent.openDrawer()` 6s 超时，`usePosPrint.openCashDrawer()` 失败提示检查代理。
- **F12 金额口径**：IGTF 先按系统口径 `toMoney(goods × rate)` 计算，实收固定为 `goods + IGTF`，与 `totalUsd` 分毫不差，不产生 1 分找零。
- **F7 常驻**：`PosView` 的 `showOverdue` 由 `false` 改 `true`，`fetchOverdue({ silent })` 在 `onMounted` 无条件静默拉取，Detal 收银员无权限时不再弹错。
- **帮助面板**：`PosHelpModal` 四组全量重排，补 `Cerrar` 词条，修正“删行 `Delete` / 清空 `Alt + Delete`”与实现一致（原写 `Ctrl + Delete`）。
- **i18n**：新增 8 条三语词条（挂单/取单、重打、钱箱、现金快结、改价、清空、空票、代理失败），`phrasebook` 2882 条、zh/en 缺失 0。
- **验证**：`npm run build` 通过；`npm run ui:check` 通过；E2E `app-smoke`、`pos-barcode-scan`、`pos-igtf`、`pos-quote` 9 条通过；新增 `e2e/pos-shortcuts.spec.js` 4 条（F4 聚焦单价、F8 双向挂单、Detal 顶栏逾期按钮、F12 一键现金结账）通过。
- **未验证**：`F10` 重打依赖历史订单与打印代理，仅代码路径；`F11` 物理钱箱需现场验收，打印代理需重启加载新分支。

## 2026-12-03（客户页 UI 对齐 T1–T7）
- **T1 i18n**：`e3022f6` 客户列表三个行内 tooltip（`Cobrar` / `Estado de cuenta` / `Eliminar`）与 `ClientFormModal` 的 `Tienda` 标签改走 `$tv()`，回收上一轮遗留的硬编码西语。
- **T2 表格**：`e46fa88` `ClientsView` 去掉 `border-0 shadow-none rounded-none flex-1` 抵消类改 `embedded`，`min-w-full table-fixed` 改 `min-w-[900px]`；`clientColumns` 客户名移到首列（24%）承载 `sticky-first-column`，编码退到第二列，列宽合计 100%。
- **T3 对账单**：`016c81a` / `167d5ae` `ClientStatementModal` 自写 `fixed z-[100]` + 全局 `keydown` 外壳改 `BaseModal size="3xl"`，Esc 交由 Reka 分层；退款/差额状态色改 `danger` token；补 `DialogTitle` 消除可访问性警告。新增“工作台内对账单按两次 Esc”回归用例。
- **T4 死文件**：`e2c56da` 删除 `clients/ClientDetailModal.vue`（235 行，零引用，已被 `ClientWorkspace` 取代），同步把 `docs/fiscal/pendientes-proxima-version.md` 中提及它的那一行改为“已并入 ClientWorkspace”。
- **T5 行操作**：`ea853cd` 收款/对账单/删除三个按钮由 `AppButton ghost icon-only` 换 `ui/ActionButton`，与供应商、商品、费用、采购页一致，权限条件与点击目标不变。
- **T6 收款渠道**：`4b93844` `ClientRepayModal` 建单一 `CHANNELS`，单笔与混合两个列表同源派生并过 `normalizeChannel()`，出站统一 `CASH_USD / CASH_BS / PAGO_MOVIL / CARD_POS / TRANSFER_BS / ZELLE`；后端与日结未改。
- **T7 选择态**：`afa3b76` `watch(activeSection)` 清空 `selectedIds`，批量删除按钮显示真实条数；e2e 覆盖勾选 5 → 取消 2 → 显示 3、切页签清零、全选删除后清空。
- **验证**：`npm run build` 通过；`npm run ui:check` 退出码 1，仅剩既有基线 `PartLabelModal.vue` 的 2 处 `bg-white`；客户相关 Playwright 4 条通过，T3 Escape 用例单独复跑通过；未跑 `pytest`（本轮未动后端）。视觉核对：1024px 横向滚动后首列客户名仍固定、欠款与操作可见，1440px 无溢出。
- **口径修正**：`<1024px` 全站切 `MobileLayout`，不渲染桌面表格，因此“768px 桌面表格横向滚动”这条验收不适用，不再作为交付条件。
- **待办**：`ClientStatementModal.vue` 的 `bg-danger/15 text-danger  `、`text-danger ` 等类名尾部有多余空格（`:56`、`:140`、`:213`），下次碰该文件时清理；历史收款记录的 `payment_method` 仍是 `Cash_USD` / `Zelle` 两套旧值，因日结 `add_to_channel()` 先 `.upper()` 再子串匹配、报表也未按 `payment_method` 精确分组，金额无影响；若要做分渠道报表，需先做一次历史归一（后端改动，另开任务）。

## 2026-12-03（界面西语全量校准与客户页合并）
- **西语（es-VE）口径**：`phrasebook.js` 392 条句首大小写归一（`Detalle de productos`、`Ganancia bruta`）、16 条 `tuteo` 改 `usted`（`Escanee` / `Indique` / `Suba` / `Complete`），筛选用 `cajero` 而非 `operador`，`conteo` 替代 `contado`；`Superadministrador` 显示改 `Super usuario` 解决顶栏截断。
- **本地化缺陷**：报表成本加成率与 `pct()` 改走 `formatPercent`（西语 `0,0%`）；报表更新时间、审计时间、收银关账时间改按语言 `toLocale*` 显示，审计时间列拆日期 + 时分两行；收银关账与 POS 班次右栏改裸数字，去掉重复 `Bs.`；`TrendChart` y 轴刻度走 `formatNumber`。
- **金额输入**：`money.js` 抽出 `parseMoneyInput()`（兼容 `1,5` / `1.234,56` / `1,234.56`），POS 收款、POS 班次实点、收银关账实点三处输入改 `type="text"` + 该解析器，占位符随语言显示 `0,00` / `0.00`。
- **功能修复**：顶栏角色徽标恒显示「员工」（取 ref 未取 `value`）；开税控模式后 POS Detal 历史被「只留税控单」过滤成整屏空白、内部单无法补打，税控过滤改为独立开关 `onlyFiscalDocuments`；库存单位徽标按语言显示（单位/箱/打…），库存分类与品牌筛选下拉加宽避免截断。
- **审计**：`AuditLogsView` 动作字典 37 → 82 条，补齐班次、薪资、备份、采购、作废/冲红等码值，时间列与筛选宽度修正。
- **客户页合并**：收款流水并入客户页，三个页签 `Clientes` / `Saldos` / `Cobros`（原欠款页签改名 `Saldos` 消歧），侧栏移除独立 `Cobros` 入口；`Cobros` 数据来自 `GET /api/clients/movements`。
- **验证**：`npm run build`、`npm run ui:check` 通过；E2E `app-smoke`、`client-receivables`、`client-repay-allocation`、`parts-edit`、`procurement-receive`、`financial-pl`、`pos-barcode-scan`、`pos-igtf`、`pos-quote` 全部通过；中文 13 页 / 西语 14 页截图逐页核对。

## 2026-12-03（AR 收款四步重构）
- `c0b4b2e` 全局应收流水查询页与 `GET /api/clients/movements`：跨客户查开票赊账 / 下单已付 / 客户还款 / 退货冲欠，支持客户、单号、日期、方式、经手人筛选，搜单号带出冲过该单的还款。
- `6009a9f` / `a8e29ff` 客户详情改为左右布局 `ClientWorkspace`，对账单与欠款、收款在同一页完成。
- `af69096` 欠款与流水对不上时当场暴露，不再静默吞差异。
- 收款弹窗支持分配预览、逐行手改、多收当场退现；还款绑定班次，去掉 `shift_id IS NULL` 兜底。

## 2026-12-02（商品表单与客户 UI 收口）
- **商品表单**：`06f6b02` 将可见字段改为 `Código de barras / Descripción / Marca / Departamento / Nota`（`Nota` 随后在 `1f34d79` 移除），价格改为 `Precio regular / Precio Mayorista 1 / Precio Mayorista 2`，弹窗改 12 栅格；`e2c404a` 仅在 `packaging_qty > 1` 时 POS 显示包装单位。
- **POS 客户价档**：`632566e` 新建客户后立即 upsert 到本地客户列表；选择/新建客户后按 `client_type` 重算购物车行价，修复新建或中途切换 Mayorista 客户仍按零售价。
- **客户 UI**：`1f34d79` 客户编辑从右侧抽屉改为居中 `BaseModal`，补回编辑时丢失的 `client_code`，`saveClient` 改由 `drawerMode` 判断创建/编辑；客户列表按 `Código / Cliente / Dirección / RIF / Teléfono` 展示并使用百分比自适应列宽，顶部按 `Todos / Normal / Mayorista` 区分。
- **客户类型**：新建/编辑只保留 `Regular`（显示 `Normal`）/ `Mayorista`；历史 `Especial/Taller` 仅后端兼容，列表、POS 头和客户选择器统一显示 `Normal`，不再出现 `Taller`。
- **商品弹窗**：移除 `Nota`；`Costo`、`Precio regular`、`Precio Mayorista 1/2` 去掉 `$`；弹窗加宽到 `2xl`、高度 96vh、图片 72px 单行、包装说明压缩，1440×900 实测内容区 `scrollHeight=clientHeight` 无滚动。
- **验证**：前端 build、`ui:check` 通过；客户还款、移动客户、商品编辑、POS 三档价共 6 条 E2E 通过；客户类型筛选与 1280×800 自适应列表实测通过。

## 2026-12-02（退款班次闭环与 IGTF 财政口径）
- **现金退款班次**：退款路由现在按退款渠道判断是否动现金。现金退款（显式 `Cash_USD/Cash_BS`，或未指定渠道但原单可能含现金）若遇上一营业日未关的钱箱，返回 409；没有当班钱箱时自动开当天班次并写入 `OrderRefundRecord.shift_id`，不再产生无班次退款。
- **非现金退款**：`Card_POS`、`Pago_Movil` 原路退回，不要求开班，也不受旧钱箱阻塞，退款记录保持 `shift_id=None`。
- **班次日结**：`compute_period_summary` 只统计 `OrderRefundRecord.shift_id == 当前班次` 的退款；移除 `shift_id IS NULL` 兜底，避免跨班次、跨收银员重复扣现金或漏算。
- **批发收款**：撤销 `Crédito / Contado` 切换与批发现结收款弹窗，批发页恢复只做挂账；仍固定 MAYOR 档价和 `MY-` 单号，不新增模块或页面。
- **IGTF 口径**：只有 `document_kind=FISCAL_INVOICE`（Facturación 财政发票）对现金美元部分计征 3%；内部销售、送货单、批发挂账一律为 0，客户端硬塞非零 IGTF 会被 400 拒绝。前端普通 POS 隐藏 IGTF 行。
- **验证**：退款新增 4 条回归；IGTF 新增内部单零税与财政单 3% 两条接口回归；后端全量 `616 passed / 4 skipped`；批发 E2E `1 passed`；POS 内部销售 IGTF E2E `1 passed`；前端 build、`ui:check` 通过。

## 2026-12-02（批发价格规则与独立单号）
- **价格规则**：`sale_mode=mayor` 的订单固定取商品 `mayorista_price`（三档价中的 MAYOR 档），为 0 时回退零售价；不再受客户档案类型影响。手工改价的目录价审批同样按批发档比较。
- **独立单号**：批发单使用 `MY-xxxx-xxxx`，普通 POS 单继续 `TK-xxxx-xxxx`；前端批发页固定按 `Mayorista` 档取价与展示包装价。
- **收款**：沿用订单接口的挂账能力，批发页当时只支持挂账；同日后续补上现结，见上一条。
- **验证**：新增批发档价与 `MY-` 单号断言；后端全量 `610 passed / 4 skipped`；前端 build、`ui:check` 通过；批发打印 E2E `1 passed`。

## 2026-12-02（移动客户账单到期信息）
- **客户账龄**：`GET /api/clients/{id}/aging` 增加逐单明细 `orders`、`unpaid_order_count`、`nearest_due_date`、`nearest_due_amount`、`max_overdue_days`；桌面端忽略新增字段，不受影响。
- **订单分页**：`GET /api/pos/orders/paginated` 支持 `client_id`，客户账单返回该客户全部单据（不再只限当前收银员本人开单）；每单增加 `unpaid_usd`、`due_date`、`overdue_days`。
- **移动端**：客户详情新增「Vencimiento más próximo」与最大逾期天数；逐单显示到期日、未付余额，逾期单据标红并显示逾期天数。
- **验证**：后端全量 `609 passed / 4 skipped`；前端 build、`ui:check` 通过；移动客户 E2E `1 passed`。

## 2026-12-02（供应商付款流水与核销）
- **后端**：`SupplierPaymentRecord` 增加凭证 URL/名称、分配模式、汇率备注、`request_id` 唯一索引；迁移 `f4a5b6c7d8e9`，head 更新为 `f4a5b6c7d8e9`。
- **接口**：新增 `POST /api/suppliers/payment-attachment`（PDF/图片，≤10MB）、`GET /api/suppliers/{id}/open-purchase-orders`（到期日升序）、`GET /api/suppliers/{id}/payments`（供应商汇总、按付款方式统计、逐采购单核销明细）；重写 `POST /api/suppliers/{id}/pay`，凭证必传、默认按到期日自动核销、可切手动选单，美元/USDT 汇率为 1，Bs 默认 BCV、CNY 必须手填汇率。
- **前端**：`SuppliersView` 付款表单增加凭证上传、自动/手动分配、未付采购单勾选与金额、USDT/CNY、汇率与备注；供应商详情增加付款汇总、按方式统计与最近付款核销记录。
- **验证**：后端全量 `607 passed / 4 skipped`；迁移测试 `5 passed / 1 skipped`；前端 build、`ui:check` 通过；本地业务库已升级到 `f4a5b6c7d8e9`。

## 2026-12-01（审计 P2/P3 收口）
- **金额口径**：新增 `app/services/money.py`，ORM `before_flush` 把所有非比率/非数量的 Float 金额列统一 4 位小数（`ROUND_HALF_UP`）；新增 `scripts/audit_money_precision.py`，扫描存量尾差并校验订单、订单行、采购单、工资单勾稽关系，当前业务库 `OK`。历史列仍是 Float，全表迁移 `Numeric` 留作独立迁移。
- **工资期**：`PayrollPeriod` 增加 `(period_start, period_end, period_type)` 唯一约束，迁移 `d2e3f4a5b6c7`；重复期间提交触发 `IntegrityError` 回归通过。
- **报表入口**：`REPORT_PERMISSIONS` 移除 `users:manage`，只持有用户管理权限的账号不再看到 Reports 菜单。
- **P3**：`operation_key` 超长时用完整输入 SHA-256 摘要收敛到 96 字符内；`b6d4e2f1a9c3` 迁移改为自带归一化函数；SQLite 外键默认开启，新增 `e3f4a5b6c7d8` 修复历史 `autopart` 外键指向，保留可降级性。
- **E2E**：新增 `frontend/playwright.main-local.config.js`，用独立 SQLite 后端 8011 + 前端 5176 跑主 E2E；主 E2E `41 passed`，报表 E2E `7 passed`。
- **验证**：后端全量 `601 passed / 4 skipped`；前端 build、`ui:check` 通过；77 个迁移，单 head `e3f4a5b6c7d8`。

## 2026-12-01（审计日志全量同事务）
- **口径**：用户确认审计日志采用“全量同事务”，不是仅高风险同事务，也不再保留 best-effort。`log_action()` 现在只 `session.add(AuditLog(...))` + `session.flush()`，不自行 commit、不吞异常；审计失败会让业务事务一并回滚。
- **调用点**：92 个 `log_action` 调用点全部迁移。库存盘点、POS 退款、工资付款/结算、采购收货、客户回款等 `commit_idempotent()` 路径的审计前移到提交之前；同键冲突回滚时审计也回滚。纯外部副作用接口（备份/恢复、报告导出）采用“写审计 + 显式 commit”后再执行外部动作或返回文件。
- **税控**：真实开票在发命令前先提交 SENDING 现场，最终结果审计与最终状态同事务提交；Mock 开票审计仍在路由提交前写入。
- **验证**：新增 `tests/test_audit_transactional.py`，模拟审计存储异常，确认业务写入回滚；后端全量 `597 passed / 4 skipped`。主 E2E / 报表 E2E 随后已重跑，见上方“审计 P2/P3 收口”。

## 2026-12-01（审计 P1 三项修复）
- **Mock 小票**：POS 打印数据带 `is_mock`；`receipt.js` Mock 时输出 `MOCK · NO VÁLIDO COMO FACTURA`，非税单仍输出 `NO VÁLIDO COMO FACTURA`；历史补打/预览同样带标识；`print-agent` ESC/POS 增加 `*** MOCK - NO VALIDO COMO FACTURA ***`，单据标题改用 `document_title`。
- **工资付款并发**：`register_item_payment` 先做 `request_id` 幂等回放，再对 `PayrollItem` 加 `with_for_update()` 行锁，拿到锁后二次检查幂等；结果通过 `commit_idempotent()` 提交。前端付款弹窗生成稳定 `request_id`。未带 `request_id` 的老客户端仍兼容，但顺序重试仍可能重复付款。
- **客户回款核销**：`allocate_payment_to_orders()` 按 `Order.id` 升序锁定该客户全部未付清订单，再按到期日重排 FIFO；`target_order_id` 只从已锁列表取，且必须属于当前客户，顺带修复旧实现可能拿其他客户订单定向核销的隐患。
- **验证**：工资/客户相关 5 文件 `30 passed`；后端全量 `596 passed / 4 skipped`；前端 `npm run build` 通过，构建产物包含 Mock 文案。主 E2E 与报表 E2E 本轮未跑，E2E 独立后端启动后管理员登录校验未通过，未在真实库上强行运行。
- **审计日志**：当时仍为 best-effort；随后已按“全量同事务”单独改造，见上方 2026-12-01 审计日志全量同事务条目。

## 2026-12-01（10.5/10.6/税控打印补充审计静态结果）
- **结论**：无阻断级问题；2 个 P1 并发风险、1 个 P1 税控标识风险。
- **P1 工资付款**：`payroll.py` 读 `PayrollItem` 后无行锁、无幂等，两个并发付款可重复通过余额校验。
- **P1 客户回款**：总欠款原子扣减，但 FIFO 核销读订单后无行锁，不同 `request_id` 并发回款可能错位核销。
- **P1 Mock 小票**：`fiscal_mode_enabled` 默认 true，无真实终端时自动落到 `MOCK-01`；POS 小票仍打印 `FACTURA`，后端已返回 `mock` 但前端打印数据未使用。
- **其他**：审计日志 best-effort、金额字段 Float、工资期无唯一约束、报表入口含 `users:manage`、标签 A4 排格已核对不越界。
- **迁移**：75 revision，单 head `b7f3c9e1a2d4`，全部有 `downgrade()`，未发现缺失 down_revision。
- **文档**：新增 `docs/AUDIT_10_5_10_6_FINDINGS.md`；`COPILOT_FULL_AUDIT.md` 与 `VSCODE_COPILOT_WORKFLOW.md` 断点同步到 `ddd3c09`。

## 2026-12-01（PR #17 合并与 main 基线）
- **合并**：PR #17 `feat/cloud-mirror` 已合入 `main`，merge commit `f67b7a2`；GitHub Actions 的 Backend、Frontend、Playwright 三项在合并前全部通过。
- **main 基线**：后端 `595 passed / 4 skipped`；前端 `npm run build` 通过；主 E2E `41 passed`；报表 E2E `7 passed`。
- **待现场验收**：物理打印机、80mm/A4/标签三尺寸、扫码枪、Windows 安装包；不能以浏览器预览代替。
- **口径确认**：IGTF 只对现金美元计 3%，一般银行卡不付美元；审计日志仅 `superadmin` 可见，其他角色前后端都隐藏；当前无客户部署，暂不需要多环境角色同步。
- **兼容策略**：老客户端不传 `request_id` 时先保持兼容，待客户端统一升级后再强制幂等键。
- **文档同步**：`docs/VSCODE_COPILOT_WORKFLOW.md` 第 9 节与 `docs/COPILOT_FULL_AUDIT.md` 第 7.1/12/13 节已更新到 PR #17 合并后的实际状态。

## 2026-12-01（POS 选客恢复电话/RIF）
- **选客接口**：`/api/clients/lookup` 对 `pos:access` 或 `clients:pii` 返回电话与 RIF；只有 `clients:view` 的账号仍只拿到基础资料，避免选客接口变成批量 PII 导出。
- **前端**：`PosClientPicker` 已有电话/RIF 展示位，本次只补后端字段，无需改前端。
- **验证**：新增 cashier 按姓名/电话/RIF 搜索并拿到联系方式、`clients:view` 仍被裁剪的测试；后端全量 **595 passed / 4 skipped**。

## 2026-12-01（Dashboard 已收口径与开票资料收口）
- **已收统一口径**：新增 `app/services/order_money.py`；`collected` 改为订单实际已付（`paid_amount_usd`，兼容 `paid_at_sale_usd` 和迁移前无实付字段的 `PAID` 老单）。Dashboard 的 `Cobrado`、报表中心 summary/daily、Finanzas 的 `total_collected_usd` 全部同口径，赊账未收部分不再算已收。
- **客单价**：改为净销售额 / 订单数，不再用含税且可能未到账的金额计算。
- **今日指标**：`/api/dashboard/stats` 的 `todaySalesUSD` 保留含税销售额，`todayCollectedUSD` 改为实际已收；`todayAvgTicketUSD` 按净销售额计算。
- **开票资料**：`invoice-profile` 改为仅 `pos:access` 或 `clients:pii` 可读，只有 `clients:view` 不能遍历 client_id 批量取 RIF；响应加 `Cache-Control: no-store, private`，只返回单客户最小字段。
- **验证**：后端全量 **594 passed / 4 skipped**；新增赊账已收、老 PAID 单回退、开票资料权限测试。

## 2026-12-01（删除入库流水与 setup 反代收口）
- **删除入库流水**：库存小于流水数量时不再 clamp 到 0 后删除流水，改为 409 `TX_ROLLBACK_INSUFFICIENT_STOCK`，保留流水和原库存，避免账实静默不符。
- **setup 本机判断**：首次初始化同时校验真实连接地址与 `X-Forwarded-For` 起始地址；反向代理后的外网请求即使连接地址显示 127.0.0.1 也会被拒绝，防止未初始化实例被远程抢占超级管理员。
- **验证**：新增 `tests/test_inventory_and_setup_guard.py`；后端全量 **591 passed / 4 skipped**。

## 2026-12-01（离线 IndexedDB 跨账号隔离）
- **数据库隔离**：`frontend/src/offline/db.js` 按 `源站 + API 基址 + 用户名` 生成独立 IndexedDB 名；不同账号的 `pending_orders`、`cached_parts`、`meta` 完全分开，账号切换自动关闭旧连接。
- **flush 防串号**：`useOfflineQueue` 在读取队列、发送请求、删除队列入队单前都校验当前账号作用域；切号立即中止本轮同步，保留原账号的离线单，不用新账号 token 发送旧队列。
- **缓存防串号**：`useInventory` 的商品缓存读写与内存列表在账号切换后会校验/清空，避免下一位登录者看到上一位的数据。
- **旧库清理**：首次打开离线库时自动删除旧全局库 `tostiyk_offline`；业务数据允许清空，不保留旧队列/商品缓存。
- **验证**：前端 `npm run build` 通过；`offline-queue.spec.js` 6 passed，新增 A/B 账号隔离与旧库清理用例。

## 2026-12-01（P1 五连与幂等收口）
- **客户还款**：请求体支持 `request_id`，与 header 共用同一幂等键；同键同 payload 回放，同键不同金额 409 `IDEMPOTENCY_CONFLICT`。前端打开还款表单生成稳定 ID，成功才清空。
- **部分退款**：退款请求支持 `request_id`，按订单 ID + 退款明细落 `operation_requests`；重复提交回放，同键不同行/数量 409。重复提交不再二次退库存、二次退款。
- **POS 下单**：`Order` 新增 `request_fingerprint`（迁移 `b7f3c9e1a2d4`）；同 `request_id` 但购物车/金额/支付方式变化返回 409，不再回放旧单。前端按 payload 签名换键，失败重试复用。
- **上传 PDF 越权**：`/uploads` 对已知 PDF 前缀做权限映射：工资单/工资表 `payroll:view`，报价单 `quotations:export`，订单 `sales:history_all`，Cierre/Z/Flujo `shift:report|shift:manage`；非图片响应加 `no-store`。商品图片仍公开。
- **客户报表 PII**：保留客户报表入口，但对无 `clients:pii` 的用户裁掉 `phone` 列、行值和电话搜索；导出同样裁剪。`clients:manage` 通过权限蕴含继续可见 PII。
- **库存幂等并发**：统一 `app/services/idempotency.py`；批量出入库/盘点/移动入库在并发同键 `IntegrityError` 时回滚并回放首次结果，不再 500。
- **采购部分收货**：收货支持 `request_id`；同键同明细回放，同键不同数量 409；前端打开收货弹窗生成稳定 ID。
- **验证**：`587 passed / 4 skipped`；前端 `npm run build` 通过；`alembic heads` 单 head `b7f3c9e1a2d4`，本地 PG 已应用；后端重启后 `/api/health` 200。
- **未在本轮**：第 10-12 项（invoice-profile RIF、setup 反代、离线 IndexedDB、Dashboard 口径）仍未改。

## 2026-12-01（新 Copilot 审计有效项收口）
- **提交**：`5beb5ca`（`fix: 收口 CORS、明文备份、移动入库并发与退款汇率`）；`641848f`（`fix: 盘点提交检测并发库存变更`）。
- **CORS**：`TK_CORS_ORIGINS` 启动期只接受精确 `http(s)://host[:port]`，拒绝 `*`/通配域名/路径/查询/用户信息；配合 `allow_credentials=True` 不再有通配源风险。
- **备份**：加密失败改为删除明文 zip、sql 和半成品 `.enc`，标记 `last_success=false`，不再静默保留明文备份。
- **移动入库**：商品行 `with_for_update()`，流水 `balance_after` 与提交后库存一致；新增 `request_id`/`X-Request-Id` 幂等，同键不同 payload 409。
- **盘点**：提交带 `expected_stock`；锁行后逐项比对，盘点期间库存被 POS/采购/入库改动则整批 409 `AUDIT_STOCK_CONFLICT`，返回最新库存并让前端重新确认，不再直接覆盖。
- **恢复快照**：前置快照生成后 `chmod 0600`，无 POSIX 权限时记录告警但不阻断。
- **退款汇率**：优先原订单 `bcv_rate`，老订单无快照才取当前汇率；当前汇率不可用/陈旧时拒绝退款。
- **验证**：`580 passed / 4 skipped`；新增 CORS、移动入库、备份加密失败、盘点库存冲突回归；本地后端重启后 `/api/health` 200。
- **口径确认**：盘点=1B 冲突检测；CORS=2A 精确来源；退款=3B 仅 Bs/卡/Pago 原快照；备份=4A 永不留明文。

## 2026-12-01（Copilot 审计第二轮收口）
- **IGTF**：`TK_IGTF_RATE` 默认 3%；服务端只按 `cashUsd`（外币现金）部分重算，客户端 `igtf_amount` 只做一致性校验；前端改为只读自动计算，设置接口返回 `igtf_rate`。当前口径下 Bs/卡/移动支付不计，若银行卡实际扣美元需另行定义。
- **严格模式**：`config_warnings()` 只返回弱 PIN/弱管理员密码等启动阻断项；JWT 本地/新生成密钥改为 `config_advisories()` 部署提示，严格模式不再因此拒绝启动；多实例仍要求显式 `TK_JWT_SECRET`。
- **幂等**：新增 `operation_requests` 表与迁移 `9c1d2e3f4a5b`；盘点/批量出入库接受 `request_id` 或 `X-Request-Id`，同键同请求回放，同键不同请求 409；前端提交带稳定 ID。
- **备份恢复**：数据库成功但 uploads 替换失败时返回 `success=true, partial=true, uploads_ok=false`，前端提示“部分成功”，不再报完整成功。
- **打印降级**：新增 `frontend/e2e/pos-print-fallback.spec.js`，mock WebSocket 离线并验证 iframe 浏览器打印被调用；`pos-igtf` E2E 改为自动计算。
- **验证**：`567 passed / 4 skipped`；前端 build 通过；`alembic heads` 单 head；本地 PG 已应用迁移，`/api/health` 200。

## 2026-12-01（Copilot 审计复核修复）
- **审计报表**：`report_center.actor_allowed()` 对 `section=="audit"` 只认 `super_admin`；普通 admin 不再能通过 `/api/reports/center/audit` 或 `section=all` 导出审计工作表。
- **客户对账单 PII**：`/api/clients/{id}/statement` 与 `/statement-image` 改为要求 `clients:pii`；普通收银/财务无 PII 时 403。`statement-data` 仍可用，但已验证不含电话/RIF/地址。
- **异常响应**：全局 500 与采购收货 500 不再回传 `str(e)`，只返回 `INTERNAL_ERROR`，细节进服务端日志。
- **License**：删除重复的 `activate_document` 定义，恢复“激活正式 License 后作废试用”的逻辑。
- **只读恢复**：License 到期只读期允许 `/api/auth/reset-admin`，避免账号与 License 双重锁死。
- **打印调试**：移除 `usePosPrint` 的成功 `console.log`。
- **验证**：`558 passed / 4 skipped`；前端 build 通过。

## 2026-12-01（收款自适应、标签预设、superadmin 审计门禁）
- **收款面板** `PosPaymentPanel` 的 `Total a cobrar` 按容器宽度逐级缩字号（ResizeObserver + 实测溢出），切换 USD/Bs 仍自适应；`Cobrar` 按钮改用新增的 `AppButton size="xl"`（48px 高、字号更大）。
- **价格标签** `PartLabelModal` 支持竖版 `30×50 / 40×60 / 50×70` 三种预设，默认 `40×60`；80mm 热敏单张居中，A4 按预设自动排格（6×5 / 4×4 / 3×3）；条码 SVG 限制最大宽度，无条码时名称居中铺满标签。
- **账号与审计** 创建 `superadmin` 管理员；本机 `admin` 角色降为 `admin`。`/api/audit-logs` 与 `/api/export/audit-logs` 改为 `require_super_admin`，普通 admin 和旧 `audit:view` 全部 403；前端 Auditoría 继续只按 `super_admin` 显示。
- **忘记密码** `/api/auth/reset-admin` 新增可选 `username` / `new_password`，可在登录页指定管理员账号并用安全 PIN 重置；默认仍重置 `admin`。
- **文档** 新增 `docs/COPILOT_FULL_AUDIT.md`（VS Code Copilot 全量审计手册）。
- **验证** 后端回归、前端 build 与审计/重置专项测试通过。

## 2026-12-01（权限第三刀：税控队列/文档、报价单下载、客户账本）
- **税控** `/api/fiscal/pending-invoices`、`/api/fiscal/documents` 默认按 `Order.operator` 收口；`sales:history_all` / `fiscal:manage` 才看全店；无 `clients:pii` 时 `client_rif` 置空。补开票、待开票申请、文档重试都校验订单归属；串口探测改 `fiscal:manage`。
- **报价单** `/api/quotations/download/{id}`、`/api/quotation/pdf/download`、`/api/quotation/image/download` 按订单/报价单 operator 校验；`sales:history_all` / `quotations:export` 才跨人。删除无单号时返回最新 PDF 的兜底；`mark-converted` 校验归属。
- **客户账本** 客户对账单、账龄、未结清订单查询要求 `sales:history_all` / `financial:view` / `clients:manage`；客户导出要求 `clients:pii`；前端隐藏无权限入口并停止自动拉账龄。
- **客户档案字段级脱敏** `GET /api/clients`、`/paginated`、`/{id}` 无 `clients:pii` 时电话/地址/RIF/备注置空，`search_words` 不下发；新增 `/api/clients/{id}/invoice-profile` 只给 POS 开票最小资料，前端选中客户后按需拉 RIF。
- **脱敏后搜索** 新增 `/api/clients/lookup`：按名称/编号/店铺/电话/RIF 匹配，只回选客最小字段；客户列表与 POS 选客无 PII 时改走服务端搜索，保持按电话/RIF 找人便利。
- **验证** 后端全量 **555 passed / 4 skipped**；前端 `npm run build` 通过；新增 `tests/test_fiscal_quotation_scope.py`。

## 2026-11-30（权限第二刀：销售历史范围、客户 PII、退款、审计、Dashboard）
- **销售历史** `GET /api/pos/orders` 与 `/paginated` 默认按 `order.operator == 当前账号` 过滤；`today_stats` 也按本人/全店收口。新增 `sales:history_all` 才返回全店；新增 `clients:pii` 才下发 `client_phone/client_rif/delivery_address/client_ref`，`clients:manage` 自动隐含 PII。逾期应收从 `pos:access` 改为 `fiado:pay` / `financial:view` / `sales:history_all`。
- **退款** 前端 `PosView` 退款入口与后端 `POST /api/pos/orders/{id}/refund` 统一要求 `pos:refund`；refund 仍保留管理员密码红线，`pos:refund` 只表示“可发起”。
- **审计** 查看 `/api/audit-logs`、导出 `/api/export/audit-logs`、报表中心 `audit` 统一为 `audit:view`；manager 由模板与迁移保留，不再出现“能导出不能看”。
- **Dashboard** `reports/dashboard-summary` 与 `trend-7days` 要求 `financial:view`；`dashboard/stats` 对无财务权限账号剥离营业额字段但保留单量；Dashboard tab 按 `financial:view` 显示。
- **前端** `can-view-sales-history` 改 computed；移动报表权限改 computed；Sidebar 展开旧总括权限。
- **迁移** `e8f9a0b1c2d3_add_sales_audit_permissions.py` 给已有 manager 补 `sales:history_all` / `clients:pii` / `audit:view`，给 accountant 补 `sales:history_all` / `clients:pii`。
- **验证** 后端全量 **550 passed / 4 skipped**；前端 `npm run build` 通过；`ui:check` 仅保留 `PartLabelModal.vue` 两处历史 `bg-white`。

## 2026-11-30（权限第一刀：税控真假标识、fiscal 强制、权限码拆分）
- **税控页面** `FiscalInvoiceView` 不再硬编码 `MODO MOCK`：按默认终端 `driver_key` 显示 `MOCK / FISCAL REAL / SIN TERMINAL`；真机必须额外勾选确认，未知终端禁止确认，真机确认框展示终端 code + fiscal serial。
- **后端强制** `POST /api/pos/orders` 在 `fiscal_mode_enabled=true` 时默认拒绝 `INTERNAL_SALE`；只有显式拥有 `fiscal:internal_sale` 的店长可走内部单，收银员不能靠客户端传 `document_kind` 绕过税控。
- **权限拆分** 新增 `fiscal:manage`（税控模式/终端探测/注册/设默认）、`fiscal:manual`（人工回填 FAILED/UNKNOWN）、`fiscal:internal_sale`（税控期内内部单）。`settings:manage` 不再自动附带税控配置，`users:manage` 不再自动附带人工补票；manager 模板保留三项，已有 manager 账号由迁移 `c6d7e8f9a0b1` 补齐。
- **验证** 后端全量 **544 passed / 4 skipped**；前端 `npm run build` 通过。

## 2026-11-30（FISCAL 资料：Aclas PP9 / PP9+ / PP9MX 型号分叉）
- **关键纠正** Aclas 不是单一协议族。`PP9 / PP9+` 在委内瑞拉税控渠道属于 **The Factory HKA 家族**，Galac 兼容表把它们与 `HKA80`、`Bixolon 812`、`Dascom 1140` 并列；安装资料要求 Aclas/Bixolon 机型加载 `fpctrl.dll` + `tfhkaif.dll`。此前“Aclas 走自己私有协议、不能碰 HKA”的判断作废。
- **PP9+ 规格** 80mm、150mm/s、203dpi、2000 个 Z、2GB 审计内存、16Mbit 工作内存、30 收银员、24 支付方式、3 税率 + 免税 + 感知税 + IGTF；USB Type-B、RJ11 RS232、RJ11 钱箱，集成 WiFi，蓝牙经外置 Dongle，13.8V 2.5A。SENIAT 依据 `SNAT/2018/0141`。
- **PP9MX 分叉** 官方手册确认它是普通 80mm 热敏机：ESC/POS、RS232 + USB、8Mbit Flash、4KB 缓冲、钱箱口，**没有税控内存，不能开合法发票**。铭牌如果是 PP9MX，税控路线直接不成立。
- **待确认** 新机铭牌具体是 `PP9`、`PP9+` 还是 `PP9MX`；PP9+ 的支付方式编号、flags 和固件版本仍需按 HKA V8.3 机型表核对。The Factory 新机型公开要求 flags `21=30、50=01、63=01`。
- **文档** 已写入 `docs/FISCAL_PROTOCOLS.md` §3.8 和品牌矩阵；本轮不写代码、不接真机。

## 2026-11-30（FISCAL 资料：HKA V8.3、SRP-350 双铭牌机、HKA 集成 DLL）
- **新机识别** 照片确认同一机体两张铭牌：原厂 `BIXOLON SRP-350plusCOG`（S/N `HKMV8KA13030459`）与 The Factory HKA 税控铭牌（Modelo `SRP-350`，税控序列号 `8008032001`，SENIAT 注册号 `Z1B8032001`）。税控身份以 HKA 铭牌为准，不能拿原厂 S/N 当税控序列。
- **接口** HKA SRP-350 手册确认 PC 通信是 RJ11 6P RS232，不是以太网；背面三口为 PC RS232 / Display RS232 / 钱箱。普通 RJ45 网线不可用，需要 RJ11→DB9 母串口线 + USB 转 RS232。串口参数 9600 / 8 / 偶校验 / 1，RTS/CTS。
- **协议基线** 找到并采用《The Factory HKA Manual de Protocolos y Comandos V8.3（Venezuela，2017-03）》作为主基线；V8.3 明确支持 `HKA-80`、`SRP-350`、`SRP-812`、`HKA-112`，含 S1/S2/S2E/S21/S22/S23/S3/S4/S5/S8E/S8P/SV 与发票/贷项/借记/非税文档命令。HKA80 与 SRP-350 支付方式编号不同，不能互相套用。
- **集成资料** 上传包补齐 `tfhkaif.dll`、`tfhkaif_rs232.dll`、`autoFI.exe`；`tfhkaif_rs232` 是串口版本，导出 `OpenPort/ClosePort/GetFpProperty/SetFpProperty/CheckDrawer`。`BemaFI32` 是 Bematech/Yanco，`WINFIS32` 是另一协议家族，`upgrade.rar` 的 `vmax3fpi` 是 VMAX 路径，均不作为 HKA 主驱动。`xFIinf.inf` 上传内容无效。
- **文档** 以上细节已写入 `docs/FISCAL_PROTOCOLS.md`：新机身份、接口/线序、V8.3 基线、机型差异、DLL 清单、接机只读顺序。
- **边界** 本轮只做资料收口，不写代码、不接真机。HKA80 仍受 `FUNCIONALIDAD LIMITADA` 限制；新机尚未做只读探测，不能宣称已可合法开票。

## 2026-11-30（价格标签：80 mm + A4 双输出）
- **标签模型** `PartLabelModal` 从「50×30 mm 固定零售价」重写为统一样板：支持 `Detal / Mayor / Especial` 三档价格、`USD / Bs / USD+Bs`、每商品份数、名称/条码/OEM/价格类型开关；`Mayor`、`Especial` 未配置时仍回退 `price`，不伪造价格。
- **两种排版** `80 mm` 用单张 `80×30 mm` 页面、标签居中；`A4` 用 `3×8 / 50×30 mm` 标签纸，支持起始格留空、多页和批量。两者使用独立 HTML/`@page`，不复用全站打印 CSS。
- **批量入口** `PartsView` 多选工具栏新增 `Etiquetas (n)`，直接进入 A4 批量；单商品详情 `Etiqueta` 默认进入 80 mm 单张。`BarcodeSvg` 新增 `fallbackFormat`，EAN13 不合法时标签可用 CODE128，不影响其他调用点。
- **打印闭环** 标签改为独立 iframe 打印，不再依赖 `window.print()` 和全局 `visibility:hidden`，规避空白打印；80 mm 与 A4 分别固定页面尺寸。打印预览与真实输出同源。
- **验证** 前端 `npm run build` 通过；Playwright 实测单商品 80 mm/A4 预览、两商品批量 A4、起始格和份数汇总；将打印 HTML 渲染为 PDF 复核：80 mm 页面 80×30 mm、A4 为 595×842 pt，标签按 50×30 mm 定位。提交 `9f63213`。
- **边界** A4 当前固定 `3×8 / 50×30 mm`；其他标签纸规格需再做模板参数。80 mm 真机打印仍需现场确认驱动自定义纸张、左右偏移和标签间距，今天未做物理出纸验收。

## 2026-11-30（POS/设置：关账权限、小票口径、汇率保存与多语言收口）
- **Cierre 权限** 收银员可打开 Cierre，但关账需管理员密码或具备 `shift:manage` 的员工条码；后端 `POST /api/pos/cash-close/close` 从仅 `shift:manage` 改为 `shift:report || shift:manage`，无 `shift:manage` 时强制校验授权方式并写审计授权人。
- **界面放大** POS 收款弹窗 `max-w` 1180→1280、总额字号提升到 `7xl`、金额输入到 `2xl`；POS 内 Cierre 同步放大；历史订单操作改为带文字的大按钮，移除“申请税票”入口。
- **小票 Bs-only** 浏览器小票与 Print Agent 的 ESC/POS 小票删除 `TOTAL USD`，商品单价/行金额、Subtotal、IVA、TOTAL、Abonado、Saldo、Deuda、Vuelto 全部按 Bs；美元现金先按 BCV 折 Bs。
- **打印反馈** POS 成功提示 1500ms→3000ms，结账遮罩 1500ms→900ms，`isSubmitting` 重置 1000ms→300ms；补打提示改 `Teleport` + `z-[300]`，不再被历史/预览弹窗遮挡；补打标签乱码 `ó` 改为 ASCII `COPIA / REIMPRESION`。
- **汇率 500 修复** `SystemSettings.bcv_rate_updated_at` 由 SQLModel 的 `UTCDateTime` 改为显式 `DateTime`，与数据库 `timestamp without time zone` 对齐；`POST /api/settings/bcv-rate {"rate":950}` 由 500 恢复 200，`GET` 返回 `rate=950.0 / source=manual_override / stale=false`，无需迁移。
- **设置页与首页** 系统设置税率/打印机/安全/版本改宽幅双栏，新增当前汇率、来源、更新时间、生效说明及打印机诊断/指南；首页右上角 BCV、语言、主题、账户、退出统一 40px 圆角控件并显示角色+用户名。
- **输入框与多语言** `Formas de pago · arqueo` 去掉 wrapper + 全局 `input` 造成的双边框；补充三语词条并做静态审计，`$tv()`/`localize()` 字面量缺失为 0；中文菜单 `presupuestos` 改“报价平台”、`fiscal` 改“销售平台”。
- **历史与模式** 销售/发票历史弹窗放大到 1280×720，新增净销售额、平均客单、退货金额/退货数、开票结构、商品行/件数，新增 `Hoy / Todo` 快捷筛选；`fiscal_mode_enabled=true` 时普通 POS 的 Detal/Mayor 切换改为仅 `!isFiscalCheckout` 隐藏，提交 `5e96107`。
- **验证** 前端 build 通过；浏览器实测 Cierre 授权、单边框、放大收款面板、历史汇总、中文菜单、汇率保存 toast；后端 `curl` 验证汇率保存/读取。主提交 `141e48a`，模式修复 `5e96107`。
- **边界** 未重跑后端全量测试与 Playwright E2E；汇率后续 UI 曾显示 980，以当前 DB/接口为准。

## 2026-11-30（FISCAL HKA80：真机只读验收与开票限制）
- **硬件** FISCAT HKA80（序列号 `1907022986`）经 USB 识别为 `GD32-CDC_ACM`，Mac 原生串口可读；`S1` 扩展状态解析通过。
- **只读验收** TOS 终端探测成功，读取到机器状态、税控模式、注册号、最后发票号 `00031886`；X 报告可正常打印和读取。未发送开票命令，未打 Z。
- **开票限制** 该退役机对开票/收银员/训练模式命令返回 `NAK`，X 报告显示 `FUNCIONALIDAD LIMITADA`；因此真实开票链路仍未验收。机器同时存在长期未上传 SENIAT 记录（报告显示 672/681 天），WiFi/上传未打通。
- **业务口径** `FiscalService` 已接入 HKA80 驱动（S1/X），真实开票按 `SENDING → ISSUED / FAILED / UNKNOWN` 状态机；Mock 仍为默认终端。贷记单、作废、补打和 Z 尚未实现或未验证，不能作为营业级税控使用。
- **文档** 协议细节、帧结构、状态位和真机限制已同步到 `docs/FISCAL_PROTOCOLS.md`；本条只记录今天的验收进度，不重复协议内容。
- **待办** 新机器重复配置前先补“真机开票硬开关”，避免界面写死 MOCK 时误发真实税票；再按“探测 → 登记 → 测试出票 → SENIAT → 退货/作废/补打”顺序验收。

## 2026-11-30（POS：收银验收修复）
- **收款** 修复默认刷卡占位金额与手工现金叠加：用户在现金 USD、现金 Bs、Pago Móvil 或按 `Espacio` 补全金额时，若刷卡金额仍是开场占位值且未被手工改过，自动清零，避免“刷卡全额 + 现金找零”的重复收款；用户手工改过刷卡金额后按真实混合支付保留，不误清。`Espacio` 补全按销售总额计算，不使用被占位刷卡抵消后的 0 应收。
- **清理** 移除 `WholesaleOrderView` 已不再使用的旧商品搜索状态和处理函数。
- **前端门禁** 修正 `PayrollParametersView` 两处百分比/倍数手写 `toFixed(2)`，`npm run ui:check` 全绿。
- **验证** 前端 build 通过；后端全量 **530 passed / 4 skipped**。隔离库验证：Fiscal 现金 $20 收款 `cashUsd=20, cardPos=0, change=0`；Detal 两行商品扫码、`↑` 选行、`+` 改数量后现金 $60 收款正确；快捷 `$25` 清空刷卡占位并显示找零 $5；手工刷卡 Bs 9285.45 + 现金 $10 的混合支付保留两个渠道，合计应收 $20。
- **待决** 实测 `/api/quotations` 只返回 `QuotationRecord`，POS/Facturación 税控单不会出现在 Presupuestos（Cotizaciones）列表；这与“Facturación 单要出现在 Presupuestos、Presupuestos 单不能出现在 Facturación”的业务口径不一致，需确认“Presupuestos”指 Cotizaciones 模块还是 Detal/Mayor 经营视图后再改。

## 2026-11-30（POS：独立扫码条 + 键盘选行）
- **扫码入口** 新增三页共用的 `PosScanBar`：Detal、Facturación（复用 `PosView`）、Mayor（`WholesaleOrderView`）都在购物车上方使用同一条独立扫码框，不再每行一个条码输入；扫码框常驻焦点，下一次扫码不会落进数量框。
- **购物车** `PosCartTable` 去掉自动追加的空白扫码行，只显示已加购商品；清空行/清空整车直接删行，不再留空白。选中行改为左侧强调条 + 11% 主色底，并自动滚入可视区。
- **键盘** 扫码框为空时，`↑↓` 选中已扫码商品（不循环、首尾夹紧），`+/-` 直接改选中行数量，扫码框内容保持为空；框内有内容时 `↑↓` 走搜索结果、`Enter` 加购，不影响手工搜索。搜索加购、同码累加、未知码报错仍保留。
- **边界** 数量框内仍按原生键盘编辑；`Ctrl/Cmd/Alt + +/-` 不拦截，避免影响浏览器缩放等系统快捷键。
- **验证** 前端 build 通过；隔离库 Playwright 验证 Detal、Facturación、Mayor 三页：初始无空白扫码行、扫码后焦点回扫码框、同码累加、`↑` 选中上一行、`+` 将选中行数量 1→2、`-` 回到 1、未知码红色报错、F9 从扫码框直接打开收款并聚焦现金。

## 2026-11-30（POS：超市高频扫码收银）
- **扫码输入** 保留购物车空行条码框为主入口；新增全局键盘楔形捕获，焦点停在按钮/空白区时也能完成扫码，扫码枪不再要求收银员先点回输入框。焦点在数量、价格、描述等可编辑框时不拦截，避免破坏手工输入；弹窗打开或结算提交中不捕获。
- **本地索引** 用 `partsList` 建条码/OEM 精确索引，扫码不上网络；同 SKU 连续扫码继续合并数量，不新增行。未知条码直接显示“Código no encontrado”，不进入描述框。
- **反馈** 购物车上方新增 36px 扫码反馈条：成功显示最近条码、商品名和累加数量，失败显示红色原因；配套 WebAudio 短提示音（成功/失败/重复），无音频设备时静默，不阻塞扫码。扫码加购、库存不足、重复商品和未找到条码统一走同一套反馈。
- **快速收款** 收款面板打开后默认聚焦 `Efectivo USD`；新增 `Exacto / 常用面额` 快捷条，按应收总额给出 5 个现金面额，点击即填入现金并清零旧的默认刷卡占位金额，随后自动聚焦现金输入。金额输入框支持 `Enter` 在已收足时直接提交收款，仍保留 `Ctrl+Enter`。
- **验证** 前端 build 通过；隔离库 Playwright 验证：空行扫码加购、焦点在 DETAL 按钮时全局扫码仍可加购、同码二次扫码数量变 2、未知码显示红色错误、F9 打开后默认现金 USD、快捷面额 $25 填入并显示找零 $5、按 Enter 提交显示“Venta registrada”。后端全量 **530 passed / 4 skipped**。
- **边界** 本轮不做称重条码/电子秤、离线扫码队列和连续扫码并发队列；混合支付中存在刷卡/Pago Móvil 时快捷现金条按剩余应收计算，不再用销售总额。

## 2026-11-30（POS：Facturación 台账隔离）
- **数据** `Order` 新增 `sales_channel`（`detal / mayor / fiscal`），与 `sale_mode` 解耦：税控单继续保持零售价格与库存口径，但历史/Cierre 可按操作台归属；迁移 `b5a6c7d8e9f0`，回填历史 `FISCAL_INVOICE → fiscal`、`sale_mode=mayor → mayor`，其余 `detal`。
- **写入** 税控正单强制 `sales_channel=fiscal`；Detal/Mayor 按入口写自己的渠道，不传时由 `document_kind / sale_mode` 推导。
- **历史** Facturación 只查 `fiscal`；Detal 与 Mayor 历史分别查自己的渠道并显式带 `fiscal`，所以两处都能看到税控单。桌面历史沿用原有列表样式，不新增另一套组件。
- **Cierre** 只有一套共享钱箱、一次实际关账。新增只读 `Facturación / Detal / Mayor / Total` 四个小计：前三者各看自己的销售、已收和退款，`Total` 汇总全部；实盘录入和“Cerrar caja”仍只在 `Total` 执行，避免与共享钱箱实盘冲突。
- **验证** 新增 `tests/test_sales_channel.py`：税控单写 `fiscal` 而 `sale_mode` 保持 `detal`；Facturación 历史不含 Detal/Mayor；Detal/Mayor 历史都包含 fiscal；Cierre 三个模块小计不重叠、`Total` 等于三者之和。后端全量 **530 passed / 4 skipped**；前端 build 通过；隔离库 Playwright 验证 Facturación 历史仅 1 张税控单、Cierre 显示 `Facturación $20 / Detal $0 / Mayor $0 / Total $20`。
- **边界** 没有独立钱箱；因此 Facturación 不做独立实盘/独立关账。内部单后补开税控正单不改写 `sales_channel`，仍按原销售入口归属，避免历史重分类。

## 2026-11-30（POS：历史列表显示退款净额）
- **展示** 桌面销售历史和移动端销售列表的订单主金额改为“原单金额 - 累计已退金额”；部分退款同时显示 `Bruto` 原额和 `Devuelto` 已退金额，避免列表继续用毛额造成误解。
- **配套** 欠款/余额同步扣除累计退款欠款；桌面历史顶部 `Facturado` 按净额汇总；移动端详情显示 `Bruto / Total USD / Devuelto` 三段，`Total Bs` 按净额比例折算。
- **验证** 前端 build 通过；隔离库 Playwright 在 1280px 桌面历史与 390px 移动销售列表均验证：原单 $100、已退 $60 时主金额显示 $40，并显示 `Devuelto $60.00`。

## 2026-11-30（POS：部分退货按行/数量闭环）
- **数据** `OrderItem` 增加 `refunded_quantity / refunded_base_quantity / refunded_amount_usd` 累计已退；新增 `OrderRefundLine` 记录每次退款的行、数量、base 数量和金额；`OrderRefundRecord.order_id` 由唯一索引改为普通索引，支持一单多次退款；迁移 `e0f1a2b3c4d5`。
- **接口** 退款请求新增可选 `items: [{order_item_id, quantity}]`；不传仍按整单剩余全退，兼容旧客户端。返回增加 `refund_amount_usd / order_status / refund_status`（`FULL` / `PARTIAL`）。
- **金额与欠款** 行金额按“折后净额 + 税 + 按行净额分摊的 IGTF”计算；部分数量按行剩余比例折算，最后一行补齐分币差。欠款优先冲减，只有超出欠款的部分才记为实际退现，Cierre 只扣真正退出去的钱。
- **状态** 部分退款订单保持 `COMPLETED`，剩余金额归零才置 `REFUNDED`；应收逾期、账龄、客户回款核销均按累计退款欠款扣减，历史弹窗用 `refund_status=PARTIAL` 显示“Parcialmente devuelto”，不引入新订单状态。
- **前端** 退款弹窗增加退货商品行：复选框、可退数量、数量输入、行金额、全选/取消全选、实时退款总额；没有选中行时禁用确认。
- **验证** 新增两段式部分退款、部分退款赊账欠款优先、逾期应收扣减测试；后端全量 **528 passed / 4 skipped**；前端 build 通过；隔离库 `e0f1a2b3c4d5` 用 Playwright 实际提交两次部分退款，剩余归零后订单 `REFUNDED`、三条退款记录合计原单金额；历史弹窗显示部分退货徽章。
- **边界** 部分退款订单的销售报表仍按原单毛额计入，退款通过退款记录/Cierre/应收单独体现；“按原支付比例退现金”未采用，当前统一为欠款优先冲减。

## 2026-11-30（POS：退款实际渠道闭环）
- **新增** `OrderRefundRecord.refund_method / refund_reference / refund_bcv_rate`，Alembic `f9a0b1c2d3e4`；旧记录为空时仍按原订单渠道兜底。
- **行为** 退款弹窗选择实际出款渠道（现金 USD / 现金 Bs / 刷卡 / Pago Móvil），非管理员仍需管理员密码；Cierre 按实际渠道扣钱箱，不再把赊账退款一律记到 `cashUsd`。
- **验证** 后端全量 526 passed / 4 skipped；前端 build 通过；隔离库 UI 验证收银员可见历史、退款弹窗含渠道与管理员密码。
- **边界** 仍是整单退款；部分退货、挂单库存预占、电子支付收单对账与外部回款账本同步未在本轮处理。

## 2026-11-29（Nómina：章节收尾）
- **状态** 定为 `DEV COMPLETE — PROD PENDING`：开发阶段功能闭环并冻结，不再新增工资功能；生产发薪/申报未签收。
- **收尾依据** 转账试跑 18/18 PASS、全现金试跑 16/16 PASS、后端全量 524 passed / 4 skipped、前端 build 通过、Alembic HEAD `d3e4f5a6b7c8`。
- **边界** 公司 IVSS/LOPCYMAT/ISLR 口径、真实员工 cutover、银行模板（仅转账需要）、物理打印/签收仍未覆盖；这些转入“生产接入”章节。
- **收尾说明** 新增 `docs/payroll_chapter_close.md`，记录已收尾范围、生产门槛、冻结规则和下一章节入口。

## 2026-11-29（Nómina：全现金发薪试跑）
- **场景** 开发阶段无真实员工数据，按最接近委内瑞拉门店现金发薪的合成基线跑：5 名员工、2026-11-01→21、BCV 100、全部 `CASH_BS / CASH_USD`，不使用银行 TXT。
- **链路** 建期 → 审批/成本过账 → A4/80mm 工资条 → 开箱（期初现金刚好覆盖工资）→ 逐人现金付款 → 全员 `PAID` → 班次工资汇总 → 钱箱应付余额 0 → 关箱差异 0。
- **结果** 16/16 PASS：净额 VES 9,545.71、USD 56.00（折合 USD 151.46）；A4/80mm 各 5 份；发放审计 10 条；银行导出 0 条；付款流水 7 条，全部 `affects_cash=True` 且归属同一班次。
- **产物** 报告 `docs/payroll_cash_dry_run.md` + JSON `docs/payroll_cash_dry_run.json`；样张在 `/tmp/payroll_cash_dry_run_2026-11-29/`；隔离库 `tos_payroll_dryrun_cash_20261129`。
- **边界** 仍是合成员工和假设口径：IVSS 风险 II 9%、LOPCYMAT 默认 0、ISLR 不代扣、Cestacicket/美元奖金按非工资；不是生产申报数据。

## 2026-11-29（Nómina：隔离 PostgreSQL 生产前试跑）
- **新增** `scripts/payroll_dry_run.py`：只允许库名含 `dryrun` 的 PostgreSQL 库运行；默认拒绝已有员工，`--reset` 才清空 dryrun 库；不碰开发/生产库。
- **链路** 5 名 DEMO 员工 → 建期 2026-11-01→21 → 审批/成本过账 → 每人 A4 + 80mm 工资条 → VES/USD 银行 TXT → 部分付款 → 反转 → 全员付清 → 反转退回 APPROVED → 补付重新 PAID。
- **结果** 18/18 检查通过：净额 VES 9,545.71、USD 56.00；VES TXT 5 笔合计 9,545.71；USD TXT 2 笔合计 56.00；A4/80mm 各 5 份工资条、80mm 宽度 80.00mm；发放审计 10 条、银行导出审计 2 条、付款流水 9 条（2 条反转）。
- **产物** 报告 `docs/payroll_dry_run.md` + JSON `docs/payroll_dry_run.json`；样张与 TXT 在 `/tmp/payroll_dry_run_2026-11-29/`；隔离库 `tos_payroll_dryrun_20261129`。
- **边界** 仍是 DEMO 合成员工，不是真实申报数据；真实银行模板、公司 IVSS/LOPCYMAT/ISLR 口径、真实员工 cutover 和物理打印机未覆盖。

## 2026-11-29（Nómina：80mm 工资条 + 银行付款 TXT）
- **新增** `build_payroll_slip_80mm_pdf()`：80mm 窄版单份工资条，页面高度随组件数自适应；`ASIGNACIONES / DEDUCCIONES / NETO A PAGAR` 分行打印，双币分别显示 `Bs` 与 `$`；组件过多时增高纸张，不截断；不计算 ISLR，LOPCYMAT 仅在配置费率时计入。
- **新增 API** `GET /api/payroll/periods/{period_id}/items/{item_id}/payslip80`：返回 `recibo80_{工号}_{period_start}.pdf`，`X-Payslip-Template: 80MM_V1`；复用 `payroll_payslip_issue` 记录发放副本号、操作员和 SHA256。
- **新增银行 TXT** `app/services/payroll_bank.py`：通用分号格式 `TOSERP;NOMINA_VE;V1`，含公司、期间、币种、笔数、合计、`OMITIDOS`、固定列头和逐笔 `DETALLE`；金额来自 `net_ves / net_usd`，只导出 `payment_method` 为转账类且银行账号非空的员工，现金员工自动跳过并计入 `OMITIDOS`。
- **新增 API** `GET /api/payroll/periods/{period_id}/bank-txt?currency=VES|USD`：仅允许 `APPROVED / PAID` 期间；返回 `X-Bank-Txt-SHA256 / Count / Skipped / Total`。新增 `PayrollBankExport` 审计表（迁移 `d3e4f5a6b7c8`），记录币种、文件名、笔数、合计、操作员和时间；新增 `GET /bank-exports` 查询历史。
- **前端** 期间工具栏增加 `TXT Bs`、有美元净额时显示 `TXT USD`；员工姓名下增加 `Recibo 80mm`；下载 toast 显示笔数，跳过无银行资料时显示 `omitidos` 警告。
- **验证** 新增 `tests/test_payroll_80mm_bank.py` 9 项（80mm 宽度/内容/审计、外币净额、20 条组件不截断、VES 合计对平、USD 仅美元行、缺银行资料拒绝、草稿期拒绝、非法币种拒绝、A4/80mm 副本号相互独立）；隔离 SQLite Playwright 实际点击下载 `recibo80_DEMO-001_2026-11-01.pdf` 与 `nomina_2026-11-01_2026-11-21_ves.txt`，再下载美元 `nomina_2026-10-01_2026-10-21_usd.txt`；TXT 的 `TOTAL` 与 `DETALLE` 求和一致。全量 **524 passed / 4 skipped**，前端 build 通过；Alembic HEAD `d3e4f5a6b7c8`，迁移总数 68。
- **边界** 当前 TXT 是通用格式，不是某一家银行的固定宽度/校验位格式；正式接入银行前需按目标银行模板替换 renderer，账号校验位和批次头尾仍需银行确认。

## 2026-11-29（Nómina：全量情景模拟，不依赖公司档案）
- **引擎新增可选情景参数** `PayrollParameters.pension_min_base_ves` 与 `lopcymat_employer_rate`，默认均为 `0`，不改变现有工资结果；只有显式传入或 `LOPCYMAT_ENABLED` 开启时才影响成本。
- **LOPCYMAT** 进入 `PayrollResult.lopcymat_employer_ves` 与 `employer_cost_ves`；`payroll_bridge.py` 在费率大于 0 时写 `LOPCYMAT_PAT` 组件和明细。默认未启用，工资条仍标注“未计算”。
- **养老金最低基数** 用 `max(工资+非工资奖金, pension_min_base_ves × monthly_factor)`；默认 0 时与旧结果完全一致。快照新增 `pension_base_raw_ves / pension_floor_ves / lopcymat_base_ves`。
- **参数装配** `build_engine_parameters()` 支持 `PENSION_MIN_BASE_VES` 与 `LOPCYMAT_ENABLED`（后者开启后才读取 `LOPCYMAT_REFERENCE_RATE`），不新增迁移、不改变种子条数。
- **合成矩阵** 新增 `scripts/simulate_payroll_ve.py`，跑 4 个企业画像（Riesgo II/IV/V、Riesgo V + 240 USD 养老金 piso）× 5 类员工 × 2 个期间，共 **40 个情景**；输出 `docs/payroll_ve_simulation.md`。
- **ISLR** 仅按 Tarifa 1 做年化压力估算，写入报告并明确标注“不含 AR-I、不是正式代扣”；未进入生产默认。
- **验证** 新增 `tests/test_payroll_ve_scenarios.py` 8 项（9/10/11% IVSS、LOPCYMAT、养老金 piso、工资/非工资奖金差异、参数装配开关、建期写 LOPCYMAT 组件/明细）；矩阵断言全部通过；后端全量 **515 passed / 4 skipped**，前端 build 通过。

## 2026-11-29（Nómina：工资条发放审计 + 多组件不截断）
- **新增迁移** `b0c1d2e3f4a5`：新建 `payroll_payslip_issue`，记录每次工资条下载的 `period_id / item_id / employee_id / employee_code / doc_no / copy_no / issued_at / issued_by / pdf_sha256 / template_version`；Alembic HEAD 推进到 `b0c1d2e3f4a5`，迁移总数 67。
- **发放/补打审计** `GET /items/{item_id}/payslip` 每次下载写一条 issue，返回 `X-Payslip-Copy / X-Payslip-Doc-No / X-Payslip-SHA256`；同员工重复下载依次为副本 1、2、3…，SHA256 用于核对交付文件。
- **新增查询** `GET /api/payroll/periods/{id}/items/{item_id}/payslip/issues`，按副本号倒序返回发放历史。
- **不截断** 工资条组件 14 条以内仍是一页上下两份；超过 14 条自动改为原件、副本各一页（2 页），全部组件按行高自适应打印，不再 `entries[:14]` 静默丢项。
- **前端** `Recibo A4` 移到员工姓名下方避免 1280 宽横向滚动藏按钮；新增 `Recibos` 发放历史弹窗（副本号/时间/单号/操作员/SHA256 前 12 位），下载 toast 显示 `#副本号`。
- **验证** `tests/test_payroll_payslip.py` 增至 5 项（A4 两份、未知员工、多组件 2 页不截断、外币折算、发放审计副本号/SHA）；隔离 SQLite Playwright 实际点击 `Recibo A4` 成功下载 `recibo_DEMO-001_2026-11-01.pdf`，再打开 `Recibos` 看到副本 #1、操作员 admin、SHA `9357db4ae244…`。全量 **507 passed / 4 skipped**，前端 build 通过。

## 2026-11-29（Nómina：A4 工资条一式两份）
- **新增** `build_payroll_slip_pdf()`：单员工 A4 一页，纵向上下两份相同 `RECIBO DE PAGO`，中间虚线 `LÍNEA DE CORTE`；上份 `ORIGINAL — TRABAJADOR`，下份 `COPIA — EMPRESA`。
- **内容** 公司名/RIF/地址、单号 `REC-{period_id}-{item_id}`、员工姓名与工号、期间、签发时间、收入/扣款 5 列（Concepto / Asig. Bs / Asig. USD / Ded. Bs / Ded. USD）、双币合计、NETO、雇主缴费提示、付款状态与方式、员工/公司签字线、ISLR/LOPCYMAT 未计算提示、操作员与 BCV。
- **新增 API** `GET /api/payroll/periods/{period_id}/items/{item_id}/payslip`，返回 `recibo_{工号}_{period_start}.pdf`；期间级 `/periods/{id}/pdf` 仍是全员工资台账，二者不混用。
- **前端** Pago 列增加 `Recibo A4` 按钮，逐人下载；已付/部分付款/未付行都可生成。
- **修复** 非工资外币奖金在不足月期间按 `monthly_factor` 折算后，组件 `amount_ves` 之前仍取月额，导致工资条外币收入、USD 净额与养老金基数看起来不一致；现统一用期间折算额，`amount_original` 保留月额。新增断言 `DEMO-009` 21 天期间 `BONO_EXTRANJERO` 组件 135.48 USD / 13,548.00 Bs。
- **验证** 新增 `tests/test_payroll_payslip.py` 3 项（A4 PDF/一页/文件名、未知员工 404、不足月外币奖金折算一致性）；实际渲染 Ana 单币与 Daniela 双币工资条，两份不重叠、裁切线居中、净额与合计可对平。

## 2026-11-29（Nómina P3：工资期逐人付款反转）
- **新增迁移** `a9b0c1d2e3f4`：`payroll_payment` 增加 `reversed_at / reversed_by / reversal_reason`，状态新增 `REVERSED`；Alembic HEAD 推进到 `a9b0c1d2e3f4`。
- **新增 API** `POST /api/payroll/periods/{id}/items/{item_id}/payments/{payment_id}/reverse`：原因必填；只允许本人员工下 `ACTIVE` 流水；同一流水不可重复反转；付款流水保留审计信息，不删除。
- **余额重算** 不再做减法，而是按全部 `ACTIVE` 流水重算 `paid_ves / paid_usd / paid_amount`；VE 双币分别求和，避免混合汇率或跨币种把历史付款冲错；无有效流水时清空 `paid_at / paid_by / payment_reference`。
- **期间回退** 任意一笔反转后若不再全员付清，`PAID` 自动退回 `APPROVED` 并清空 `paid_at`，可继续补付；全员仍付清时保持 `PAID`。
- **现金口径** 工资付款创建时**不写** `CashMovement`，班次与日结直接按 `PayrollPayment.status == ACTIVE` 统计；因此反转只把流水置 `REVERSED`，自动退出班次现金渠道和日结，不额外补 `CASH_IN`，避免与既有汇总重复计数。
- **前端** Pago 列增加 `Pagos` 入口、付款流水弹窗（日期/金额/方式/参考/状态/原因）、`Reversar` 原因弹窗；已付行也能查看历史，部分付款行保留 `Registrar pago`。
- **验证** 新增 `tests/test_payroll_payment_reversal.py` 3 项（部分付款反转与补付、现金付款反转退出班次汇总、VE 双币 USD 付款反转）；隔离 SQLite 实际 UI 走通“Pagos → Reversar → 原因 → 确认 → Pendiente / Saldo 恢复”。后端全量 **502 passed / 4 skipped**，前端 build 通过。
- **仍未做** 已 APPLIED/PARTIAL 预支的反向冲回、80mm 工资条、银行 TXT、ISLR/LOPCYMAT。

## 2026-11-29（Nómina P3 收口：预支作废 + 现金冲回）
- **新增迁移** `f8a9b0c1d2e3`：`payroll_advance` 增加 `voided_at / voided_by / void_reason`，Alembic HEAD 推进到 `f8a9b0c1d2e3`；序列化补三个审计字段。
- **新增 API** `POST /api/payroll/advances/{id}/void`：必须填原因；已作废不可重复；`deducted_amount > 0` 一律拒绝，避免作废已被工资期抵扣的预支；只允许未抵扣的 `OPEN` 预支。
- **现金冲回** 现金预支作废要求当前用户有打开班次，校验 `shift_id` 归属，并写 `CashMovement(CASH_IN)`，参考号 `REV ANTICIPO <工号> #<id>`；转账预支只改状态，不动现金箱。
- **前端** Anticipos 表格增加行级 `Anular`、作废原因弹窗和现金提示；状态筛选增加 `Anulados`，作废后在“Todos”可见状态、原因和审计人。
- **验证** `tests/test_payroll_advances.py` 追加 3 项（手工预支作废/重复拦截、已抵扣拒绝、现金预支写 `CASH_IN`），文件 8 项通过；隔离 SQLite 实际 UI 走通“Anular → 原因 → 确认 → 状态 VOID”。后端全量 **499 passed / 4 skipped**，前端 build 通过。
- **取代** 上一版 P3 条目中的“未做：预支作废与现金冲回”。
- **仍未做** 已 APPLIED/PARTIAL 预支的反向冲回（需同时反写 `PayrollItem` / `PayrollAdvanceApplication`）、工资期逐人付款流水作废、80mm 工资条、银行 TXT、ISLR/LOPCYMAT。

## 2026-11-29（Nómina P3：离职结算付款 / 作废）
- **新增** `PayrollSettlementPayment` 与迁移 `c5d6e7f8a9b0`、`d6e7f8a9b0c1`：离职结算支持 VES/USD 分次付款、BCV 折算、付款方式、参考号、现金班次；新增 `paid_ves/paid_usd/paid_equiv_ves`、`paid_at/paid_by`、`void_reason/voided_by/voided_at`。
- **新增 API** `GET/POST /api/payroll/settlements/{id}/payments`、`POST /api/payroll/settlements/{id}/payment`、`POST /api/payroll/settlements/{id}/void`：只允许已确认结算付款；USD 付款保留 6 位小数；现金付款必须开箱并写 `CashMovement(CASH_OUT)`；未付清保持 `CONFIRMED`，付清转 `PAID`；有付款流水的结算禁止直接作废。
- **前端** Liquidación 页面增加 `Pagar` / `Pagos` / `Anular`：付款弹窗显示总额/已付/余额，支持 VES/USD、转账/现金/Zelle/USDT；付款流水可逐笔查看并填写原因反查；列表演示已付与余额，表格在 1280 宽下不再横向溢出。
- **付款反转** 新增 `POST /api/payroll/settlements/{id}/payments/{payment_id}/reverse` 与迁移 `e7f8a9b0c1d2`：只允许反转 ACTIVE 流水；VES/USD 分别冲回，`paid_equiv_ves` 按每条流水的实付等值重算，付清转回 `CONFIRMED`；现金反转要求开箱并写 `CashMovement(CASH_IN)`；同一流水不可重复反转。
- **验证** P2/P3 结算测试共 11 项（分期付款、USD BCV 折算、现金出款、草稿确认、未付作废、已付禁止作废、部分反转、USD 全额反转、现金反转）；实际隔离 UI 走通“新建→确认→付款→查看 Pagos→Reversar→余额恢复”；后端全量 **496 passed / 4 skipped**，前端 build 通过。
- **未做** 离职付款退款出账规则、预支作废与现金冲回、80mm 工资条、银行 TXT、ISLR/LOPCYMAT。

## 2026-11-29（Nómina P2：prestaciones 台账 + 离职结算）
- **新增** `PayrollBenefitLedger` / `PayrollSettlement` 与迁移 `b4c5d6e7f8a9`：prestaciones 按员工+季度唯一，记录 15 天 integral daily、金额和 `ACCRUED/PAID/CANCELLED`；离职结算保存完整的假期、bono、utilidades、prestaciones 台账/法定比较、预支和其他扣减，状态 `DRAFT/CONFIRMED/PAID/VOID`，并落 `calculation_snapshot_json`。
- **新增** `app/services/payroll_benefits.py`：年度福利参考额（vacaciones/bono/utilidades 用 salario normal diario）、季度 15 天 prestaciones 计提（integral daily）、离职 preview/save（prestaciones 取台账与 30 天/年孰高，扣未结预支，USD 预支按 BCV 折算），参数一律从当前 ACTIVE 版本装配。
- **新增 API** `GET /api/payroll/benefits`、`GET /api/payroll/benefits/ledger`、`POST /api/payroll/benefits/prestaciones`、`GET /api/payroll/settlements`、`POST /api/payroll/settlements/preview`、`POST /api/payroll/settlements`、`POST /api/payroll/settlements/{id}/confirm`。
- **前端** 新增 “Prestaciones” 与 “Liquidación” 两个 tab：福利汇总/季度计提、离职预览/保存/确认；明确提示不计算 ISLR、LOPCYMAT、不当解雇赔偿和利息。
- **验证** 新增 `tests/test_payroll_benefits.py` 4 项（normal daily 口径、季度幂等、台账 vs 法定孰高+预支扣减、草稿保存/列表/确认）；后端全量 **489 passed / 4 skipped**，前端 build 通过。
- **未做** 离职付款/作废、结算冲回台账、vacaciones fraccionadas 单独口径、遣散费/通知期、利息、ISLR/LOPCYMAT。

## 2026-11-29（Nómina P1：预支/POS 借支 + 现金出款 + 工资期抵扣）
- **新增** `PayrollAdvance` / `PayrollAdvanceApplication` 与迁移 `a3b4c5d6e7f8`：预支按原币登记，记录 BCV 双币折算、已抵扣、状态 `OPEN/PARTIAL/APPLIED`、来源 `MANUAL/POS_CASH`、付款方式、班次与 `affects_cash`；每次工资期抵扣写独立 application 流水。
- **新增** `GET/POST /api/payroll/advances`：列表支持 `status=OPEN`（含 PARTIAL）与员工过滤；创建支持 VES/USD，USD 必须能取得 BCV；`CASH_USD/CASH_BS` 强制要求当前打开班次，并写 `CashMovement(CASH_OUT)`，银行/转账不动现金箱。
- **工资期抵扣** `app/services/payroll_advances.py`：只扣同币种 `net_ves` / `net_usd`，不改毛额、法定扣款基数和雇主成本；逐笔写 `ANTICIPO_{id}` component、`ANTICIPO` detail 和 application；支持跨期分次扣完。
- **接口/序列化**：建期时调用 `apply_advances_to_item()`；`PayrollItem` 输出 `advance_deduction_ves/usd`；前端新增 “Anticipos” tab、台账/汇总/新建弹窗和工资明细预支提示。
- **A4 工资单**：`build_payroll_pdf()` 对 `VE_LEGAL` 改用 9 列版式（Base/Bono/Ded./Anticipo/Neto Bs/Neto USD/Costo Bs/Pago），合计区增加 Anticipos Bs/USD 与 BCV 行；备注明确“不计算 ISLR/LOPCYMAT”，并说明预支不改变 IVSS/RPE/FAOV 基数。
- **验证**：新增 5 项预支集成测试（VES 抵扣、USD 抵扣、超额跨期 PARTIAL、现金出款/无班次拒绝、PDF 双币/预支/未税提示）；后端全量 **485 passed / 4 skipped**，前端 build 通过。
- **未做**：预支作废与现金冲回、每期抵扣上限/最低净额、跨币种抵扣、80mm 工资条与银行 TXT。

## 2026-11-29（税控：PNP 协议基座 + 现场工具箱 + 客户信息表）
- **新增** `docs/FISCAL_PNP_PROTOCOL.md`：DESARROLLOS PNP《Protocolo de Comunicación Fiscal V5.4》压缩基座（帧、`0x12` 续传、状态位与独立状态码 `00–14`、9 个命令字段、`0x40` 九字段、错误码摘录、Z 规则、与 RIGAZSA 的 5 个冲突点）；明确标注“PNP 标准答案，非 RIGAZSA 官方手册，`[待验]` 不作为事实”。
- **修正** `docs/FISCAL_RIGAZSA.md` §10：§10.4 `0x40` 改为“被退发票号 + 客户名/RIF/机器序列 + 日期/时间 + 类型”、`0x45` 补 PNP 的 `A/B/T/U`；§10.5 整表重写（第 3 槽 = 被退发票号，5/7/9 = 客户名/RIF/机器序列，11/13 = 日期/时间，16/17 未用）；§10.6 改为 IGTF 双路径并存（官方 `0x45` `B`/`U` + 外币金额 vs DLL `0x44` 分类 `I`）；§10.7 改为序号 `0x1F` vs `0x20`、日期 `AAMMDD`、`0x44` 无手册、`0x45` 是否支持 `B/U`。
- **修正** `docs/FISCAL_UNDERSTANDING.md`：HKA80 串口定为 `9600 8E1`（来源官方 Python SDK `Tfhka.py`），§5 待验清单去掉 parity；关系一节补 PNP 文档。
- **新增** `docs/FISCAL_CONTRACT.md` 附录 A“双打印机契约”：热敏（spooler/ESC-POS/单向）与税控（独占 COM/帧协议/有状态）并存，八条硬约束（税控机不得注册为打印机、法定重打只能由机器出、关单前纸面不得出现 fiscal 号、纸上有字≠发票成立、通道隔离与超时、不用从机打印口、端口不写死、缺纸归属）、纸面文案表、四条验收。
- **新增** `docs/FISCAL_CUSTOMER_INTAKE.md`：阶段 0 客户/机器信息表（客户与主体、机器身份、历史锚点、授权号段、测试授权、运营窗口、现场条件、内部登记）+ 判定表与五条红线。
- **新增** `tools/fiscal-field-kit/`（独立目录，不依赖业务代码）：`rigazsa_frames.py`（组帧/拆帧/状态位）、`fiscal_probe.py`（只读诊断：列端口+芯片推断、状态查询、自定义只读 payload、hexdump、JSONL 日志）、`fiscal_try.py`（可配置单张试打，默认 dry-run，`--send` 需手输确认，预检不过即拒，超时即停不重发）、`fiscal_try_config.json`（序号起点/占位/日期格式/金额格式/税率码/关单修饰符全部可调）、`sample_document.json`（0.01 Bs 最小单）、`README.md`（现场三步、判定表、试打纪律、参数表）。
- **验证**：三脚本编译通过；`ports` 正常；状态帧 `02 20 4D 1C 4E 03 30 30 44 43` 与文档测试向量一致；dry-run 生成开单/商品/付款/关单四帧且 BCC 正确；打不开端口与无响应两条错误路径均给出可读提示。
- **未做**：未接真机，`issue_invoice` 仍未实现；`STRICT/DEGRADED/SHADOW`、人工回填页、贷项、X/Z 未落地。

## 2026-11-29（税控文档：认知备忘 + DLL 静态分析）
- **新增** `docs/FISCAL_UNDERSTANDING.md`：三种 HKA80 版本判定（FISCAT Venezuela V02 / Panamá V1.01 / 商用 ESC/POS）、物理层-帧层-语义层三层模型、四条开发约束；更正原文“必须启用 rtscts”，该条只适用 HKA80，RIGAZSA 相反。
- **`docs/FISCAL_RIGAZSA.md` 增 §10**：对 `dll.zip` 内两份 x86 构建做只读反汇编（2021/41 导出、2022 IGTF/43 导出，哈希与 §2 记录不同）；确认 `9600 8N1`、无流控、BCC 为 STX..ETX 加法求和 `%04X`、分隔符 `0x1C`、日期 6 位/时间 4 位、`0x40` 17 字段布局、IGTF 为 `0x44` + 硬编码 "IGTF" + 分类 `0x49`；`PFabrefiscal` 只传单号 + 1 串，日期时间由机器侧补。
- **`docs/README.md`**：索引新增 `FISCAL_UNDERSTANDING.md`，`FISCAL_RIGAZSA.md` 行补 §10 说明，“单一事实源”补税控协议口径指向。
- **未做**：未加载执行任何 DLL，未接真机；三个业务串次序、日期格式、应答字段、序号回绕仍待实测。

## 2026-11-29（RIGAZSA FD-TA55A 离线准备）
- **驱动骨架**：新增 `app/fiscal/drivers/rigazsa_dll.py`，按现有 `FiscalDriver` 契约实现 `probe()` / `get_status()` / `close()`，只调用 `PFabrepuerto`、`PFestatus`、`PFcierrapuerto`；开票/作废/X/Z 明确抛 `FiscalNotImplementedError`。
- **Mock 与探测**：新增 `rigazsa_mock.py` 和 `scripts/rigazsa_probe.py`，无真机时可跑契约测试，有真机时只读探测 COM 口，不打印、不开票。
- **注册表**：`rigazsa_dll` 已注册，`implemented_operations` 只有 `probe/get_status`；现有 `hka80` 行为不变。
- **文档**：新增 `docs/FISCAL_RIGAZSA.md`，记录 DLL 哈希、44 个 `PF*` 导出、税码参考、`COM3` 端口约定和真机验收顺序；`docs/README.md` 增加索引。
- **测试**：`tests/test_fiscal_rigazsa.py` 覆盖端口归一化、状态成功/失败、打开失败、重复关闭、未实现边界和注册表；fiscal 相关 29 个测试通过。
- **未做**：没有真实 RIGAZSA 机器；`PFabrefiscal/PFrenglon/PFtotal/PFpagoMonto/PFCierraNF` 参数顺序未确认；DLL 未进仓库，放在本地 `vendor/rigazsa/` 并由 `.gitignore` 排除。
- **NetSoft-App 逆向补充**：解出 `Netsoft-App-Distribuidor-x64 1.2.2` / `x86-Portable-Cliente 1.2.0` 的 Electron `app.asar`，确认厂商实际走 **serialport 9600 8N1 + `\\.\COMx`**，不调用 DLL；还原帧格式 `STX+seq+payload+ETX+4位ASCII BCC`、状态查询 `4D 1C 4E`、开单 `0x40/0x41/0x42/0x44/0x45` 和数值补零规则。新增 `rigazsa_serial.py` 只读驱动与 9 个协议测试；合计 37 个 fiscal 测试通过。
## 2026-11-29（Windows 交付四项：print-agent / PG 预检 / 安装卡死 / 升级保留）
- **P0-01 print-agent 内置**：新增 `packaging/build-print-agent.ps1`，下载 `node.exe`、复制 `agent.js` / `ws` / `iconv-lite`，产出 `dist\win\tos-print-agent-win64`；`deploy\build_setup.bat` 自动构建；`TOSERP.iss` 增加默认勾选的 `printagent` 任务，安装到 `{app}\print-agent`，以原用户身份执行 `windows\install-autostart.ps1 -StartNow`，写当前用户 Startup。客户机不再需要 Node。
- **P0-02 PostgreSQL 密码预检**：`TOSERP.iss` 在密码向导 `NextButtonClick` 对已有 PostgreSQL 调 `psql -w` 实测，使用临时 `.pgpass` 避免引号问题；失败弹明确错误并停在向导，不进入文件复制。
- **P1-01 隐藏安装卡死**：`deploy\post_install.bat` 删除两处 `pause`；DB 初始化 / `tos_erp` 连接失败时写 `logs\post_install.log`，并追加 `init_db.log` 尾部，立即 `exit /b 1`。
- **P2-04 升级保留**：写新 `.env` 前自动备份旧 `.env` / `license.json` / `.backup_key` 到 `backups\pre-upgrade-YYYYMMDD-HHMMSS\` 并收紧 ACL；新增 `deploy\verify_upgrade.ps1` 的 Before/After 验收（行数、admin 登录、License、`.backup_key`、备份 `.env` 哈希）。
- **文档**：`docs/deploy-guide.md` 增加 print-agent、覆盖升级、验收清单；`docs/BACKLOG.md` 四项补实现说明。
- **2026-11-29 Windows 实测**：在 `WIN-JJAIQEL6UI9` 用 x64 便携 Python 3.12.16 构建 `dist\TOSERP\TOSERP.exe`（PyInstaller `Windows-64bit-intel`，115MB）与 `TOSERP_Setup_4.11.1.exe`（417,614,096 字节，SHA256 `9CE42D9A7FB85D6DBE93880732A1ECD5DDAD514A3B6AF5B1137FE077788B32B5`，未签名）。全新安装：PG 16.10 静默安装、`post_install` done、admin 登录成功、print-agent 用内置 `node.exe` 监听 8899、Startup 快捷方式生成。覆盖升级：`verify_upgrade.ps1 -Phase After` 通过，数据/License/`.backup_key`/admin 登录保留。错误 PG 密码：停在向导，`psql exit 2`，不复制文件。
- **2026-11-29 实测补修**：`b866a32` 在 `PrepareToInstall` 先停服务/杀进程/停打印代理，解决升级替换 `TOSERP.exe` 时 `DeleteFile failed; code 5`；`63449d7` 在 PG 预检批处理清空 `PGPASSWORD`，避免环境变量绕过 `.pgpass`。

## 2026-11-29（Windows 第 9/10 项：卸载验收 + 4.5.0→4.11.1 升级）

- **最终包重建**：包含 `dc7b6fe` 的 `TOSERP_Setup_4.11.1.exe` 重打完成，417,619,099 字节，SHA256 `509813736163C374ED89A00CC26CBB9222CB5CD8800FA7DB3175AEA86C8367B5`；`TOSERP.exe` 内含当前与 legacy 两把 License 公钥。
- **卸载验收**：在独立目录 `C:\TOS-ERP-UninstallTest` 走 Inno 卸载。服务、`TOSERP.exe`、print-agent、Startup 快捷方式、`TOS-ERP-Backup` 计划任务、防火墙规则 `TOS-ERP-8000` 全部清除，8000 端口关闭；PostgreSQL 服务与 `tos_erp` 数据保留。卸载目录只留下 `.env`、`.backup_key`、`.license_trial`、`backups`、`logs`、`deploy\db_credentials.bat`、`print-agent\agent.log` 等数据文件。
- **4.5.0 真实升级**：用真实 `TOSERP_Setup_4.5.0.exe`（SHA256 `8411DC7D...`）装到 `C:\TOS-ERP-UpgradeTest`，旧版 API 写入 2 个客户、1 个商品（库存 10）、2 张订单；再用最终 4.11.1 覆盖升级。
- **升级缺陷 1**：4.5.0 内置公钥与当前公钥不同，直接放当前 License 会报“签名无效”。修复 `dc7b6fe` 让 `app/license/verifier.py` 依次尝试 `license_public.pem` 与 `license_public_legacy.pem`，`TOSERP.spec` 把两把公钥都打进包。当前 License 路径已实测；旧签名分支因仓库没有旧私钥，未做真实旧 License 运行验证。
- **升级缺陷 2**：覆盖升级只覆盖文件、不清理旧 `_internal`，4.5.0 的旧 numpy 会让 4.11.1 启动报 `module 'numpy' has no attribute 'short'`。修复 `dc7b6fe` 在 `deploy/TOSERP.iss` 增加 `[InstallDelete]`，升级复制前删除 `_internal`、`assets`、`scripts`、`deploy`、`print-agent`、`TOSERP.exe`，保留 `.env`、`license.json`、`.backup_key`、`logs`、`backups`、`uploads`。
- **最终升级实测**：新包覆盖后服务 Running、8000 监听、`post_install done`；`_internal` 在 12:38 被重新创建（旧目录已删除），`_internal\keys\license_public_legacy.pem` 哈希 `43A4923C...` 正确；商品库存 10→8、2 张订单、2 个客户全部保留；`/api/license/status` 仍为 `IMPORTACION HIL 88 C.A`、full、365 天、trial false；`/api/system/version` 返回 4.11.1。
- **主环境恢复**：测试库 `tos_erp` 删除，`tos_erp_main_20261129_v2` 改回 `tos_erp`；最终 4.11.1 重装到 `C:\TOS-ERP`，重新下发正式 License。恢复后主库 `client=1 orders=0 adminuser=1`，服务路径 `C:\TOS-ERP\deploy\nssm.exe`，License 正确。
- **备份**：升级测试前主库 `C:\tos-erp\backups\main-before-upgrade-v2.dump`；4.5.0 测试库 `C:\tos-erp\backups\upgrade-test-4.5.0.dump`。
- **未做**：代码签名；原生 x64 Win10/11 干净机；POS-80 真机出纸；旧签名 License 的真实运行验证。

## 2026-11-29（HKA80 协议基线 + 多品牌驱动骨架）
- **协议文档**：新增 `docs/FISCAL_PROTOCOLS.md`，记录 FISCAT HKA80 税控用户手册要点、The Factory HKA Rev 3.6 的串口/帧/LRC/状态命令、多品牌公开手册矩阵和真机验收顺序；`docs/README.md` 索引同步。
- **驱动骨架**：新增 `app/fiscal/drivers/`，落地品牌无关的 `FiscalDriver` / `DriverCapabilities` / `TerminalStatus` / `FiscalResult` 契约；`frame.py` 支持 `STX + DATA + ETX + LRC` 帧、坏 LRC 和超时；`transport.py` 提供 `SerialTransport`（默认 `9600, 8, E, 1`，pyserial 延迟导入）；`hka80.py` 提供 `Hka80Codec` 与 `Hka80Driver`，只实现 `probe()` / `get_status()`，开票/贷项/作废/X/Z 明确未实现。
- **依赖**：`requirements-prod.txt` 增加 `pyserial==3.5`，本地 venv 已安装。
- **测试**：新增 `tests/test_fiscal_protocol.py` 11 个测试通过，覆盖 LRC、帧往返、前置噪声、坏 LRC、`ENQ` 状态请求、ST1 状态位、`probe()`、未实现边界、串口默认参数和驱动注册表。
- **未做**：未改 `FiscalService` 的 Mock 开票路径；未凭 Rev 3.6 直接发开票命令；HKA112 / Dascom 1125 只作结构参考，不套 HKA80。

## 2026-11-27（统一字号字重 + 表格/列表减重）
- **排版 token**：`style.css` 新增页面标题 20px/800、区块标题 17px/700、卡片标题 15px/600、KPI 24px/800、标签 11px/500、说明 11px/400；新增 `.erp-page-title` / `.erp-section-title` / `.erp-card-title` / `.erp-label` / `.erp-caption` / `.erp-kpi`，全站不再混用 9/10/11/12/13/18/20/26px 与 900 字重。
- **页面接入**：App 页头、Resumen 的 KPI/分区标题、Finanzas 的 6 张 KPI 与图表标题、Gastos/Clientes 的详情标签统一改用上述 token；KPI 标签取消全大写与加粗，主数字 26px/900 收敛到 24px/800，正文与分区标题降一档字重。
- **表格减重**：`BaseTable` 去外层阴影，表头去灰底/去全大写/去字距，表头与行线改为 65%/45% 透明度的细线，`tbody` 去掉 `divide-y`，行高 32→34px，最后一行不画线；选中条 4→2px，`tfoot` 背景与边框减淡。全局 `table` 规则同步，9 个原生表格页一并生效。
- **列表减重**：行内操作按钮由持续填充底色改为透明底 + hover 淡色；Gastos 分类徽标改中性灰底，Clientes 的 `Regular` 类型徽标去蓝底、删除按钮去红底。
- **验证**：`npm run build` 通过；`npm run ui:check` 全项 0 问题；采集 1600×1000 同视口前后截图（Resumen / Finanzas / Gastos / Clientes），见 `artifacts/ui-cleanliness/`。
- **未做**：仅调整排版与视觉权重，未改业务逻辑、数据口径或页面结构。
- **首页入口**：按反馈移除 Resumen 页的两张 Detal / Mayor 入口卡，首页从欢迎横幅直接进入周期摘要；两个 POS 入口继续保留在侧边栏 `Detal` / `Mayor`，`reportes-cashier` 专项改为点击侧边栏进入 Mayor。

## 2026-11-27（Detal / Mayor 拆成两个独立入口）
- **入口**：首页新增 `Detal 零售` 与 `Mayor 批发` 两张入口卡；桌面侧边栏新增 `Mayor`，原 `Detal` 保留。POS 仍为全屏层，但两个入口用独立 `activeTab`（`pos` / `pos_mayor`）承载，不再从 Detal 内部按钮切 Mayor。
- **模式隔离**：`PosView` 按 `mode` 只渲染当前模式；Detal 不再显示 `Vencidas`、F7、批发按钮；Mayor 顶栏不再提供“Inicio”按钮，通过右上角退出回主页，Vencidas/逾期只在 Mayor 加载。顶栏模式徽标只保留 `DETAL` / `MAYOR`，不再附加销售方式小标题。购物车保持 Detal 与 Mayor 分离。
- **挂单**：`held_orders` 新增 `sale_mode`（默认 `detal`，迁移 `c2d3e4f5a6b7`），创建/查询按模式隔离；历史订单 `/api/pos/orders` 与移动端分页也支持 `sale_mode` 过滤。
- **退出 POS**：顶栏只保留右上角退出按钮，Detal / Mayor 均回主页重新选择入口，不再把只有 POS 权限的收银员直接登出。
- **全站页头**：移除每个页面标题下的通用说明小字（如“Visión general del negocio.”“Gestión de ingresos y gastos.”），保留页面标题本身；各业务区内的操作规则、字段解释和状态提示不动。
- **验证**：后端 `407 passed, 4 skipped`；`npm run build` 通过；`reportes-cashier` 16/16；POS 回归 8/8（离线、扫码、IGTF、分级价、报价/补打）；`pos-wholesale-print` 通过；`npm run ui:check` 通过；`alembic check` 无漂移。

## 2026-11-27（Detal / Mayor 销售模式分层：前端隐藏应收入口，后端拒绝零售赊账）
- **Detal（零售）**：POS 顶栏不再显示 `Vencidas` / F7，帮助弹窗也不列该快捷键；页面挂载和零售结账后不再请求逾期应收，只有进入 Mayor 才按需拉取。零售支付面板本来就没有 Fiado 选项，继续只允许现结。
- **Mayor（批发）**：继续保留赊账、账期、逾期、账龄和回款能力；打开 Mayor 时再加载 `Vencidas` 数据，帮助弹窗恢复 F7 说明。
- **订单落库**：`Order` 新增 `sale_mode`（`detal` / `mayor`，默认 `detal`，带索引），迁移 `b1c2d3e4f5a6` 已应用到真实库；POS 创建、历史列表、分页列表和幂等响应都回传该字段。Detal 结账显式传 `detal`，Mayor 批发开单显式传 `mayor`。
- **接口门禁**：`POST /api/pos/orders` 的 `POSOrderCreatePayload` 默认 `sale_mode=detal`。Detal 只要存在未结清余额（含 `Fiado` 旧请求、部分实收）直接 400，不再只靠前端拦截；Mayor 挂账必须有客户和账期，保留信用额度校验。
- **验证**：后端 `407 passed, 4 skipped`（新增 Detal 拒赊账且库存/欠款回滚测试）；`npm run build` 通过；`reportes-cashier` 专项 `16/16`（新增 Detal 无 `pos-overdue-btn`，进入 Mayor 后才验证应收弹窗）；`npm run ui:check` 无新增问题；`alembic check` 无漂移。

## 2026-11-26（健康体检修复：P0 安全、报表性能、依赖与备份恢复）
- **P0 默认凭据**：`.env` 的 `TK_MASTER_PIN` / `TK_ADMIN_PASSWORD` 轮换为 32 字符随机值，开启 `TK_STRICT_SECURITY=1`，`.env` 权限收紧到 `600`；真实库 admin 密码按用户要求保留，未重置。`startup_checks.py` 改为比较实际值是否属于 `change-me/CHANGE_ME/changeme/change_me`，修复“显式写弱值仍误报通过”的问题，并补充弱值/显式弱值/强值三组测试。
- **接口与上传鉴权**：`/api/categories`、`/api/units` 的读接口加 `parts:view`、写接口加 `parts:manage`；移除 `/uploads` 全公开静态挂载，改为显式文件路由，图片扩展名公开、PDF/压缩包等必须 Bearer token。补充分类/单位 401、admin 200、PDF 上传 401/200 测试。
- **安全响应头与文档**：增加 CSP、`X-Frame-Options: DENY`、`X-Content-Type-Options: nosniff`、`Referrer-Policy: no-referrer`、`Permissions-Policy`，HTTPS 时加 HSTS；`/docs`、`/redoc`、`/openapi.json` 改为按 `TK_ENABLE_API_DOCS` 控制，严格模式默认关闭并显式返回 404（不再落到前端 index），`.env.example` 已补说明。
- **报表性能**：`profit_summary` 的订单/明细统计改为 SQL 聚合；`report_center` 的 summary 分支改为 SQL 聚合库存成本/零售值、低库存、应收、应付、采购总额/应付、收银场次和 Top 5，不再把 6 万客户、600 商品、3.2 万采购单全量拉进 Python。真实库 11/1–26 结果不变（净销售 `$3,882,351.91`、成本 `$2,377,112.90`、毛利 `$1,505,239.01`、净利 `$1,504,876.98`），API summary 从约 1.8s 降到 0.12–0.28s。
- **时间索引**：`clientpaymentrecord.timestamp`、`inventorytransaction.timestamp`、`purchase_orders.created_at` 加索引，新增迁移 `a7c1d2e3f4b5` 并已应用到真实库；`alembic check` 无漂移，库存流水按月聚合约 215ms → 32ms。
- **依赖一致性**：源码未使用的 `vue-i18n` 已卸载，`npm audit --omit=dev` 从 4 high 降为 0；本地 venv 的 `pymupdf4llm` 卸载并安装 `PyMuPDF==1.26.7`，与 `requirements-prod.txt` 对齐，`pip check` 无 broken requirements；`scripts/build_windows.ps1` 改 `npm ci`。
- **备份恢复演练**：`backups/backup_20261126_220752.zip.enc` 已实际解密、校验 ZIP CRC，并恢复到临时库 `tos_restore_audit`；核心表数量与真实库一致，11 月汇总一致，临时库与临时 ZIP 已删除。`backups` 目录 `700`、备份文件 `600`。
- **前端金额格式统一**：48 处手写 `.toFixed(2)` 全部迁到 `utils/money.js`（显示走 `formatMoney`/`formatBsAmount`，计算归一走 `toMoney`，费率/百分比走 `formatNumber`）；POS 本地 `format.js` 改为复用统一工具。`npm run ui:check` 从 48 警告降到 0，退出码 0。
- **回归**：后端 `406 passed, 4 skipped`；前端 `npm run build` 通过；隔离库主 Playwright `38/38`；`reportes-cashier` 专项 `16/16`。报告页签测试同步从旧的 `aria-current` / `button` 断言改为当前 `AppSegmented` 的 `aria-selected` / `tab`。
- **未完成/限制**：Windows EXE 仍未在干净 Windows 实机打包安装验证。

## 2026-11-26（移动端首页压缩 + 手机登录保持）
- 移动端首页从 8 张等权重 KPI 卡压缩为 5 个模块：今日净销售主卡、`Utilidad neta` 结果卡（毛利/支出/加成率收进一行）、`Por cobrar` + `Bajo stock` 待办双卡、`Inventario a costo` 单行、热销商品前 3（可展开到 5）。`Inventario a venta` 从首页移除，保留在库存页；`Hoy` 不再重复显示日期区间；右上角去掉 `Mi Perfil` 文字，只留头像。
- 首页金额改用紧凑格式（`$141.7K` / `$68.3M`），完整金额放进 `title`；热销商品名不再被金额挤断，金额下沉到第二行。深色模式同步验证。
- 手机登录态由 `sessionStorage` 改为 `localStorage`，杀后台/锁屏后重开不再要求登录；桌面仍保留 `sessionStorage` 关窗即退。保留一次性平滑迁移：当前 session 有有效登录时自动转存，避免升级版本被强制退出；退出登录会同时清 local/session 并保留主动登出能力。
- PWA 静态缓存版本 `v1.3.4 → v1.3.5`。
- 验证：`npm run build` 通过；390×844 iPhone 视口下首页/深色截图通过；新标签页模拟杀后台重开仍停留首页；桌面新标签页仍回登录页；主动退出后新标签页回登录页。`npm run ui:check` 仍为既有 48 个手写 `toFixed` 警告，无新增样式高危项。

## 2026-11-26（真实库全量验收：标准数据、Finanzas 日汇总、启动保护）
- 先在 `backups/tos_erp_before_full_seed_20261126-153638.dump` 备份真实库，再用 `scripts/db_data.py seed --profile standard --yes` 写入标准全量数据并保留：44 万+ 订单、3.2 万采购、600 SKU、6 万客户、24.5 万支出、138.9 万条库存流水；管理员密码未改。
- 修复 seed 采购成本复利问题：采购单价改为围绕每个商品的初始成本波动，不再基于已被加权平均抬高的 `product.cost_price`；否则多轮入库会把成本推到售价数倍，真实库毛利变负数。已对当前测试库回刷 `products.cost_price` 与 `order_items.cost_price_usd`，11 月净销售 `$3,882,351.91`、成本 `$2,377,112.90`、毛利 `$1,505,239.01`。
- 新增 `GET /api/reports/center/financial-daily`：数据库按日聚合净销售、实收、成本、毛利和支付方式；几十万订单不再由前端拉 `/api/pos/orders` 的 200 条自己算。
- `Finanzas` 改为日汇总表：日期、订单数、净销售 USD/Ves、成本、毛利、毛利率；趋势图和支付分布改用后端聚合，支付方式支持 Zelle、USDT、Fiado、转账等全部实际渠道，不再只显示 5 类。
- 修复全量库启动卡死：`backfill_allocations` 在所有历史付款都已有核销明细时直接跳过，避免 6 万客户 × 4 万付款的 O(N²) 启动扫描；真实库重启已恢复到秒级。
- 验证：真实库 UI 三页净销售/毛利/净利一致（`$3,882,351.91` / `$1,505,239.01` / `$1,504,876.98`，1–26 日）；`financial-daily` 26 天合计与 summary 完全一致；后端 55 passed；前端 build 通过。

## 2026-11-26（桌面财务口径统一：Resumen / Finanzas / Reportes / 导出）
- 新增 `app/services/profit_summary.py` 作为唯一利润口径：销售净额取 `Order.base_amount_usd`（不含 IVA / IGTF），毛利 = 净销售 − 销货成本，日常支出与工资分开，净利润 = 毛利 − 日常支出 − 工资；历史工资支出按工资期间去重。
- `Resumen` 主卡由含税 `Ventas del Periodo` 改为 `Ventas Netas`，直接显示净销售、Bs. 净销售与 `Cobrado`；毛利标签改为 `Beneficio Bruto`，趋势图改用净销售。
- `Finanzas` 改为以后端 `report_center` summary 为权威数字，不再用前端订单含税总额自行算收入；收入用 `baseAmountUsd`，支付方式分布仍按实收总额；切换日期会重新拉取支出、工资和 summary。清除不存在的 `loadPayables()` 调用。
- `Reportes` 汇总、移动端首页报表与桌面导出口径同步：净销售、毛利、净利、日常支出、工资全部一致；导出标签由 `Ingresos Totales` / `总收入` / `Total Revenue` 改为 `Ventas Netas` / `净销售额` / `Net Sales`，明细收入改为不含税 base。
- 验证：`pytest tests/test_financial_export.py tests/test_report_center.py tests/test_reports_financials.py tests/test_payroll.py tests/test_data_visibility.py` 62 passed；`npm run build` 通过；移动端 Playwright 5 passed；桌面 `financial-pl` 1 passed；隔离数据实测三页均为净销售 `$25.86`、毛利 `$10.46`、净利 `$9.46`。

## 2026-11-26（移动端只读查看器；报表并入首页；客户模块只读回归；全站手刷按钮下线）
- 移动端底部导航为 4 个业务入口：`Inicio` / `Inventario` / `Ventas` / `Clientes`；`Mi Perfil` 仍走首页右上角头像。移除 `Compras`、`Reportes` 两个独立 tab，保留只读客户模块。
- 报表不再作为独立页面：`MobileReportsView` 作为首页内嵌区块，首页顶部即可切 `Hoy / 7 días / Este mes / Mes anterior`，直接展示净销售、已收款、订单、客单、毛利、净利、成本加成率、费用、库存成本/售价、低库存、应收与热销商品；无销售/成本缺失有明确提示。默认周期为 `Hoy`，首页打开先看今天。首页 `Por cobrar` 可直接进入客户列表。
- 客户模块保留但只读：`Clientes` 页提供总应收、账龄、全部/有欠款/无欠款筛选、搜索、客户详情、欠款/信用额度、订单历史与付款记录；详情内只保留电话、WhatsApp、地址导航，没有新增、编辑、收款、改信用额度或对账单生成。
- 库存页移除只读改造后残留的单选项分段控件 `Productos`：原先的 `Conteo` 已删除，只剩一个无法切换的白色胶囊，容易被误认为商品卡片；现在直接进入库存 KPI、搜索和 `Todos / Stock bajo / Agotados` 筛选。
- 删除移动端三份未引用的写操作死代码：`MobileProcurementView.vue`（采购收货）、`MobileInventoryAudit.vue`（库存盘点）、`MobileScannerModal.vue`（扫码入库）。当前移动端只保留只读查询、导出和账户操作，不再保留任何业务写接口入口。
- 首页在具备 `financial:view` 时改用同一份 `report_center` 汇总：今日净销售、毛利、订单、客单与低库存和周期报表对齐；无财务权限时回退 `/api/dashboard/stats`。
- 移动端改为只读查看：库存页去掉新增/编辑、拍照上传、改价、库存加减、盘点与扫码；Ventas 页去掉 `Cobrar Pedido` 收款弹窗与付款提交；Mi Perfil 去掉权限矩阵；采购页不再进入底部导航，客户页以只读形式保留。桌面端保留全部写操作。
- 移除移动端所有标题栏刷新按钮及 `MobileRefreshButton.vue`；同时删除 Reportes / Auditoría / Compras / Inventario 流水 / 班次历史 / 报价历史 / 应收弹窗中的手刷按钮。保存、查询、重试、在线拉汇率、检查更新、更新后 Reload 等业务动作保留。
- `sw.js` 缓存版本升至 `v1.3.1`，避免已安装 PWA 继续使用旧壳。
- 验证：`npm run build` 通过；移动端 Playwright 5 tests passed（Tab 切换/深色模式、商品详情手势返回、库存空态、只读无写入口、深色无白块）；390×844 实测 4 tab 与 Reportes 数据正常。`npm run ui:check` 仍报既有 48 处手写 `toFixed`（本次未新增）。
## 2026-11-24（全站二级 tab 尺寸统一）
- `AppSegmented` 增加可选 `icon`（sm 12 / md 14 / lg 16），二级 tab 统一 `size="sm"`：Reportes 子报表与模式切换、Existencias 出入库、Ajustes de Precios、Compras 订单子 tab、Movimientos。
- 去掉 Compras / Movimientos 外层重复的 `bg-surface-muted p-1` 包裹，避免同一套组件被撑高；System 设置页的一级 tab 也切到 `AppSegmented size="md"`。
- 实测二级 tab 统一为 tablist 30px / 按钮 24px / 字号 11px；一级 tab 保持 34px / 28px / 12px。子报表 `report-subtab-*` testid 与各页切换逻辑均保留。

## 2026-11-24（一级 tab 尺寸统一）
- `ReportsView` 的描边一级 tab、`CashRegisterView` 的下划线一级 tab 全部切到 `AppSegmented size="md"`，与 Inventarios / Compras 共用同一套尺寸和选中态。
- 四个页面实测一致：tablist 高 34px、按钮高 28px、字号 12px；Reportes 保留 `report-tab-*` testid，Cierre de Caja 保留 `shift:manage` 才显示“Cierre Diario”的权限逻辑。

## 2026-11-24（商品详情图片预览层级）
- 修复 `Detalles del Producto` 内点击商品图后，图片预览被详情弹窗挡在后层的问题：预览 `Teleport` 到 `body`，层级提到 `z-[260]`，高于 `DialogShell` 的 `z-[200]/z-[201]`。
- 预览层标记 `data-erp-floating-layer` 并显式 `pointer-events-auto`，兼容 Reka 弹窗对 `body` 的 pointer-events 限制；关闭预览、点遮罩或按 Esc 只关预览，不会连带关闭商品详情。

## 2026-11-24（毛利口径改为成本加成）
- 全站 `Margen` 改为成本加成：`(Precio − Costo) / Costo`。10 / 20 显示 `100.0%`，10 / 5 显示 `-50.0%`；成本未录入仍显示 `—`。
- 同步覆盖商品编辑、商品列表、商品详情、移动端、Dashboard、Reportes、报表导出和采购异常提示；相关标签改为 `Margen s/ costo` / `Markup`。
- 更新 `tests/test_margin_pct.py` 与 `frontend/e2e/parts-edit.spec.js` 的期望值；此前按售价毛利率的日志保留为历史记录。

## 2026-11-24（全局毛利闭环复查）
- 修复 `POST /api/parts/batch-price`：补齐 `custom_prices` 分支，按商品 id 精确更新；同时补上缺失的 `PriceAdjustmentLog` 导入。此前“修改选择”会走 `price + 0`，且日志创建处会抛 `NameError`。
- 报表汇总统一成本缺失口径：`report_center`、Dashboard、Financial analytics 在存在未录成本行时 `margin` 返回 `null`，并返回 `cost_missing_count`；`gross_profit` 保留金额但页面提示“成本未完整录入”。
- 报表导出同步：Excel/PDF 汇总中 `margin` 为 `null` 显示 `—`，并输出“未录成本行数”；PDF 不再把缺失值格式化成 `0.00%`。
- 商品详情补齐 `Precio Especial`，批发价/特价未设置时回退标价并显示“Usa precio de lista”；移动端详情同步。移动端快速改价增加成本、毛利率与低于成本提示。
- 采购收货 `above_sale` 改为同时比较标价、批发价、特价，异常消息标出受影响价格层。
- 清理 `PartReadView` 残留 `formatMarginPct`、`PartEditForm` 未使用价格层标签，并更新过期的 e2e 注释。
- 验证：全量 `pytest` 397 passed / 4 skipped；`npm run build`、`npm run ui:check` 通过；Playwright 验证 Dashboard/Reportes 成本缺失提示、商品详情特价回退。

## 2026-11-24（商品毛利口径闭环）
- 明确 `Margen` 为“按标价的毛利率”：标签改为 `Margen bruto (precio de lista)`，公式说明同步写明 `(Precio − Costo) / Precio`；编辑表单、列表、详情统一使用同一口径。
- 成本未录入（`cost_price <= 0`）不再显示 100% 毛利：后端 `profit_margin_pct` / `profit_usd` 返回 `None`，前端显示 `—`；新增 `app/services/margin.py` 与 `frontend/src/utils/margin.js` 作为单一事实来源。
- 负毛利不再隐藏：编辑表单、列表和详情保留负值并用 danger 色显示。
- 多级价闭环：批发价 / 特价低于成本时，编辑表单显示“价格低于成本”警告；批量调价页面注明仅调整标价，批发价和特价不重算。
- 删除“按毛利率反算售价”死代码：`PartEditForm` 的 `marginPct` prop / emit、`PartsView` 的 `marginPct` / watch / `onMarginInput`、`usePartActions` 的 `newPartMargin` 及 `App.vue` 解构全部移除。
- 验证：`pytest tests/test_margin_pct.py tests/test_data_visibility.py tests/test_reports_financials.py tests/test_sales_overview.py` 20 passed；`npm run build` 通过；Playwright 实测 10/20 → 50.0%、10/5 → -100.0% danger、成本 0 → `—`、批发价 8 < 成本 10 显示警告。

## 2026-11-24（4.11.1 前端全站布局、日期入口与会话优化）
- 统一页面外壳：`App.vue` 的 `main` 改为全宽容器，统一 `p-4 md:p-6 xl:p-8 pb-24`；Header 横向 padding 对齐；删除所有一级页面的 `max-w-[96rem]` / `mx-auto` / `pb-12` / `pb-24`，根容器统一 `w-full min-w-0 space-y-6`。
- 日期入口清理：移除 Inventarios/Productos 的坏日期（Product 无 timestamp，选日期会清空列表）和 Clientes 主工具条日期；Reportes/Cartera 快照、ReportExportCenter 快照报表不再受日期影响；Proveedores 账龄 as-of 移到导出按钮旁；FMCG 日期移入流水卡片；Cotizaciones 日期只在 Historial 显示。
- 布局统一：Cotizaciones 与 Nóminas tab 改 `AppSegmented`；Nóminas 删除页内标题卡、主按钮右置；Inventarios 一级 tab 改 `AppSegmented` 并修 `aria-:label`。
- 导出合并：`PartsView` 的低库存/全量两个按钮合并为一个，`ExportDialog` 增加“范围：全部商品 / 仅低库存”。
- 会话改为“关窗即退”：token、当前用户、登录标记从 `localStorage` 改 `sessionStorage`；刷新保留，新窗口/新标签页必须重新登录；旧 `localStorage` 只清不读。E2E 取 token 同步改 `sessionStorage`。
- 验证：`npm run build`、`npm run ui:check` 通过；Playwright 1920×1080 实测侧边栏展开/收起左边缘 252/96px、内容宽度 1792px；Cartera 日期控件 0、Summary 1；刷新保持登录、新标签页回登录页。
- 提交 `3289885`。
- 未完成：Windows 安装包需重打；print-agent、PG 密码预检等 P0/P1 安装器项仍按 `docs/BACKLOG.md` 排队。

## 2026-11-24（Windows 4.11.1 安装包交付验收 + 字体路径修复 + 待办清单）
- 在 Windows 11（UTM / ARM64 guest + x64 模拟）上用 x64 便携 Python 3.12.16 完成构建：PyInstaller 产物 `dist\TOSERP`（115.5MB / 867 文件），Inno 安装包 `TOSERP_Setup_4.11.1.exe`（427.2MB，SHA256 `91EAA92B6467A5EDE83029D86CAC8745FA9BB1BC7018EC03E1EE732040A5ABD1`）。`TOSERP.exe` 与 `python312.dll` 均为 AMD64。
- 修复打包版字体路径：`app/config.py` frozen 时优先使用 exe 同级 `assets/fonts`，缺失才回退 `sys._MEIPASS`；此前 `register_fonts()` 在 import 阶段抛 `FileNotFoundError`，导致服务进程存在但 8000 不监听。提交 `dcd074b`。
- 安装包干净机验收通过：PostgreSQL 16 静默安装、建库/建角色、48 个 Alembic 迁移、`TOS-ERP-Backend` 服务、防火墙 8000、每日备份任务；30 天试用与 365 天正式 License 均激活成功。
- 安装复装失败一次，根因是 PG 密码页误填 `admin123`（现有密码为 `amin123`），`post_install.bat` 报 `password authentication failed for user "postgres"` 并退出 1；改回正确密码后通过。安装器缺少密码预检、`post_install.bat` 的 `pause` 会卡死隐藏进程，已记入 BACKLOG。
- License 文档扩充：`docs/deploy-guide.md` §5 重写为取码 → 签发 → 激活 → 验证 → 排查 → 运维的单页教程，提交 `7b2a56e`。
- 新增 `docs/BACKLOG.md`，按 P0/P1/P2/P3 记录交付后待优化项（print-agent 便携包、PG 密码预检、单实例锁、令牌持久化、批量签发 sources 默认值、局域网客户端部署等）。

## 2026-11-24（三语文案补齐：Nómina / Usuarios / Caja / Empleados）
- `phrasebook.js` 新增 102 条中西英词条，覆盖此前会回退成西语的 `$tv` / `localize` 调用；集中在 `PayrollView` 25、`UsersView` 25、`CashRegisterView` 24、`PayrollConceptsView` 10、`EmployeesView` 8，其余为 POS 历史/报价/批发与小票工具。
- 清理 10 处重复 key（对象字面量后者覆盖前者），按“保留最后定义”去重，界面文案不变。
- 修正 9 处近似 key 调用：`Diferencia total`、`Nueva contraseña (opcional)`、`empleados`、`resultados`、`moverse` / `agregar` / `cerrar`、`Procesando…`、`Cargando…`，统一改为词条表已有写法。
- 验证：`npm run build` 通过；`npm run ui:check` 通过（`redundant-ui-alias` 0，仍保留 55 条历史 `toFixed` 提示）；复扫字面调用，缺失从 111 降到 0（剩余 1 处为注释示例、1 处为带换行键的误报）。
- 未处理：动态变量传入 `$tv` 的 32 处、未走 `$tv` / `localize` 的硬编码文案；留待下一步。
- 第二轮（交付前）：补齐动态字典值（班次类型、付款方式代码、页面标题与描述、盘点差异、移动端分组标题）；29 处 toast 与 6 处带插值提示改走 `localize` / `localizeTemplate`；修复模板硬编码 5 处与 `aria-label` 中文硬编码；`BaseTable` 默认空态改 `Sin datos`；`BatchInventoryModal` 原因选项去掉提前 `localize`，改由渲染时 `$tv` 处理。
- 验证：`npm run build`、`npm run ui:check` 通过；复扫 `$tv` / `localize` 字面调用缺失 0（仅剩 `main.js` 注释示例和带换行键的误报）；模板文本与绑定属性硬编码扫描为 0。

## 2026-11-23（文档事实校准：迁移 head / 打印代理 / 客户类型文案）
- 迁移实况校准为 **48 个**，HEAD `e9f3b7c1a5d2`；同步 `README.md`、`ARCHITECTURE.md`、`HANDBOOK.md`。
- 打印代理口径改为“已启用”：`PRINT_ENABLED=true`，本地 `ws://127.0.0.1:8899` 静默打印，失败降级浏览器打印；同步 `ARCHITECTURE.md`、`OPERATIONS.md`、`API.md`、`USER_GUIDE.md`、`print-agent/README.md`。
- 客户类型可见文案统一为 `Regular` / `Mayorista` / `Especial`，删除 `Mayorista (Distribuidor)`、`Detal (minorista)` 残留表述；同步 `ARCHITECTURE.md`、`FRONTEND_GUIDELINES.md`。
- `ARCHITECTURE.md`、`FRONTEND_GUIDELINES.md`、`HANDBOOK.md` 的“最后核对”日期统一为 2026-11-23。
- 验证：全仓 grep 确认旧 HEAD、`PRINT_ENABLED=false`、别名括号只存在于历史 LOG 条目；`git diff --check` 干净。

## 2026-11-23（Reportes 一级入口 12 → 7）
- `Reportes` 一级页签精简为 `Resumen`、`Ventas`、`Libro de Ventas`、`Libro de Compras`、`Resumen IVA`、`Compras`、`Cartera`。
- 移除重复的 `Inventario`、`Caja`、`Gastos`、`Auditoría` 入口；库存、收银、费用、操作日志回各自模块操作。
- `Clientes` + `Proveedores` 合并为 `Cartera`，子页签为 `Cuentas por Cobrar` / `Cuentas por Pagar`，按 `clients:view` / `procurement:view` 分别过滤。
- 报表导出把 `cartera` 展平为后端合法的 `clients` / `suppliers`，避免导出接口 404；当前导出、筛选和分页都走 `dataSection` 映射。
- `Gastos` 工具栏新增按日期/搜索条件导出 Excel，承接移除的 `Gastos` 报表入口。
- 验证：前端 `npm run build` 通过；报表 E2E `16 passed`（含 Cartera 双子页签、三语页签、收银闭环）。

## 2026-11-23（本地开发目录 A 阶段清理）
- 删除已忽略的旧构建产物：`dist/` 296M（`TOSERP` 146M、`win` 84M、`tos-print-agent-win64.zip` 32M）、`build/` 69M；同时清理 `.pytest_cache`、`__pycache__`、`frontend/test-results`、仓库内旧日志和临时文件。
- 仓库总占用从约 1.1G 降到 784M；`git status` 干净。
- 保留 `.venv`（354M）、`frontend/node_modules`（269M）、`.git`（80M）、`backups/`（36M）、`uploads/`（2.5M）、`assets/`（20M）；生产后端/前端未受影响，`8000` / `5173` 均返回 200。
- 旧打印代理二进制包已随 `dist/` 删除，源码仍在 `print-agent/`；Windows 安装包仍需后续重建。
- 本轮未清理数据库、`backups/`、`uploads/`；B 阶段安装包瘦身与数据清理均未开始。

## 2026-11-23（报表 PDF 全量分页 + POS 销售 IGTF）
- 报表 PDF 去掉 `[:200]` 明细上限，超过 200 行自动跨页，不再静默截断；新增 201 行跨页回归。
- POS 收款面板新增 `IGTF (USD)` 手工输入，默认 0、上限 3%，计入应收总额、销售台账和小票。
- `PosView` 重置、离线排队、成功结账都会清零 IGTF，避免下一单串税。

## 2026-11-23（Libro de Compras PDF 横向双币）
- `Libro de Compras` PDF 改为横向 A4，新增 `Tasa BCV`、`Base Bs.`、`IVA Bs.`、`IGTF Bs.`、`Total Bs.` 列，与 XLSX 的 USD/Bs 双币口径一致。
- 横向表格单独压缩字号和内边距，日期、RIF 不再折行；其他报表 PDF 仍保持 A4 纵向。
- 新增 PDF 回归：验证横向页面、Bs 列表头和 Bs 总额。

## 2026-11-23（采购 IGTF 入账）
- `PurchaseOrder` 新增 `igtf_amount_usd`；新建采购单可手工录入供应商发票实际 IGTF，不做 3% 自动计算。
- 采购总额改为 `底价 + IVA + IGTF`；收货时按底价比例把 IGTF 分摊进库存成本，并计入供应商应付。
- `Libro de Compras` / `Resumen IVA` / XLSX 导出不再固定 `IGTF=0`；采购单 A4 PDF 增加 Base/IVA/IGTF 明细行。
- 前端采购创建弹窗新增 `IGTF (USD)` 输入，总计与订单详情展示三税拆分。
- 新增迁移 `e9f3b7c1a5d2` 与后端回归：IGTF 计入总额、库存成本、供应商应付和台账。

## 2026-11-23（Libro de Compras 口径修正）
- `Libro de Compras` 只纳入**已收货（`RECEIVED` / `PARTIALLY_RECEIVED`）且填写供应商发票号**的采购单；`PENDING` 待收货单、收货但无发票号的单据不再进入台账，也不参与 `Resumen IVA` 采购税额汇总。
- 修复前，待收货采购单会出现在台账；供应商发票号为空时还会回退用采购单号充当发票号。
- 新增后端回归：待收货单（即使有发票号）与已收货但无发票号的单据均被排除；`Resumen IVA` 的采购文档数同步只算有效发票。
- 文档：`USER_GUIDE.md`、`API.md` 同步台账口径。

## 2026-11-23（UI 文案去纯别名括号）
- 清理纯解释性别名括号：`Cuentas por Cobrar (Fiado)`、`Deuda (Fiado)`、`Cobrar crédito (fiado)`、`Mayorista (Distribuidor)`、`Regular (Minorista)`、`Detal (minorista)`、`Cierre de Caja (Arqueo Teórico)`、`Entendido (Cerrar)`、`Nombre (Contacto)`、`Producto (Código y Nombre)`、`RIF (Cumplimiento)`、`Carga de inventario (Compra)`。
- 同步 phrasebook 与调用点：复用已有干净词条 `Cuentas por Cobrar`、`Deuda`、`Mayorista`、`Regular`、`Nombre`、`Producto`、`RIF`、`Cierre de Caja`、`Entendido`，新增 `Cobrar crédito`。
- 保留币种、单位、税率、技术缩写和必要状态括号（`USD`、`VES`、`Bs.`、`%`、`RIF`、`FIFO`、`A4`、`80mm`、`Días` 等）。
- `frontend/scripts/ui-check.mjs` 新增 `redundant-ui-alias` 静态规则；`FRONTEND_GUIDELINES.md` 增加文案括号约定。

## 2026-11-23（POS 纸型按模式锁定；2026-12-08 #41 已取代）
- **Detal** 收款与历史只允许 80mm 热敏：结账自动出热敏票，历史只保留“查看/补打 80mm”，A4 入口移除。
- **Mayor** 收款与历史只允许 A4：确认批发单后继续走 A4 送货单 PDF，历史只保留 A4 预览/打印，热敏补打入口移除。
- `PosHistoryModal` 新增 `mode` / `isWholesale`；`PosView` 用 `wholesaleVisible` 计算 `historyPrintMode`，并为 Detal 历史接入 `previewOrderTicket` 热敏预览。`WholesaleOrderView` 根节点补 `pos-wholesale-view` 便于作用域测试。
- 验证：前端 `npm run build` 通过，bundle `732.2 / 735 KB`；`pos-quote` E2E `2 passed`；新增 `pos-wholesale-print` E2E `1 passed`（真实创建批发单并校验 A4 PDF 与历史入口）。
- 文档：`ARCHITECTURE.md`、`FRONTEND_GUIDELINES.md`、`USER_GUIDE.md` 同步纸型路由规则。
- 清理：删除 `App.vue` 中已无节点使用的 `#print-section` 80mm 打印 CSS；保留 `@media print` 与 `@page`，避免影响对账单等主窗口打印。

## 2026-11-23（4.11.1 发布收尾）
- 后端、`frontend/package.json`、Inno `MyAppVersion`、`build_setup.bat`、PostgreSQL 离线包说明统一到 `4.11.1`；`BUILD_DATE` 更新为 `2026-11-23`。
- 文档事实校准：`README.md` 改为 `main` / 最近合并 PR #8 / 47 个迁移 / HEAD `d1e2f3a4b5c6`；`ARCHITECTURE.md`、`HANDBOOK.md`、`OPERATIONS.md`、`deploy-guide.md`、`NEW_CHAT_PROMPT.md` 同步；`PROJECT_HANDOFF_2026-11-20.md` 明确为历史快照。
- 验证：后端全量 `389 passed, 4 skipped`；`alembic check` 无 schema drift，HEAD `d1e2f3a4b5c6`；前端 `npm run build` 通过，bundle `732.0 / 735 KB`；报表 E2E `15 passed`（含 Resumen IVA、Libro de Ventas/Compras 与导出）。
- Windows 安装器源码版本已对齐，但本轮未在 Windows 重新编译安装包；macOS 不能交叉编译 exe。
- 业务侧保持：正式库 0 供应商 / 0 采购单，Libro de Compras 0 行；真实采购发票与供应商 RIF 待录入；采购 IGTF 固定 `0.0`；IVSS/FAOV/INCES 费率待确认。

## 2026-11-23（Resumen IVA 月度汇总）
- 新增 `vat_summary` 报表 section：按月汇总销售/采购底税、IVA、IGTF 与 USD/Bs 金额。
- 采购 IVA 不可抵扣，报表中与销售 IVA 并列展示，不冲减销售 IVA；Bs 按每张单据历史 BCV 汇率汇总。
- 支持 XLSX/CSV/PDF、全量 Excel 新增“IVA 汇总”工作表；权限 `financial:view`。
- 接口 `GET /api/reports/center/vat_summary`，导出 `section=vat_summary`；前端新增 `Resumen IVA` 页签。
- 后端报表测试新增月度聚合与 XLSX/PDF 用例；版本升至 `4.11.0`。

## 2026-11-23（Libro de Compras + 采购 IVA 入成本）
- `PurchaseOrder` 新增 `base_amount_usd`、`iva_amount_usd`；`Supplier` 新增 `rif_or_cedula`。迁移 `d1e2f3a4b5c6` 回填历史 `base = total`、`IVA = 0`，历史成本和应付不变。
- 新建采购单支持 `iva_amount_usd`；总额 = 底价合计 + IVA。历史单据不回溯。
- 按业务确认：客户不抵扣采购 IVA，IVA 计入库存成本和供应商应付；收货按底价比例分摊 IVA，加权成本和库存流水都用含税成本。
- 新增 `purchases_book` 报表 section：按委内瑞拉营业日列出供应商发票、RIF、底税、IVA、总额、USD/Bs 双币；支持 XLSX/CSV/PDF 和全量 Excel。
- 供应商管理/导入支持 RIF，供应商搜索包含 RIF；采购单详情和表单显示小计/IVA/总额。
- 后端全量 `388 passed, 4 skipped`；采购台账单测 `20 passed`；报表 E2E `14 passed`（含采购台账 IVA、RIF、导出）。
- 版本升至 `4.10.0`，迁移 head `d1e2f3a4b5c6`。


## 2026-11-22（Libro de Ventas 销售台账）
- 新增 `sales_book` 报表 section：按营业日输出销售发票与红字贷项，不改结账、库存和税额。
- 列覆盖单据号、客户、RIF/C.I.、底税、IVA、IGTF、BCV 汇率、USD/Bs 双币与总额；红字按原单退款比例冲减三税，保证行内合计一致。
- 销售台账支持 `q` 搜索、分页，以及 XLSX/CSV/PDF 导出；全量报表导出新增“销售台账”工作表。
- 权限沿用 `financial:view`；接口为 `GET /api/reports/center/sales_book`，导出为 `GET /api/export/reportes?section=sales_book`。
- 采购台账暂不并入：现有 `PurchaseOrder` 没有底税/IVA/IGTF 字段，需先补供应商发票税额录入；本次没有伪造零税额。
- 后端报表测试 `19 passed`；报表 E2E `13 passed`（含销售台账发票行、RIF 列与 XLSX 导出）；版本升至 `4.9.0`。


## 2026-11-22（Users 员工档案只读收口）
- Users 页不再编辑姓名、Cédula/RIF、电话、岗位、部门等 HR 字段，只读展示 `Employee` 摘要。
- 新增 **Gestionar en Empleados / Abrir ficha en Empleados**，直接从 Users 跳到 `Nómina → Empleados` 并自动打开员工页签。
- `GET /api/staff` 改为优先读取关联 `Employee`，老账号即使 StaffUser 字段为空也能显示正确档案。
- `PUT /api/staff` 拒绝任何 HR 档案字段，返回 400 并提示到 `Nómina → Empleados` 维护，堵住两边写入漂移。
- 新建账号只填账号与权限；保存后自动生成员工档案，个人资料统一在员工页补全。
- 日汇总默认日期改为委内瑞拉营业日（`America/Caracas`），不再跟随设备时区；UTC 晚间不会再默认查到“明天”。
- 修复采购报表跨 UTC 日边界：`PurchaseOrder.created_at` 存 UTC，报表按委内瑞拉营业日筛选，当地 20:00 后录入的采购单不再落错日期；筛选选项与汇总同口径。
- 后端 `383 passed, 4 skipped`；前端构建通过，包体积 `731.7 KB / 735 KB`。


## 2026-11-22（Employee 主数据）
- 新增 `Employee` 表：工号、姓名、Cédula/RIF、岗位、部门、入职日期、地址、紧急联系人、状态、可选 `user_id`。
- 迁移 `f4c5d6e7a8b9` 回填所有 `StaffUser` 为员工，并把薪资档案、工资明细、付款流水挂到 `employee_id`；旧 `staff_id` 保留兼容。
- 新增 `/api/employees` CRUD；无系统账号员工可以建档、建期、审批、付款和出工资单。
- 薪资档案 `PUT /api/payroll/profiles/{employee_id}`；旧 StaffUser ID 自动解析。建期支持 `employee_ids`，旧 `staff_ids` 仍兼容。
- Nómina 增加 **Empleados** 页签；账号创建自动生成员工，删除账号只解绑不删 HR 档案。
- 员工 HR 字段与 Users 页双向保持显示一致；有工资数据的员工禁止删除。
- 工资单 PDF 优先显示员工姓名，雇主/扣款表头保持单行。
- 前端构建 `731.6 KB / 735 KB`；后端 `379 passed, 4 skipped`；迁移 `5 passed, 1 skipped`。
- 正式库已应用 `f4c5d6e7a8b9`，`elias` 回填为 `EMP-0001`；迁移前备份 `/tmp/tos_erp_pre_employee_20261122.sql`。


## 2026-11-22（历史工资费用归类）
- `Expense` 新增 `is_payroll_legacy` 标记；迁移 `e2b3c4d5f6a7` 自动把 `Nómina`、`Salarios`、`Sueldo`、`工资` 等历史分类标记出来，保留原分类和金额，不删除记录。
- 财务口径：历史工资费用不再计入 `total_expenses_usd`，改计入 `total_payroll_cost_usd`，并新增 `total_legacy_payroll_usd` 供核对；净利润只扣一次。
- Caja 口径：历史工资费用仍按原支付方式扣现金/银行渠道，但单独归入 `total_payroll_usd`，不再混入日常费用。
- `Gastos` 列表保留历史工资记录并显示“历史记录”标识；编辑成非工资分类时自动取消标记。
- 迁移已在隔离 SQLite 用 `Nómina/Salarios/Sueldo/工资/Servicios` 样本验证 upgrade/downgrade，并应用到真实 PostgreSQL；真实库当前无历史费用，标记数为 0。
- 新增按期间去重：历史工资费用日期落在已过账工资周期内时，不再重复计入工资成本；Finanzas 页面、后端财务分析和 XLSX/CSV/PDF 导出共用同一规则。现金支付仍保留在 Caja。
- 新增去重测试：API 财务分析与 XLSX 导出均验证同期间只计 `PayrollCost` 一次。
- 后端全量 `374 passed, 4 skipped`；前端构建通过，包体积 728.8 KB / 735 KB。

## 2026-11-22（Gastos 移除工资分类）
- `Gastos` 新增/编辑下拉移除 `Nómina` / `Salarios` 分类，新增入口提示工资应在 `Nómina` 登记。
- 后端 `POST /api/expenses` 拒绝 `Nómina`、`Nomina`、`Salarios`、`Sueldo`、`工资` 等工资类分类；更新已有非工资费用时也不能改成工资类，防止绕过界面重复计入。历史工资类费用仍保留可查、可编辑。
- 增加费用分类拒绝测试；全量后端与前端构建重新验证。

## 2026-11-22（Nómina 第二层：权责发生制成本 + 法定项目 + 部分付款）
把工资从“台账 + 付款状态”推进到专业财务闭环：
- 新增 `PayrollConcept`：法定员工扣款与雇主缴费可配置，支持百分比/固定金额、工资总额/基本工资基数、基数上限、有效期和启停；建期时快照费率，后续改概念不回溯已建周期。
- 新增 `PayrollItemDetail` 保存逐人概念计算快照；`PayrollItem` 增加 `manual_deductions`、`gross_salary`、`employer_contributions`、`total_cost`，`deductions` 改为“法定 + 手工”合计，付款状态增加 `PARTIAL`。
- 审批 `DRAFT→APPROVED` 时按权责发生制过账 `PayrollCost`（工资总额 + 雇主缴费），只进 Finanzas 和财务导出；重开冲销当前版本，再次审批生成新版本。工资不再写 `Expense`，避免重复计入。
- 新增 `PayrollPayment` 付款流水：支持部分付款、金额/付款方式/参考号，现金必须绑定本人 OPEN 班次并扣现金渠道，非现金扣对应渠道；全部员工付完才把期间置 `PAID`。付款方式统一规范为 `CASH_USD/CASH_BS/TRANSFER/PAGO_MOVIL/CARD/ZELLE/USDT`。
- Finanzas 增加 `Costo de Nómina` KPI 与 `total_payroll_cost_usd`，净利润扣除工资成本；财务导出增加工资成本行。Caja 班次汇总增加 `total_payroll_usd`，净利润扣实际工资付款，日常费用仍单列。
- Nómina 前端新增 **Conceptos** 页签，明细增加法定扣款、雇主缴费、企业总成本列和成本状态徽标；付款弹窗增加本次金额、付款方式下拉、`Neto/Pagado/Saldo` 摘要。
- 工资单 PDF 增加 `Aportes`、`Costo total` 列和成本汇总。
- 修复 `shift_summary` 净现金流在工资付款扣减时引用未初始化变量的运行时错误。
- 迁移 `d9a5b3e7f2c4` 接在 `c8f4a2d6e1b3` 之后，已在隔离 SQLite 验证 upgrade/downgrade，并应用到本地 PostgreSQL 业务库，为当前单头。
- 后端全量 `369 passed, 4 skipped`；前端构建通过，包体积预算调整到 735 KB（实际 728.1 KB）。

## 2026-11-22（Nómina 建期选人 + 员工入口）
- `POST /api/payroll/periods` 新增可选 `staff_ids`：只快照勾选员工；空数组、未知员工或未配置/失效档案返回 400。
- `GET /api/payroll/profiles` 支持 `period_start`/`period_end`，返回 `eligible`，供建期弹窗按日期筛选可发薪员工。
- 建期弹窗增加员工勾选、全选/取消全选、默认全选与无可用档案提示；档案页增加“Nuevo empleado”入口，跳转 `Sistema → Usuarios`。

## 2026-11-22（Nómina 第一层：薪资档案、审批锁定、逐人付款）
把 Nómina 从“全员 0 金额手填台账”推进到有来源、有审批、有付款状态的闭环：
- 新增 `PayrollProfile`（`payroll_profile`）：薪资类型、默认金额、币种、发薪频率、付款方式、银行/账号/户名、生效/失效日期、启停、更新人/时间。新周期只快照启用且覆盖该期间的档案，默认金额直接带入。
- `PayrollPeriod` 新增 `created_by`、`approved_by/at`、`paid_at`、`reopen_count/reason/by/at`；`PayrollItem` 新增档案快照字段与 `payment_status`、`paid_amount`、`paid_at/by`、`payment_reference`。
- 审批拆成 `payroll:approve`，付款拆成 `payroll:pay`；`payroll:manage` 只负责档案和草稿。迁移把旧有 `payroll:manage` 账号一次性补上两个动作权限，之后可单独撤销。
- `APPROVED` 锁定明细；重开必须填原因，已有付款禁止重开；逐人登记付款，全员付完期间自动 `PAID`。A4 工资单增加审批人、付款状态与已付人数。
- 前端新增 **Perfiles salariales** 页签和编辑弹窗；周期详情改为审批/重开/逐人付款，草稿才可编辑。
- 修复 Nómina 空白页根因验证：旧 8000 进程未加载 payroll 路由时返回 `200 {"error":"Not Found"}`，前端已补数组契约防御，避免整页 `.find` 崩溃；新增 Nómina 页面冒烟 E2E（默认套件 35 条）。
- 迁移 `c8f4a2d6e1b3` 接在 `c1d2e3f4a5b6` 之后，保持 Alembic 单头；已应用到本地 PostgreSQL 业务库。
验证：后端全量 `363 passed, 4 skipped`；前端构建与 bundle 检查通过；隔离 SQLite 的 Nómina smoke E2E `1 passed`；另用隔离库在真实浏览器完成“档案→建期→审批→逐人付款→期间自动 PAID”，接口回读 `reference=TRF-E2E-001`、`approved_by` 和 `paid_at` 均正确；真实业务库页面档案页签截图核对、Console 无报错。

## 2026-11-22（管理员代开班与日汇总 ACTA）
按已确认的现金责任口径补两条完整链路：
- 新增 `GET /api/pos/shifts/cashiers`、`POST /api/pos/shifts/open-proxy`：管理员只能为具备 `pos:checkout` 的指定收银员开班；`operator` 归该收银员，`opened_by` 记执行管理员，期初由代开人现场录入，目标已有 OPEN 时 409，写 `SHIFT_OPEN_PROXY` 审计。
- 后台 Caja 顶部增加“Abrir caja para un cajero”卡片；所有钱箱展示改为优先显示 `operator`，避免代开班后显示成管理员的名字。
- 新增 `GET/POST /api/pos/day-close` 和 `GET /api/pos/day-close/pdf`：按 `opened_at` 营业日汇总已关闭班次；有 OPEN 时禁止生成；产出 `ACTA DE CIERRE DIARIO（D-YYYYMMDD）`，保留每班 Z、收银员、系统/实盘/差额，写 `DAILY_CLOSE` 审计。
- 后台新增 **Cierre Diario** 页签：日期查询、OPEN 阻断提示、汇总指标、班次明细和 ACTA PDF；日汇总不改变班次归属、不重新分配现金，生成后若再开新班次需重新生成。
验证：后端全量 `362 passed, 4 skipped`；前端构建与 `ui:check` 通过；E2E `12 passed (39.9s)`，覆盖代开班→代关→日汇总 ACTA；日汇总页面和 PDF 已截图核对。

## 2026-11-22（班次关账文档与权限迁移回滚）
收掉两处遗留口径：
- `docs/USER_GUIDE.md` 第 9 节从旧“选日期做日结、生成 Cierre Z”改写为当前班次口径：收银员显式开班的期初备用金、首单自动开班待补、逐渠道实盘、差额授权、关班 ACTA，以及后台代管只能管理已存在 OPEN 班次。
- 明确旧 `GET /api/reports/daily-close?date=` 仅是按自然日的兼容查询，不是关账动作；当前没有单独“每日汇总关账”，跨班汇总走报表 Caja。
- 迁移 `c1d2e3f4a5b6` 的 `downgrade()` 从 no-op 改为移除 `role=manager` 的 `shift:manage`，保留其他权限不动。
验证：临时 SQLite 跑 `upgrade head → 插入经理 → downgrade a8b9c0d1e2f3 → upgrade head`，权限从 `["shift:report"]` 变为追加 `shift:manage`，回滚后恢复为只剩 `shift:report`；后端全量测试通过。

## 2026-11-22（代管权限独立与代关 E2E）
把后台 Caja 从“必须同时有报表权限”改成可独立使用：
- `shift:manage` 现在可读 `GET /shifts/open`、`GET /shifts`、`GET /shifts/{id}/summary`、`GET /shifts/{id}/flow(.pdf)` 和 `GET /shift-records(.pdf)`；写操作仍只认 `shift:manage`。
- 前端导航与 `CashRegisterView` 渲染条件改为 `shift:report` 或 `shift:manage` 任一，只有代管权限的经理不再被菜单挡住。
- E2E 种子新增一个只含 `shift:manage` 的经理账号，浏览器验证其能看到 Caja 导航、选择他人 OPEN 钱箱并加载理论账，不出现权限提示。
- 后台实盘输入补 `data-testid`，E2E 新增“管理员逐渠道盘点后代关”的完整浏览器路径，校验 `operator` 仍是原收银员、`closed_by` 是管理员、差额为 0，并确认关班后该班次从 OPEN 选择器消失、ACTA PDF 打开。
- 后端经理测试从 `shift:report + shift:manage` 收紧为仅 `shift:manage`，并覆盖历史、逐笔流水和关账 PDF。
验证：后端全量 `360 passed, 4 skipped`；前端构建与 `ui:check` 通过；E2E `10 passed (35.5s)`。

## 2026-11-22（POS 弹窗统一合同）
把 POS 五个常用弹窗从“各自写尺寸和页脚”改为统一合同，减少操作位置漂移：
- `DialogShell`/`BaseModal` 新增 `compact`(480) / `standard`(960) 两档语义宽度；POS 五个内容弹窗全部统一到 `standard`，确认类保留 `compact`。
- 页脚固定 `min-h-16`，统一“左侧 meta（可选）+ 右侧动作”，动作始终右对齐；新增 `footer-meta` 插槽。
- 弹窗打开时不再自动聚焦右上角 X，改聚焦面板或 `[data-autofocus]` 元素，避免关闭按钮出现主操作焦点圈。
- 发票历史、挂单、逾期应收、Caja、快捷键五个弹窗统一页脚按钮为 40px；关闭类只读操作统一为次级按钮，不再把 `Cerrar` 做成主按钮。
- 发票历史、挂单、逾期应收、Caja、快捷键统一为 960 宽，消除左右边界跳动；高度仍由内容自适应，最高 `90vh`。
- 分段标签统一复用 `AppSegmented`，新增 `lg` 36px 档；Caja 原先自定义 tab 改为共享控件。
- 能力边界未改：只调整弹窗视觉合同和焦点行为，不改开班/关班/挂单/应收业务逻辑。
验证：前端构建与 `ui:check` 通过；E2E `8 passed (33.1s)`，新增“统一宽度、页脚右对齐、关闭按钮不抢焦点”弹窗合同用例（断言四个内容弹窗实际宽度完全相同）；五个弹窗已按 1600×1000 固定视口截图核对。

## 2026-11-22（后台代管钱箱）
后台 Caja 增加“代管未关班”闭环，同时保持收银员固定钱箱：
- 新增 `GET /api/pos/shifts/open` 列出所有 OPEN 班次；新增 `POST /shifts/{id}/opening-float`、`/movements`、`/close`。
- 代操作需要新权限 `shift:manage`；`shift:report` 仍只读，admin/super_admin 角色自动具备。
- 代关时 `closed_by` 记管理员，`operator` 保持原收银员；补备用金、现金流动、关班分别写 `SHIFT_*_PROXY` 审计，并记录归属人与执行人。
- 后台 Caja 操作页增加 OPEN 班次选择器，选中后复用理论账/实盘/流水面板；无 OPEN 时提示从收银员 POS 开班，不再误开管理员自己的钱箱。
验证：班次测试 `12 passed`；后端全量 `360 passed, 4 skipped`；前端构建与 `ui:check` 通过；E2E `7 passed (32.1s)`（新增后台代管用例）；迁移 `c1d2e3f4a5b6` 已应用到本地业务库，现有经理账号补齐 `shift:manage`。

## 2026-11-22（显式开班与备用金待补）
班次口径从“第一笔销售静默自动开班”改为“显式开班为主、自动开班只兜底”：
- `CashRegisterSession` 新增 `opened_automatically`、`opening_float_pending`；迁移 `a8b9c0d1e2f3`（接 `f7b8c9d0e1a2`）。
- POS 第一笔销售仍会自动开本人班次，但标记自动开班与备用金待补，并写 `SHIFT_AUTO_OPEN` 审计。
- 未补期初前关班返回 409；补录期初后清除待补标记，自动开班历史仍保留。
- POS「Caja」顶栏出现红点，弹窗顶部提示待补，关班按钮在待补期间禁用；「Mis turnos」历史显示 `Fondo pendiente`。
- 新增显式开班必须填写 USD/Bs 备用金（可为 0）的前端校验，关班后不沿用上一钱箱数值。
验证：班次测试 `11 passed`；后端全量 `359 passed, 4 skipped`；前端构建与 `ui:check` 通过；E2E 扩为 6 条 `6 passed (30.6s)`。迁移 `a8b9c0d1e2f3` 已应用到本地业务库。

## 2026-11-22（收银员固定钱箱）
班次模型从「全店唯一 OPEN」改为「每个收银员固定自己的钱箱」：同一 `operator` 最多一个 OPEN，多个收银员可同时开班。
- 唯一索引 `ux_cashregistersession_open` 改为 `(operator, status)` 部分唯一索引，新增迁移 `f7b8c9d0e1a2`（接 `e5f6a7b8c9d0`）。
- `shifts.get_open_shift(session, operator)` 按账号过滤；`open_shift` / `ensure_open_shift` 只复用本人班次，POS 自动开班不再挂到别人钱箱。
- `current`、期初备用金、现金流动、关班、销售、退款、客户回款、支出全部按当前操作员的 OPEN 班次归属；`GET /shifts/current` 只返回本人班次。
- 双收银员测试：A、B 可同时 OPEN，各自 `current` 隔离；重复开班复用本人钱箱；A 关班后 B 仍保持 OPEN。
- E2E 扩为 5 条：第二个收银员保留自己的 OPEN 钱箱，验证一人已关、一人进行中且互不串班。
验证：后端 `358 passed, 4 skipped`；前端构建通过；`npm run e2e:reportes` `5 passed (28.6s)`。

## 2026-11-22（E2E 固化：报表 + 收银）
新增独立 Playwright 套件 `frontend/playwright.reportes.config.js`：自动启动隔离 SQLite 后端 `:8010` 与前端 `:5180`，种子覆盖商品、采购收货、客户欠款、供应商应付、支出、收银班次、赊账/现金销售与审计流水。
`frontend/e2e/reportes-cashier.spec.js` 覆盖 9 模块切换与筛选、XLSX 导出、销售员→商品明细、采购/库存/客户/供应商/班次/支出/审计钻取、Resumen Top 商品→库存、西/中/英无 JSON 泄漏，以及仅 `pos:access + pos:checkout` 的收银员本人班次、逐笔流水和 PDF 打印。
运行：`cd frontend && npm run e2e:reportes`。当前 `4 passed`，每次启动自动删除并重建 `/tmp/tos-erp-reportes-e2e.db`，不影响本地业务库。

## 2026-11-22（收银本人历史 + 报表回归）
新增 `GET /api/pos/shifts/mine`：只按当前账号的 `operator/opened_by/closed_by` 返回本人班次，支持日期、状态与分页上限；`pos:checkout` 即可访问，后台 `/api/pos/shifts` 仍需 `shift:report`。
POS「Caja」弹窗拆为「Turno actual / Mis turnos」两页签，新增 `PosShiftHistory.vue`：近 30 天日期范围 + Hoy、本人班次表、行内展开逐笔流水、A4 流水打印；补齐西/中/英词条。
修复 `Reportes` 动态筛选把多语言 `all_label` 对象直接渲染成 JSON 的问题；筛选框恢复显示「Todos los vendedores / Todos los cajeros」。
修复收银员进入 POS 时无条件请求 `/api/held-orders` 触发「权限不足」提示：无 `pos:hold` 权限时跳过挂单加载。
Playwright 实际登录回归：9 模块筛选占位、单模块 XLSX 导出、销售员→商品明细、收银员→班次→流水弹窗、商品→库存流水、审计→记录明细、Resumen Top 商品→库存；西/中/英切换无 JSON/undefined；收银账号仅有 `pos:checkout` 时本人班次、流水 PDF 正常，后台接口 403。
验证：后端 `357 passed, 4 skipped`；前端构建通过；`ui:check` 无高危。

## 2026-11-22（POS 班次补全）
收银员只有 `pos:checkout`，后台不可见，因此把开班/备用金/现金流动/关班权限下放到收银端；POS 顶栏新增「Caja」入口和 `PosShiftModal`，可在收银界面完成钱箱闭环；删除旧 `/shift-handover` 前端残留代码；补齐班次相关中西英词条；总 JS 体积上限从 700 KB 调整为 720 KB 以容纳新弹窗。
新增班次逐笔流水 A4 PDF `/api/pos/shifts/{id}/flow.pdf`，收银员可打印本人班次但不可打印他人班次；后台历史与 POS 关班结果均加入流水入口。
后台报表「Ventas > Transacciones por producto / Órdenes」新增收银员筛选与操作员下拉，可直接查某天某收银员的逐笔订单和商品行明细；当前报表导出同步继承 `operator` 条件。
统一销售报表状态口径：保留 `COMPLETED` 与已全额退款的 `REFUNDED` 原单，待处理/取消订单不计入销售；商品明细新增状态列；退款单独展示，不再重复扣减。分页报表的 KPI/表尾合计改为按全周期计算；前端子报表目录改读后端 catalog，减少两边硬编码漂移。
修复 `Caja` 弹窗 ESC：`DialogShell` 补 `erp-modal-content` 标记，POS ESC 优先关闭班次弹窗，并用 `modalOpenAtEsc` 防止同一次 ESC 继续触发退出确认。
`Reportes > Caja` 接入统一筛选与钻取：四个子报表共享收银员与日期筛选，导出继承 `operator`；`Por cajero` 点行切到该收银员的 `Sesiones`，`Sesiones / Auditoría` 点行打开逐笔流水弹窗（JSON `flow` 端点，支持直接打印 A4）。`Ventas > Por vendedor` 点行则切到该销售员的商品明细。日期栏增加「Hoy」快捷按钮。
第二阶段补齐其余模块：新增 `/api/reports/center/{section}/filters` 返回各模块主筛选维度，前端工具栏动态渲染；采购按供应商/状态/付款状态，库存按分类/品牌/库存状态，客户按类型/欠款状态，供应商按欠款状态，支出按类别/支付方式，审计按用户/操作。列表与导出共用 `filters`，翻页、搜索、导出均保留当前筛选。
行钻取：采购单→采购明细弹窗；商品→库存流水弹窗；客户→历史对账单；供应商→未付单据/账龄；支出与审计→记录明细；Resumen 的 Top 商品可跳到库存并按编码搜索。

## 2026-11-22
日结升级为多班次钱箱闭环：`CashRegisterSession` 增加 OPEN/CLOSED、期初备用金、授权差异；新增 `CashMovement`；订单/退款/开支/回款写 `shift_id`；POS 首单自动开班；关班后端重算理论账并锁定；回款保存原币/汇率/分拆快照；旧 `daily-close` 统一走 `compute_period_summary`；前端新增开班、备用金、现金流动、班次历史；新增 `tests/test_shift_lifecycle.py`。

### 2026-11-21 恢复本地打印代理（macOS 开发版）
- 从历史恢复 `print-agent/`：WebSocket `127.0.0.1:8899` → `lp -o raw`，42 列 ESC/POS。
- 去掉硬编码打印机名：启动时枚举 `lpstat -p`，优先匹配 `POS-80`，再模糊 `POS/thermal/80mm`；`agent.config.json` 可覆盖。
- 前端 `PRINT_ENABLED=true`，收款后静默打印不弹系统框；代理失败时 toast + 降级浏览器打印。
- 验证：本机识别 `Printer_POS_80`；`npm test` 与 WS 打印均成功；POS 页状态显示「Impresora conectada」。
- 待办：Windows 适配器（node-thermal-printer）与安装包。

### 2026-11-21 新建账号改居中弹窗 + 员工档案 + Nómina 独立模块
- `Nuevo usuario` 从右侧窄栏改为居中 `BaseModal`（`DialogShell` 新增 `2xl`/`3xl` 宽度档）：左栏账号 + 员工档案，右栏权限矩阵（搜索、只看已选、分组计数、角色切换防覆盖、显式重置模板）。
- 账号表单校验：用户名失焦查重、密码 ≥8 位 + 确认、邮箱格式；脏数据关闭先确认。
- `StaffUser` 增 11 个可空档案字段（全名、证件号、电话、邮箱、职位、部门、入职日期、地址、紧急联系人/电话、备注）；`/api/staff` GET/POST/PUT 读写，`PUT` 仅更新 payload 出现的字段，空串归一 `null`。
- 新独立模块 `Nómina`：`PayrollPeriod` + `PayrollItem`，期间建单按员工快照生成 0 金额明细；明细批量写、状态 `DRAFT→APPROVED→PAID`、A4 PDF；权限 `payroll:view` / `payroll:manage`。
- 口径：工资不进 `Expense`、不进关账现金箱，避免重复计入财务。
- 迁移第 37 个 `b3e8d5f7a1c9`（down_revision `a7c1e3b5d9f2`）；业务表 22→24。
- 前端：`PayrollView.vue`、菜单 `payroll`（Wallet 图标）、`App.vue` 路由/`pageTitles`/`canAccessTab`；管理员与 manager 模板加 `payroll:manage`，accountant 加 `payroll:view`。
- 测试：新增 `tests/test_payroll.py`（8 条），后端 342 passed / 4 skipped。

### 2026-11-21 Respaldos → Sistema，用户账号并入系统页
- 侧边栏入口 `Respaldos` 改名 `Sistema`（zh 系统设置 / en System），页头描述改为「Usuarios, configuración, respaldos y versión」。
- `Usuarios` 不再单独占侧边栏：`UsersView` 作为 `Sistema` 的页签嵌入（`<UsersView embedded />`），侧边栏移除 `staff` 项。
- 系统页页签改为按权限过滤：`Empresa`（settings:manage）、`Tasas BCV`（rate_manage/settings）、`Usuarios`（users:manage）、`Respaldos`（db:maintenance）、`Exportación`/`Hardware`（settings 或 db）、`Seguridad` 与 `Versión` 所有人可见；原「Sistema」页签改名 `Versión`，避免与页面名重复。
- 初始化按权限拉取：无 settings:manage 不请求 `/api/settings`，无 db:maintenance 不请求备份列表/状态，避免整页 403 红条。
- 权限口径：`Sistema` 入口与页面渲染条件扩为 `settings:manage || db:maintenance || users:manage`；默认落点 `users:manage` 由 `staff` 改为 `backup`。
- `UsersView` 新增 `embedded` prop：嵌入时去掉整页 `max-w/pb-12`，右栏高度改用 `100vh-18rem`。
- 验证：`npm run build` 通过；真实浏览器三组权限（全权限 / manager 无 db / 仅 users:manage）页签与页面均正确、`ERRORS 0`。
- 文档：`USER_GUIDE.md` 菜单表与第 12/13 节、`README.md` 命名约定、`FRONTEND_GUIDELINES.md` 3.2 同步。

### 2026-11-21 Personal → Usuarios：账号详情移出抽屉
- 页面改名：侧边栏/首页入口 `Personal` → `Usuarios`（zh 用户 / en Users），页头标题与描述同步；`StaffManagementView.vue` → `UsersView.vue`。
- 结构重做：左列表（ID / 用户名 / 角色 / 权限数 / 创建时间，支持用户名搜索 + 角色筛选）+ 右常驻详情面板；详情显示身份块、角色、创建时间、权限总数、状态和按组列出的已授予权限。
- 新建与编辑从 `SideDrawer` 移入右侧面板：编辑态固定面板高度、表单区滚动、页脚按钮常驻；`Esc` / `X` 退回详情；保存后自动选中该账号。
- 列表行点击选中，历史权限键（不在权限矩阵内）归入「Otros」分组展示。
- 内部契约不变：key 仍是 `staff`、权限码仍是 `users:manage`、接口仍是 `/api/staff`，后端与权限校验零改动。
- 新增 testid：`user-detail-panel`、`user-row-{id}`、`user-create-btn`、`user-edit-btn`、`user-delete-btn`、`user-save-btn`。
- 验证：`npm run build` 通过；`npm run ui:check` 无新增问题；本地 1500×1000 与 1500×800 真实浏览器核验（列表→详情→编辑→Esc→新建→空提交校验）`ERRORS 0`。
- 文档：`USER_GUIDE.md` 第 12 节改写；`FRONTEND_GUIDELINES.md` 新增 3.2「详情型页面不用抽屉」；`docs/README.md` 命名约定补充 `Usuarios`。

### 2026-11-21 Detal / Mayor 辨识度与 E2E 收口
- 抽出 `PosCartSummary`：Detal / Mayor 的 `artículos` 摘要统一 `h-10`、`text-[11px]`、`tabular-nums`、同 padding 与字重，只保留模式色差异。
- 新增常驻模式徽标：Detal 蓝、Mayor 琥珀；新增独立 `wholesale` / `wholesale-hover` / `wholesale-soft` 色 token，Mayor 不再借用 `warning` 语义。
- 防错路径：预览区显式显示 `Precio al detal` / `Precio al mayor`；Mayor CTA 改 `Confirmar pedido a crédito`。按反馈移除 Mayor 顶部“赊账 · 客户必选 · 批发价”提示条。
- Detal 有商品时切 Mayor 增加二次确认，购物车保留；Mayor 返回 Detal 继续走原有退出确认。
- 修复 A4 预览空白页：弹窗不再直接 `location.replace(blob:)`，改为在 `about:blank` 中挂同源 iframe 加载 PDF。
- E2E 收口：4 个 spec 的 `API_BASE` 改用 `PW_API_BASE`（CI 后端起在 8001）；主题切换、移动端 4 Tab + 头像入口、ListEndHint 空态、POS 支付面板、采购收货、财务开支卡、流水空态等选择器按当前 UI 更新。
- 验证：`npm run build` 通过；隔离 SQLite + 本地 8002 后端全量 Playwright `34 passed`（0 failed）。
- 提交：`631699e`（UI + E2E 收口）、`4afc171`（artifact 上传失败改为 non-fatal）、`638107d`（按反馈移除 Mayor 顶部冗余提示条）。
- 远端验收：CI `44972247715` success；E2E `44972247655` success，`34 passed (3.2m)`；PR #1 `CLEAN / MERGEABLE`，HEAD `638107d`。
- 文档沉淀：`docs/FRONTEND_GUIDELINES.md` 新增 9.1，把共享摘要、浅色/实心徽标、独立 `wholesale` 色、价格标签、切模确认固化为后续 POS 改动规则。

### 2026-11-21 CI 收口：恢复体积检查脚本 + 对齐迁移漂移
- 恢复 `scripts/check_bundle_size.py`（快照时遗漏）；前端 `npm run build` 通过，gzip 首屏 49.5 KB / 全量 JS 692.9 KB，低于 120 / 700 上限。
- 模型 6 个长文本字段显式使用 `Text`（商品/客户/供应商 `search_words`、采购备注与收货快照、订单送货地址），与既有迁移一致。
- 新增迁移 `a7c1e3b5d9f2`：回填并收紧两张核销明细表的 `created_at`，清理冗余 `ix_cpa_effective` / `ix_spa_effective` 索引。
- 移除 CI 中已失效的 `drill_backup_restore.py` 步骤（脚本已在瘦身中删除，备份恢复由 `tests/test_backup_download_pg.py` 覆盖）。
- 修复 CI 跨日时区抖动：可见性、应收逾期、批发账期用例统一按 `America/Caracas` 业务日造数；`TZ=UTC` 全量 `334 passed, 4 skipped`。
- 修复客户/供应商删除的 PostgreSQL FK 顺序：先落核销删除，再删单据与付款，最后删主档；SQLite 不校验 FK 时不会暴露。
- 验证：临时 PostgreSQL 从空库 `alembic upgrade head` 后 `alembic check` 返回 “No new upgrade operations detected”；后端全量 `334 passed, 4 skipped`。
- 当前迁移 36 个，HEAD `a7c1e3b5d9f2`。

### 2026-11-21 商品导入宽容性收紧
- 表头归一化：`Código/código/CODIGO/Codigo Producto/Referencia` 等大小写、重音、空格差异均可识别；仍兼容旧 `N° OEM`、`OEM编号`。
- CSV 自动识别逗号、分号、Tab 分隔；`Precio Venta` 支持 `10,50` 这类小数逗号。
- `Nombre` 列缺失从“200 导 0 条”改为 `400` 明确报错；旧 `.xls` 直接提示另存为 `.xlsx` 或 CSV。
- 数字字段不再静默归零：非法价格/数量、负库存、负价格、超范围 IVA 按行报错并跳过该行，其他行继续导入。
- 同一文件内 `Código + Marca` 重复不再最后一行覆盖：保留第一行，后续重复行跳过并返回错误。
- 非 dry-run 部分成功返回 `status=success_with_errors` 与 `has_errors`，前端仍展示导入数、跳过数和错误明细。
- 编码归一：商品编码/品牌在 Excel 导入、手工建档/改档、采购收货写入时统一 `strip().upper()`；查询用大小写不敏感匹配，已有 `abc` 再导 `ABC` 会更新原商品而不是新建。
- 名称、客户/供应商名、地址、备注等自然语言字段不做大写转换。
- 验证：商品导入/编码归一专项 16 项通过；后端全量 `334 passed, 4 skipped`。
- 历史归一：新增 `scripts/normalize_product_codes.py`，默认 dry-run，覆盖 `Product.oem/brand`、库存流水、订单明细和采购/报价/挂单 JSON 快照里的编码字段；默认备份、单事务提交、写审计，检测到 `(oem, brand)` 归一冲突直接中止。
- 验证：临时 SQLite 库上 `--apply` 成功归一且名称/备注不变；构造 `abc` + `ABC` 冲突时脚本退出码 2 且未改任何行；新增编码归一测试 3 项。
- PostgreSQL 冒烟：独立临时库上验证备份加密、单事务写入、审计记录；构造冲突后 dry-run 退出码 2 且原数据未变；临时库已删除，`tos_erp` 未动。

### 2026-11-21 行业通用化收口：可见术语统一为 Código / 编码 / Code
- 产品定位保持“行业通用零售 / 批发 ERP”，不绑定汽配或任何单一行业。
- 前端可见文案统一：登录页副标题、插件描述、库存/采购/POS/盘点/全局搜索的列名、标签和占位提示不再出现 OEM。
- 导出与单据：Excel/CSV、报表中心、报价 PDF 的商品编码表头统一为 `Código / 编码 / Code`。
- 导入兼容：`/api/import/parts` 继续接受旧表头 `N° OEM`、`OEM编号`、`oem`、`OEM`、`OEM 编码`，历史模板不失效；新模板使用 `Código`。
- 后端可见错误与审计文案改为“Código / 编码 / Code”；内部字段 `oem`、表名、唯一约束、翻译 key 保留，不改数据库和 API 契约。
- 验证：`npm run build` 通过；后端全量 `320 passed, 4 skipped`；新增新旧表头导入兼容测试。

### 2026-11-21 账号退出、Detal/Mayor 布局与报价权限收口
- `cajero` 退出修复：`handleExitPos` 不再仅看 `parts:view` / `clients:view`，而是先取默认落点；默认落点仍为 `pos`（如 `cashier`）时直接 `handleLogout()`，不会再回到 POS。
- `Detal` 报价入口全部移除：顶栏 `Cotizaciones`、支付面板 `Cotizar`、F8 快捷键与帮助里的 F8 条目；`QuotationHistoryModal` 保留给 `Mayor` 使用。
- `Mayor` 与 `Detal` 布局对齐：`PosTopBar` 移出双层 `p-2` 包裹、工作区统一单层 `p-2 gap-2`、右栏统一 `aside w-[25%]`、root 统一 `bg-surface-raised`。
- 权限 UI 收口：无 `pos:hold` 隐藏挂单/挂单池并禁用 F4；无 `pos:refund` 隐藏历史退货；报价列表/删除要求 `quotations:export`，`cashier`/普通员工不再看到报价页和 POS 报价历史。
- 修复登录后红条：`useInventory.fetchQuotations` 与 `refreshAll` 同步改用 `quotations:export` 守卫，`cashier` 登录不再请求 `/api/quotations` 触发 403。
- 全局品牌：根目录 `logo.svg` 已复制为 `frontend/public/logo.svg`，替换侧边栏与登录页占位图标；`favicon.svg`、`pwa-192x192.png`、`pwa-512x512.png`、`apple-touch-icon.png` 同步重生成，浏览器标题改为 `TOS ERP`。
- 验证：`cashier` 实机登录无 403 红条；退出确认后回到登录页；`npm run build` 通过；权限/认证/报价/POS 测试通过。

### 2026-11-21 文档全量校准 + POS 命名/日期弹层收口
- 全项目文档按当前代码重写/补注：`README.md`、`docs/README.md`、`ARCHITECTURE.md`、`HANDBOOK.md`、`FRONTEND_GUIDELINES.md`、`USER_GUIDE.md`、`DATA_TOOLS.md`、`OPERATIONS.md`、`API.md`、`NEW_CHAT_PROMPT.md`、`frontend/README.md`。
- 修正过期事实：Alembic 迁移数改为 **35**、HEAD `b4f6a8c0d2e1`；插件注册实际是 `ProductsPlugin` + `FmcgPlugin`，路由方法为空、实际路由仍由 `app/main.py` 直接 include；`main` 与当前分支有共同祖先 `60b12fd`。
- POS 显示命名：侧边栏/首页入口保持 `Facturación`；进入 POS 后页面标题 `Detal`；批发按钮 `Mayor`；退出 `Salir de Detal`；批发退出 `¿Salir de Mayor?`。客户类型内部值 `Regular / Mayorista / Especial` 不变。
- 日期弹层：`panelZ=1000`；外层 `pointer-events-none` + 面板 `pointer-events-auto`；`document` capture `pointerdown` 关闭外部点击；`window` capture `keydown` 关闭 Esc 并阻止冒泡；面板加 `data-erp-floating-layer`，`DialogShell` 忽略其外部事件，点面板 `X` 不再关闭父弹窗。
- 验证：真实 `BaseModal + BaseDateRange` 下，日期 `X`、Esc、点外部三条路径均只收起日期；`npm run build` 通过。提交 `68879a3`、`5474ee9`、`41e093a`。

### 2026-11-21 脚本瘦身 + seed 进度条
- 删除 `seed_huge_data.py`、`stop.sh`、`generate_key.py`、`scan-i18n-keys.mjs`、`drill_backup_restore.py`；`stop.sh` 合并为 `./scripts/start-dev.sh --stop`。
- 保留 `db_data.py`、`seed_year_standard.py`、`factory_reset.py`、`db_restore_worker.py`、`start-dev.sh`、`start.sh`、`set_admin_password.py`、`make_license.py`、`get_machine_id.ps1`、`build_windows.ps1`。
- seed 增加 `Operacion` / `Kardex` 进度条，修复小订单目标下 `daily_order_counts()` 死循环，去掉硬编码“600 productos”。
- 临时 PG smoke 库 `tos_erp_seed_smoke` 以 120 单 / 30 采购 / 60 SKU 验证通过后删除；真实业务表未动。
- 提交 `caf0c73`。

### 2026-11-20 Compras 页面重构（三 Tab 展示/操作统一）
- 三个 Tab 统一为「独立工具栏卡片 + 独立表格卡片」：工具栏不再塞在表格卡片内，间距统一 `space-y-6`，与 Clientes / Gastos / Reportes 一致。
- 订单 Tab：手写搜索框换成共享 `BaseSearchInput`（支持清空/图标/焦点样式），工具栏 padding 对齐其他页；批量操作文案改「Seleccionados N」。
- 补货 Tab：新增独立工具栏（商品搜索、已选数量、Añadir a Orden、Deseleccionar、Actualizar），选中操作从表格内部移到工具栏；表格增加「Detalle」眼睛操作，行点击/眼睛都能打开详情。
- 供应商 Tab：工具栏从表格卡片内拆出为独立卡片，搜索/账龄日期/导出/导入/新建与列表面板分离；操作列由居中改为左对齐，按钮数量不同的行左缘不再跳动。
- 修复补货详情 Drawer：模板里只剩注释、实际抽屉早已丢失，点击行/眼睛无反应；按订单 Drawer 同款结构恢复（OEM/品牌/分类/库存、建议数量、成本、预估金额、Cerrar/Añadir a Orden），并修 `addSuggestionToCart` 落选后可继续生成 PO。
- 补货「Último Costo」改取 `cost_price`（此前误用售价 `unit_price`，与 Costo Estimado 对不上）；订单时间列标题 `Hora` 改 `Fecha`，与值（日期+时间）一致。
- 切换 Tab 时清空共享搜索词，避免订单页的过滤条件污染供应商/补货列表。
- 验证：三 Tab 搜索、行详情、补货选中→加入订单→打开新建 PO 弹窗、订单批量选择、供应商分页与操作列均正常；`ERRORS 0`、无 Vue warning；`npm run build`、`ui:check`、`pytest 296 passed / 4 skipped`。

### 2026-11-20 全站分页统一（首/末页 + 页码 + 跳页）
- `BasePagination.vue` 重写为完整分页：首页/上一页/页码窗口（>7 页折叠 1 … cur±2 … last）/下一页/末页 + “Ir a [n] / total”，Enter 与按钮均可跳转，越界自动 clamp；`tx-page-indicator` 与 `tx-page-first/prev/next/last` testid 齐备。
- 迁移到共享组件的页面：Inventario（Productos）、Clientes、Auditoría、Compras（Órdenes/Historial/Reabastecimiento）、Gastos、Finanzas（每日流水）、Movimientos（Transactions 改「Mostrando …」）、Historial（Inventario）、Proveedores、Reportes（服务端分页）、Cotizaciones（原本完全无分页，新增 20/页）。
- 此前只有上一页/下一页的页面（Gastos、Movimientos、Historial、Finanzas、Reabastecimiento）与只有左右箭头的 Reportes 一并补齐，全站分页信息文案统一为「Mostrando X a Y de N …」。
- Compras「Reabastecimiento」空选中状态下的空 header 条（p-6 留白）改为选中后才显示；表格贴顶，消除白块。
- 清理 `phrasebook` 中已无引用的 `Cotización v1.0` 死键，全局版本只剩后端 `4.5.0` 一个来源。
- 实机验证（1500×1000，admin/es）：Productos 558→末页 541-558、跳 7 = 121-140；Clientes 80→61-80；Gastos 246→241-246；Compras Historial 140→131-140、跳 8 = 71-80；Cotizaciones 108→101-108；Auditoría 500、Proveedores 25、Movimientos 13680、Historial 500、Finanzas 200、Reportes 279 均末页可达；`ERRORS 0`。
- 回归：`npm run build`、`npm run ui:check` 通过；`pytest` 296 passed / 4 skipped。

### 2026-11-20 采购操作列 + 全局版本号
- 采购单列表操作列：`justify-center` → `justify-start`，有/无「Anular」的行按钮左缘对齐；列头改左对齐。
- `ActionButton` 的 tooltip 从浅色底白字（亮色主题下几乎不可见）改为 `bg-primary/text-surface`，并改为按钮下方显示、左右按视口收边；零件、开支等所有用该按钮的表格同步受益。
- 版本号统一：新增 `frontend/src/utils/appVersion.js` 作为唯一来源（读 `/api/system/version` → 后端 `4.5.0`）。登录页 `v1.0`、POS 徽标 `v3.1` 均改为动态版本；备份页/移动端原本就读该接口，保持不变。
- POS 顶部徽标、日期、汇率胶囊加 `whitespace-nowrap`/`shrink-0`，窄屏不再折行。
### 2026-11-20 首页与 POS 细节统一
- 首页移除「Resumen de Cuentas por Pagar」整块，应付信息只在采购/供应商页呈现。
- POS 客户选择弹窗与新建客户弹窗改 `BaseModal`（xl/5xl、右上关闭、footer 按钮区），与历史/帮助/报价弹窗同一外壳；弹窗内 ESC 只关弹窗，不再连带弹「退出收银台」。
- POS 与批发开单支持 ESC 退出确认：POS 弹「¿Salir de Caja?」并回到后台；Mayorista 弹「¿Salir de Mayorista?」并退回 POS 收银台。批发界面打开时 POS 层不再拦截 ESC（避免弹错对话框）；商品搜索框有内容时 ESC 优先清空/收下拉。
- POS 商品区去掉 `border-white/60` 玻璃边，改语义 `border-line/80` + `shadow-sm`，暗色/亮色都不再出现白边。
- POS 顶部汇率改为与首页一致的 BCV 胶囊（银行图标 + 数值 + Bs/USD + 刷新），刷新按钮复用首页 `refreshBcvRate`。
### 2026-11-20 关账渠道口径 + 全量演示数据
- `daily-close` 的现金箱改为「真实拆分优先，支付方式兜底」：拆分全 0 或缺失时按 `payment_method` + 本单实收（`paid_at_sale_usd`）入账；`Fiado/Crédito/Abono` 一律不进箱（回款走 `ClientPaymentRecord` 段）；老单据 `paid_at_sale=0` 但 `payment_status=PAID` 按总额兜底。顺手修掉 Bs 开支按当日汇率二次换算的尾差。
- 报表中心「Resumen」补齐 8 张 KPI 卡（净收入 / 毛利 / 净利 / 订单 / 应收 / 应付 / 库存成本 / 低库存），此前只渲染 Top 5 商品，页面大半空白；卡片文案沿用已有 `cards/cardSub` 三语文案。
- 演示数据：`scripts/seed_year_standard.py` 改为「一年移动窗口」（END=今天 VE），修正开支币种与支付方式错配、采购单号日期与创建日不一致；对开发库执行 `--apply`，灌入 600 SKU / 80 客户 / 25 供应商 / 4500 销售 / 150 采购 / 246 开支 / 180 报价 / 311 关账记录。执行前已 `pg_dump` 备份到 `backups/tos_erp_before_seed_*.dump`。
- 现场核验：POS 开单→收银→清空购物车链路、收银历史/欠款看板、Compras 三个 tab、报表 9 个 tab、关账「Usar sistema」7 渠道对齐与差额判定均正常。
### 2026-11-20 UI 一致性收口 + Cierre de Caja 完善
- 首页：横幅去掉右侧装饰图案，只留标题与日期；四张 KPI 卡改数据驱动渲染（顶部色条、图标 chip、delta 胶囊、等宽数字），库存/应付卡统一内边距与 hover。
- Compras：一级三 tab 由手写 pill 换成共享 `AppSegmented`（与 Caja/Clientes 等页同款），分页状态在切换时重置。
- POS 头部：`Mayorista` 从右侧客户区移到左侧 `POS v3.1` 徽标旁，实心主色 + Truck 图标 + tooltip，保留 `data-testid`。
- POS 弹窗：历史、帮助、报价历史三个自绘遮罩统一改 `BaseModal` 外壳（xl 面板、右上关闭、`#footer` 按钮区），不再各自实现遮罩与关闭图标。
- 关账后端：`GET /api/reports/daily-close` 增 `bcv_rate`、`total_iva_usd`、`total_igtf_usd`、`ticket_count`；新增 `build_shift_close_pdf`（A4「ACTA DE CIERRE DE CAJA」，7 渠道系统/实盘/差额 + 合计 + 备注 + 三栏签名）；新增 `GET /api/pos/shift-records/{id}/pdf`；`shift-handover` 返回 `id` 供前端预览。
- 关账前端：Tab1 改为「左侧系统账（销售/客单/流水/税基/税率/单数/同日已关闭提示）+ 右侧 7 渠道盘点表（可一键填系统值或清空）+ 差额与授权校验」，提交前必须实盘现金 USD 与 Bs 都数过，差额非零必须填授权说明；成功后直接预览 Z 报告；历史表每行增加报告按钮。
- 修正关账页三处误导：实盘不再用系统值预填（只做参考）、未开始盘点时差额显示中性「Pendiente de conteo」而非绿色「Cuadrado」、差额文案按符号区分「Sobrante / Faltante」。
- 测试：新增 `tests/test_shift_close.py` 3 项（汇总字段、Z PDF 文本、未知 id 404）；全量 293 passed / 4 skipped。


### 2026-11-20 批发开单（赊账出货 + 送货单）
- 后端：`Order` 增 `payment_terms_days / delivery_date / delivery_address / client_ref`，迁移 `d7a2f4c9e6b1`（四列全可空，POS 现结单不受影响）。
- 结账：`POSOrderCreatePayload` 接收上述字段；到期日改为「单据账期优先，缺省回落客户档案账期」，送货日期非法格式只忽略不阻断下单；响应与历史列表回读四个字段。
- 送货单：`build_delivery_note_pdf` 支持覆盖送货地址、打印 `Entrega:` 与 `Ref. cliente:` 两行 meta；仍不印价格。
- 前端：POS 顶部 `Mayorista` 入口 → `WholesaleOrderView`（全屏第二外壳，复用 `PosCartTable` + `/api/pos/orders`）；单据级账期、送货日期/地址、客户单号、行级折扣（`PosCartTable` 新增 `showDiscount` 列，折扣按标价重算并回写父级合计）、客户欠款/可用额度；下单后自动预览送货单。
- 测试：`tests/test_wholesale_orders.py` 4 项（单据账期覆盖/回读、缺省回落客户档案、送货单 PDF、未知 API 路径真 404）。

### 2026-11-20 送货单预览 404 修复
- 根因：桌面版 SPA 兜底 `/{full_path:path}` 对 `api/` 未匹配路径返回 `200 {"error":"Not Found"}`，前端把这段 JSON 当 PDF 塞进 iframe，预览和白页一致。
- 后端：兜底改为 `raise HTTPException(404)`；送货单 meta 去掉与 `Nro:` 重复的 `Pedido:` 行。
- 前端：`PosView.previewDeliveryNote` 与批发页预览增加 `content-type` 必须含 `pdf` 的守卫，失败给 toast 而不是空白 iframe。

### 2026-11-20 逾期看板 + 送货单
- 新增 `app/services/receivables.py`（按客户聚合逾期单，业务日口径）；接口 `GET /api/pos/receivables/overdue`。
- 新增 `doc_pdf.build_delivery_note_pdf`（NOTA DE ENTREGA：只印数量、双签收）；接口 `GET /api/pos/orders/{id}/delivery-note`。
- 前端：`PosReceivablesModal`（汇总 + 客户聚合 + 展开明细 + WhatsApp 催款）、POS 顶部 `Vencidos (N)` 入口、历史每行送货单按钮 + `PdfPreviewModal` 预览。
- 测试：`tests/test_receivables_delivery.py` 4 项（分组/排除已付与退货/接口/送货单 PDF 文本且不含金额）。

### 2026-11-20 赊账显示闭环（面板 / 历史 / 打印）
- 后端：结账响应补 `payment_status / due_date / payment_terms / client_debt_after`；历史列表补 `due_date / client_id`；幂等响应同步补字段。
- 结账面板：三格金额（应收/实收/挂账）+ 客户额度与可用额度 + 到期日预览 + `Todo a crédito` + 挂账时按钮改为 `Confirmar y Fiar`；未选客户不能挂账。
- 历史弹窗：四色付款徽章（含 `VENCIDO N días`）+ `Abonado / Saldo / Vence` 一行。
- 打印：80mm 补 `Abonado / Saldo / Plazo / Vence / Deuda total`；A4 订单补 `Plazo N días`、`Deuda actual`；`doc_pdf` 单价格式补 `price_usd` 兜底。
- 测试：`tests/test_pos_financials.py` 新增赊销响应断言（due_date/账期/累计欠款）。

### 2026-11-20 搜索铺开：客户 / 供应商 / 单据
- `client.search_words`、`suppliers.search_words` 新增列 + `before_flush` 维护；迁移 `c4d8e2f6a1b9` 建列并分批回填（本地已 upgrade）。
- `app/services/search.py` 增加 `search_clauses(model, q)`（分页列表用，包含式 AND）与 `sql_words/order_search_clauses`（单据归一化，PG `translate+regexp_replace`，SQLite 回退）。
- 接入点：`GET /api/clients`、`GET /api/suppliers`（新增 `q` 参数）、商品分页 `/api/inventory/parts`、批量调价搜索、POS 历史两处搜索（单号 / 客户 / 明细）。
- 前端：`PartsView`、`GlobalSearchModal`（商品+客户）、POS 客户选择器全部改为 `filterBySmartSearch` 排序过滤；`ClientsView` 去掉未使用的匹配器导入。
- 新增用例 `tests/test_search.py` 3 项（客户词串+接口、供应商接口、单据三路命中）。

### 2026-11-20 商品搜索：词前缀 + 数字字母切分
- 新增 `app/utils/search_text.py`（归一化/切词）与 `app/services/search.py`（前缀 AND + 排序 + 模糊兜底），`GET /api/parts/search` 改走统一服务。
- `Product.search_words` 新增列，`before_flush` 自动维护；迁移 `b6d4e2f1a9c3` 建列并分批回填。
- 前端 `searchUtils.js` 升级为同规则打分版：`matchSmartSearch` 兼容旧布尔用法，新增 `filterBySmartSearch` 用于排序；POS 搜索改为按分数排序取前 10。
- 验证用例：`co la 35ml → Coca Cola Lata 350ml`；`amor de hi 2008` / `amo delan hi 2008 → Amortiguador Delantero ... Hilux 2008`（有库存优先）。新增 `tests/test_search.py` 7 项。

### 2026-11-19 第三轮：报表 A4、采购/销售汇总、PDF 内嵌预览
- **报表**：`build_summary_pdf` 从 Letter 改为 **A4**，抬头沿用单据规范（公司名一次、缺失占位符不打印）、页脚 `Página x de y`；新增「销售汇总」「采购汇总」两张：KPI 卡片 + 明细表，状态与支付方式转西语标签。
- **导出**：`/api/export/reportes` 的 `format=pdf` 从只允许 summary 扩到 summary / sales / purchases；子报表（orders/sessions）仍只出 Excel。
- **预览**：新增 `ui/PdfPreviewModal.vue`（iframe + Imprimir / Descargar），采购单打印改为「先预览再打印」，报价单列表加「Vista previa」；不再 window.open 后盲打。
- **修复**：报价单 EMPRESA 区块重复公司名、客户首行重复「Cliente:」前缀。

### 2026-11-19 第二轮：对账单 A4 与移动端小票抬头
- **对账单**：客户/供应商对账单从 Letter 横向改为 **A4 横向**，列宽按 782pt 重排；页脚改为 `Página x de y`（两遍渲染的 canvas 子类）；公司块的 RIF / 地址 / 电话为空或占位符时不再打印短横线；客户对账单删掉与「Fecha Emisión」完全重复的「Fecha Entrega」列。
- **移动端小票**：`MobileOrderHistoryView` 抬头改为读取 `/api/settings` 的真实公司名 / RIF / 地址 / 电话 / 邮箱，删掉重复的 TOS ERP 行与硬编码城市；金额统一走 `utils/money.js`；操作员取订单真实 `operator`；Bs 合计优先用订单存储的 `totalBs`。
- **接口**：POS 分页历史补 `operator` / `totalBs`，移动端与桌面补打共用同一份数据口径。

### 2026-11-19 小票与 A4 单据收口
- **小票**：新建 `frontend/src/utils/print/receipt.js` 作为唯一 80mm 渲染器（模型归一 + 转义 + 缺失字段不出行 + 补打 COPIA 标记）；删除 `utils/pos/receipt.js`、`PosView` 的 DOM 打印区与两处不可达预览弹窗，原生 `<button>` 再减。
- **历史补打**：`PosHistoryModal` 新增 80mm 补打动作，不再用 A4 PDF 打热敏纸；接口补 `paymentSplits` / `operator` / `totalBs` 以便还原支付明细。
- **A4**：新增 `app/services/doc_pdf.py`（A4、统一抬头/双方信息/合计/页码），订单、报价单、采购单全部改由它出 PDF；删除 `ProcurementCenterView` 的前端 A4 排版与 `@media print`，改为拉 `/api/purchase-orders/{id}/pdf`。
- **数据**：`PurchaseOrder.bcv_rate` 下单汇率快照（迁移 `e3c9b1d4f2a7`），A4 重打不再随打印日汇率漂移。
- 版面：A4 抬头只保留公司名，RIF / 地址 / 电话 / 邮箱 / 经办人集中到下方「EMPRESA」区块，客户与供应商首行去掉重复前缀，消除抬头重复。
- 测试：新增 `tests/test_purchase_order_pdf.py`；`test_pos_a4_download` 等 11 项 PDF 相关用例通过。

### 2026-11-19 定位表述统一：行业通用
- README、PROJECT_HANDOFF 的产品定位句由「汽配 / FMCG」改为「**行业通用**零售与批发，不绑定具体行业」
- 2026-11-13 条目标题的「汽配通用化」改为「行业通用化」（只换行业词，事实不变）
- ARCHITECTURE 新增决策条款「行业定位：通用，不绑定汽配」；FRONTEND_GUIDELINES 的 `OEM` 提及补注「商品参考编号，历史字段名 `oem`」，交叉参考改为「不绑定具体行业」
- 未改代码：`oem`、`taller_price` 等历史字段名保留
- 同日续：用户可见行业词清零（B 层）——`PartReadView` 图片 alt、对账单 PDF 两处兜底公司名、`SystemSettings.company_name` 默认值、客户导入模板示例公司名，统一改为通用文案（`MI EMPRESA C.A` / `Comercial Ejemplo` / `Imagen del producto`）；无迁移、无接口契约变化

### 2026-11-17 文档一致化
- 文档与代码对齐：迁移改为「25 个 / HEAD `8f2c4a6d9b1e` / BASE `8d4738dec4d2`」；字体文件名改为 `NotoSans-Regular.ttf` / `-Bold.ttf`（原文误写 `NotoSansSC-*`）
- 打印代理改为「新交付包不含独立 PrintAgent.exe、前端 `PRINT_ENABLED=false`」；后端 `printer` 兼容路由仍保留。FMCG 钱包统一表述为「已下线、表保留、`register_routes` 为 `pass`」
- HANDBOOK 踩坑按 A/B/C/D 四组重排（合计 22 条，原文标题写「12 条」）；OPERATIONS 补正 `TOSERP.spec` 检查项并标注 `scripts/get_machine_id.ps1` 缺失
- 根 README 承接技术栈与启动步骤，`docs/README.md` 只做索引（原文「技术栈 → 根 README」原本悬空）

### 2026-11-14 史诗级 UI 重构、废弃模块下线与 E2E 全量修复
- **采购模块重构**：修复补货算法（引入 `min_stock`，修复天量 9997 补货 Bug）；修复前端“一键生成采购单”将售价当进价的致命 Bug；清理采购页废弃的详情抽屉及死代码；隐藏供应商/补货 Tab 下重复的全局过滤栏；移除冗余的大标题。
- **库存模块优化**：统一“商品与库存”下属所有二级 Tab 的样式（统一为独立圆角边框）；移除“部门”、“单位”、“流水”等子组件中重复的冗余大标题；修复部门/单位添加数据时后端报 `Field required` 的接口契约 Bug（后端改用 Pydantic 模型接收 JSON）。
- **废弃功能下线**：FMCG 钱包（Monedero）模块下架。前端清理菜单、路由及组件渲染，后端 `FmcgPlugin.register_routes` 改为 `pass`，数据库表及历史数据原封不动封存保留。
- **E2E 扫雷与修复**：修复了 18 个因 UI 重构导致的 E2E 测试失败。涉及：补充全站缺失的 `data-testid` 属性；修复按钮样式类名变更导致的定位失败；修正状态断言大小写匹配（`received` vs `RECEIVED`）；修正进销存流水表格列索引错位及国际化文案匹配（`SALIDA` vs `Descargar de inventario`）；补回 `transactions` 流水的真实 UI 入口。

### 2026-11-13 收银台重构与 UI 统一
- **POS 重构**：废弃旧版，实现 Excel 极速录入（OEM回车跳行、重复商品拦截）、右侧大图总账、悬浮支付面板（无遮罩、全键盘流、空格自动补齐）。
- **Sidebar 修复**：修复折叠按钮只读报错，改为双箭头样式，折叠时图标完美居中。
- **Gastos 模块**：增加分页器；重写详情抽屉（无遮罩、ESC/点击空白关闭）；新增弹窗对齐 PartsView 尺寸。
- **清理与优化**：移除全局 Toast 颜色误判；清理死代码、Debug 日志与残留原生 alert；修复 Dashboard 横幅冗余。

### 2026-11-13 全站 i18n 补全与行业通用化
- **三语补全**：彻底扫描全站，修复 `localizeTemplate` / `$tv` 未导入报错（Dashboard、PriceAdjust、Inventory 等）；补齐 `phrasebook.js` 缺失的百余条词条（涵盖 POS、库存、客户、交班、报价单等）；动态拼接字符串（如分页 `Mostrando...`、确认按钮 `Confirmar...`）全面接入 `localizeTemplate`。
- **行业通用化**：客户类型移除 `Taller` 选项（三档变两档，老数据兼容保留），显示文案改为 `Servicio`（服务业/Service）；产品示例数据替换为 `ABC-12345`、`Empresa Ejemplo C.A.` 等通用文案，去除行业局限。
- **修复遗漏**：Dashboard 日期基于 `currentLang` 本地化；`pageTitles` 引入 `localize()`，修复报价单页面顶部标题缺失；原生硬编码 `confirm()` 替换为 `localizeTemplate`。

### 2026-11-12 文档瘦身、字体替换与资损排查
- **文档瘦身**：26 个混乱文档收拢为 5 个单一事实源文件（HANDBOOK / ARCHITECTURE / OPERATIONS / LOG / README）。
- **字体替换**：移除存有版权风险的 STHeiti，全面替换为 Noto Sans（SIL OFL 1.1 免费商用），支持中、英、西三语。
- **安全加固**：补充 License 授权防退化测试（开发环境跳过 / 打包环境强校验）。
- **跨方言 SQL**：移除 `func.max` / `func.greatest`，统一改为 `CASE WHEN`，兼容 PG 与 SQLite。
- **金额精度**：修复客户还款、供应商应付累加因 Float 导致的 `1.0000000000000007` 精度丢失，全站核心欠款 SQL 加 `ROUND(..., 2)`。
- **POS 连环雷修复**：修复 F4-F7 焦点崩溃、前端浮点尾巴过长导致的 422 拦截、以及最严重的“挂账串客户名”UI状态覆盖 Bug。

### 2026-11-11（旧记作 v3.1）
表格操作列图标 + Tooltip；审计西语；es-VE：Vuelto / Cerrar Sesión / Nro. Referencia / Punto de Venta
修复：还款提示变红、Gastos 崩溃、vendor chunk 612KB→19KB

### 2026-11-07（后期）
时区链修复（前端 5 处 America/Caracas）；bundle 681KB→203KB；新增 4 组测试；删 10 个 .bak

### 2026-11-07
422 可读化 47 处；迁移链先探针；E2E 端口错位修复；parts 契约收敛；PartsView 1581→1059

### 2026-11-06
三大巨无霸抽 Service；X-Request-Id 幂等；InventoryTransaction 加 part_id + balance_after（回填 20230 条）；移动端扫码改后端搜索

### 2026-11-05
移动端 5 页 Token 统一；ListEndHint；GlobalToast；数据恢复；改密；维护中心；8 个移动端 bug

### 2026-11-04
移动端全屏化；右滑返回；客户 CRM / 商品 CRUD / 交易历史

### 2026-11-03 v4.5.0（BREAKING）
Tostiyk ERP → TOS ERP；DB 改名；SW 缓存 `tos-erp-*`
保留兼容：加密盐、数据目录、PrintAgent.exe、localStorage/IndexedDB
新增：AR/AP 账龄、payment_terms、智能补货、分页跳页
修复：报价转收银 client_id 丢失、defineEmits 白屏、ESC 冒泡、E2E 商品初始化

### 2026-10-31
PageHeader；emoji 清理 233 处；应付账单 + FIFO 反馈；PWA 版本感知；三档定价；条码 EAN-13；placeholder 语法盲区

### 2026-10-30
i18n 9 批次 ~167 处，修 15 bug（3 P0）；后端 i18n ContextVar

### 2026-10-29~30
AR/AP 账龄、FIFO、payment_terms、due_date；菜单洗牌

### 2026-10-26
安全审计 8 端点鉴权；E2E 幂等 upsert；busy_timeout；AUTO_CREATE_TABLES=0；.env 出库；Dashboard 双字段

### 更早
见 `.archive/docs-YYYYMMDD/`

## Flaky
| Spec | 日期 | 状态 |
|---|---|---|
| procurement-receive | 2026-10-27 | retries:1 |
| mobile-app | 2026-10-30 | 已记录 |
| pos-offline | 2026-10-30 | 已记录 |
| pos-quote | 2026-10-30 | 已记录 |

根因：vite 冷编译落在 beforeEach 超时
方向：拆 projects / 用 preview / networkidle
