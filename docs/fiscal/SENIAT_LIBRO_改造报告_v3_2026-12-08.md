# SENIAT 账本 + Contabilidad/Reportes 拆分 改造报告 v3

- 版本：v3（2026-12-08），替代 v2
- 状态：PR1 数据层、PR2-A 服务骨架、PR3-A 空期/作废/贷项/Z 对账骨架已落地（2026-12-08）；PR3-B 代扣与 PR4 起仍为设计审查稿
- 实施进度：`tax_profile` / `tax_book_run` / `tax_book_entry` / `tax_withholding_record` + 相关字段 + 迁移 `a9b8c7d6e5f4` 已完成；`app/services/tax_book_service.py` 完成期间、快照、锁版、重出、空期、Anuladas 清单、贷项父子标记与 Z 对账闸门；API、UI、导出未做
- 范围：`app/services/tax_books.py`、`app/services/report_center.py`、`app/services/report_export.py`、`app/fiscal/models.py`、`app/models.py`、`app/routers/report_center.py`、`app/routers/report_exports.py`、前端 `ReportsView` / `ReportExportCenter` / 侧栏 / 权限
- v3 重点：修复 v2 的 5 个 P0，补多门店作用域、代扣凭证流程、官方导出闸门、UI 规范与验收口径
- 已确认：D2 三格式全出（PDF + TXT + XML）；D3 IGTF 不设独立账簿、Libro 按官方模板拆分；D5 模块名 `Contabilidad` + 官方页签名；D6 一店一库；D7 店主 + 会计 + 店长；D8 手工 + 导入 + 对接
- 待确认：D1 本店 SPE 身份；D4 作废发票口径（按官方模板）

### v3 相对 v2 的硬修正

| # | v2 问题 | v3 处理 |
|---|---|---|
| 1 | 期间口径写死自然月，与 SPE 双周冲突 | 增加 `tax_profile.period_frequency`，SPE 强制双周 |
| 2 | 销售代扣条件写成“本店 + 客户都是 SPE” | 销售看客户身份；采购看本店身份；两套规则分开 |
| 3 | 只有 `tax_book_entry` 行表，无法保证一期一份 | 增加 `tax_book_run` 头表、版本、锁版、哈希 |
| 4 | 验收公式漏 `exempt_bs` | 改为 `base + exempt + IVA + IGTF = total` |
| 5 | `doc_id` 同时指两类来源，无法约束 | 改为 `source_type + source_id`，加唯一键 |

---

## 一、v3 结论

1. 方向不变：把现在混在 `Reportes` 里的法定账本拆成独立的 `Contabilidad`，经营分析继续留在 `Reportes`。
2. v2 不能直接开工。v3 先修正 5 个会直接影响申报正确性的问题：期间口径、代扣方向、账本锁版模型、免税合计公式、多态来源键。
3. D5 已确认使用 `Contabilidad`，副标题固定 **“Libros de IVA y retenciones”**；页签和导出用官方名称 `Libro de Ventas` / `Libro de Compras` / `Resumen de IVA`，不承诺 Libro Diario / Libro Mayor / Balance General / Estado de Resultados。
4. 本店现状仍是：Libro 只覆盖 `Facturación` 的税控发票；`Detal` / `Mayor` 的无票销售只进 `Reportes`。这是 D3 的既定口径，也是已知合规缺口，软件不修补。
5. 法规结论不替代税务意见。上线前由委内瑞拉税务顾问按 Gaceta 原文和官方模板签字确认。

---

## 二、法规与口径

| 项目 | v3 采用口径 | 落地要求 |
|---|---|---|
| IVA 一般税率 | 16% | 保留现有税率表；8% / 免税档位继续按商品配置 |
| IVA 代扣 | 一般 75%；100%（IVA 未分列、发票不合形式要件、开票方/供应商 RIF 无效） | 销售侧、采购侧分开实现，不得共用一条判断 |
| 代扣义务人 | SPE（含 firma personal 自然人）、国有实体、贵金属买方 | 客户/供应商档案必须有税务身份字段；本店身份单独配置 |
| 代扣文号 | SNAT/2025/000054 | 文档、界面说明、审计记录统一引用，不写 2026/000054 |
| 课税期 | 普通纳税人按月；SPE 双周 | 由 `tax_profile.period_frequency` 决定，不能全局写死自然月 |
| 附加 IVA | 法条存在，费率须由 Decreto 确定；当前无法令依据 | 只预留字段，默认 0，不参与合计；UI 标注“Sin decreto vigente” |
| IGTF | 不设独立账簿；在 Libro de Ventas 按官方模板保留 `Base IGTF` / `% IGTF` / `IGTF` 列或附注，另出 IGTF 汇总 | 行业实现参考：`consultoresjfc.com.ve`、`cachicamo.app`；最终以 SENIAT 官方模板为准 |
| 开票通则 | SNAT/2026/00093 于 2027-04-19 生效 | `invoice_channel` 预留 `FISCAL_MACHINE` / `DIGITAL` / `CONTINGENCY`，未来不因数字发票重构账本表 |

> 法规结论以 `docs/fiscal/LEGAL_COMPLIANCE_VE.md` 和税务顾问签字版为准。本文件只定义软件口径。

---

## 三、现状核查（代码事实）

### 3.1 结构性缺陷

