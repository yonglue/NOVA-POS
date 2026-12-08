# FISCAL CONTRACT — 税控机接入契约（草案）

最后核对：2026-12-08（v4.12.3：已开票列表按文档 `Reimprimir`，Detal 默认 80mm / Mayor 默认 A4；v4.12.0：UNKNOWN 禁止自动重发、failover 保留 FAILED 记录、号段断层告警；v4.11.3：T1 净额口径、T1+ 支付明细缩放、T2 号段告警、T3 Mock 序号、T4 探测权限）
状态：Draft v5；Mock 正单可运行，HKA80 原始驱动已接入 `FiscalService`（真实开票待机器解锁）

> **4.12.0 实现注记**：Agent 连接错误、超时、机器拒绝等“可能已经出票”的异常统一落 `UNKNOWN` 且 `retryable=false`，禁止自动重试/切机重打；主终端失败切备用终端时新建第二张 `FiscalDocument`，主机 `FAILED` 记录保留并写 `FISCAL_FAILOVER`；终端回传号不等于上一张 +1 时写 `FISCAL_SEQUENCE_GAP`。

> **读法**：§0 是 2026-12-03 定稿的目标口径。下文 §2.1、§2.2、§16、§17 里“结账自动开票 / 收银台勾选待开票”的描述是旧方案，与 §0 冲突时一律以 §0 为准。
>
> **落地状态（2026-12-04）**：前端开票调用已从共享 `PosView` 移到 `FiscalCashierView`，Detal / Mayor 结账不再请求 `/api/fiscal/orders/{id}/invoice`；后端删除 `fiscal_mode_enabled` 对内部单的 400 拦截，并且 `billing_status` 只在 `document_kind=FISCAL_INVOICE` 时落 `PENDING`——内部单结账一律 `NOT_REQUIRED`，要开票走 `/api/fiscal/orders/{id}/request` 人工打标（符合 §0.2）。`invoice_requested` 字段保留但已废弃、不再影响状态。回归见 `tests/test_fiscal_semantics.py` 与 `frontend/e2e/fiscal-entry-boundary.spec.js`。

## 0. 口径变更（2026-12-03 定稿，取代旧描述）

### 0.1 税控票只在 Facturación 出

- **唯一税控出票入口 = Facturación**。启用税控时，Facturación 结账只由税控机出票，本地热敏/A4 都不再重复出单；`Facturas emitidas` 列表提供 `Reimprimir`，重打仍走税控机。**Presupuestos** 下的 Detal（零售）与 Mayor（批发）结账一律**不出税控票**；Detal 默认只出 80mm 内部小票，Mayor 默认只出 A4 订单/送货单 PDF，历史两边都保留两种补发入口。非税控安装没有独立税控入口，Facturación 仍按普通 POS 处理。
- 摘掉 `frontend/src/components/PosView.vue` 里 `isFiscalCheckout` 时自动调 `POST /api/fiscal/orders/{id}/invoice` 的整段逻辑，**不保留“当场开票”开关**。
- 维护中心保留 X 报告、补打（`/api/fiscal/terminals/{id}/report-x`、`/reprint`）作为运维入口，不算销售出票入口。

### 0.2 结账不再自动进待开票队列

- 所有销售结账后 `Order.billing_status` 默认 `NOT_REQUIRED`。
- `PENDING` 机制保留，但只作**“人工要求开票”的标记**：在订单详情/后台手工打标，不再由收银台结账流程产生。
- 事后补开：在 Facturación 按单号拉单、开票，落 `INVOICED_LATER`，`document_kind` 不改写。
- 正单入口（Facturación）成交直接 `INVOICED`。

### 0.3 Detal / Mayor 不计 IGTF

- 既然这两条路径不出 fiscal 票，IGTF 恒为 `0.00`，**不保留开关**。
- 现存代码本就只在 `document_kind=FISCAL` 时按外币现金部分计 3%，与本节一致；改造只需保证结账不再产生 FISCAL 单。
- 提示：SENIAT 的 IGTF 按外币现金收款计征，不看是否开票。系统不计是否需要申报，属会计判断，不是代码问题。

### 0.4 挂单池按模式隔离

| 项 | 口径 |
|---|---|
| 池数量 | 两个，按 `sale_mode` 隔离，互不可见 |
| Detal 池入口 | POS Detal、客户收款页（Cobros）、Facturación |
| Mayor 池入口 | 只有批发界面（`WholesaleOrderView.vue`） |
| 共享范围 | 全店共享，不分终端 / 收银员 / 班次 |
| 取回 | 任意当班收银员可取任意人的挂单；取回即原子占位（ACTIVE → TAKEN），防双收 |
| 取回后 | 完全可改单（增删商品、改数量），价格与库存重新校验 |
| 收款 | 必须一次结清，不允许部分收款后继续挂 |
| 作废 | 任意当班收银员可作废，必须写审计（操作员、时间、单号、金额、明细行数） |
| 跨班次 | 上一班挂的单下一班可见可取 |
| Facturación 结款 | 需收银 + 财政双权限，且必须有开着的钱箱 |
| 结款产物 | `TK-` / `MY-` 单、扣库存、进当前班次；Presupuestos 的 Detal 默认出 80mm 内部小票，Mayor 默认出 A4 订单/送货单 PDF；历史都保留两种补发 |

排除项：客户赊账单（批发挂账已进应收）不进挂单池。

**落地状态（2026-12-04）**：按模式分池、全店共享、跨班可取回已经生效（`HeldOrder.sale_mode` + 按池查询）。以下三项仍是口径、未实现，不要当成已有能力：

