# ARCHITECTURE — 为什么这么设计

最后核对：2026-12-10（对照 `app/`、`frontend/src/`、`alembic/versions/`）

## 分层

```text
Vue 3 / Vite
    ↓
app/main.py（FastAPI 装配、鉴权中间件、静态 SPA、路由 include）
    ↓
app/routers/*.py（HTTP 入口、权限依赖、请求/响应）
    ↓
app/schemas.py + app/deps.py（Pydantic 契约、Session、当前用户、权限）
    ↓
app/services/*.py（结账、库存、采购收货、还款、PDF、报表、搜索、备份）
    ↓
app/models.py + app/plugins/fmcg/models.py
    ↓
PostgreSQL 16（开发可用 SQLite；SQL 必须跨方言）/ Alembic
```

### 事务提交边界

- HTTP 路由负责提交只属于该请求的业务事务；收银、采购收货、客户回款应在路由完成并提交后统一落审计。
- `app/services/pos_checkout.py`、`app/services/purchase_receive.py`、`app/services/client_repayment.py` 是纯业务事务参与者：不得调用 `session.commit()`。
- 审计日志 `log_action()` 加入当前事务并 `flush()`；镜像只读模式例外：审计写入独立 auth 数据库。
- 幂等记录、初始化配置、运维修复等仍需提交时，应使用清楚命名的入口，不得让普通领域函数隐式提交调用方未提交的改动。
- 新增提交入口必须通过 `tests/test_operational_redlines.py` 的事务红线回归；提交前先确认异常分支是否调用 `rollback()`。
- 其余允许提交的服务入口必须登记在 `EXPLICIT_COMMIT_SERVICE_FUNCTIONS`：
  初始化配置、幂等提交、班次占坑/恢复、汇率独立事务、旧数据修复、工资种子属于明确基础设施入口；普通领域服务不得增加提交。

### 插件装配

- 后端插件：`app/plugins/base.py` + `registry.py`；`app/plugins/__init__.py` 注册 `ProductsPlugin`（内部 code 为 `products`）和 `FmcgPlugin`。
- `app/main.py::bootstrap()` 调用 `plugins.install_models()`，确保 FMCG 模型进入 `SQLModel.metadata`，Alembic autogenerate 不会误判。
- `app/main.py` 末尾调用 `plugins.install_routes(app)`；当前两个插件的 `register_routes()` 都是空实现 / `pass`，实际路由仍由 `app/main.py` 直接 `include_router`。
- 前端清单：`frontend/src/plugins/registry.js`。`core`、`products`（界面名“通用商品”）、`fmcg` 均 `enabled: true`；插件 code 只作内部标识，不代表产品绑定具体行业。
- 产品定位：行业通用零售 / 批发 ERP。界面、示例、导出模板不得出现限定行业的字眼；`Taller` 只作为历史客户类型兼容。

## 数据模型

核心表：`Product`、`InventoryTransaction`、`Order` / `OrderItem`、`HeldOrder`、`CashRegisterSession`、`Client` / `ClientPaymentRecord` / `ClientPaymentAllocation`、`Supplier` / `SupplierPaymentRecord` / `SupplierPaymentAllocation`、`PurchaseOrder`、`QuotationRecord`、`Expense`、`AdminUser` / `StaffUser`、`AuditLog`、`SystemSettings`。

FMCG 表：`fmcg_product_unit`、`fmcg_product_price`、`fmcg_wallet`、`fmcg_wallet_ledger`。钱包两表已下线但保留，见文末。

金额一律 `Numeric/Decimal`，不用 `Float`。前端计算中间态用 `toMoney()` 归一，传给后端前截断到 4 位；后端金额累加 / 扣减在 SQL 层 `ROUND(..., 2)`。

### 商品编码命名约定（2026-12 去汽配化）

项目已从汽配专用转向行业通用，商品编码在**数据库、API、界面**三层统一叫 `code`（中文「编码」）：

