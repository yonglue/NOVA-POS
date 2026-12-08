# SENIAT 账本 + Contabilidad/Reportes 拆分 改造报告

- 版本：v2（2026-12-08），覆盖 v1
- 状态：方案稿，代码、数据库、配置均未改动
- 范围：`app/services/tax_books.py`、`app/services/report_center.py`、`app/services/report_export.py`、`app/fiscal/models.py`、`app/models.py`、`app/routers/report_center.py`、`app/routers/report_exports.py`、前端 `ReportsView` / `ReportExportCenter` / 侧栏
- v2 变更：加入模块层重构（Contabilidad 与 Reportes 拆分）、六条决策记录、三方对账与术语定义

---

## 一、结论

1. 法规两条悬案已闭合：IVA 代扣适用 **SNAT/2025/000054**（G.O. 43.171，2025-07-16 公布，2025-08-01 生效，废止 SNAT/2015/0049）；外币销售附加 IVA（5%–25%）**法令尚未公布，不得计征**。
2. 现账本是经营报表，不是税务账本：数据源是 `Order`，没有税控号、没有代扣、没有免税额分列、没有空期声明，Bs 全部由 USD 反算。
3. 改造不是"改一个账本"，而是**把现在混在一起的 Reportes 拆成两块**：对外的 `Contabilidad`（法定账本，按期、锁定、只 Bs）与对内的 `Reportes`（经营分析，自由查询）。
4. 本店现状决定了 Libro 只能覆盖 Facturación 一台的税控发票；Detal / Mayor 的无票销售只进 Reportes。**这是已决策口径，也是已知合规缺口，软件不修补。**

---

## 二、法规结论（已核实）

| 项目 | 结论 | 依据 |
|---|---|---|
| IVA 一般税率 | 16% | Ley IVA 2020 |
| IVA 代扣比例 | 一般 75%；100%（IVA 未分列、发票不合形式要件、供应商无有效 RIF） | SNAT/2025/000054 art. 4、5 |
| 代扣义务人 | SPE（含被认定为 SPE 的 firma personal 自然人）、国有实体、贵金属买方 | SNAT/2025/000054 art. 1、2 |
| 代扣文号 | SNAT/2025/000054，非 2026/000054 | G.O. 43.171（2025-07-16）；PwC / Baker McKenzie / Grant Thornton / Forvis Mazars 口径一致 |
| IGTF | 外币或非本国加密资产支付 3%；玻利瓦尔支付 0 | Ley IGTF 2022 |
| 附加 IVA（5%–25%） | 法条存在（Ley IVA 2020 art. 62，区间见 art. 27 第三款），费率须由行政机关以 Decreto 确定，公布后满 30 天生效；**至今无此法令** | art. 62；PwC 2026-09 版仍表述为待法令 |
| 附加 IVA 边界 | 与 IGTF 是两个税，可同时适用；免税/豁免交易仍只交附加税 | art. 62 Parágrafo Primero |
| 课税期 | 普通纳税人按月；SPE 双周 | Ley IVA / 现行日历 Providencia |

落地判定：代扣按 75% / 100% 实现；附加 IVA **只预留字段、默认 0、注明"无法令依据"**，不参与计算。

---

## 三、现状核查（代码事实）

### 3.1 结构性缺陷

| # | 缺陷 | 位置 | 事实 |
|---|---|---|---|
| S1 | 内部销售单混入 Libro | `tax_books.py:105-113` | `collect_sales_book` 只按 `created_at` + `status in (COMPLETED, REFUNDED)` 过滤，**没有 `document_kind` 条件**；`Order.document_kind` 默认即 `INTERNAL_SALE`（`models.py:386`） |
| S2 | RIF 取现值，历史漂移 | `tax_books.py:36-40`、`:54`、`:83`、`:222` | 销售侧读 `Client.rif_or_cedula` 当前值，未用已有的 `Order.client_rif` 快照；采购侧同样读 `Supplier` 现值 |
| S3 | Bs 金额是反算的 | `tax_books.py:61-63`、`:90-93`、`:228-231` | 全部 `usd × order.bcv_rate`。`FiscalDocument` 已有机器回传的原生 `base_total_bs / tax_total_bs / igtf_total_bs / exempt_total_bs`（`fiscal/models.py:141-156`），未使用 |

### 3.2 口径缺失