- **原子占位**：`HeldOrder` 没有状态列，取回没有 `ACTIVE → TAKEN` 的条件 UPDATE，两人同时取回同一单会都成功（最后提交的覆盖业务）。
- **作废审计**：`DELETE /api/held-orders/{id}` 直接 `session.delete()` + `commit()`，不写 `log_action`。
- **必须一次结清**：后端没有“部分收款后不许继续挂”的约束，只靠前端约束。

## 1. 目标与边界

目标：让 NOVA POS 在不依赖具体税控机品牌的前提下，具备“税控单据”的完整生命周期：

- 税控终端配置与状态
- 发票开具、失败重试、重打
- 贷项单（Nota de Crédito）
- Reporte X / Reporte Z
- 人工回填与降级模式
- 审计、幂等、金额对账

明确不做：

- 不把普通 80mm ESC/POS 小票当税控发票
- 不直接向 SENIAT 实时上送数据
- 不替代现有 80mm 热敏与 A4 单据通道
- 不在没有真机和协议时承诺生产合规
- 不先做全品牌兼容，只留统一适配器

## 2. 核心原则

1. **商业订单与税控单据分离。** `Order` 只负责销售、库存、收款、赊账；税控状态放独立表。
2. **税控合法金额以 Bs 为准。** USD 是参考金额，`bcv_rate` 使用订单成交时快照。
3. **税控单号以机器回传为准。** ERP 不预生成发票号、控制号，不伪造税控号。
4. **人工回填只录入真实外部税控单号。** 不允许系统自行生成一个“看起来像税控号”的编号。
5. **一张订单可以有多次开票尝试，但只能有一张有效税控发票。** 重试是同一税控单据的状态流转，不是新建单据。
6. **金额差异必须显性化。** 税控机返回值与 ERP 标准单据不一致时，记录差异并阻断日结，不静默覆盖。

## 2.1 产品结构

目标结构不是“再做一套税控 POS”，而是“两个入口、一个销售内核、三种单据性质、两种销售模式”。

```text
首页
├── Presupuestos（非正单入口）
│     └── 销售工作区（预选 INTERNAL_SALE）
│           ├── Detal / Mayor
│           ├── 商品 / 购物车 / 定价
│           ├── 收款 / 扣库存 / 班次
│           └── Detal：80mm 内部小票；Mayor：A4 订单/送货单 PDF
│                 └── 订单详情 → 后续补开正单
│
└── Facturación（正单入口）
      └── 同一销售工作区（锁定 FISCAL_INVOICE）
            ├── Detal / Mayor
            ├── 客户 / RIF 校验
            ├── 税控终端预检
            ├── 税基 / IVA / IGTF 预览
            ├── 收款
            └── 税控机开票
                  ├── 成功 → 发票号 / 控制号 + 可选 80mm 副本
                  └── 失败 → 重试 / 待开票 / 管理员回填
```

命名规则：

- 对外菜单名由运营决定，可以叫 `Presupuestos` / `Facturación`，也可以后续改成 `Ventas internas` / `Facturación Fiscal`。
- 菜单名不进入数据模型。底层单据性质固定为 `INTERNAL_SALE` / `FISCAL_INVOICE`，报价仍是独立的 `QuotationRecord`。
- `Presupuestos` 如果同时承载报价和内部销售，必须拆成 `Cotización` / `Venta interna` 两个子页签；不能混在同一张单里。

订单侧新增语义：

| 字段 | 取值 | 说明 |
|---|---|---|
| `Order.document_kind` | `INTERNAL_SALE` / `FISCAL_INVOICE` | 成交时按哪种单据性质完成 |
| `Order.sale_mode` | `DETAL` / `MAYOR` | 复用现有字段 |
| `Order.billing_status` | `NOT_REQUIRED` / `PENDING` / `INVOICED` / `INVOICED_LATER` | 待开票、已开票、后补开票 |
| `FiscalDocument` | 0 或 1 张有效发票 | 发票号、控制号只存在这里 |

`billing_status` 规则（按 §0.2 更新）：

- 所有结账默认 `NOT_REQUIRED`，不进入待开票队列。
- `PENDING` 只作“人工要求开票”标记，在订单详情/后台手工打标，收银台结账流程不再产生。
- 内部单已经补开正单后变为 `INVOICED_LATER`。
- 正单入口（Facturación）成交直接 `INVOICED`。
- 不允许把所有内部单默认塞进待开票队列，否则队列会失去意义。

原则：

- 内部销售后补正单时，`document_kind` 不改写，`billing_status` 变为 `INVOICED_LATER`，避免历史销售被重新归类。
- 内部单和正单共用同一个 `Order`、同一套库存和班次，不生成第二张订单。
- `QUOTE` 不属于 `Order`，不扣库存、不收款，也不进入销售报表。

## 2.2 单据流转

```text
内部销售：
选商品 → 收款 → 扣库存 → Detal 出 80mm 内部小票 / Mayor 出 A4 订单 PDF → Order(INTERNAL_SALE)
    └── 需要正单时：Facturación 按单号拉单 → FiscalDocument → 税控机 → 发票号
          └── 不再收款、不再扣库存、不动 document_kind

正单销售（只在 Facturación 发生）：
选客户/RIF → 选商品 → 税控终端预检 → 税基/IVA/IGTF 预览 → 收款 → 税控机
    ├── 成功 → Order(FISCAL_INVOICE) + FiscalDocument(ISSUED)
    │           └── 可选 80mm「COPIA NO FISCAL」
    └── 失败 → FAILED / UNKNOWN → 重试 / 待开票 / 管理员回填

Detal 结账不含上面的分支：收款 → 扣库存 → 80mm 小票，结束；A4 只能从历史补发。
Mayor 结账不含上面的分支：收款 → 扣库存 → A4 送货单/订单 PDF，结束；80mm 只能从历史补发。
```