| # | 缺陷 | 位置 | 事实 |
|---|---|---|---|
| S1 | 内部销售单混入 Libro | `app/services/tax_books.py` | `collect_sales_book` 只按 `created_at` + `status in (COMPLETED, REFUNDED)` 过滤，没有 `document_kind` 条件 |
| S2 | RIF 取现值，历史漂移 | `app/services/tax_books.py` | 销售侧读 `Client.rif_or_cedula` 当前值，未优先用 `Order.client_rif` / `FiscalDocument.client_rif` 快照 |
| S3 | Bs 金额是反算的 | `app/services/tax_books.py` | 全部 `usd × order.bcv_rate`；`FiscalDocument` 已有原生 Bs 字段但未使用 |

### 3.2 口径缺失

| # | 缺项 | 事实 |
|---|---|---|
| M1 | 税控发票号 / 控制号 | 账本行只有 `order_no`；`FiscalDocument.fiscal_invoice_no`、`fiscal_control_no`、`fiscal_serial` 未接入 |
| M2 | 免税额 / 不征税分列 | 只有 `base_amount`；`FiscalDocument.exempt_total_bs` 未使用 |
| M3 | IVA 代扣 | `app/` 下没有销售侧/采购侧代扣模型与凭证 |
| M4 | 零业务期声明 | 无 `NO HUBO ACTIVIDAD COMERCIAL` |
| M5 | 作废 / 贷项状态 | 贷项靠 `OrderRefundRecord` 按比例反推，未读 `FiscalDocument.document_type=CREDIT_NOTE / status=VOIDED` |
| M6 | 出口口径 | 现有 `sales_book` 14 列含 4 个 USD 列 + 1 个 IGTF 列；`report_export.py` 汇总键同含 USD |

### 3.3 已确认无需改动

- 时区：`Order.created_at` 存委内瑞拉本地时间；`PurchaseOrder.created_at` 存 UTC，采购账本转本地。两侧“营业日”取值正确。
- 采购账本纳入条件：已收货 + 已登记供应商发票号，符合当前要求。
- 贷项按总额反推 base，保证 `base + IVA + IGTF = total`，保留；但 v3 增加免税后，验收公式改为四项。

---

## 四、数据层

### 4.1 `tax_profile`（纳税人 / 门店税务身份）

v2 缺“本店是不是 SPE、按月还是双周、首期从哪个月开始”的持久配置。v3 新增：

| 字段 | 说明 |
|---|---|
| `id` | 主键 |
| `store_key` | 门店/账套键；单店固定 `default`，多店一店一行 |
| `legal_name` | 法定名称 |
| `rif` | 本店 RIF |
| `taxpayer_type` | `ORDINARY` / `SPE` / `STATE` / `PRECIOUS_METALS` |
| `period_frequency` | `MONTHLY` / `BIWEEKLY`；`SPE` 必须为 `BIWEEKLY` |
| `tax_start_date` | 税务初始化日期；首期取包含该日期的完整期间 |
| `spe_valid_until` | SPE 证明到期日，可空；到期前 30 天提示 |
| `default_aliquot` | 默认 16，允许 8 / 0 |
| `status` | `ACTIVE` / `INACTIVE` |

规则：

- `taxpayer_type=SPE` 时，服务层拒绝 `MONTHLY`，避免配置错期。
- 单店升级时自动建一行，`legal_name` / `rif` 取 `SystemSettings`；`taxpayer_type` / `tax_start_date` 必须由管理员在首次向导确认。
- 未配置 `tax_profile` 时，`Contabilidad` 只显示“配置税务身份”引导，不生成账本。

### 4.2 `tax_book_run`（账本期 / 版本头表）

v2 只有 `tax_book_entry` 行表，无法保证“一期一份、出账即锁”。v3 新增头表：

| 字段 | 说明 |
|---|---|
| `id` | 主键 |
| `tax_profile_id` | 所属税务身份/门店 |
| `book` | `SALES` / `PURCHASES` |
| `period_start` / `period_end` | 期间起止，`America/Caracas` 日历日 |
| `period_label` | `2026-12` / `2026-12-Q1` |
| `period_kind` | `FIRST` / `NORMAL` / `REISSUE` |
| `version` | 从 1 递增；重出 +1 |
| `status` | `DRAFT` / `LOCKED` / `SUPERSEDED` |
| `is_empty` | 该期无业务时为 true，不强行造 entry |
| `status_flag` | `OK` / `NO_HUBO_ACTIVIDAD` / `PERIODO_PREVIO_FALTANTE` |
| `base_bs` / `exempt_bs` / `iva_bs` / `igtf_bs` | 合计 |
| `retencion_bs` | 代扣合计，仅备忘，不冲减 `total_bs` |
| `total_bs` | `base_bs + exempt_bs + iva_bs + igtf_bs` |
| `run_hash` | 头表 + 全部 entry 的规范化哈希 |
| `previous_run_id` | 重出时指向旧版本 |
| `generated_at` / `generated_by` | 生成信息 |
| `locked_at` / `locked_by` | 锁版信息 |
| `notes` | 重出原因、税务顾问意见等 |

约束：