- 物理列：`products.code`，唯一索引 `uq_product_code_brand`，普通索引 `ix_products_code`。
- API：响应同时输出 `code` 与历史字段 `oem`（同值）；入参两个 key 都接受（`AliasChoices`）。
- 导入模板：同时接受 `Código / SKU / OEM` 表头，历史 Excel 不会失效。
- **Python 属性仍叫 `Product.oem`**：它已映射到物理列 `code`，改名会波及大量测试与序列化，
  收益低于风险；新代码请优先读写 `code`（API 层）而不是新增 `oem` 依赖。

历史遗留、**有意保留**的汽配痕迹：

- `Product.taller_price`（四档价格中的 `mayor 2`）：客户类型 `Taller` 仍作为历史客户类型兼容，
  内部字段名不动，界面显示「Precio Mayorista 2」。
- `InventoryTransaction.part_oem`：历史审计列，保留。
- API 路径：`/api/products` 为对外正式路径，`/api/parts` 作为历史别名继续可用。
  别名由 `app/main.py::generic_products_path_alias` 中间件在 ASGI 层把 `/api/products*` 改写为 `/api/parts*`，
  路由表、权限矩阵、OpenAPI 与 114 条只读守卫路由不变量均不变；新代码统一写 `/api/products`。

### 公共金额工具

- 后端公共入口：`app/services/money.py`。
- 两位金额使用 `CENT = Decimal("0.01")` 和 `quantize_cent()`。
- 汇率及四位精度字段使用 `RATE_QUANT/MONEY_QUANT` 和对应量化函数。
- 多语言千分位、美元和玻利瓦尔金额显示统一走 `frontend/src/utils/money.js`；报表页不得另建独立金额舍入公式。
- 外部导入和可选字段必须保留“空值返回 None/0”的领域语义，不能让前端格式化工具决定后端有效性。

### 会计与工资格式边界

- `app/services/accounting_format.py` 负责税务 API 的金额、百分比、日期、时间和标志序列化。
- `app/services/payroll_format.py` 负责工资枚举、日期、货币和金额校验；不承载数据库或 PDF。
- 会计税务主流程仍在 `tax_book_service`、`tax_withholding_service` 和 Z 报告服务。
- 工资计算主流程仍在 `payroll_ve`、`payroll_bridge`、`payroll_benefits` 和 `payroll_advances`。

### 会计路由契约

- `app/services/accounting_contract.py` 负责税务档案、账本、代扣和 Z 报告请求模型。
- `app/routers/accounting.py` 保留权限、读取、提交、导入和导出路由。
- 修改请求字段前先同步契约、服务校验和 API 测试。

### 会计 Z 报告路由

- Z 报告终端、列表、手工录入和导入端点位于 `app/routers/accounting_z_reports.py`。
- 主会计路由挂载该子路由，URL 和 OpenAPI 路径保持不变。

### 会计代扣与税务账本路由

- `app/routers/accounting_withholdings.py` 承载代扣列表、录入、导入和外部接入。
- `app/routers/accounting_tax_books.py` 承载税务档案、期间、账本生成/锁版/重出、VAT汇总和导出。
- 主 [accounting.py](/Users/elias/NOVA-POS/app/routers/accounting.py) 只负责组合三个子路由。

### 路由拆分与遍历约束

- FastAPI 0.143 起 `include_router()` 不再扁平化子路由，父 router 只保留 `_IncludedRouter` 占位。
- 权限矩阵、云端镜像白名单、路由审计脚本必须递归 `route.original_router`，不能只遍历一层；否则拆出去的接口会静默退出覆盖或在镜像端 404。
- 新增子路由后跑 `tests/test_permission_endpoint_matrix.py` 和 `tests/test_cloud_mirror.py`；只读守卫路由数仍应为 114。

### 工资路由分域