Presupuestos 内部单打印规则（Detal / Mayor）：

- 标题只能是 `RECIBO INTERNO` / `DOCUMENTO INTERNO` / `NOTA DE ENTREGA`，不能出现 `FACTURA`。
- 必须有 `NO VÁLIDO COMO FACTURA` 标识。
- 80mm 与 A4 共用同一个 `order_id`，可以使用独立展示前缀，但底层仍关联同一张内部单。
- 后续补开正单时，原内部单不变，只新增税控单据。

## 2.3 三闭环与日期口径

### 库存闭环

- 内部销售和正单销售都只扣一次库存。
- 报价不扣库存。
- 后补正单不再扣库存。
- 退款/退货只回滚一次。

### 销售与资金闭环

- 当日销售 = 内部销售 + 正单销售，按 `Order` 只统计一次。
- 税控发票不生成第二笔收入。
- 后补正单不重复计收入。
- 退款只冲减一次；贷项单关联退款，不在 ERP 再冲一次。
- 报价单独统计，不进销售、不进现金。

### 税控闭环

- 正单成功，或人工回填真实外部单号后，税控单据才闭环。
- 降级模式允许 `PENDING / 待开票`，库存和销售可以先闭环，但必须进入待开票队列。
- Z 报表只做税控累计与 ERP 汇总的对账，不作为第二套销售数据源。

### 日期口径

- `Order.created_at`：销售业务日，用于库存、现金、销售统计。
- `FiscalDocument.fiscal_issued_at`：税控开票日，用于 Libro Fiscal / IVA 台账。
- 退款日、贷项单开票日分开记录。
- 内部单今天卖、明天补正单时，销售计入今天，税控台账计入实际开票日；不能用一个日期打天下。

### 必要报表

- `Ventas del día`：内部销售 + 正单销售合计。
- `Pendientes de factura`：内部销售中 `billing_status=PENDING` 的待开票队列。
- `Libro Fiscal`：只读 `FiscalDocument`，按税控开票日归集。
- `Reporte Z`：税控机累计 vs ERP 汇总，差异单独列出。

## 3. 分层

```text
Vue 3 界面
    ↓
FastAPI /api/fiscal/*
    ↓
FiscalService（标准单据组装、状态机、幂等、审计、对账）
    ↓
FiscalDriver 契约
    ├── MockFiscalDriver（开发/测试）
    ├── ManualFiscalDriver（外部机器出票，人工回填）
    └── VendorFiscalDriver（真机协议适配，后续实现）
```

厂商协议、串口参数、命令字、错误码只存在于 `VendorFiscalDriver`，不得进入 `FiscalService` 或订单业务。

## 4. 数据模型

### 4.1 FiscalTerminal

| 字段 | 说明 |
|---|---|
| `id` | 主键 |
| `code` | 终端编码，唯一 |
| `name` | 显示名称 |
| `driver_key` | `mock` / `manual` / 厂商适配器 key |
| `brand` / `model` | 品牌型号，未知可空 |
| `fiscal_serial` | 机器税控序列号，首次连接后回填 |
| `connection_type` | `serial` / `usb` / `network` / `manual` |
| `connection_config` | JSON：端口、波特率、校验、编码等 |
| `capabilities` | JSON：支持税率、支付类型、贷项、X/Z 等能力 |
| `status` | `UNCONFIGURED / OFFLINE / READY / ERROR / Z_PENDING` |
| `last_status_at` | 最近状态时间 |
| `last_invoice_no` | 最近成功发票号，仅用于展示/对账 |
| `last_z_no` / `last_z_at` | 最近 Z |
| `enabled` / `is_default` | 启用与默认终端 |
| `created_at` / `updated_at` | 时间 |

### 4.2 FiscalDocument

| 字段 | 说明 |
|---|---|
| `id` | 主键 |
| `terminal_id` | 税控终端 |
| `order_id` | 关联商业订单，可空但发票必填 |
| `refund_id` | 贷项单关联退款记录，可空 |
| `parent_document_id` | 贷项单关联原发票 |
| `document_type` | `INVOICE` / `CREDIT_NOTE` |
| `status` | 见状态机 |
| `idempotency_key` | 服务端生成的唯一键 |
| `fiscal_invoice_no` | 机器回传发票号 |
| `fiscal_control_no` | 机器回传控制号 |
| `fiscal_serial` | 开票机器序列号快照 |
| `fiscal_issued_at` | 机器开票时间 |
| `currency` | 固定 `VES` |
| `bcv_rate` | 成交汇率快照 |
| `base_total_bs` / `tax_total_bs` / `igtf_total_bs` | 标准单据汇总 |
| `exempt_total_bs` / `discount_total_bs` | 免税与折扣 |
| `total_bs` / `total_usd_reference` | 税控总额与 USD 参考 |
| `request_payload` | 不可变的标准单据快照 |
| `response_payload` | 机器原始响应，敏感字段脱敏 |
| `error_code` / `error_message` | 失败分类与可读原因 |
| `retryable` | 是否允许直接重试 |
| `attempt_count` | 尝试次数 |
| `manual_entered_by` / `manual_reason` | 人工回填人与原因 |
| `print_count` / `last_printed_at` | 重打次数 |
| `created_at` / `updated_at` | 时间 |

约束：

- `idempotency_key` 唯一。
- 同一 `terminal_id + order_id + document_type=INVOICE` 只允许一张有效发票，不靠用户界面防重。
- `fiscal_invoice_no` 在同一终端内唯一（允许空值）。
- 贷项单必须能追溯到原发票；部分退款允许多张贷项单，按 `refund_id` 区分。