- 唯一键：`(tax_profile_id, book, period_start, period_end, version)`。
- 同一 `(tax_profile_id, book, period_start, period_end)` 只允许一个 `LOCKED` 版本；重出后旧版本改 `SUPERSEDED`，仍可查。
- `LOCKED` 后禁止新增、修改、删除 entry；只能通过重出生成新 `run`。
- `is_empty=true` 时，导出一行 `NO HUBO ACTIVIDAD COMERCIAL`，合计 0；不要求 `doc_id` 非空。

### 4.3 `tax_book_entry`（账本行）

| 字段 | 说明 |
|---|---|
| `id` | 主键 |
| `run_id` | 外键 → `tax_book_run.id`，禁止跨 run 混行 |
| `source_type` | `FISCAL_DOCUMENT` / `PURCHASE_ORDER` |
| `source_id` | 对应来源主键；替代 v2 的单一 `doc_id` |
| `source_order_id` | 销售侧可选，指向 `orders.id`，仅追溯 |
| `doc_no` | 票号；采购侧为供应商发票号 |
| `control_no` | 税控控制号；采购侧可空 |
| `doc_date` | 票面日期 |
| `party_name` / `party_rif` | 交易对方名称与 RIF 快照 |
| `party_rif_source` | `FISCAL` / `ORDER` / `ESTIMATED` |
| `base_bs` / `exempt_bs` / `iva_bs` / `igtf_bs` / `total_bs` | Bs 金额，优先取票面原生值 |
| `aliquot` | 16 / 8 / 0 |
| `retencion_pct` | 0 / 75 / 100 |
| `retencion_bs` | 代扣金额；销售侧=被扣，采购侧=本店代扣 |
| `retencion_role` | `WITHHELD_FROM_US` / `WITHHELD_BY_US` / `NONE` |
| `additional_iva_pct` / `additional_iva_bs` | 附加 IVA，默认 0；当前不参与合计 |
| `bcv_rate_audit` | 交易当日 BCV 汇率，仅审计，不出现在 Libro |
| `is_voided` / `void_reason` | 作废标记与原因 |
| `row_flags` | JSON：`RIF_ESTIMADO` / `AMOUNT_DERIVED` / `MISSING_CONTROL_NO` 等 |
| `created_at` | 写入时间 |

约束：

- 唯一键：`(run_id, source_type, source_id)`；同一 run 内一张来源单据只出现一次。
- `total_bs = base_bs + exempt_bs + iva_bs + igtf_bs`，服务层写入前校验，分差 0.00。
- `retencion_bs` 是独立备忘列，不进入 `total_bs`；销售侧表示“被客户扣”，采购侧表示“本店扣供应商”。
- `LOCKED` 后数据库层禁止 `UPDATE` / `DELETE`；应用层只读，测试必须覆盖直接写库被拒。

### 4.4 `tax_withholding_record`（代扣凭证，P1/P2）

只加字段不够，代扣必须有凭证链路。v3 增加：

| 字段 | 说明 |
|---|---|
| `id` | 主键 |
| `direction` | `SALES`（客户扣本店）/ `PURCHASES`（本店扣供应商） |
| `source_type` / `source_id` | 对应发票或采购单 |
| `agent_rif` / `agent_name` | 代扣主体 |
| `subject_rif` / `subject_name` | 被扣主体 |
| `base_bs` / `iva_bs` | 税基与税额 |
| `retencion_pct` / `retencion_bs` | 比例与金额 |
| `certificate_no` | 预扣凭证号；按 SNAT/2026/00093 预留 14 位格式 |
| `certificate_date` | 凭证日期 |
| `period_start` / `period_end` | 归属期间 |
| `source_channel` | `MANUAL` / `IMPORT` / `INTEGRATION` |
| `external_id` | 外部系统凭证 ID；手工/导入为空 |
| `status` | `PENDING` / `RECEIVED` / `ISSUED` / `VOID` |
| `attachment_path` | 凭证 PDF/图片，可空 |
| `created_by` / `created_at` | 审计 |

规则：

- 销售侧：客户是代扣主体时，`direction=SALES`，本店是 `subject`；凭证由客户给本店。
- 采购侧：本店是代扣主体时，`direction=PURCHASES`，供应商是 `subject`；凭证由本店开给供应商。
- 一张发票最多一条有效凭证；重复凭证进异常清单。
- 对接通道必须幂等：以 `certificate_no` + `agent_rif` + `subject_rif` 去重，重复推送不得覆盖人工/导入记录。
- 手工、Excel/CSV、外部系统三种来源共用同一张表；`source_channel` 只表示入口，不改变金额口径。
- 没有凭证的代扣行允许存在，但 `Libro` 行标 `MISSING_WITHHOLDING_CERT`，锁版前必须处理或由管理员留原因。

### 4.5 现有表补充字段