- `app/routers/payroll_advances.py`：预支登记与作废（现金预支绑 OPEN 班次并写流水）。
- `app/routers/payroll_master_data.py`：薪资档案、法定参数、工资概念（配置期主数据，不参与期间结算事务）。
- `app/routers/payroll_periods.py`：期间列表、创建、明细、审批与重开，以及财务口径的工资成本列表（读模型与 `post_period_cost` 同域）。
- `app/routers/payroll_exports.py`：期间汇总 CSV、银行导出留痕列表与 `bank-txt`。`bank-txt` 是 GET 但写 `PayrollBankExport`，400 分支必须在写留痕之前返回；镜像端按 `/api/payroll/periods/*/bank-txt` 排除。
- `app/routers/payroll_benefits.py`：福利汇总、福利台账与季度 prestaciones。
- `app/routers/payroll_settlements.py`：离职结算预览/创建/确认/付款/逆转/作废；现金付款必须绑定本人 OPEN 班次并写班次流水，确认只改状态。
- `app/routers/payroll_payments.py`：按员工登记付款与逆转。行锁串行化同项付款、幂等键在锁后二次校验、现金付款必须绑定操作员自己的 OPEN 班次；逆转只改状态不删记录，全部逆转后期间回到 APPROVED。
- `app/routers/payroll_payslips.py`：工资条 A4/80mm、发放历史、周期 PDF。
- `app/services/payroll_periods.py`：期间与付款共用的领域逻辑（期间汇总、成本过账、明细序列化、汇率解析），
  路由只做权限和 HTTP 装配。
- 主 `payroll.py` 只做装配：导入 9 个子路由并 `include_router`，不含业务代码。
- 三个模块共用的 `now_label()` / `text()` 在 `app/services/payroll_format.py`；员工解析与档案序列化留在主数据模块，主路由反向导入（与会计子路由同一模式，禁止子路由回导主路由）。

### 收银与采购模块边界

- `app/routers/pos_shifts.py`：开班/交接/点钞/日结/关账（关账先 CAS 占坑再汇总，失败退回 OPEN）。
- `app/routers/pos_shift_reports.py`：班次历史/流水/审计/PDF/关账导出；共享读模型在 `app/services/pos_shift_view.py`（`shift_totals` / `can_read_shift` / `shift_payload`）。
- `app/routers/pos_orders.py`：下单（扣库存、落单、挂账）；算钱在 `app/services/pos_order_calculation.py` 的纯函数 `compute_order_totals()`，路由只做装配与事务。
- `app/routers/pos_refunds.py`：退款（岗位权限 + 管理员密码双红线、现金退款绑当班钱箱、汇率优先原单快照、与幂等同事务）。
- `app/routers/pos_order_history.py`：订单历史（收银全量 + 移动端分页）与明细序列化；数据范围纪律：无 `sales:history_all` 只看本人单，`client_id` 不自动扩大范围，PII 要 `clients:pii`。
- `app/routers/pos_held_orders.py`：挂单池（Detal / Mayor 按 `sale_mode` 隔离），保留销售单位与换算数量快照。
- `app/services/pos_pricing.py` 只放折扣、档位和目录价纯规则，不持久化。
- `app/services/purchase_receiving_math.py` 只放采购明细解析和行总额计算，不更新库存或应付。
- `pos_checkout.py` 保留订单准备、库存和事务逻辑；`purchase_receive.py` 保留加权成本、库存和供应商应付流程。
- 新拆分模块不得自行提交；数据库写入仍由原调用路由和原业务服务提交。

### PP9/HKA80 字段协议

- `app/fiscal/field_codec.py` 是 PP9 与 HKA80 共用的定长字段编码层：负数、有限值、分/毫、小数舍入和溢出。
- 品牌前缀、最大值、税率标记、状态位、串口参数和命令码仍留在各驱动。
- 两个驱动不得复制同一 `_fixed_digits` 实现；新增字段格式先进入共享编解码并补黄金测试。

