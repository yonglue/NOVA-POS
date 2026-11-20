# ARCHITECTURE — 为什么这么设计

最后核对：2026-11-17（对照 app/、alembic/versions/、frontend/src/）

## 分层
Vue → FastAPI main.py → routers/ → deps/schemas → services/ + plugins/ → models.py → PostgreSQL/Alembic
插件：app/plugins/base.py + registry.py；前端 manifest src/plugins/registry.js
挂载方式：main.py 末尾统一 `_plugin_registry.install_routes(app)`，插件自身决定挂哪些路由

## 行业定位：通用，不绑定汽配（2026-11-19）
- TOS ERP 是**行业通用**的零售 / 批发 ERP，不绑定汽配，也不绑定 FMCG；任何行业客户拿到同一套系统应能直接建档使用。
- 界面文案、示例数据、导出模板、帮助文案**不得出现限定某行业的字眼**（`Taller`、`repuesto`、`autopart` 等）。`Taller` 仅作为历史数据值兼容保留，UI 不出现（见「客户分类与定价」）。
- 历史字段名不改（`oem` = 商品参考编号、`taller_price` = 特殊价）：改名要动迁移与前后端契约，收益低；只在可见文案里用通用词。
- 判断标准：新增文案/示例数据先问「换一个行业还成立吗」，不成立就重写。

## 数据模型
核心：Product、InventoryTransaction、Order/OrderItem、HeldOrder、CashRegisterSession、Client/ClientPaymentRecord、Supplier/SupplierPaymentRecord、PurchaseOrder、QuotationRecord、Expense、AdminUser/StaffUser、AuditLog、SystemSettings
FMCG：fmcg_product_unit、fmcg_product_price、fmcg_wallet、fmcg_wallet_ledger（`(ref_type,ref_id)` 幂等；`sum(amount)==balance`）
　　　注：钱包两表**已下线但保留**，见本文末「FMCG 钱包」
金额：Numeric/Decimal，不用 Float

## 时区三口径
- A 委内瑞拉业务 VE naive：Order.created_at/due_date、Expense.expense_date、AuditLog.created_at
- B UTC 技术：InventoryTransaction.timestamp、PurchaseOrder.created_at
- C 本地时区：禁止
前端 `toLocaleDateString('en-CA',{timeZone:'America/Caracas'})`；payload 的 `default_factory` 会覆盖模型默认值，**模型和 payload 两处都要改**
Expense 双字段：expense_date(VE) + created_at(UTC)，不可合并

## 离线同步
IndexedDB + online event + request_id 幂等。财务交易禁止自动合并。

## 数据库迁移
- 单链 **25 个**迁移；BASE `8d4738dec4d2`（baseline）；HEAD `8f2c4a6d9b1e`（add_operator_to_quotationrecord）
- 旧链已删；历史 revision 不得改名或改编号
- 老库（只有 baseline 的库）：`alembic stamp 8d4738dec4d2`
- 自查：`alembic heads` 必须**只有一个** head；数字随代码变，以 `ls alembic/versions/*.py | wc -l` 和 `alembic heads` 为准

## 授权（已签字）
机器指纹 MachineGuid+主板+CPU（不用 MAC）→ SHA256 前 16 位
RSA-4096 PSS SHA-256。私钥离线，公钥随 exe。启动强校验，心跳 30 分钟仅告警

## 单据与打印（2026-11-19）
### 小票（80mm）
- **唯一渲染器**：`frontend/src/utils/print/receipt.js` 的 `renderThermalHtml()`。结账、历史补打、预览都走它，禁止再手写小票 DOM。
- 数据先经 `buildReceiptModel()` 归一：缺失字段不出行，不打印 `0.00` 占位；用户文本必须转义。
- 固定西语（对客单据），不随界面语言切换；纸宽 80mm、可打印区 72mm、`@page margin: 0`。
- 补打统一加 `COPIA / REIMPRESIÓN` 标记；补打入口与原件走同一个渲染器。
- 离线必须能出票：渲染在前端完成，不依赖后端接口。

### A4
- **唯一出单源**：`app/services/doc_pdf.py`，固定 A4；抬头只放公司名，法定信息（RIF/地址/电话/邮箱）只在「EMPRESA」区块出现一次，明细、合计、备注、签名、`Página x de y` 都在这里。
- 已接入：销售订单（`build_order_pdf`）、报价单（`build_quotation_pdf`）、采购单（`build_purchase_order_pdf`，端点 `/api/purchase-orders/{id}/pdf`）。
- 前端不得再自行拼 A4 版式（原 `ProcurementCenterView` 的 `a4-table` 已删除），只负责拉 PDF 并调用浏览器打印。
- 采购单金额以 `PurchaseOrder.bcv_rate`（下单汇率快照）为准，重打不随打印日汇率漂移；快照缺失时单据上标注「No registrada」。
- 客户/供应商对账单为 A4 横向（landscape）独立版式：列多、按客户看账目，页脚统一 `Página x de y`；公司抬头只出现一次，占位符（-/N/A）按空值处理。
- 报表 PDF 走同一套 A4 抬头 + 页码：经营汇总（KPI + Top 商品）、销售汇总、采购汇总（KPI + 明细表），由 `report_export.build_summary_pdf` 生成。