| 表 | 新增字段 | 说明 |
|---|---|---|
| `Client` | `tax_agent_type` | `NONE` / `SPE` / `STATE` / `PRECIOUS_METALS`；用于销售侧判断 |
| `Client` | `spe_valid_until` | SPE 证明到期日，可空 |
| `FiscalDocument` | `client_tax_agent_type` | 开票时客户身份快照 |
| `FiscalDocument` | `retencion_pct` / `retencion_iva_bs` / `retencion_certificate_no` | 销售侧被扣 |
| `FiscalDocument` | `additional_iva_pct` / `additional_iva_bs` | 默认 0，不参与合计 |
| `FiscalDocument` | `invoice_channel` | `FISCAL_MACHINE` / `DIGITAL` / `CONTINGENCY`，默认 `FISCAL_MACHINE` |
| `PurchaseOrder` | `supplier_name_snapshot` / `supplier_rif_snapshot` / `supplier_rif_source` | 采购侧快照 |
| `PurchaseOrder` | `retencion_pct` / `retencion_iva_bs` / `retencion_certificate_no` | 本店代扣供应商 |
| `PurchaseOrder` | `additional_iva_pct` / `additional_iva_bs` | 默认 0，不参与合计 |
| `Order` | `client_rif` | 已存在；本次只做历史回填与优先级使用，不重复加列 |

`Order.client_rif` 已存在于 `app/models.py`，v2 写成“新增”不准确；v3 明确为“回填 + 读取优先级”。

---

## 五、服务层规则

### 5.1 期间生成

- `MONTHLY`：`period_start` = 当月 1 日，`period_end` = 当月最后一日。
- `BIWEEKLY`：1–15 日、16 日–月末。
- 首期：取包含 `tax_profile.tax_start_date` 的完整期间；首期前的税控票纳入，缺记录标 `PERIODO_PREVIO_FALTANTE`。
- 期号连续递增；缺期不自动补空期，必须由管理员确认后生成 `NO_HUBO_ACTIVIDAD`。
- 时区固定 `America/Caracas`，不跟随设备时区。

### 5.2 销售账本数据源

- 主表改为 `FiscalDocument`：
  - 纳入 `document_type=INVOICE`、`document_type=CREDIT_NOTE`。
  - 排除 `DRAFT`、`FAILED`。
  - `VOIDED` 单不进入合计，进入内部“Anuladas”清单；是否在官方 Libro 附注由税务顾问确认。
- `join Order` 只用于成本、渠道、IGTF 归属，不用 `Order` 金额覆盖票面金额。
- `document_kind='INTERNAL_SALE'` 一律不入账；没有 `FiscalDocument` 的销售单整单不入，输出内部“未开票清单”。
- 同一笔 `Facturación` 销售在 `Reportes` 只占一行；`Contabilidad` 只读 `FiscalDocument`，不得“票 + 单”重复计。

### 5.3 采购账本数据源

- 纳入条件：`PurchaseOrder.status=RECEIVED` 且 `supplier_invoice_no` 非空。
- `supplier_name_snapshot` / `supplier_rif_snapshot` 优先；缺失时回退 `Supplier` 现值，标 `RIF_ESTIMADO`。
- 采购侧代扣由本店作为 SPE/国有/贵金属买方时产生；不是供应商身份决定。

### 5.4 快照与金额优先级

RIF / 名称回退链：

1. `FiscalDocument.client_rif` / `client_name`
2. `Order.client_rif` / `client_name`
3. `Client.rif_or_cedula` / `name`（标 `RIF_ESTIMADO`）

金额优先级：

1. `FiscalDocument.base_total_bs` / `tax_total_bs` / `igtf_total_bs` / `exempt_total_bs` / `total_bs`
2. 原生值为 0 或缺失时，才用 `Order` 的 USD × `bcv_rate` 反算，标 `AMOUNT_DERIVED`
3. 反算行在锁版前必须进入“待核对”清单；不能静默当原生值

### 5.5 代扣规则（销售 / 采购分开）

**销售侧（客户扣本店）**

- 客户 `tax_agent_type` 为 `SPE` / `STATE` / `PRECIOUS_METALS`，且 RIF 有效 → 75%。
- 票面 IVA 未分列、缺控制号、本店 RIF 无效或发票不合形式要件 → 100%。
- 其他 → 0%。
- `retencion_bs = iva_bs × pct / 100`，四舍五入 2 位。
- `total_bs` 不扣减代扣；`retencion_bs` 只做 Libro 的“IVA retenido”列和应收核对。

**采购侧（本店扣供应商）**

- 本店 `tax_profile.taxpayer_type` 为 `SPE` / `STATE` / `PRECIOUS_METALS` → 75%。
- 供应商发票 IVA 未分列、发票不合形式要件、供应商无有效 RIF → 100%。
- 其他 → 0%。
- `retencion_bs = iva_bs × pct / 100`；采购成本不因代扣减少，代扣只影响应付/付款。

**禁止**

- 不得用“本店是 SPE 且客户是 SPE”作为销售侧唯一条件。
- 不得把销售侧和采购侧的 100% 条件混成一条。
- 不得把 `retencion_bs` 从 `total_bs` 中扣掉。

### 5.6 免税、空期、作废

- `aliquot=0` 且属于免税/不征税的金额进 `exempt_bs`，不并入 `base_bs`。
- 空期：`tax_book_run.is_empty=true`，`status_flag=NO_HUBO_ACTIVIDAD`；导出时输出一行，金额 0。
- 作废：D4 未锁定前，暂按“不进入合计”实现；内部 `Anuladas` 清单保留票号、控制号、原因。最终导出口径等官方模板/税务顾问确认后再冻结。
- 贷项：`CREDIT_NOTE` 以负数行进入，`source_type=FISCAL_DOCUMENT`，必须能追溯到原发票。

### 5.7 锁版与重出