## 时区三口径

- A 委内瑞拉业务日（VE naive）：`Order.created_at` / `due_date`、`Expense.expense_date`、`AuditLog.created_at`
- B UTC 技术时间：`InventoryTransaction.timestamp`、`PurchaseOrder.created_at`
- C 本地时区：禁止

前端日期显示固定 `America/Caracas`；传给后端始终 `YYYY-MM-DD`。`Expense` 同时保留 `expense_date`（VE 业务日）和 `created_at`（UTC），不可合并。

## 离线同步

IndexedDB + `online` 事件 + `request_id` 幂等。财务交易禁止自动合并；离线队列只负责重放，不负责改写金额。

## 数据库迁移

- 单链 **115 个**迁移；BASE `8d4738dec4d2`（baseline）；HEAD `e7a2b4c6d8f0`
- 历史 revision 不得改名或改编号；只在 head 后追加
- 老库（只有 baseline）：`alembic stamp 8d4738dec4d2`
- 自查：`alembic heads` 必须只有一个 head；数量以 `ls alembic/versions/*.py | wc -l` 为准
- 4.12.0：`d9e0f1a2b3c4` 补 `cash_daily_settlements.created_at` 非空、`cashregistersession.handover_from_id` 外键和两个模型索引；`ab12cd34ef56` 只把旧 `INTERNAL_SALE + PENDING` 孤儿单重置为 `NOT_REQUIRED`，`downgrade` 不回写
- 4.12.3 / 4.12.4：`a1b2c3d4e5f7` 设备身份、`a6b7c8d9e0f1` 内部编码、`c3a1f7b2d9e4` 计数器、`d5e6f7a8b9c0` 15 个数量字段转 `NUMERIC(14,4)`、`e4f5a6b7c8d9` 初始库存修正、`e8b7c6d5a4f3` 店铺 Logo、`c7d8e9f0a1b2` 代扣凭证外部来源幂等索引、`d8e9f0a1b2c3` 删除商品条码、`f9e8d7c6b5a4` 设备别名/换机恢复、`e1d2c3b4a596` 去汽配化 C 阶段 `products.oem` → `code`（含索引改名，可升级/降级）、`b8daafa2ea85` 订单号流水、`d4f1a7c9b2e3` 客户回款作废（红冲）、`c2e4f6a8b9d1` 收银管控模式 `system_settings.cash_control_mode`（simple / strict）
- 4.12.8 及之后：`a9f8e7d6c5b4` auditlog `created_at` 索引（2026-12-19）、`e6f7a8b9c0d1` 订单 `salesperson` 字段（2026-12-20）、`c8e4d2a1f9b7` 客户信用控制 `system_settings.client_credit_control_enabled`（2026-12-21）、`d9f1a2b3c4e5` 热点查询单列索引（2026-12-23）、`e7a2b4c6d8f0` 供应商付款作废 `voided_at` / `voided_by` / `void_reason`（2026-12-23，当前 head）

## 授权

机器指纹 = MachineGuid + 主板 + CPU（不用 MAC），SHA256 前 16 位；RSA-4096 PSS SHA-256。私钥离线保存，公钥随 exe。启动强校验，心跳 30 分钟仅告警；无 License 进入 30 天试用，到期转只读。

## 汇率与税务口径

### BCV 每日锁定

- `daily_exchange_rate` 一天一行（`rate_date + kind` 唯一），`kind=bcv`。
- 当日第一次取到官方值时写入并锁定；之后自动刷新只更新 `reference_rate`，不覆盖锁定值。
- 管理员手工保存覆盖当日行（`source=manual`，记录 `operator`）；切换自动模式不会改写已锁定日。
- `get_effective_rate(session=...)` 优先读当日锁定行；不传 session 时只用进程内缓存，避免测试/后台任务误写生产库。
- 关账、报表、收款默认带出当天锁定值；历史单据保留各自 `bcv_rate` 快照。
- `Sistema → Tasas` 展示当日状态与 `GET /api/settings/bcv-rate/history` 历史表。