### 4.3 FiscalDocumentLine

| 字段 | 说明 |
|---|---|
| `document_id` | 所属税控单据 |
| `line_no` | 行号 |
| `order_item_id` / `part_id` | 来源，可空 |
| `description` | 打印描述 |
| `quantity` / `unit_price_bs` | 数量与本币单价 |
| `discount_bs` | 行折扣 |
| `tax_code` / `tax_rate` | 税控税率档位与税率 |
| `base_bs` / `tax_bs` / `igtf_bs` / `total_bs` | 行金额 |
| `is_exempt` | 是否免税 |
| `source_line_id` | 贷项单冲回的原行 |

### 4.4 FiscalZReport

| 字段 | 说明 |
|---|---|
| `terminal_id` | 终端 |
| `z_no` | 机器回传 Z 号 |
| `business_date` | 业务日 |
| `shift_id` | 关联班次，可空 |
| `invoice_from` / `invoice_to` | 发票号区间 |
| `invoice_count` | 张数 |
| `gross_bs` / `exempt_bs` / `base_bs` / `tax_bs` / `igtf_bs` / `total_bs` | 税控累计 |
| `erp_total_bs` | ERP 汇总 |
| `diff_bs` / `diff_detail` | 差异与明细 |
| `status` | `ISSUED / FAILED / RECONCILED / DIFF` |
| `raw_response` | 机器原始响应 |
| `closed_by` / `created_at` | 操作人与时间 |

### 4.5 FiscalEvent

记录所有关键动作：连接、状态查询、开票请求、机器响应、失败、重试、重打、人工回填、作废、X、Z。用于审计和问题复盘，不替代 `AuditLog`。

## 5. 标准税控单据

`FiscalService` 只认这一份内部文档，驱动负责翻译成厂商命令。

```text
document_type
terminal / company
client: name, rif, address, special_taxpayer
lines: description, qty, unit_price_bs, discount_bs, tax_code, tax_rate,
       base_bs, tax_bs, igtf_bs, total_bs
tax_summary: [{tax_code, rate, base_bs, tax_bs, exempt_bs}]
payment_summary: [{channel, fiscal_payment_type, amount_bs, amount_usd_ref}]
totals: base, exempt, tax, igtf, discount, total_bs, total_usd_ref, bcv_rate
related: original_invoice_no, original_control_no, refund_reason
```

规则：

- 金额统一用 `Decimal`，禁止 `float` 进入税控计算。
- 先按行计算 Bs，再按税率汇总；最后总额用行合计，不用“总额反推”。
- 税控总额与 ERP 订单总额允许的展示差异为 `0.00`；机器舍入导致的差异单独记录，超过 `0.01 Bs` 进入 `RECONCILIATION_REQUIRED`。
- IGTF 是否独立成行、按哪些支付方式收取，由配置决定，不写死 3%。
- 特殊纳税人代扣 IVA 先作为配置能力；第一版只保留字段和校验，不默认启用。
- 客户 RIF 缺失时，第一版允许“Consumidor Final”，但正式发票是否允许由终端配置决定。

## 6. 状态机

```text
DRAFT
  → QUEUED
  → SENDING
      → ISSUED
      → FAILED
      → UNKNOWN（已发出但未收到确认，必须先查询/人工核对，禁止直接重发）
  → MANUAL_ENTERED（外部机器已出票，人工回填真实单号）
ISSUED → VOIDED
```

约束：

- `UNKNOWN` 是防重复开票的关键状态，不能当成普通失败直接重试。
- 重试只允许 `FAILED + retryable=true`；`UNKNOWN` 必须先做状态查询或人工确认。
- 重打不改变状态，只增加 `print_count` 并写 `FiscalEvent`。
- 作废必须保留原单据，不删除记录。
- 贷项单是独立 `FiscalDocument`，不是把原发票状态改成退款。

## 7. 幂等与防重

- 服务端生成 `idempotency_key`，不由前端传入。
- 发票键：`terminal_code + order_id + INVOICE`。
- 贷项键：`terminal_code + order_id + CREDIT_NOTE + refund_id`。
- 相同键重复请求返回原单据，不再次调用机器。
- 超时后进入 `UNKNOWN`，先查询机器状态；查询不到则要求管理员核对，不允许自动重发。
- 机器回传号是最终真相；ERP 只保存，不参与生成。

## 8. 驱动契约

```text
probe() -> Capabilities
open(config) -> void
get_status() -> TerminalStatus
issue_invoice(document) -> FiscalResult
issue_credit_note(document) -> FiscalResult
void_document(document_ref, reason) -> FiscalResult
reprint(document_ref, copy_label) -> FiscalResult
report_x() -> ReportResult
report_z() -> ReportResult
close() -> void
```

`FiscalResult` 至少包含：

- `success`
- `invoice_no` / `control_no` / `fiscal_serial`
- `issued_at`
- `total_bs` / `tax_bs` / `igtf_bs`
- `raw_response`
- `error_code` / `error_message` / `retryable`
- `capability_warnings`

错误分类固定为：

- `CONNECTION`
- `OFFLINE`
- `NOT_FISCALIZED`
- `PAPER`
- `Z_PENDING`
- `TAX_RATE_UNSUPPORTED`
- `PAYMENT_UNSUPPORTED`
- `DATA_INVALID`
- `TIMEOUT_UNKNOWN`
- `MACHINE_REJECTED`
- `INTERNAL`

## 9. 运行模式