1. 生成 `DRAFT` run，允许重新计算。
2. 管理员核对“未开票清单 / 金额反算清单 / 缺凭证清单”。
3. 执行 `LOCK`：写 `locked_at`、`locked_by`、`run_hash`；entry 只读。
4. 需要更正：生成 `REISSUE` run，`version+1`，`previous_run_id` 指向旧 run；旧 run 改 `SUPERSEDED`，仍可查。
5. 重出必须填原因；审计日志记录旧版本、新版本、操作人、原因。
6. 不允许直接改 `LOCKED` run 的任何金额、RIF、票号、期间。

### 5.8 三方对账

| 数据源 | 覆盖范围 | 用途 |
|---|---|---|
| POS 收银汇总 | 三台全部 | 经营真相、报税参考 |
| 税控机 Z 报告 | 仅 Facturación | 与 Libro 逐期核对 |
| Libro de Ventas | 仅税控发票 | 申报与归档 |

对账输出至少包含：

- `pos_total_bs`：三台全部销售合计。
- `z_total_bs`：Z 报告同期间合计。
- `libro_total_bs`：Libro 合计。
- `uninvoiced_bs = pos_total_bs - libro_total_bs`：D3 差额。
- `z_diff_bs = libro_total_bs - z_total_bs`：必须为 0.00；不为 0 时禁止锁版，除非管理员留原因并升级为异常。

“合计”必须明确是含 IVA/IGTF 的总额还是 base；v3 默认对账用**含 IVA/IGTF 的票面总额**，并在页面显示拆分。若官方 Z 口径不同，以 Z 报告字段为准做映射，不直接改账本金额。

---

## 六、导出层

### 6.1 `libro_oficial`

新增导出，与经营报表并存：

- 只有 Bs，无 USD 列、无辅助列。
- 输出三件套：PDF（归档）、TXT、XML（申报/导入）；三者字段同源，不能各算一套。
- IGTF 不设独立 Libro。Libro de Ventas 按官方模板保留 `Base IGTF`、`% IGTF`、`IGTF` 列；若官方模板不含这些列，放进附注或单独汇总，不混进 IVA base。
- 列序（工作版，落地前必须用官方附录逐列对齐）：
  `Fecha`、`RIF`、`Razón social`、`N° factura`、`N° control`、`Total incl. IVA`、`Ventas exentas`、`Base imponible`、`Alícuota`、`IVA`、`Base IGTF`、`% IGTF`、`IGTF`、`Retención %`、`Retención Bs`。
- 末行合计；空期行；页眉带 RIF、期间、版本；页脚带页码与生成时间。
- PDF 用于归档；TXT / XML 用于官方申报或导入；Excel 仅内部核对副本。
- 如果官方模板要求列序不同，以官方样例为准；`Base IGTF` / `% IGTF` / `IGTF` 是否出现、出现在哪一列，PR2 前锁定。

### 6.2 旧报表兼容

- `sales_book` / `purchases_book` / `vat_summary` 从 `Reportes` 菜单移除，但 API 保留一个版本，标 `Deprecated`，避免外部自动化立即断。
- 旧页面如果要保留，移到 `Contabilidad` 的“Vista interna”页签，不要同时留在 `Reportes`。
- 新增 `libro_oficial` 导出；旧 `sales_book` 导出不删除，继续服务内部经营分析。

---

## 七、模块与 UI

### 7.1 边界

| | Contabilidad | Reportes |
|---|---|---|
| 受众 | SENIAT、审计、银行、大客户 | 老板、店长、会计自查 |
| 内容 | Libro de Ventas、Libro de Compras、Resumen de IVA、对账 | 销售汇总、采购汇总、库存、客户、供应商、现金、费用、审计日志 |
| 生成方式 | 按课税期生成，一期一份 | 任意起止区间，随时重算 |
| 可变性 | 出账即锁，只能重出留版本 | 随时重算，无历史概念 |
| 币种 | 只有 Bs | USD + Bs |
| 筛选 / 分页 | 禁止自由筛选；按期间 | 自由 |
| 权限 | `accounting:view` / `accounting:manage` / `accounting:reissue` / `accounting:export` | 按原权限 |

### 7.2 导航

- 侧栏新增 **`Contabilidad`**，副标题固定 `Libros de IVA y retenciones`；页签和导出用官方名称 `Libro de Ventas` / `Libro de Compras` / `Resumen de IVA`。
- 放在 `core` 分组，`Reportes` 之后；图标用 `BookOpenCheck` / `LibraryBig`，在 `Sidebar` 的 `ICON_MAP` 注册。
- `Reportes` 保留，去掉 `sales_book` / `purchases_book` / `vat_summary` 三个 section。
- 桌面端入口；移动端不占底部主 tab，必要时放“Más”只读入口。

### 7.3 页面结构

**Contabilidad 首页**

- 顶部：标题、`tax_profile` 摘要（RIF / 纳税人类型 / 期间频率）、状态徽标。
- 期间选择器：按月或双周，不用自由日期范围。
- 三个页签：`Libro de Ventas` / `Libro de Compras` / `Resumen de IVA`。
- 操作：`Generar` / `Bloquear` / `Reemitir` / `Exportar`。
- 汇总卡：Base、Exentas、IVA、IGTF、Retención、Total，全部 Bs。
- 表格：`BaseTable`，金额右对齐、`tabular-nums`；如需横向滚动并固定首列，首列用 `RIF` / `Razón social` 身份列，不把 `Fecha` 设为 sticky 列。
- 空期：显示 `NO HUBO ACTIVIDAD COMERCIAL` 状态行，合计 0；不要用空白 `EmptyState` 代替。
- 锁版后：显示 `Bloqueado` 徽标、版本号、锁版人/时间；编辑按钮禁用，只留 `Reemitir`。
- 重出弹窗：旧版本、新版本、原因必填；用 `DialogShell`，不要手写遮罩。