| # | 缺项 | 事实 |
|---|---|---|
| M1 | 税控发票号 / 控制号 | 账本行只有 `order_no`；`FiscalDocument.fiscal_invoice_no`、`fiscal_control_no`、`fiscal_serial` 未接入 |
| M2 | 免税额 / 不征税分列 | 只有 `base_amount`；`FiscalDocument.exempt_total_bs` 未使用 |
| M3 | IVA 代扣 | `grep -i "retencion|withhold"` 在 `app/` 下 0 命中 |
| M4 | 零业务期声明 | 无 `NO HUBO ACTIVIDAD COMERCIAL` |
| M5 | 作废 / 贷项状态 | 贷项靠 `OrderRefundRecord` 按比例反推，未读 `FiscalDocument.document_type=CREDIT_NOTE / status=VOIDED` |
| M6 | 出口口径 | `report_center.py` `sales_book` 14 列含 4 个 USD 列 + 1 个 IGTF 列；`report_export.py:773` 汇总键同含 USD |

### 3.3 已确认无需改动

- 时区：`Order.created_at` 存委内瑞拉本地时间，`PurchaseOrder.created_at` 存 UTC 后在采购账本转本地，两侧"营业日"取值正确。
- 采购账本纳入条件（已收货 + 已登记供应商发票号）符合要求。
- 贷项按总额反推 base，保证 `base + IVA + IGTF = total`，保留。

---

## 四、模块重构：Contabilidad 与 Reportes

### 4.1 为什么必须拆

现在 `Reportes` 一个模块里同时装着两件性质完全不同的事：给 SENIAT 的账，和给老板自己的分析。两者要求相反——法定要固定、要冻结、要只 Bs；经营要自由、要实时、要多币种。混在一起的结果是两边都做不好，也解释不清"为什么两个数字不一样"。

### 4.2 拆分后的边界

| | Contabilidad | Reportes |
|---|---|---|
| 受众 | SENIAT、审计、银行、大客户 | 老板、店长、会计自查 |
| 内容 | Libro de Ventas、Libro de Compras、Resumen IVA | 销售汇总、采购汇总、库存、客户、供应商、现金、费用、审计日志 |
| 生成方式 | 按课税期生成，一期一份 | 任意起止区间，随时重算 |
| 可变性 | 出账即锁，只能重出留版本 | 随时重算，无历史概念 |
| 币种 | 只有 Bs | USD + Bs |
| 筛选 / 分页 | 禁止 | 自由 |
| 出错后果 | 法律责任 | 决策偏差 |
| 权限 | 老板 + 会计 + 店长 | 按原权限 |

### 4.3 命名与导航

- 侧栏新增独立入口 **`Contabilidad`**；原 `Reportes` 保留，去掉其中 `sales_book` / `purchases_book` / `vat_summary` 三个 section。
- 不做"把 Reportes 整体改名为 Contabilidad"：在委内瑞拉语境下，Contabilidad 意味着 Libro Diario、Libro Mayor、Balance General、Estado de Resultados，本系统一样都没有，改名等于过度承诺。

### 4.4 术语（必须固定，避免混淆）

- **发票（factura fiscal）**：税控机开出、有票号与控制号，只有 Facturación 能产生。
- **销售单（documento de venta）**：系统里的 `Order`，三台都有；Detal / Mayor 只有单、没有票。
- **Contabilidad 只有发票；Reportes 是三台的单。** 同一笔 Facturación 销售在 Reportes 里只占一行，不是"票 + 单"两行，不得重复计。

---

## 五、账本改造方案

### 5.1 数据层

新增账本快照表 `tax_book_entry`（出账即冻结）：

| 字段 | 说明 |
|---|---|
| `period` / `period_kind` | 期号 + 类型（首期 / 正常 / 重出） |
| `book` | `SALES` / `PURCHASES` |
| `doc_id` | `fiscal_document.id`；采购侧 `purchase_order.id` |
| `doc_no` / `control_no` | 票号、控制号，以机器回传为准 |
| `party_name` / `party_rif` | 交易对方名称与 RIF **快照** |
| `base_bs` / `exempt_bs` / `iva_bs` / `igtf_bs` / `total_bs` | Bs，取票面原生值 |
| `aliquot` | 16 / 8 / 0 |
| `retencion_pct` / `retencion_bs` | 代扣比例与金额（销售侧被代扣、采购侧代扣） |
| `bcv_rate` | 交易当日 BCV 汇率，仅审计用，不出现在 Libro |
| `is_voided` / `void_reason` | 作废标记 |
| `status_flag` | `OK` / `PERIODO_PREVIO_FALTANTE` / `NO_HUBO_ACTIVIDAD` |
| `frozen_at` / `frozen_by` / `version` | 冻结时间、操作人、版本 |