| 模式 | 行为 | 适用 |
|---|---|---|
| `OFF` | 不调用税控，订单按现有流程完成 | 未启用终端 |
| `STRICT` | 税控成功后才允许完成订单 | 有正式税控机的门店 |
| `DEGRADED` | 订单先完成，税控待回填；仅管理员可补录 | 机器故障、协议未通 |
| `SHADOW` | 只生成标准单据和预览，不调用机器 | 开发/演练 |

`DEGRADED` 的人工回填只能录入外部税控机已开出的真实号码，并记录操作人、原因、外部票据照片/备注。它不是“免开票”。

## 10. UI 与入口

入口层 2 个，流程内 5 个，另加 1 个待开票队列。`Facturación` 是同一销售工作区的锁定模式，不是第二套 POS。

1. **Presupuestos**：非正单入口。默认 `INTERNAL_SALE`；Detal 结账默认 80mm 内部小票、Mayor 结账默认 A4 订单 PDF，历史两边都保留两种补发入口；如同时承载报价，内部再分 `Cotización / Venta interna`。
2. **Facturación**：正单入口，也是**全场唯一税控出票入口**（§0.1）。锁定 `FISCAL_INVOICE`，强制客户/RIF、税控终端和税控金额校验。
3. **Sistema → Hardware**：`Impresora Fiscal` 卡片。终端配置、连接状态、测试、X/Z。
4. **销售结算区**：显示单据性质与税控状态。`内部单 / 正单 / 未配置 / 就绪 / 开票中 / 已开票 / 失败 / 待回填`。
5. **订单详情/历史**：显示 `INTERNAL_SALE / FISCAL_INVOICE`、税控发票号、控制号、开票日期、重打、复制标记，以及“补开正单”入口。
6. **退款流程**：生成贷项单，关联原发票，展示冲回的 base/IVA/IGTF。
7. **Cierre / 日结**：Z 状态、发票区间、税控累计、ERP 汇总、差异；Z 未完成时按模式阻断或警告。
8. **Pendientes de factura**：待开票队列，按客户、金额、销售日期、账期筛选，支持补开正单。

默认策略：

- 按你的运营场景，`Presupuestos → Detal` 结账默认只出 80mm、`Mayor` 默认只出 A4；需要另一种纸型或正单时，分别从历史补发 / 去 `Facturación`。
- `Facturación` 入口不允许切内部单。
- 如果会计确认某些销售必须当场开正单，则终端默认单据改为 `FISCAL_INVOICE`，内部单只能作为副本。
- 内部单必须独立标识、独立编号展示、独立台账，不能与 `Factura` 共用模板。

界面文案固定西班牙语；键盘流和现有 POS 操作不能被税控弹窗打断。税控失败以行内状态和单次提示为主，不连续弹窗。

后续再做：Libro Fiscal、终端管理、税率/支付映射配置、管理员人工回填页。

## 11. 配置项

以下全部配置化，不硬编码：

- 默认单据性质：`INTERNAL_SALE` / `FISCAL_INVOICE`
- 税率档位与税控税率代码
- 支付渠道 → 税控支付类型
- IGTF 规则与独立行策略
- 特殊纳税人代扣规则
- 发票系列、抬头附加信息、法律声明
- Z 触发方式与关账闸门
- 终端连接参数、编码、超时、重试次数
- 各终端运行模式
- 是否允许内部单后补正单、谁有权操作
- 是否允许 80mm `COPIA NO FISCAL`

## 12. 分阶段推进

### P0：契约评审（当前）

产出：本文档。确认数据模型、状态机、幂等、运行模式、销售入口、三闭环和第一版范围。不改代码。

### P1A：销售入口与单据语义

- 建立共享 `SalesWorkspace`，合并 Detal / Mayor 为两个模式
- `Order.document_kind`、`Order.billing_status`
- 内部销售 80mm 模板与独立标识
- `Presupuestos` / `Facturación` 两个入口，底层同一内核
- `Pendientes de factura` 队列
- 验收：内部销售扣库存只一次、销售只计一次、报价不扣库存

### P1B：税控内核 + Mock

- 新增 5 张税控表与迁移
- `FiscalService`、`FiscalDriver` 契约、`MockFiscalDriver`
- `/api/fiscal/*` 最小接口
- 终端配置、测试开票、订单税控状态
- 特性开关默认关闭
- 验收：成功、失败、超时 `UNKNOWN`、防重、重打、审计

### P2：业务映射

- 税率分组、支付映射、IGTF、Bs 舍入
- 贷项单
- X/Z 与班次日结对账
- `STRICT / DEGRADED / SHADOW`
- 内部单后补正单：不重复库存、不重复收入、双日期归档
- 验收：标准单据与订单金额零差异；贷项正确冲回；Z 可对账

### P3：人工回填与降级试点

- 管理员回填真实外部税控号
- 失败队列、差异处理
- 验收：断网/断机时业务可继续，但税控状态不伪造

### P4：真机适配

- 拿到机器和协议后新增 `VendorFiscalDriver`
- 能力探测、错误码映射、串口/USB 接入
- 真机验收：状态、发票、失败恢复、重打、贷项、X、Z

## 13. 范围与实施顺序

目标结构：

- Detal / Mayor 共用销售工作区，保留两个模式。
- `Presupuestos` / `Facturación` 两个入口，同一内核。
- 同时支持 `INTERNAL_SALE` 和 `FISCAL_INVOICE`。
- 支持内部单后补正单。

首个可运行切片：

- 先做 **Detal 现结**
- 只做 **单终端**
- 只做 **一个税控税率档位**
- 只做 **现金 Bs / 现金 USD / 卡 / Pago Móvil**
- 只做 **发票 + 重打 + 失败重试 + X/Z**
- 贷项单放 P2；Mayor 赊销、报价单、送货单在 P1A 后逐步并入，不在第一切片同时重构