**Reportes**

- 保留自由日期范围、分页、多币种。
- 销售汇总顶部常驻说明：`Incluye ventas sin factura: Bs X`，用 `bg-warning/10`；不要用自定义琥珀色。
- 与 Libro 的差额可点击跳转到对账说明。

### 7.4 权限

新增权限码，加入 `ALL_PERMISSIONS`、`SECTION_PERMISSIONS`、`actor_allowed`、`usePermissions`、`registry.js`：

- `accounting:view`：查看账本、汇总、对账。
- `accounting:manage`：生成、锁版。
- `accounting:reissue`：重出；可与 `accounting:manage` 分权。
- `accounting:export`：导出 PDF/TXT/XML/Excel。

规则：

- 不按 `role == "accountant"` 硬编码；角色只是权限集合的默认模板。
- `super_admin`（店主）默认拥有全部。
- `manager`（店长）默认 `accounting:view` + `accounting:manage` + `accounting:reissue` + `accounting:export`；D7 已确认店长可锁版/重出。
- 会计账号用 `StaffUser` + 同一组权限，按人授权、按人收回；不新增角色枚举。
- `cashier` 默认无 `Contabilidad` 权限。
- 锁版/重出必须写审计日志；`audit:view` 仍只给超级管理员，会计只看“账本操作记录”，不看完整审计日志。

### 7.5 UI 规范核对

已核对 `docs/FRONTEND_GUIDELINES.md`（2026-12-02 版）。落地必须满足：

- 只用语义 token：`bg-page`、`bg-surface`、`text-primary`、`text-secondary`、`border-line`、`bg-accent/10`、`bg-warning/10`。
- 禁止 `bg-white`、`text-black`、`bg-gray-*`、`dark:*`、`bg-*-soft`（`wholesale-soft` 例外）。
- 表格统一 `BaseTable`；嵌在卡片里用 `embedded`；数字右对齐、等宽、`tabular-nums`。
- 按钮统一 `BaseButton` / `AppButton`；弹窗统一 `DialogShell` / `BaseModal`；选择器统一 `BaseSelect`；空状态统一 `EmptyState`。
- 金额用 `formatBs()` / `formatBsAmount()` / `formatPercent()`；模板不再拼 `Bs.`；输入用 `parseMoneyInput()`，不用 `type=number`。
- 日期用 `utils/date.js`，固定 `America/Caracas`；不直接渲染 ISO 串。
- 西语按 es-VE：`Libro de Ventas`、`Libro de Compras`、`Resumen de IVA`、`Retención`、`Comprobante de retención`；人称 `usted`，句首只大写第一个词。
- 新增文案进 `locales/phrasebook.js`，三语齐（es + zh + en）；`NO HUBO ACTIVIDAD COMERCIAL` 保留西语原文。
- 新组件放 `components/` 对应目录；不在页面里重复写按钮、输入框、弹层结构。
- 关键 testid：`accounting-period-select`、`accounting-book-tab-sales`、`accounting-book-tab-purchases`、`accounting-book-tab-vat`、`accounting-generate-btn`、`accounting-lock-btn`、`accounting-reissue-btn`、`accounting-export-btn`、`accounting-status-badge`。
- 构建前跑 `npm run ui:check`，必须不新增告警；`npm run build` 必须过。

---

## 八、迁移策略

1. 新增表：`tax_profile`、`tax_book_run`、`tax_book_entry`、`tax_withholding_record`。
2. 新增列一律 nullable + 服务端默认值；SQLite 与 PostgreSQL 均可跑，不重建表。
3. 首次升级向导：管理员确认 `taxpayer_type`、`period_frequency`、`tax_start_date`、`SPE` 到期日；未确认前不生成账本。
4. 历史账本不回写、不重算；`tax_book_run` 默认从升级后第一个完整期间开始。
5. 一次性“回填历史”开关：只允许执行一次，按期间生成 `REISSUE` 或 `FIRST` run，留审计日志；执行前备份。
6. `Order.client_rif` 历史回填用 `Client` 当前值，标 `RIF_ESTIMADO`；逐户对账确认。
7. `PurchaseOrder` 供应商快照回填用 `Supplier` 当前值，标 `RIF_ESTIMADO`。
8. 多门店：D6 已确认 **一店一库**；`tax_profile.store_key` 固定 `default`，账本表不强制 `store_id`。如果未来改为单库多店，另立项目迁移，不在本次偷偷加作用域。

---

## 九、验收标准