## 应收与送货（2026-11-20）
- **逾期口径**：`payment_status != PAID` 且 `total_usd > paid_amount_usd` 且 `due_date < 业务日`（委内瑞拉）；`REFUNDED` 单排除。服务在 `app/services/receivables.py`，接口 `GET /api/pos/receivables/overdue`（`as_of` 可选）。
- **看板**：POS 顶部 `Vencidos (N)` 入口 → `PosReceivablesModal`：总额/客户数/单据数 + 按客户聚合（最长逾期天数、最早到期、电话、额度），展开看每张单的 `Vence / 逾期 / Abonado / Total / Saldo`，可直接发 WhatsApp 催款（本地号自动补 `58`）。
- **送货单**：`NOTA DE ENTREGA` A4，**只印数量不印价格**（避免成本/售价外泄），带 `CONDICIONES` 与三栏签名（Entregado / Recibido / Fecha）。生成器 `doc_pdf.build_delivery_note_pdf`，接口 `GET /api/pos/orders/{id}/delivery-note`，打印前统一走 `PdfPreviewModal` 预览再打。
- **关账 ACTA（Cierre Z）**：`ACTA DE CIERRE DE CAJA` A4，按 7 个渠道（Efectivo USD/Bs、Pago Móvil、Card POS、Transferencia、Zelle、USDT）列「Sistema / Real / Diferencia」，合计含 Tasa BCV、当日销售、差额合计，备注带盘点说明与授权人，末尾三栏签名。生成器 `doc_pdf.build_shift_close_pdf`，接口 `GET /api/pos/shift-records/{id}/pdf`；理论值统一取自 `GET /api/reports/daily-close`（含 `bcv_rate / total_iva_usd / total_igtf_usd / ticket_count`）。
- **关账渠道口径**：`daily-close` 的 `expected_cash_drawer` 以订单真实拆分为准（`cashUsd / cashBs / cardPos / pagoMovil / transfer / zelle / usdt`）；拆分缺失或全 0 时按 `payment_method` + `paid_at_sale_usd` 兜底；赊销单（`Fiado / Crédito / Abono`）不计入箱，回款只在客户回款段进账。
- **入口位置**：POS 销售历史每行新增送货单按钮；打印不改单据号，重打始终覆盖 `entrega_{order_no}.pdf`。

## 赊账（批发）显示口径（2026-11-20）
- **口径**：一张单只有 `payment_status` 一个真相：`PAID / PARTIAL / UNPAID`，逾期由 `due_date < 今天` 且仍有余额推导，不额外落库状态（避免两套状态打架）。
- **结账面板**：固定三格 `A cobrar / Recibido / A crédito`；挂账时展示客户 `Cupo` 与 `Disponible`、到期日预览（今天+`payment_terms`）；未选客户禁止确认。
- **按钮文案**：有挂账额时显示 `Confirmar y Fiar`，全额收清才是 `Confirmar Cobro`；`Todo a crédito` 一键把各渠道清零。
- **历史列表**：四色徽章 `PAGADO / PARCIAL / SIN PAGO / VENCIDO N días`，并显示 `Abonado / Saldo / Vence` 行。
- **打印**：80mm 小票与 A4 订单在欠款时必打印 `Abonado / Saldo / Plazo N días / Vence / Deuda total`；`Deuda total` 取结账响应里的 `client_debt_after`（历史补打没有该字段则不出行）。
- **接口**：`POST /api/pos/orders` 返回 `payment_status / due_date / payment_terms / client_debt_after`；`GET /api/pos/orders` 补 `due_date / client_id`。

## 批发开单（2026-11-20）
- 入口：POS 顶部 `Mayorista` → `WholesaleOrderView`（全屏覆盖层），与 POS 共用 `PosCartTable`、`utils/pos/calc` 和同一个 `POST /api/pos/orders`；**不另建订单表、不另算价格/税/额度**。
- 单据字段：`payment_terms_days`（单据级账期，覆盖客户档案）、`delivery_date`、`delivery_address`（默认取客户地址、可改）、`client_ref`（客户 PO/单号）。均落 `orders` 表，POS 现结单为 NULL。
- 到期日：`debt > 0` 时用「单据账期 ?? 客户账期」，仍以委内瑞拉时间 + N 天写 `due_date`；POS 现结单行为不变。
- 收款口径：批发页不收款（`payment_splits` 全 0），整单进应收；需要部分收款时仍在 POS 结账面板操作。
- 行级折扣：折扣作用在标价（`base_price`/`packaging_price`）上算单价，`price` 仍是最终成交价，后端只认 `price`；切换单位后折扣重算。
- 送货单：`GET /api/pos/orders/{id}/delivery-note`，批发字段存在时多印 `Entrega` 与 `Ref. cliente`，地址优先 `delivery_address`。