实施顺序建议：

1. 先定单据语义和共享销售内核，避免两套订单。
2. 再做内部单和待开票队列。
3. 再接税控内核和 Mock。
4. 最后做 Detal/Mayor 的完整 UI 合并和真机适配。

不要同时重构 Detal/Mayor UI、税控内核、打印通道；这三件事一起做，回归面太大。

## 14. 待确认决策

| 决策 | 建议默认 |
|---|---|
| Detal / Mayor 合并为同一销售工作区 | 是，保留两个模式，不做两套订单 |
| `Presupuestos` / `Facturación` 只作为入口名 | 是；底层用 `INTERNAL_SALE` / `FISCAL_INVOICE` |
| `Presupuestos` 是否同时放报价 | 待确认；若放，必须拆 `Cotización / Venta interna` |
| 默认走 80mm 内部单，按需切正单 | 暂按你的场景；但需会计确认法定开票义务 |
| 内部单后补正单 | 是，关联原单，不重复库存/收入 |
| 销售日与税控开票日分开 | 是 |
| 允许 DEGRADED 人工回填 | 是，仅管理员，且只录真实外部单号 |
| Z 并入现有 Cierre | 否，独立税控 Z 再对账 |
| 税率/支付/IGTF 全部配置化 | 是 |
| 超时后自动重发 | 否，先进入 UNKNOWN 核对 |
| 第一个可运行切片只做 Detal | 是 |
| 第一版支持多品牌 | 否，只留适配器 |

## 15. 验收口径

- 现有 `428 passed, 4 skipped` 不得回退。
- 税控关闭时，现有 POS、打印、日结行为零变化。
- 内部销售：扣库存一次、销售计一次、80mm 内部单不出现 `FACTURA`。
- 正单销售：税控成功后才完成法定单据；失败进入 `FAILED / UNKNOWN`，不自动重发。
- 内部单后补正单：不生成第二张订单、不再扣库存、不重复计收入。
- 报价：不扣库存、不收款、不进销售报表。
- 当日销售 = 内部销售 + 正单销售，税控单据不产生第二笔收入。
- 退款只冲减一次；贷项单不重复冲减。
- `Order.created_at` 与 `FiscalDocument.fiscal_issued_at` 分别归档，Libro Fiscal 按开票日归集。
- Mock 驱动下发票、失败、超时、重试、重打、贷项、X/Z 全部可跑通。
- 标准单据金额与订单金额差异 `0.00`。
- 机器返回差异超过 `0.01 Bs` 时，必须产生 `RECONCILIATION_REQUIRED`，不得静默通过。
- 所有税控动作可在 `FiscalEvent` + `AuditLog` 追溯。


## 16. P1A-1 / P1A-2 实现进度（2026-11-28）

已落地：

- `Order.document_kind` / `Order.billing_status` 与迁移。
- `FiscalTerminal` / `FiscalDocument` / `FiscalDocumentLine` / `FiscalZReport` / `FiscalEvent` 五张表。
- `SystemSettings.fiscal_mode_enabled` 总开关，关闭时保持旧菜单与旧行为。
- POS 下单默认 `INTERNAL_SALE + NOT_REQUIRED`；勾选“以后补开正单”后进入 `PENDING`。
- `Presupuestos` 入口（税控模式开启后替代旧 Detal 菜单名）。
- 销售入口合并为单一 `Ventas`：顶栏内切换 `Detal / Mayor`，`pos_mayor` 不再单独占菜单项；购物车有货时禁止切换模式。
- `Facturación` 入口：待开票队列、已开票列表、Mock 补开正单；历史内部单可直接申请补开。
- 80mm 内部单标题与 `NO VÁLIDO COMO FACTURA` 标识；Mock 不冒用 SENIAT 编号。
- 内部单补开后只改 `billing_status`，不改 `document_kind`，不生成第二张订单、不重复扣库存/收入。

## 17. P1B 正单收银台进度（2026-11-28）

> 本节是 2026-11-28 的实现记录，**开票触发方式已被 §0.1 取代**：当时“结账后自动调用 Mock / 真实驱动开票”的做法要在改造中摘掉，改成只在 Facturación 页面内发起。其余条目（RIF 校验、状态机、retry/manual 接口、待开票队列）仍然有效。

已落地：

- `Facturación` 现在是正单收银台：复用同一套销售工作区，锁定 `FISCAL_INVOICE`，顶栏不允许切 Detal/Mayor。
- 客户 RIF：`Order.client_rif`、`FiscalDocument.client_name/client_rif` 快照；已有客户无 RIF 时后端 400，格式按 `J/V/G/E/P-12345678-9` 校验。
- 支付面板显示客户 RIF、税基、IVA、IGTF 的 Bs 预览。
- 结账后自动调用 Mock 税控开票；成功才把发票号/控制号/机器号写入 80mm 副本，并更新 `billing_status`。
- Mock `failed`：单据 `FAILED`、订单保持 `PENDING`，可重试；Mock `timeout`：单据 `UNKNOWN`，禁止自动重发，必须人工核对。
- `POST /api/fiscal/documents/{id}/retry` 仅重试 `FAILED`；`POST /api/fiscal/documents/{id}/manual` 仅管理员回填真实外部发票号/控制号，状态变 `MANUAL_ENTERED`。
- `Facturación` 内“Facturas”抽屉增加 `Incidencias` 页签，可重试/人工登记。
- 迁移 `b7c8d9e0f1a2` 已执行；后端 `428 passed, 4 skipped`，前端 build 与 `ui:check` 通过。