| # | 项 | 判据 |
|---|---|---|
| 1 | 内部单隔离 | `INTERNAL_SALE` 在 Libro 行数为 0；`FISCAL_INVOICE` 正常入账 |
| 2 | RIF 快照 | 开票后改客户 RIF，重出历史账本 RIF 不变 |
| 3 | 金额一致 | 每行 `base + exempt + IVA + IGTF = total`，分差 0.00 |
| 4 | 销售代扣 | 客户 SPE 75%、缺控制号/IVA 未分列 100%、普通客户 0%，三条用例各一 |
| 5 | 采购代扣 | 本店 SPE 75%、供应商无有效 RIF 100%、普通供应商 0%，三条用例各一 |
| 6 | 代扣不冲收入 | `total_bs` 不因 `retencion_bs` 减少；应收/应付按代扣后金额单独核对 |
| 7 | 空期 | 空期 `is_empty=true`，导出一行 `NO HUBO ACTIVIDAD COMERCIAL`，合计 0 |
| 8 | 锁版 | 锁版后直接改订单/写库，账本数字不变；重出产生新版本，旧版本可查 |
| 9 | Z 对账 | 取一期，`libro_total_bs - z_total_bs = 0.00`；不为 0 时禁止锁版 |
| 10 | 口径分离 | Reportes 默认三台总额并标注 `Incluye ventas sin factura: Bs X`；`Contabilidad` 只显示税控发票额 |
| 11 | 多店隔离 | 两个 `tax_profile` 的期间、版本、合计不串 |
| 12 | 导出 | 官方模板 golden sample 列序、合计、页眉页脚一致；PDF/Excel 可打开 |
| 13 | 回归 | SQLite / PostgreSQL 全量测试通过；前端 `ui:check` / `build` 通过；POS 开单结账不受影响 |
| 14 | 作废 | 未定稿前 `VOIDED` 不进合计；`Anuladas` 清单能查到票号、控制号、原因；官方模板到了只改导出口径 |
| 15 | 锁版权限 | 店主/店长/会计可锁版/重出，`cashier` 被拒；每次锁版/重出都有操作记录 |
| 16 | 代扣凭证 | 手工、CSV、对接三种入口都能落库；同一凭证重复导入/推送不产生第二条有效记录 |

---

## 十、明确不做

1. 附加 IVA（5%–25%）不计算，只留字段，默认 0，UI 注明“Sin decreto vigente”。
2. 历史已出账期不重算。
3. 不改 POS 结账、库存、税额逻辑。
4. 账本内不出现美元列。
5. 不给 Detal / Mayor 加开票入口（属业务流程改造，不在本次范围）。
6. 不做 Libro Diario / Libro Mayor / Balance General / Estado de Resultados；`Contabilidad` 不是完整会计。

---

## 十一、风险清单

| 风险 | 影响 | 处置 |
|---|---|---|
| 本店 SPE 身份未确认 | 期间频率、采购代扣全错 | 首次向导强制确认；`tax_profile` 未配置不生成账本 |
| 销售/采购代扣方向搞反 | 申报错、应收应付错 | 两套规则分开单测；账本行标 `WITHHELD_FROM_US` / `WITHHELD_BY_US` |
| 历史单缺 `FiscalDocument` | Libro 少行 | 输出“未开票清单”，不静默跳过 |
| 原生 Bs 缺失 | 金额反算，申报风险 | 标 `AMOUNT_DERIVED`，锁版前人工核对 |
| 官方模板列序/格式差异 | 导出被退 | PR2 前拿官方样例做 golden test；PDF/电子文件分开 |
| 多门店作用域漏 | 账本串店 | 当前一店一库；所有表带 `tax_profile_id`；测试双店隔离 |
| D8 外部对接接口未定 | 工期不可控 | 先交付手工/导入闭环；PR7 只做适配器与幂等，接口规范未到不排死日期 |
| `Contabilidad` 被当完整会计 | 客户期待失衡 | 侧栏优先 `Contabilidad`；副标题限定 Libros de IVA y retenciones |
| 无票差额被误读为系统错误 | 反复答疑 | Reportes 常驻差额说明；交付文档写死 D3 口径 |
| 2027 开票新规 | 未来数字发票无法入账 | `invoice_channel` 预留；账本按票面来源，不绑死税控机 |

---

## 十二、工作量与 PR

v2 的 6 人日偏乐观。v3 增加头表、代扣凭证、官方模板、多店作用域、权限与测试；D8 又确认含外部对接，核心范围建议 **18–20 人日**，对接接口未定前 PR7 只做适配器骨架：

| 阶段 | 内容 | 估时 |
|---|---|---|
| PR1 | 数据层：`tax_profile`、`tax_book_run`、`tax_book_entry`、新列、迁移 | 3 人日（2026-12-08 完成） |
| PR2 | 服务层：期间、销售/采购数据源、内部单隔离、RIF/金额快照 | 3 人日（2026-12-08 完成骨架） |
| PR3 | 代扣、免税、空期、作废/贷项、Z 对账 | 2.5 人日（2026-12-08 完成非代扣骨架） |
| PR4 | `libro_oficial` 导出、旧 API 兼容、官方 golden sample | 2 人日 |
| PR5 | 前端 `Contabilidad`、`Reportes` 拆分、权限、i18n | 2.5 人日 |
| PR6 | 历史回填、双库测试、UI 检查、交付文档 | 2 人日 |
| PR7 | 代扣凭证：手工/CSV 之外的外部适配器与幂等 | 3–5 人日，接口未定另计 |
| 合计 | | **约 18–20 人日** |