### 税务单客户

- `document_kind=FISCAL_INVOICE` 的 POS 订单必须带 `client_id`；`consumidor_final` 仅为旧客户端兼容字段，不再放行。
- `POST /api/fiscal/orders/{id}/invoice` 再校验一次 `client_id` 和客户名不是通用散客，防止历史内部单绕过。
- 前端 `PosClientPicker` 在 fiscal 结账隐藏“Consumidor final”；`FiscalInvoiceView` 对无客户订单只显示只读阻断提示。

### 支付通道

- `payment_splits` 支持 `cashUsd / cashBs / cardPos / biopago / pagoMovil / transfer / zelle / usdt / other`。
- `payment_reference` 对所有电子支付统一选填，不阻塞结账；填写时原样落库。接入支付 API 后可自动回填完整参考号。
- Biopago 收 Bs，进入班次 `system_biopago / actual_biopago` 和 Cierre Z 的 Bs 渠道；不参与 IGTF（IGTF 只对现金美元计征）。
- 税控开票把 Biopago 归入 `card` 支付桶；退款白名单同样接受 `Biopago`。

## 单据与打印

### 80mm 小票

- 唯一渲染器：`frontend/src/utils/print/receipt.js::renderThermalHtml()`
- 结账、历史补打、预览都走同一渲染器；数据先经 `buildReceiptModel()` 归一，缺失字段不出行，用户文本转义
- 固定西语、80mm（可打印区 72mm）、`@page margin: 0`
- 补打统一加 `COPIA / REIMPRESIÓN`
- 离线必须能出票：渲染在前端完成，不依赖后端接口

### A4

- 唯一出单源：`app/services/doc_pdf.py`，固定 A4
- 已接入：销售订单、报价单、采购单、送货单、客户/供应商对账单、关账 ACTA、报表汇总
- 前端只负责通过认证接口拉取 PDF 并用预览组件或窗口显示，不得自绘 A4 表格
- 采购单金额以 `PurchaseOrder.bcv_rate` 下单汇率快照为准

### POS 纸型路由

- **Facturación（税控开票）**：结账只由税控机出法律凭证；成功后本地热敏和 A4 都不再重复出单。历史提示到 `Facturas emitidas` 重打；`Reimprimir` 仍走税控机，不产生本地纸。
- **Presupuestos（Detal / Mayor）**：结账默认按模式出纸——`Detal` 只出 80mm 内部小票，`Mayor` 只出 A4 订单/送货单 PDF；不再自动双出。
- **历史补发**：`Detal` 与 `Mayor` 的历史都保留 `Ver/Imprimir A4` 与 `Ver ticket/Reimprimir` 两种入口，可按需补发任一纸型。
- A4 统一走 `frontend/src/utils/print/orderA4.js::printOrPreviewOrderA4()`：本地 Print Agent 报告 `pdfPrinterReady` 时优先静默打印 PDF；否则桌面壳用隐藏 iframe 打印，浏览器优先复用结账前同步打开的窗口，被拦截则下载 PDF。`previewOnly` 只预览、不触发 Agent。组件内不要再复制 PDF 拉取逻辑。
- 税控切换看 `PosHistoryModal.fiscalCheckout`，不再按 Detal / Mayor 锁定纸型。新增打印入口必须继承这条规则。

### 打印代理（本地，已启用）