尚未落地：

- 真实厂商驱动、串口/网络协议、控制号/发票号自动回传、终端预检心跳。
- 贷项单、Reporte X/Z、STRICT/DEGRADED/SHADOW 运行模式。
- Facturación 历史不再提供本地 A4/80mm 补打；`Facturas emitidas → Reimprimir` 走税控机，税控号不会进入本地 A4 版式。
- Detal/Mayor 共用同一套购物车/定价组件的深度合并；当前只统一了入口和模式切换，底层仍是两套工作区组件。

## 18. 协议层进度（2026-11-29）

已落地：

- 新增 `docs/FISCAL_PROTOCOLS.md`：HKA80 税控用户手册要点、The Factory HKA Rev 3.6 协议基线、多品牌手册矩阵、真机验收顺序。
- 新增 `app/fiscal/drivers/`：品牌无关的 `FiscalDriver` / `DriverCapabilities` / `TerminalStatus` / `FiscalResult` 契约。
- 新增 `frame.py`：`STX + DATA + ETX + LRC` 帧构造/解析，LRC 覆盖到 ETX；统一处理超时、坏 LRC、前置噪声。
- 新增 `transport.py`：`SerialTransport`，默认按协议手册 `9600, 8, E, 1`，支持后续改用 `8N1`；pyserial 延迟导入。
- 新增 `hka80.py`：`Hka80Codec` + `Hka80Driver` 骨架，已实现 `probe()` / `get_status()`，通过 `ENQ` 读状态；开票/贷项/作废/X/Z 明确抛 `FiscalNotImplementedError`。
- 新增 `tests/test_fiscal_protocol.py`：帧、LRC、状态位、`probe()`、未实现边界、串口默认参数、驱动注册表共 11 个测试通过。
- `requirements-prod.txt` 增加 `pyserial==3.5`。

刻意未做：

- 保留 Mock 开票路径；真实终端通过 `FiscalTerminal.driver_key` 分流，共用同一 `FiscalDocument` 状态机。
- 没有凭 Rev 3.6 直接发开票命令；先等真机 `ENQ/S1/S2` 和测试发票确认。
- 没有把 HKA112 / Dascom 1125 当成 HKA80 的现成命令集；它们只作结构参考。

下一步闸门：

1. 真机 `ENQ` 能稳定返回状态帧。
2. 确认 `8E1` 还是 `8N1`。
3. 用测试模式或最小发票确认 HKA80 的实际开票命令。
4. 再实现 `issue_invoice()`，之后才接贷项、作废、X/Z。

详细协议基线见 `docs/FISCAL_PROTOCOLS.md`。

## 附录 A：双打印机契约（2026-11-29）

场景：门店同时使用一台普通 80mm 热敏机（Xprinter 类，ESC/POS，Windows 队列）与一台税控正单机（RIGAZSA FD-TA55A，串口帧协议）。本节定义两者并存的硬约束。

### A.1 结论

两条通道物理与驱动层完全独立，可以并存：

| 维度 | 普通热敏机（Xprinter） | 税控正单机 |
|---|---|---|
| 通道 | Windows spooler → USB 打印机端口 | 独占打开的 COM 口（pyserial 直接读写） |
| 协议 | ESC/POS，单向 | 自定义帧，一问一答 |
| 状态 | 无（最多读缺纸位） | 有完整状态帧，必须解析 |
| 失败语义 | 打不出来就重打 | 失败可能已产生 fiscal 记录，禁止盲目重发 |
| 法律属性 | 内部联 / 副本 | 唯一合法凭证 |

### A.2 硬约束

**R1 税控机不得注册为 Windows 打印机。**
只装 USB-串口芯片驱动（CH34x / CP210x），结果必须是设备管理器出现 `COMx`，且**不出现在“打印机和扫描仪”列表**。一旦有为它装的打印机驱动，spooler 会占用 USB 设备，COM 口消失——这是两机并存唯一的硬冲突源。

**R2 法定重打只能由税控机出。**
`reprint()` 若税控机支持自身重打/副本，走机器命令；80mm 那张永远是 `COPIA`，不承担法定重打职责。不能因为 80mm 打得快就用它替代法定重打。

**R3 未关单前，纸面不得出现任何 fiscal 号。**
fiscal 发票号、控制号是关单响应才返回的。因此允许的时序只有一种：

```text
预单（无 fiscal 号，纯拣货/内部用）
  → 开单 → 关单 → 收到发票号/控制号
      → 副本（可印号，必须带 COPIA 标记）
```

禁止“先打带号副本再关单”——那个号当时还不存在。

**R4 纸上有字不等于发票成立。**
发票是否成立只由 `FiscalResult.success` 与机器回传号决定。`UNKNOWN` 状态下，80mm 不得印号，`billing_status` 不得推进。

**R5 通道隔离与超时。**
税控串口是独占资源，单进程单写入者，加锁；不得与 spooler 共用重试预算。税控超时（含 `UNKNOWN`）必须立即返回、不阻塞 80mm 作业；80mm 缺纸/离线也不得阻断税控流程。

**R6 不使用税控机的“从机打印口”。**
若 FD-TA55A 存在 passthrough / slave printer 口，不用它驱动热敏机。保持两台物理独立、各一条通道，故障可分段排查。

**R7 端口不写死。**
`connection_config` 记录端口，但必须允许“按 USB 序列号或固定物理口绑定 + 启动时校验”，换口后重新确认。换 USB 口 COM 号会变是常态，不是异常。

**R8 缺纸归属。**
税控机缺纸 = 阻断，进 `FAILED` 或 `UNKNOWN`，不得静默降级为内部单；热敏机缺纸 = 只影响副本，不影响发票成立。