## 搜索（2026-11-20）
- **一套规则，两处实现**：后端 `app/services/search.py` + `app/utils/search_text.py`；前端 `frontend/src/utils/searchUtils.js`。规则必须逐字一致，改动要同步两边。
- **归一化**：小写、去重音（NFKD）、标点/连字符当空格；词内再按「字母段 / 数字段」切开（`350ml → 350 | ml`，`ABC-123 → abc | 123`）。
- **匹配**：查询切词后，每个词只需是某个词的前缀，顺序不限、全部命中；前缀不中退回词内包含，连写串（OEM 尾号/条码）再兜一层。
- **排序**：条码/OEM 完全相等 > 整串短语 > 精确词 > 前缀 > 包含；同分有库存优先。`0` 分即不匹配。
- **索引字段**：`Product.search_words` 由 `before_flush` 事件统一维护（任何写入路径都不会漏），旧数据由迁移 `b6d4e2f1a9c3` 分批回填；默认品牌（GENERAL）和占位分类不进索引，避免噪音词。
- **已接入**：
  - 商品：`GET /api/parts/search`（前缀 + 打分）、商品列表/全局搜索/POS/移动端分页（`search_clauses` 包含式 AND）。
  - 客户 / 供应商：`client.search_words`、`suppliers.search_words`（同一 `before_flush` 维护）；`GET /api/clients?q=`、`GET /api/suppliers?q=` 走 `search_clauses`。
  - 单据：`order_search_clauses` 覆盖单号 / 客户名 / 明细商品名或 OEM，PG 侧用 `translate + regexp_replace` 现算归一化串（不依赖 `unaccent` 扩展），SQLite 退回 `lower + replace`。
- **两套过滤口径**：需要 `count` + 稳定分页的列表用 `search_clauses`（每个词包含式 AND，不排序）；POS/搜索面板/选择框用 `search_products` / `filterBySmartSearch`（前缀 + 打分排序 + 模糊兜底）。

## 打印代理：暂停（唯一结论）
2026-10-28 起停用。当前仓库已无 print-agent 后端代码。
前端开关在 `frontend/src/composables/usePrintAgent.js` → `PRINT_ENABLED = false`；
`usePosPrint.js` 已临时放行浏览器打印，收据走 `window.print()`。
本状态以此为准，不要再提"注释 main.py 注册"。

## 字体：Noto Sans
SIL OFL 1.1（`assets/fonts/OFL.txt`），免费商用、可嵌入 PDF。
实际文件：`assets/fonts/NotoSans-Regular.ttf`、`assets/fonts/NotoSans-Bold.ttf` —— **没有 "SC" 后缀**
引用点：`app/config.py` 的 `FONT_PATH` / `FONT_PATH_BOLD`；`app/services/quotation_pdf.py`
STHeiti 已移除，不得再引入（`node_modules` 里的同名字符串与项目无关）

## 部署
Windows 单机：PyInstaller + NSSM + PG16 + 8000；局域网 4 客户端浏览器
详见 OPERATIONS.md

## 客户分类与定价（2026-11-13 调整）
- **UI 层面**：客户类型下拉框收敛为两档：`Regular`（零售）与 `Mayorista`（批发）。
- **数据兼容**：`Taller` 不在 UI 出现，但前后端仍保留 —— `models.py` 的 `client_type` 为自由字符串（默认 `Regular`，无枚举约束），`frontend/src/utils/pricing.js` 仍有 `if (tier === "Taller")` 分支，展示文案统一渲染为 `Servicio`（服务业）。
- **结论**：新增客户只能选两档；历史 `Taller` 客户按服务业价继续算。要真正删掉 `Taller`，得先迁移存量数据，不要只删前端分支。

## FMCG 钱包（Monedero）：已下线，数据保留
- **决策**：2026-11-14，业务评估后暂停预付费/储值，功能下架（**不是删数据**）
- **前端**：`registry.js` 已无 Monedero 路由；`App.vue` 中的菜单定义是注释
- **后端**：`FmcgPlugin` 仍在 `app/plugins/__init__.py` 注册，但 `register_routes()` 里两行 `include_router` 已注释、方法体为 `pass`，因此 `/api/fmcg/wallets/*` **不挂载**；`app/plugins/fmcg/routers/wallet.py` 文件保留未删
- **数据安全**：`fmcg_wallet`、`fmcg_wallet_ledger` 两张表、`app/plugins/fmcg/models.py` 及 Alembic 迁移历史**完全保留**
- **恢复方式**：解开 `register_routes` 里两行注释 + 恢复前端菜单/组件渲染即可，无需建表
- **注意**：`install_models()` 仍会注册这两张表，autogenerate 不会误判为"待删表"