- 源码在 `print-agent/`，WebSocket `ws://127.0.0.1:8899`，42 列 CP850 ESC/POS。
- macOS 走 `lp -o raw`；Windows 走 `print-agent/windows/raw-print.ps1`（Winspool RAW），不经过驱动重排。
- 前端开关：`frontend/src/composables/usePrintAgent.js` 的 `PRINT_ENABLED = true`。
- 打印路径：`usePosPrint` 先走代理静默打印；代理未连接或打印失败时 toast 提示，降级 `window.print()` 浏览器打印，离线也能出票。
- **焦点必须归还**：`window.print()` 前要先把隐藏 iframe 聚焦，打印后（含 `print()` 抛错）必须把 `activeElement` 还回打印前的元素。否则焦点留在 iframe 里，收银台 F1/F2/F3 等全局快捷键全部打进 iframe、页面收不到，只有鼠标点一下才恢复（4.11.2 修复，E2E `无打印代理时结账后快捷键仍可用` 盯这条）。
- 自启动脚本：`print-agent/macos/`、`print-agent/windows/`；运行日志 `agent.log`（1 MB 轮转），PID 写 `agent.pid`。
- Windows 安装器构建时会生成并打包 print-agent payload；安装器提供可选安装任务（默认勾选），安装后使用随包 Node 运行时。源码手动部署仍可作为替代方式。
- 后端兼容端点 `app/routers/printer.py` + `app/services/printer.py` 保留，但新代码不要依赖它们。

## 应收、赊账与批发

### 逾期口径

`payment_status != PAID` 且仍有余额，且 `due_date < 业务日（America/Caracas）`；`REFUNDED` 排除。服务 `app/services/receivables.py`，接口 `GET /api/pos/receivables/overdue`（`as_of` 可选）。

POS 顶部 `Vencidos (N)` → `PosReceivablesModal`：按客户聚合逾期金额、最长逾期天数、最早到期、电话、额度，可展开订单明细并 WhatsApp 催款。

- 客户页 `Saldos` 复用同一逾期口径，但按客户聚合：`Vencido` 为未付发票中 `overdue_days > 0` 的金额合计；`Días vencidos` 取该客户最老未付发票的最大逾期天数，不是平均值。`>30 días` / `>60 días` 快捷筛选是严格大于 30 / 60 天；默认按逾期天数降序 → 逾期金额降序 → 总欠款降序。聚合字段来自 `app/services/aging.py` 的 `total_overdue` / `max_overdue_days`，接口 `GET /api/finance/aging-summary?side=ar`（`as_of` 可选）。
- 客户详情每张未付发票显示 `Vence dd/mm/yyyy · Vencida hace N días / Por vencer / Sin fecha de vencimiento`；逾期天数按业务日 `America/Caracas` 计算。

### 收款与翻账

- 客户页（`ClientsView`）三个页签：`Clientes` 档案、`Saldos` 欠款客户 + 账龄、`Cobros` 跨客户收款流水（内嵌 `ReceivablesView`）。侧栏不再单独挂 `Cobros` 入口，旧 `activeTab=receivables` 统一重定向到 `Clientes → Cobros`，不再渲染独立页。
- 翻账接口 `GET /api/clients/movements`：四类流水——开票赊账、下单已付、客户还款、退货冲欠；按客户 / 单号 / 收款号 / 日期 / 方式 / 经手人筛，搜单号时一并带出冲过该单的还款。
- 欠款只认 USD；Bs. 收款按收款当场手输汇率折美元并留痕，不用历史汇率回算。
- 收款弹窗（`ClientRepayModal`）支持分配预览、逐行手改冲哪张单、多收当场退现；还款必须绑定 OPEN 班次。
- 对账不一致（`client.debt` 与订单派生余额不符）时前端当场暴露，不静默取其一。

### 赊账状态

一张单只有 `payment_status` 一个真相：`PAID / PARTIAL / UNPAID`；逾期由 `due_date` + 余额推导，不额外落库状态。结账面板固定 `A cobrar / Recibido / A crédito`，挂账时展示客户额度与到期日；有挂账额按钮为 `Confirmar y Fiar`。

### 批发开单