### A.3 纸面文案

| 单据 | 允许出现的字样 | 禁止 |
|---|---|---|
| 税控发票 | `FACTURA`、fiscal 号、控制号、机器序列、RIF | — |
| 80mm 副本 | `COPIA`、`NO VÁLIDA FISCALMENTE`、可含 fiscal 号 | 单独以 `FACTURA` 为标题 |
| 内部单 | `RECIBO INTERNO` / `NOTA DE ENTREGA`、`NO VÁLIDO COMO FACTURA` | 任何 fiscal 号、`FACTURA` |

### A.4 验收清单

1. 税控机只在“端口（COM/LPT）”出现，不在打印机列表；Xprinter 只在打印机列表，不占 COM。
2. 一次正单：80mm 预单无号 → 税控票有号 → 80mm 副本带号且标 `COPIA`。
3. 税控失败：80mm 有纸但 `billing_status` 不变，`Pendientes de factura` 可见。
4. 拔掉税控机：80mm 照常出单，税控侧只报 `OFFLINE`，POS 不冻结。

## 19. 2026-12-05 审计修复后的口径补齐（v4.11.3）

本节把 §5「标准税控单据」里几条原本只写在口径里的规则落成代码后的**实际行为**。凡与本节冲突的旧描述以本节为准。

### 19.1 单据头一律按净额（T1）

内部单部分退款后再补开正单，是最容易自相矛盾的一条路径：订单 `total_usd` 是毛值、支付快照是毛值、而发票必须是退后净额。现在统一处理：

- 行金额来自 `_order_invoice_lines`，按未退数量计，退掉的行不再进税控单。
- `doc.total_bs = (order.total_usd − 已退金额) × bcv_rate`，`total_usd_reference` 同为净额。
- `igtf_total_bs` 按 `net_usd / gross_usd` 等比缩放（IGTF 随货金额走，退掉的部分不含税基）。
- 恒等式必须成立：**base + exempt + tax + igtf = total_bs**。此前只有 total 是净额、base/tax 是毛额，税务台账自己就对不上。

### 19.2 支付明细随净额缩放（T1+）

`_payment_entries` 从订单支付快照拼 `[method_code, amount_bs]`：

1. 先按毛值拼（`cashUsd × rate`、`cashBs`、`card`（Biopago 并入 card 桶）、`pago_movil`）。
2. 若 `paid > total_bs`（典型场景就是部分退款后补开），按 `total_bs / paid` **等比缩放每一笔**。
3. 缩放后的分币差补到最后一笔，保证 `Σ payments == total_bs`，否则 HKA 校验直接拒收（`FISCAL_PAYMENT_MISMATCH`）。

规则：**支付明细永远服从发票总额，不能反过来拿支付合计去改税基**——那是改法定金额。

### 19.3 号段断层只告警、不阻断（T2）

机器回传发票号尾部数字 ≠ 上一张 +1 时，写 `FiscalEvent(event_type="FISCAL_SEQUENCE_GAP")`，payload 带 `previous / current / expected`。

- 不阻断开票：号是机器给的，ERP 无权否认。
- 价值在于**可发现性**：有人在机器上绕过 ERP 直接开票、或漏票，从此留痕。上现场后建议每天扫一眼这条事件。
- 任一边号码解析不出数字时静默跳过，不制造噪音。

### 19.4 Mock 序号单调（T3）

`MOCK-` 序号优先取 `terminal.last_invoice_no` 尾号 +1；取不到时回退为「库里已有最大 `MOCK-` 号 +1」。清表、换终端、重装后都不重号——重号会让「一单只能一张有效发票」的唯一键失去意义。

### 19.5 终端探测权限（T4）

`POST /api/fiscal/terminals/{id}/probe` 从 `pos:access` 收紧到 **`fiscal:manage`**。探测会独占打开串口并向机器发命令（`ENQ`），不属于“查看”，收银员不应能触发。

### 19.6 IGTF 现金门禁与 Bs 现金（2026-12-05 已修）

`POST /api/pos/orders` 在 `document_kind=FISCAL` 时有一道通道一致性门禁：声明现金但拆分里没有对应现金 → 400 `IGTF_CASH_CHANNEL_MISMATCH`。

**修正前**：判据只有 `"cash" in payment_method.lower()`。前端把 Bs 现金映射成 `Cash_Bs`，字符串含 `cash` 且 `cashUsd=0` → 玻利瓦尔现金开税控票被直接打回，与「IGTF 只对 Cash_USD 计征」矛盾。

**修正后**（`app/routers/pos.py`）分两支：

| 声明 | 要求 | 守的是什么 |
|---|---|---|
| 外币现金（`usd` / `divisa` / `dolar`） | 净 `cashUsd > 0` | 声明美元现金、拆分里却没有美元现金 → 想规避 3% IGTF |
| 通用现金（`cash` / `efectivo` / `billete`） | 净 `cashUsd > 0` 或 `cashBs > 0` | 声明现金、实际全是卡/移动支付 |
| 不带 `payment_splits`（旧客户端） | 不跑门禁 | 保持「声明 Cash_USD 即全额现金」的历史口径 |

要点：**门禁只管通道与拆分是否自相矛盾，不管该不该计 IGTF**；计税口径始终只有 `calculate_igtf` 一处（只认 `cashUsd`）。Bs 现金税控票现在能正常结账，IGTF = 0。

回归用例在 `tests/test_audit_fix_group1.py`：Bs 现金放行、USD 现金无美元现金仍拒、通用现金全卡仍拒、旧客户端无拆分仍按全额计。