字段补充：`fiscal_document` 加 `retencion_pct`、`retencion_iva_bs`；`Order.client_rif` 历史回填；`PurchaseOrder` 加快照字段。

### 5.2 服务层

| 改动 | 说明 |
|---|---|
| 换数据源 | `collect_sales_book` 改以 `FiscalDocument` 为主表（`INVOICE` / `CREDIT_NOTE`，排除 `DRAFT` / `FAILED`），`join Order` 只取成本与 IGTF 归属 |
| 内部单隔离 | `document_kind='INTERNAL_SALE'` 一律不入账；无 `FiscalDocument` 的单整单不入，并输出"未开票清单"（仅内部可见） |
| 快照取值 | RIF / 名称取冻结快照，回退链：`FiscalDocument.client_rif` → `Order.client_rif` → `Client` 现值（末档标 `RIF_ESTIMADO`） |
| 代扣 | 本店为 SPE 且客户为 SPE → 75%；票面 IVA 未分列 / 缺控制号 / RIF 无效 → 100%；其余 0 |
| 免税分列 | `aliquot=0` 行进 `exempt_bs`，不并入 `base_bs` |
| 空期 | 该期无行时输出一行 `NO HUBO ACTIVIDAD COMERCIAL`，金额 0 |
| 采购侧 | 同步快照；`supplier_rif` 改快照；补代扣字段 |
| 期号 | 按客户建账月自动生成，连续递增；重出生成新版本，旧版本保留可查 |

### 5.3 导出层

新增 `libro_oficial` 导出，与经营报表并存：

- **只有 Bs，无 USD 列、无辅助列。**
- 列序（工作版，落地前按官方附录逐列对齐）：Fecha、RIF、Razón social、N° factura、N° control、Total incl. IVA、Ventas exentas、Base imponible、Alícuota、IVA、（代扣区）Retención % / Retención Bs。
- 末行合计；空期行；页眉带 RIF、期间、版本；页脚带页码与生成时间。
- PDF 为归档与提交件；Excel 仅作内部核对副本。
- 原 `sales_book` / `purchases_book` 页面保留原样，继续服务内部经营分析。

---

## 六、迁移策略

1. 新增列一律 nullable + 服务端默认值，SQLite 与 PostgreSQL 均可跑，不重建表。
2. 历史账本不回写、不重算：已出账期锁死；更正走当期红字或审批重出。
3. `Order.client_rif` 历史回填用客户当前值，统一标 `RIF_ESTIMADO`，逐户对账时确认。
4. `tax_book_entry` 支持一次性"回填历史"开关，只允许执行一次并留审计日志。
5. 首期由每套系统在建账时写入数据库一次，此后不可修改（改需重出流程）。

---

## 七、验收标准

| 项 | 判据 |
|---|---|
| 内部单隔离 | `INTERNAL_SALE` 单在 Libro 行数为 0；`FISCAL_INVOICE` 正常入账 |
| RIF 快照 | 开票后改客户 RIF，重出历史账本 RIF 不变 |
| 金额一致 | 单行 `base+IVA+IGTF` 与 `FiscalDocument.total_bs` 完全相等，无分差 |
| 代扣 | SPE 客户 75%、缺控制号 100%、普通客户 0，三条用例各一 |
| 空期 | 空月输出一行 `NO HUBO ACTIVIDAD COMERCIAL`，合计 0 |
| 冻结 | 出账后直接改订单，已冻结账本数字不变；重出产生新版本且旧版本可查 |
| 对账 | 取一月，Libro 合计 = Z 报告区间合计，差额 0 |
| 口径分离 | Reportes 默认显示三台总额并标注"含无票销售"，Contabilidad 只显示税控发票额 |
| 回归 | SQLite / PostgreSQL 全量测试通过；前端构建通过；POS 开单结账不受影响 |

---

## 八、明确不做

1. 附加 IVA（5%–25%）不计算，只留字段。
2. 历史已出账期不重算。
3. 不改 POS 结账、库存、税额逻辑。
4. 账本内不出现美元列。
5. 不给 Detal / Mayor 加开票入口（属业务流程改造，不在本次范围）。

---

## 九、决策记录（2026-12-08 逐条确认）