PR 顺序必须是 **PR1 → PR2 → PR3 → PR4 → PR5 → PR6**；PR7 可在 PR2 后并行，但不得阻塞核心账本上线。UI 放最后，避免字段和权限返工。

---

## 十三、决策确认状态（2026-12-08）

| # | 决策 | 状态 | 当前落地 |
|---|---|---|---|
| D1 | 本店是否为 SPE | **待确认**：先查 SPE 证明 | 期间频率、采购代扣不写死；配置项保留，值留空 |
| D2 | 官方提交格式 | **已确认：PDF + TXT + XML 全出** | 三件套同源；官方字段样例未到前不锁列序 |
| D3 | IGTF 在 Libro 的呈现 | **已查：不设独立账簿，按官方模板拆分** | Libro 保留 `Base IGTF` / `% IGTF` / `IGTF` 列或附注，另出 IGTF 汇总 |
| D4 | 作废发票处理 | **待确认：按官方模板** | 暂按“不进入合计”实现；内部 `Anuladas` 清单保留票号、控制号、原因，模板到了再冻结 |
| D5 | 侧栏名称 | **已确认：Contabilidad** | 副标题固定 `Libros de IVA y retenciones`；页签用 `Libro de Ventas` / `Libro de Compras` / `Resumen de IVA` |
| D6 | 多门店部署 | **已确认：一店一库** | `tax_profile.store_key='default'`；账本表不强制 `store_id` |
| D7 | 锁版/重出权限 | **已确认：店主 + 会计 + 店长** | 仍用 `accounting:manage` / `accounting:reissue` 逐人授权；`manager` 默认给 |
| D8 | 代扣凭证录入 | **已确认：手工 + 导入 + 对接** | P1 手工 + Excel/CSV；P2 外部适配器；对接接口未定，单独排期 |

---

## 十四、当前开工边界

1. **PR1 已落地**：`tax_profile`、`tax_book_run`、`tax_book_entry`、`tax_withholding_record` 四张表、`Client` / `FiscalDocument` / `PurchaseOrder` 新字段、迁移 `a9b8c7d6e5f4` 已完成；`taxpayer_type` 仍允许空值，不默认 SPE，也不默认按月。
2. **PR2-A 服务骨架已落地（2026-12-08）**：`app/services/tax_book_service.py` 已覆盖期间解析与对齐、profile 读写、run 创建 / 重复拦截 / 锁版 / 重出、销售与采购快照、内部单隔离、余额校验、空期标记和 `run_hash`；服务层不 commit。
3. **PR3-A 非代扣骨架已落地（2026-12-08）**：空期锁版写 `NO_HUBO_ACTIVIDAD`；`collect_voided_sales_documents` 输出内部 `Anuladas` 清单（票号、控制号、原因、金额），`VOIDED` 不进合计；贷项以负数行进入，`row_flags` 标 `CREDIT_NOTE` 与 `PARENT_DOCUMENT_ID:<id>`；`collect_z_reports` / `reconcile_z` 按含 IVA/IGTF 的票面总额汇总有效且未标记差异的 Z（排除 FAILED/VOID/DIFF），`lock_tax_book_run` 在 `libro_total - z_total != 0` 时拒绝锁版。当前非空销售账本无 Z 报告也会被拒绝。**已知集成缺口**：税控 Z 打印端点目前只写 `FiscalEvent`，不落 `FiscalZReport`；PR5 接 API 前必须补 Z 金额录入/导入，否则真实非空账本会被锁版闸门挡住。
4. **D1 未确认前仍不写死默认值**：期间频率必须由 `tax_profile` 显式配置；SPE 明确时强制双周，未明确时不填默认频率。采购代扣计算、销售代扣比例、免税分类与 ITF/IGTF 汇总属于 PR3-B，尚未实现。
5. **D2 已确认三格式**，但 PDF / TXT / XML 的字段映射必须等官方样例；PR4 不凭经验锁列序。
6. **D3 已确认 IGTF 不设独立账簿**；Libro 的 IGTF 列是否出现、出现在哪一列，仍以官方模板为准。另出 IGTF 汇总，不能把 IGTF 混进 IVA base。
7. **D4 仍待官方模板**：作废票暂按“不进入合计”实现，内部 `Anuladas` 清单保留票号、控制号、原因；官方模板/税务顾问确认后再冻结导出口径。Z 差异的例外放行和原因留痕尚未接入，留到 PR3-B/审计接口。
8. **D5 / D7 / D8 已确认**：侧栏用 `Contabilidad` + 副标题；店主/会计/店长可锁版/重出（仍按权限逐人授权）；代扣凭证支持手工、Excel/CSV 和外部对接。
9. **D6 已确认一店一库**；本次不实现单库多店，不做跨店汇总。未来改单库多店另立项目，不偷偷加 `store_id`。
10. **D8 的外部对接单独排期**：PR1–PR6 先交付手工/导入闭环；PR7 做适配器骨架和幂等，接口规范未到前不承诺对接完成日期。

PR1、PR2-A、PR3-A 已完成，不改 4.12.3 版本号；PR3-B 的代扣与免税仍受 D1 / D4 约束，官方导出仍受 D2/D3 样例约束。`tests/test_tax_book_service.py` 10 条通过，全量 `pytest -q` 为 **937 passed / 11 skipped**。