- 入口：POS 顶部按钮 **`Mayor`**（客户类型内部值仍是 `Mayorista`）→ `WholesaleOrderView`
- 与 POS 共用 `PosCartTable`、`utils/pos/calc` 和 `POST /api/pos/orders`，不另建订单表
- 单据字段：`payment_terms_days`、`delivery_date`、`delivery_address`、`client_ref`
- 到期日：`debt > 0` 时用「单据账期 ?? 客户账期」，按 VE 时间 + N 天
- 收款：批发页 `payment_splits` 全 0，整单进应收；部分收款仍在 POS 结账面板操作
- 送货单 `NOTA DE ENTREGA` 只印数量不印价格，接口 `GET /api/pos/orders/{id}/delivery-note`

## 搜索

一套规则，两处实现：后端 `app/services/search.py` + `app/utils/search_text.py`；前端 `frontend/src/utils/searchUtils.js`。改动必须同步两边。

- 归一化：小写、去重音、标点/连字符转空格；词内按字母段/数字段切开
- 匹配：查询切词后每个词只做前缀匹配，顺序不限；前缀不中退回包含；连写串兜底
- 排序：OEM 编码完全相等 > 整串短语 > 精确词 > 前缀 > 包含；同分有库存优先
- 商品 / 客户 / 供应商 / 单据均已接入；`search_words` 由 `before_flush` 维护
- 分页 + count 用 `search_clauses`；需要排名用 `search_products` / `order_filter...`

## POS 显示命名与日期弹层

- 侧边栏 / 首页入口：`Facturación`
- POS 页面标题：`Detal`（`App.vue::pageTitles.pos` 与 `useI18n.pos.title`）
- POS 批发按钮：`Mayor`；客户类型显示 `Normal` / `Mayorista`（`Normal` 内部值为 `Regular`）
- 退出：`Salir de Detal`；批发退出：`¿Salir de Mayor?`
- 日期组件：`frontend/src/components/ui/BaseDateRange.vue`
  - 面板 `panelZ` 默认 `1000`，高于 `DialogShell` 的遮罩 `z-[200]` / 面板 `z-[201]`
  - Teleport 外层 `pointer-events-none`，日期面板 `pointer-events-auto`，点击外部可穿透到底层按钮
  - `document` capture `pointerdown` 关闭外部点击；`window` capture `keydown` 关闭 Esc，并阻止同一次 Esc 继续关闭外层弹窗
  - 面板带 `data-erp-floating-layer`；`DialogShell.handleInteractOutside` 忽略来自该标记的点击/焦点，避免点日期面板 `X` 时把父弹窗一起关掉

## 客户分类与定价

- 客户类型 UI 两档：`Regular`（显示 `Normal`，零售）/ `Mayorista`（批发）；新建/编辑只提供这两项
- 历史 `Especial` / `Taller` 仅后端兼容，不在 UI 新增；客户列表、POS 头和客户选择器统一显示 `Normal`
- 价格：`Regular → price`；`Mayorista → mayorista_price`（0 回退零售价）；历史 `Especial/Taller → taller_price`（0 回退零售价）
- `taller_price` 可见文案为 `Precio Mayorista 2`，仅保留历史客户/数据兼容；当前没有新建客户类型映射到该档
- `taller_price`、`oem` 是历史字段名，不改；只在可见文案使用通用词

## FMCG 钱包：已下线，数据保留

- 前端 `registry.js` 已无 Monedero 路由；`App.vue` 菜单为注释
- 后端 `FmcgPlugin.register_routes()` 为 `pass`，`/api/fmcg/wallets/*` 不挂载；`app/plugins/fmcg/routers/wallet.py` 保留
- `fmcg_wallet`、`fmcg_wallet_ledger` 两张表、模型和迁移历史完全保留
- 恢复方式：解开 `register_routes` 两行注释 + 恢复前端菜单/组件渲染；无需建表

## 部署

Windows 单机：PyInstaller onedir + NSSM + PostgreSQL 16 + 8000；局域网 4 客户端浏览器访问。详见 `OPERATIONS.md` 和 `deploy-guide.md`。