| # | 决策点 | 结论 | 落地含义 |
|---|---|---|---|
| D1 | Contabilidad 入口权限 | 老板 + 会计 + 店长 | 按人授权、按人记审计日志；店长换岗/离职需回收权限 |
| D2 | 课税期切分 | 自然月（委内瑞拉时区 1 日至月末） | 与申报口径一致；Z 的跨日差在月内消化，不设跨期调整 |
| D3 | Detal / Mayor 无票销售 | **不进 Libro，只进 Reportes** | Libro 仅覆盖 Facturación 的税控发票；"Libro 合计 < 全店营业额"成为常态 |
| D4 | 出账后是否可改 | 锁死，只能重出并留版本 | 出账即冻结；更正走下期红字或审批重出，记录版本号、操作人、原因 |
| D5 | 首期起点 | 客户完成税务初始化所在自然月，**整月** | 首期不做全局常量，建账时写死一次；首期前已有票纳入，缺记录标 `PERIODO_PREVIO_FALTANTE` |
| D6 | Reportes 销售汇总默认口径 | 默认含三台全部，并标注"含无票销售 Bs X" | 老板看到真实营业额；与 Libro 差额在页面可直接解释 |

### 9.1 D3 的后果（写进交付文档）

Libro 只等于 Facturación 一台的营业额。审计时差额只能以"另两台不出税控票"解释，而"不出票"在委内瑞拉本身即合规缺口。**软件只保证账记得干净、台账留全，不解决不出票的流程问题。** 若日后决定给另两台补票，只需放开 D3，账本数据源无需重构。

### 9.2 三方对账关系

| 数据源 | 覆盖范围 | 用途 |
|---|---|---|
| POS 收银汇总 | 三台全部 | 经营真相、报税参考 |
| 税控机 Z 报告 | 仅 Facturación | 与 Libro 逐月核对 |
| Libro de Ventas | 仅税控发票 | 申报与归档 |

要求：Libro 合计 = Z 报告同区间合计；POS 汇总 − Libro = D3 差额，每月出一个数并留档，不做调整分录。

---

## 十、影响面

| 模块 | 影响 | 性质 |
|---|---|---|
| POS 开单 / 结账 | 写入路径不动；账本改为"有票才入账" | 读侧 |
| Cierre / Z 对账 | 账本销售额将小于经营报表，对账逻辑需按 9.2 重写 | 读侧 |
| 退货 / 贷项 | 来源改 `FiscalDocument(CREDIT_NOTE)`，历史退款若无 fiscal 记录会缺行 | 读侧 |
| 客户 / 供应商档案 | 改 RIF 不再影响历史账本 | 读侧 |
| 报表中心 / 导出 | 新增 Contabilidad 路由与 `libro_oficial`；Reportes 去掉三个 section；新列需同步 `COLUMNS`、`MONEY_KEYS`、权限映射、三语短语表 | 读写 |
| 税控模块 | 只读 `FiscalDocument` 状态与号段，不改状态机 | 读侧 |
| 权限 / 侧栏 | 新增 Contabilidad 入口与三项权限 | 前端 + 后端 |
| 库存 / 成本 / 现金班次 / 工资 | 不受影响 | — |

---

## 十一、工作量

| 阶段 | 内容 | 估时 |
|---|---|---|
| 1 | 数据层：快照表、新列、迁移 | 1 人日 |
| 2 | 服务层：换数据源、代扣、免税分列、空期、采购侧、期号 | 2 人日 |
| 3 | Contabilidad 路由与 `libro_oficial` 导出（只 Bs） | 1.5 人日 |
| 4 | Reportes 拆分、口径标注、前端入口与权限 | 1 人日 |
| 5 | 测试与对账（含 Z 比对） | 1 人日 |
| 6 | 历史 RIF 回填与逐户确认 | 0.5 人日 |
| 合计 | | **约 6 人日** |

拆三个 PR：PR1 = 数据层 + 内部单隔离 + RIF 快照（先止错账）；PR2 = 代扣 + 免税分列 + 空期 + 官方导出；PR3 = Contabilidad/Reportes 拆分与前端入口。

---

## 十二、风险清单

| 风险 | 影响 | 处置 |
|---|---|---|
| 历史单缺 `FiscalDocument` | 账本少行 | 出"未开票清单"（内部可见），不静默跳过 |
| 代扣方向搞反 | 申报错 | 销售侧=被代扣、采购侧=代扣，两侧分别单测 |
| SPE 身份未登记 | 该扣未扣 | 门店配置显式维护 SPE 标记与证明到期日 |
| 官方模板列序差异 | 导出被退 | 落地前逐列对齐官方附录 |
| Contabilidad 被当"完整会计" | 客户期待失衡 | 界面标注"账本与申报"，不承诺 Balance / Mayor |
| 无票差额被误读为系统错误 | 反复答疑 | Reportes 常驻差额说明，交付文档写死口径 |
