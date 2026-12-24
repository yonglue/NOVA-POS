# NOVA-POS 数据闭环审计报告（第一轮）

- 日期：2026-12-18
- 状态：第一轮只读审计。修复进度见 [修复记录](2026-12-18-data-closed-loop-fix-status.md)。
- 审计对象：commit 47d923c8d6959184fe55a63cc2168eaeacbcab8d（main），应用版本 4.12.8
- 数据库基线：本地 PostgreSQL，Alembic b8daafa2ea85，与代码脚本 head 一致；66 张表
- 数据快照：474 张订单 / 3,269 行明细 / 871 个商品 / 855 条库存流水 / 143 个客户 / 3 个班次 / 2 张退款单（18 行）；fiscal 文档、采购单、客户回款、费用、现金流水、工资付款均为 0

## 1. 结论

**粗粒度账面守恒基本对得上，但闭环不可判定为健康。** 已通过的对账包括：474 张订单 total = base + tax + igtf；471 张 PAID 单的 paid = total；库存 871/871 等于带符号流水之和；427/427 个有流水商品的 balance_after 链连续；库存 934,243 = IN 934,257 − OUT 3,118 + REFUND 3,104；客户欠款 237.40 与唯一未退未付订单 470 一致；2 笔退款 22,860 = 18 行退款行合计；12 月 summary、sales_book、vat_summary、financial-daily 的总数一致。

但下列高风险问题说明：对得上只是因为某些口径错误互相没有暴露。**建议先把 shift summary、客户对账单、利润/支付方式报表视为不可用于经营决策，直到修复。** 同时存在多条当前未触发、但一旦触发会确定性破坏库存/资金/税账的代码路径；全量测试基线也不是绿的。

## 2. 已通过的对账（证据）

- 标题金额：474/474 total = base + tax + igtf；471/471 PAID 单 paid_amount = total；无 paid > total；3 张 UNPAID 单合计 23,097.40（其中 2 张已退 22,860，唯一真实欠款 237.40）。
- 库存：有账流 427 个商品，stock = SUM(带符号流水) 0 违例；stock = 最后 balance_after 0 违例；无负库存、无空 part_id；805 IN、32 OUT、18 REFUND。
- 最新 5 张单（470-474）的 32 条 order_items.base_quantity 合计 3,118，等于 OUT 流水合计 3,118；两张整单退款的 18 条流水与退款行数量/金额一致。
- 应收：client.debt 合计 237.40 = 唯一未结订单 470；AR aging、overdue_summary 一致；账龄 0 逾期（due 2027-01-13）。
- 12 月 COMPLETED 24 单：base 145,579.32、tax 23,292.68、total 168,872.00、collected 168,634.60，summary / sales_book / vat_summary / financial-daily 逐日合计一致。
- 全期 472 张 COMPLETED：5,164,356.08 = 4,452,031.11 + 712,324.97。
- 无重复 order_no；request_id 等未发现重复；订单 header 守恒 0 违例。

## 3. 当前数据已经触发的缺陷

### F01 [High] OPEN 班次的 closed_at 被默认值填成 now，shift summary 只剩开班后 1 分钟窗口

- 位置：[app/models.py](../app/models.py#L680) closed_at 有 default_factory；[app/services/shifts.py](../app/services/shifts.py#L135-L151) 开班传了 closed_at=None，但 ORM 默认仍生效；[app/routers/pos_shift_reports.py](../app/routers/pos_shift_reports.py#L172) 无条件传 end_ve=parse_ve(closed_at)；[app/services/shifts.py](../app/services/shifts.py#L472-L482) 在 end<=start 时补 1 分钟。
- 实测：session 3 status=OPEN、opened_at=closed_at=2026-12-17 22:12:53；/api/pos/shifts/3/summary 窗口 22:12:53→22:13:53，返回 total_sales=11,430、refund=0、net=9,853.46；同一时刻按 correct OPEN window 重算为 sales=22,860、refund=22,860、net=0。漏一张 11,430 单及两笔 22,860 退款。
- 连带：report_center 的 cash_sessions 按 closed_at 计入 OPEN #3，12 月显示 3 次关班而实际 CLOSED 只有 2；report_analysis 现金报表同样。
- 建议：closed_at 去掉 default_factory；仅 CLOSED 传 end_ve；所有查询加 status=CLOSED；补 OPEN+销售/退款的 summary 回归测试。

### F02 [High] 已退款但从未付款的赊销单被班次汇总当成“已收”其他渠道 22,860

- 位置：[app/services/shift_summary.py](../app/services/shift_summary.py#L102-L122)（status==REFUNDED 时 paid_usd=order.total_usd）；[app/services/shift_summary.py](../app/services/shift_summary.py#L125-L148) 对 returned_paid_usd=0 的退款直接 return，不冲销；add_to_channel 兜底 other（:77-78）。
- 实测：474 中 470/473/474 的 payment_splits 五个值全 0，payment_method=Pago_Mixto；473/474 status=REFUNDED、payment_status=UNPAID、paid=0、shift_id=3、total 各 11,430。build_shift_summary(3) 的 expected_cash_drawer：cashUsd=1、cashBs=1、other=22,860；expected_total_usd=22,861（expected_drawer_usd=1）。shift_audit 的渠道表没有 other，故看不见。同期 total_wholesale_credit_usd 也仍为 22,860。
- 建议：REFUNDED 分支改用 paid_at_sale/paid_amount 扣已退，绝不能用 total；无付款不入渠道；把 other 纳入 audit；已退赊销额冲减。

### F03 [High] 客户对账单 PDF 仍把已退款订单列为欠款（当前 2 行 / $22,860）

- 位置：[app/services/client_statement_pdf.py](../app/services/client_statement_pdf.py#L132-L136) 只按 payment_status != PAID 收敛；:198-215 未付 = total - paid_amount；[app/routers/clients.py](../app/routers/clients.py#L1120-L1133) 传入全部订单。退款只改 order.status 为 REFUNDED，未改 payment_status/paid_amount（[app/services/pos_checkout.py](../app/services/pos_checkout.py#L1044-L1055)）。
- 实测：客户 276 的 PDF 抬头 Deuda Total: $0.00，但 M-00002、M-00003 各显示 Pendiente $11,430.00，共 22,860；due period 未到，total_overdue 的同一错误暂未显形。
- 建议：对账单复用在用的 unpaid 口径（排除 REFUNDED，扣 reversed_debt_usd）；补实际解析 PDF 内容的退款回归测试。

### F04 [High] 客户对账单 PDF 混入同名其他客户订单（跨客户信息泄漏）

- 位置：[app/routers/clients.py](../app/routers/clients.py#L1120-L1131) where (client_id==id) OR (client_name==client.name)，没有 client_id IS NULL 限定；同文件正确写法 statement-data 在 :1153-1158。
- 实测：当前库有 4 组同名客户（167/276、163/273、164/274、166/275）。167 的 PDF 会取到 276 的 473/474 两张退款单各 11,430；276 也会混入 167 的 PAID 单。等于把 A 客户的发票/金额发给 B 客户。
- 建议：name 回退必须带 client_id IS NULL；合并成同一个查询 helper；补同名客户测试。

### F05 [High] 成本缺失时，多条利润出口把营收当利润（summary 已正确给 N/D）

- 位置：正确守卫在 [app/services/profit_summary.py](../app/services/profit_summary.py#L199-L206)（cost_incomplete→gross_profit/net_profit=None）。但 [app/services/report_analysis.py](../app/services/report_analysis.py#L426-L439) 及 614/669/708/792 直接用 total_revenue - total_cost (=0) 出 profit；[app/routers/report_center.py](../app/routers/report_center.py#L218-L230) financial-daily；[app/services/financial_export.py](../app/services/financial_export.py#L190-L207)；[app/routers/reports.py](../app/routers/reports.py#L421-L452) /api/financial/analytics。
- 实测：3,269/3,269 条 order_items.cost_price_usd=0；12 月 113 条 COMPLETED 行 cost=0、coverage 0.0；compute_profit_summary 返回 gross_profit=None，但 collect_analysis(sales,overview) 的 profit=165,286.24（等于毛营收，且含 2 张 REFUNDED），全期 4,471,738.03；financial-daily 12-02 gross_profit=4,860、margin=100.0；financial_export 明细 profit 合计 145,579.32 而 summary net_profit=NULL；/api/financial/analytics gross_profit_usd=net_profit_usd=4,452,031.11。
- 根因：成本覆盖守卫只有 profit_summary 实现；各出口各自 revenue-cost。建议全部统一走 compute_profit_summary；cost_incomplete 时一律 null 并标注。

### F06 [High] 按支付方式报表把 3 张 UNPAID 赊销当已收，虚增 23,097.40

- 位置：[app/services/report_analysis.py](../app/services/report_analysis.py#L716-L763) 的 _payment_rows 用 order.total_usd；zero payment_splits 时取 payment_method（[app/services/pos_checkout.py](../app/services/pos_checkout.py#L718-L722) 回退客户端标签 Pago_Mixto），且包含 status=REFUNDED。
- 实测：12 月 payments totals.amount=191,732.00，而 summary.collected=168,634.60，差 23,097.40 = 470/473/474 三张 UNPAID 单的 total 合计；其中 22,860 已 REFUNDED。payments 的「Ventas brutas」191,732 与 overview 165,286.24 同名不同值（差 tax 26,445.76）。
- 建议：付款渠道只按实际 paid_amount / 非零 payment_splits 汇总；UNPAID 不计入；退款扣 returned_paid；若保留毛额统计则改名，避免与营收/实收混用。

### F07 [High，数据质量] 469 张 MIGRACION 旧单的 subtotal 口径与现行“含税价”不一致，差 712,287.25

- 证据：469/474 单 operator=MIGRACION；3237/3269 条明细 |subtotal - (base_subtotal + tax_subtotal)|>0.011；Σ差 −712,287.25；469 张 header.total != Σ item.subtotal（差异约等于 tax）。例 id=309：subtotal=168,000、base_subtotal=168,000、tax_subtotal=26,880、total=194,880 —— 旧口径是“税外加 16%”，现行 pos_checkout 是“税内含”（[app/services/pos_checkout.py](../app/services/pos_checkout.py#L552-L557)）。另 3237 行 base_quantity=0、unit_code=NULL；3 张单 header tax 与行合计差 0.01-0.02。
- 影响：report_center 的 top_products 仍用 SUM(OrderItem.subtotal_usd)（[app/services/report_center.py](../app/services/report_center.py#L649-L681)），新单含税、旧单不含税，产品销售额/占比混口径；header 对但行不守恒，现有“订单 total=Σ明细”的测试仅针对新建对象，覆盖不到 469 张旧单。
- 建议：先备份；确定唯一口径后回填（若按现行含税：base_subtotal=round(subtotal/(1+rate),2)、tax_subtotal=subtotal-base_subtotal），修 3 张税差；补 469 行数据迁移验收。

### F08 [High，必须业务确认] 信用额度限制被显式移除，3 条回归测试仍要求拦截

- commit e9c61a2c（2026-12-17 17:02，“fix(pos): 取消开单信用额度限制，所有客户均可挂账开单”）在 [app/routers/pos_orders.py](../app/routers/pos_orders.py#L333-L345) 把 Client.debt 更新 WHERE 中的 rounded_debt <= Client.credit_limit 删除，只剩 Client.id == client.id。
- 测试基线：tests/test_pos_financials.py 的 test_pos_credit_limit_exceeded / test_pos_credit_limit_exact_float_boundary / test_pos_mayor_partial_payment_counts_against_credit_limit 全部失败（实际 200，预期 400）。前端仍显示信用额度、超额文案（Locales/phrasebook）。
- 判断：commit 明示是业务决定，因此这不列为“代码 bug”；但它是未封闭的控制变更：测试、UI 文案没有同步，若客户仍认为额度生效，当前所有超限均可挂账。当前 143 客户中 0 超限，未发生数据后果。请业务书面确认：取消还是保留。

### F09 [High，代码路径已复现] 回收卡死 CLOSING 的 release_stale_closing 会在结账中途 commit，库存/流水被永久提交而无订单

- 位置：checkout 在 [app/routers/pos_orders.py](../app/routers/pos_orders.py#L159-L172) 已扣库存并加 InventoryTransaction；之后 :218 current_shift_for_sale → [app/services/shifts.py](../app/services/shifts.py#L360-L377) require_open_shift → release_stale_closing 的 :768 无条件 session.commit()（fixed>0 时）；此后若 make_order_no / flush / log_action 等抛异常，route 的 rollback 只能回滚 commit 之后的写入。
- 复现：内存 SQLite 造 stock=5→prepare_order_items(1件)→current_shift_for_sale 在有 stale CLOSING 时把它置 OPEN 并 commit→人为抛异常→rollback→新 session 查：stock=4、InventoryTransaction=1、Order=0。当前库无 CLOSING 状态，未触发；需断电/杀进程遗留才会命中。释放后也没有复查旧日 opened_at 的日期校验。
- 建议：共享事务的读写路径不得 commit；把 stale 清理放到结账事务开始前的独立修复，或在点库存前完成；补充 stale-CLOSING+后续失败不写库存的回归。

### F10 [High] IGTF 在 validate 之后按扣找零后的净拆分重算：total 变了，collected/change 没重算，可致 paid > total、负欠款

- 位置：[app/services/pos_order_calculation.py](../app/services/pos_order_calculation.py#L58-L89) 先用原始 splits 算 provisional total 并 validate_and_sum；:85-89 用扣找零后的 normalized_splits 重算 expected_igtf；:130-134 用新 igtf 的 total，却沿用第一次的 collected/change。
- 纯函数复现：sale_mode=detal、FISCAL_INVOICE、goods=100、bcv_rate=100、splits={cashUsd:100, cardPos:5000}(=50 USD)，declared_igtf=1.59 → igtf=1.59、total=101.59、collected=103.00、change=47、debt_amount=-1.41、payment_status=PAID、normalized_splits={cashUsd:53,cardPos:5000}。UI 通常会被 IGTF_MISMATCH 拦住，但 API/离线补传可落库。
- 当前 474 单全为 INTERNAL_SALE、igtf=0，尚未命中。修复：算完 expected_igtf 后重新 validate/重算并循环到一致；断言 collected<=total、debt>=0、tendered=collected+change。

### F11 [High] 手工库存流水可被无限次“撤销”，每次再加一次库存

- 位置：[app/routers/transactions.py](../app/routers/transactions.py#L234-L350) 的 DELETE；:266-274 只检查 kind/批次/前缀，不检查是否已有 REVERSAL；:322-337 每次新增反向行；无 request_id。
- 复现：stock=10，先 OUT 2→8；对同 tx DELETE 第一次→10；第二次对同一 tx 仍 200→12，并新增两条相同 REVERSAL（balance_after 10、12）。库存与流水仍自洽，全量对账看不出来。当前无 REVERSAL 行，未触发。
- 建议：单次反向标记/唯一索引，锁原行并原子 CAS；重复 409；加 request_id 幂等。

### F12 [High] 采购单同一 (legacy_code,brand) 重复行被 dict 覆盖：100 的单只收 50 也标 RECEIVED

- 位置：[app/routers/purchase_orders.py](../app/routers/purchase_orders.py#L699-L701) ordered[key]=item 覆盖前一行；:567-578 创建 total 已把两行都计入；后续遍历 ordered 只剩最后行。复现：两行同 key 各 5×10，total=100；receive 返回 RECEIVED、received_now_usd=50、received_total_usd=50、stock=5，之后不能再收。当前 purchase_orders=0。
- 建议：创建时拒绝重复 key 或接收时按 key 聚合；不要覆盖。

### F13 [High] 商品改 旧编码 后撤销旧流水：接口 200 成功但不改库存；旧 旧编码 被别商品占用时改错商品

- 位置：[app/routers/transactions.py](../app/routers/transactions.py#L278-L290) 用 tx.part_legacy_code 查当前 Product，而非 tx.part_id；找不到则 part=None，后续 stock 处理全跳过但最终仍 commit 并 success。复现：旧编码 改名后 DELETE 200 但 stock 未恢复、0 条 REVERSAL；另建一个旧 旧编码 商品时会被改其 stock。当前 855 条 part_legacy_code 都等于现 code。
- 建议：优先 part_id 并锁行；找不到 409，绝不能按 旧编码 回退改多商品。

### F14 [High] 免税行 base 与 exempt 双计，含免税行的销售税簿永远无法锁版

- 位置：[app/fiscal/service.py](../app/fiscal/service.py#L608-L636) 无条件累加 base_total，又把 is_exempt 的 base 加到 exempt_total；[app/services/tax_book_service.py](../app/services/tax_book_service.py#L514-L523) / :905-920 校验 base+exempt+iva+igtf=total。
- 内存复现：base 100、tax_rate=0 → doc base=100、exempt=100、iva=0、total=100 → _fiscal_entry 标 TOTAL_MISMATCH → lock 抛 RUN_BALANCE_MISMATCH。当前库无 tax_rate=0 product/order_item，未触发。
- 建议：is_exempt 时只加 exempt_total，不再加 base_total；补免税/混合税率开票→锁版测试。

### F15 [High] 逐行 Bs 四舍五入之和 != 单头 total 时税簿锁版失败；当前 64/472 已完成单命中

- 位置：[app/fiscal/service.py](../app/fiscal/service.py#L608-L609) 每行 _dec(base*rate) 求和；:1004-1005 单头用 order.total_usd*rate；税簿 :522-523 精确 TOTAL_MISMATCH / validate_run_balances :905-920 失败。测试只允许绝对差 0.02（tests/test_audit_fix_group5.py:176-179），放过了 0.01。
- 实测：472 张有行 COMPLETED 单中 64 张不一致，例 M-00001: base_bs 192,289.97 + tax_bs 30,761.13 = 223,051.10 vs total_bs 223,051.09。当前这些全是 INTERNAL_SALE 未开税票；一旦转 fiscal 就卡死。
- 建议：分位差额分配（把 0.01 调到一行/尾行），同一量化层级校验；不要放宽 validate。

### F16 [High] 报告中心的“销售簿 / VAT 汇总”读订单，不是税票/税簿；与会计税簿口径不同

- 位置：[app/services/tax_books.py](../app/services/tax_books.py#L97-L162) collect_sales_book 只读 Order status COMPLETED/REFUNDED + OrderRefundRecord 造红字；客户 RIF 读当前档案（:36-40），不读 FiscalDocument/TaxBookEntry；:276-355 collect_vat_summary 同源；report_center 路由 :496-575。
- 实测：2026-12 该“Libro de Ventas”返回 26 invoice + 2 credit note = 28 行，total_bs 425,943.07、IVA 58,751.41，而同期 fiscal_document=0、tax_book_run=0。所有 474 单 document_kind=INTERNAL_SALE、billing NOT_REQUIRED，不可能有税票。另会计 /api/accounting/vat-summary 会扣采购 IVA，report center 的 vat_summary 明说不抵扣采购 IVA —— 同库两个“IVA 应付”答案。采购日期一处按 created_at，一处按 received_at。
- 建议：报告中心直接使用 TaxBookRun/TaxBookEntry 或明确降级为“非税务运营报表”并改名；统一 VAT 抵扣、采购期间口径、身份快照。补与税簿对账测试。

### F17 [High] 非现金退款 shift_id 为 NULL 被所有班次汇总排除；公司账户支出反过来被每个时间窗班次重复计入

- 位置：[app/routers/pos_refunds.py](../app/routers/pos_refunds.py#L101-L104) 只在 cash_refund 时取 open_shift，其余 shift=None；[app/services/shift_summary.py](../app/services/shift_summary.py#L307-L311) refund_records 模式只认 shift_id==shift_id，故 Card_POS/Biopago/Pago_Movil 退款不出现。反向：[app/services/shift_summary.py](../app/services/shift_summary.py#L386-L397) 把 shift_id IS NULL 的 Expense 按时间窗计入任意班次，无 operator/terminal 过滤；[app/routers/expenses.py](../app/routers/expenses.py#L152-L160) pay_from_shift 默认 False→NULL；两个同时开班的时间窗会被重复扣 25 USD。当前 expenses/非现金退款均为 0。
- 建议：所有退款都写发生班次 shift_id；订单/收退款归属统一；NULL 支出不得重复进班次。

### F18 [High] 客户收款前端每次提交都生成新 request_id，超时重试可重复扣款

- 位置：[frontend/src/components/ClientsView.vue](../frontend/src/components/ClientsView.vue#L867-L878) 在 submitRepayment 里 globalThis.crypto.randomUUID()；重试是新 id。后端 [app/routers/clients.py](../app/routers/clients.py#L783-L788) 的 OperationRequest 按 id 回放，查不到旧键就会再扣。
- 场景：客户 267 欠 237.40，付 100 的请求已提交但响应丢失，再点一次→两条 payment，debt 变 37.40（应 137.40）。schema 注释要求“打开表单生成一次，重试复用”。建议表单打开时生成一次并保留，成功/关闭后才重建；补 UI 重试测试。

### F19 [High] 备份异常路径遗留明文全库 .sql（含 password_hash/PII，0644）

- 位置：[app/services/backup.py](../app/services/backup.py#L139-L155) pg_dump -f 先写 .sql；:194-198 只有成功路径才 chmod 600 并删除；:207-238 异常分支只删 zip_path。
- 实证：backups/backup_20261218_000027.sql 存在，-rw-r--r--，1,106,739 B，66 个 COPY 段（adminuser.password_hash、client 电话/地址/RIF、orders、auditlog 等）；同目录另有 .zip.enc。触发：pg_dump 成功但 zip/校验/其它异常。exports.py:799-807 的下载候选还包含 backup_*.sql。
- 建议：sql 用 mkstemp/O_EXCL 0600；try/finally 所有路径 unlink；错误分支清理；不要放到下载候选。

### F20 [High] 期初库存修正的幂等键漏 part_id：同一 request_id 用到别的商品会假成功

- 位置：[app/routers/parts_initial_stock.py](../app/routers/parts_initial_stock.py#L26-L29) payload 无 part_id（路径参数），:53-56 的 operation_key / replay_or_conflict / commit_idempotent 都用该 payload，不含 part_id。
- 复现：对 A 用 request_id=R、new_quantity=5、reason=x 成功；对 B 同 R 同 payload → replay A.result（part_id=A）返回 idempotent:true，B 库存未改。建议 idem payload 加 part_id；replay 与 commit 两处一致。当前初始库存修正表 0 行。

### F21 [High] 任意登录账号可按 id 读取他人的班次现金 PDF

- 位置：[app/main.py](../app/main.py#L447-L458) 的 SENSITIVE_UPLOAD_PERMISSIONS 没有 resumen_caja；:459-466 返回空权限；:477-480 只在 required 非空时检查权限。uploads/resumen_caja_{shift.id}.pdf 由 [app/routers/pos_shifts.py](../app/routers/pos_shifts.py#L70-L97) 生成，id 可枚举；生成接口的 owner 校验保护不到 /uploads 读取。
- 实证：uploads/resumen_caja_1.pdf 存在、22,264 B；内容含现金渠道 expected、净销售、IVA、票数、操作员。任何合法登录 token（甚至无 shift:report）直接 GET 可行。
- 建议：把 ('resumen_caja', ('shift:report','shift:manage')) 加入白名单，并按 can_read_shift 做 owner 校验，或改成鉴权端点。

## 4. 其他已确认问题（中/低优先级）

以下均已静态确认，部分有内存复现；标“当前”者能在本地快照上量到。

- 报表｜低库存筛选仍是旧定义（当前）：[app/services/report_filters.py](../app/services/report_filters.py#L383-L399) 的 stock_status=low 会把 444 个 stock=0 售罄商品返回，而 summary.low_stock=22 的正确低库存（stock 1..5）被漏掉。summary 用 [app/services/report_center.py](../app/services/report_center.py#L596-L606) 的 stock>0 且 stock<=max(min_stock,5)。同一查询两套谓词。
- 权限｜financial-daily 绕过字段级成本/利润权限：[app/routers/report_center.py](../app/routers/report_center.py#L82) 只查 financial:view，:234-246 直接返回未 sanitize；main 报表路由 :419-427 / :463 会裁剪。实测只有 financial:view 的 staff 能拿到 cost、gross_profit、margin=100.0、payments 金额。
- 权限｜AP 账龄放行 warehouse 的 procurement:view：[app/routers/aging.py](../app/routers/aging.py#L25-L31) 与 [app/deps.py](../app/deps.py#L239-L241) can_view_supplier_debt 不一致；供应商列表会隐藏 debt，但侧门接口能读。当前供应商数据 0 条。
- 报表｜多报表导出选 orders/sessions 必 400：[app/services/report_export.py](../app/services/report_export.py#L475-L488) 未像 :636 那样排除 detail token；collect_analysis [app/services/report_analysis.py](../app/services/report_analysis.py#L555-L556)、:849-850 raise。build_multi_report_export(..., reports='sales:orders') → ValueError unknown_report；前端全选会带上这些 key。
- 报表｜应收 debt-drift 对全额退款客户误报（当前）：[app/routers/clients.py](../app/routers/clients.py#L560-L583) 的订单余额排除 REFUNDED，但 refund sum 不筛 status。客户 276 stored 0、open 0、refund sum 22,860 → derived −22,860、difference +22,860。会诱导人员“平账”成 22,860。
- 班次｜shift_flow 的 DEVOLUCION 只看 returned_paid_usd（当前）：[app/services/shift_flow.py](../app/services/shift_flow.py#L81-L99) 对 #3 两笔退款的 -0.0 与 summary 的 22,860 打架。另 :58-62 不排 CANCELLED，expense/payment 只认 shift_id 与 summary 的时间窗兜底不一致。
- 班次｜shift_audit 拿毛销售对净现金流：[app/services/shift_audit.py](../app/services/shift_audit.py#L272-L281) booked.total_revenue_usd vs recomputed.net_cash_flow_usd。任一班有退款/回款/开支就会假报 revenue_mismatch；OPEN #3 现在还有 2 条假 channel_mismatch（期初 1）。
- 班次｜历史重算用今日汇率：[app/services/shifts.py](../app/services/shifts.py#L483-L494) 不用 bcv_rate_snapshot；#1 expected_drawer 从 221.29 变 221.26、#2 257.77→257.71。#1/2 的 snapshot 是 939.5581/939.7554，今日 940.7704。
- 班次｜terminal 被 reclaim 后日结交叉校验永久错（当前）：[app/services/shifts.py](../app/services/shifts.py#L191-L226) 只改 shift.terminal_id；[app/services/daily_settlement.py](../app/services/daily_settlement.py#L135-L144) 按 order.terminal_id。audit #36 把 shift1 从 caja3 改到 caja1，order 470 仍 caja3；12-14 caja1 settlement 0 单而应 237.4。
- 班次｜total_wholesale_credit_usd 退款后仍 22,860（当前）：[app/services/shift_summary.py](../app/services/shift_summary.py#L284-L290) 不看 status/退款；[frontend ShiftClosePanel.vue](../frontend/src/components/pos/ShiftClosePanel.vue#L223) 显示“Ventas a crédito del día”。
- 班次｜日结 ACTA 可以带着 CLOSING 出：[app/routers/pos_shifts.py](../app/routers/pos_shifts.py#L146-L157) 只把 CLOSED 计 closed、OPEN 计 open_count，CLOSING 两边都不进；:192 can_close=open_count==0 and closed_count>0；:1137-1140 只查 open_shift_count。
- 班次｜同 operator 在不同 terminal 并发可开两个 OPEN：[app/models.py](../app/models.py#L664-L676) 唯一索引含 terminal_id；[app/services/shifts.py](../app/services/shifts.py#L247-L278) 先查后插非原子。另 checkout 的 current_shift_for_sale 只 SELECT/refresh 不锁，可和 _claim_closing 形成 TOCTOU（:380-394 vs :715-737），订单仍可挂到已 CLOSING 的班。
- 销售｜手工改价 tolerance=0.01 按“单位价”比较且不限数量：[app/services/pos_checkout.py](../app/services/pos_checkout.py#L96-L107) + POSItemPayload.quantity；100,000 件×0.01=1,000 USD 的价差无需 PIN。应比较行总额/相对差并限制大数量。
- 销售｜report_analysis 成本用 base_quantity × 每销售单位成本：[app/services/report_analysis.py](../app/services/report_analysis.py#L268-L277) 与 [app/services/pos_checkout.py](../app/services/pos_checkout.py#L459-L463) 的 cost_price=part_cost*base_qty/quantity 不一致，箱装会放大 12-480 倍（当前成本全 0 未显形）。
- 销售｜幂等回放响应字段只有 16 个（缺 client_debt_after/payment_terms/gross 等）：[app/routers/pos_orders.py](../app/routers/pos_orders.py#L67-L85) vs :390-423；前端 PosView.vue 用 ||0 兜底会显示 0。
- 库存｜不传 expected_stock 的 stock 编辑有并发账实错位：[app/routers/parts_crud.py](../app/routers/parts_crud.py#L807-L842) 用旧 stock 算 delta，但 balance_after 用 updated_stock-old_stock 算流水数量；并发 OUT 1 时 stock 11、ledger 10。应锁行/RETURNING 或强制 expected_stock。
- 库存｜2 条 UPDATE_STOCK 审计与库存不符（当前、根因待查）：auditlog id=25/28（2026-12-14 14:41/14:42）称 旧编码 040 698→699→700(IN 1)，现 stock=698；ID 1203 最后一笔流水 balance=698，之后无行；inventorytransaction id 1611-1620 正好空 10 个号（1610 导入→1621 销售）。当前“stock=ledger”只是少了 10 个号，不是完整闭环。需查当时服务器/DB 日志。
- 库存｜旧 /api/transactions 日期过滤按 UTC naive（[app/routers/transactions.py](../app/routers/transactions.py#L114-L122)）；42 条流水的 UTC 日期与 Caracas 营业日不同（例 id1644 UTC 12-18 02:13=VE 12-17 22:13）；前端 useInventory.js:179 仍用它。新 /api/inventory/transactions 才按 VE。
- 库存｜移动端 stock-in 流水不写 batch_no，且锁查询无 order_by（[app/routers/inventory.py](../app/routers/inventory.py#L457-L460), :502-514），可能批号筛选缺失/顺序死锁。
- 应收｜backfill_allocations 忽略退款与 change_usd，可给 REFUNDED 单重建核销：[app/services/aging.py](../app/services/aging.py#L377-L416)（只排 CANCELLED；remaining=amount；paid=paid_at_sale+allocation，不减 reversed_debt）；main.py 每次启动自动调用。还会因为 supplier 付款为空时 early-exit 永不成立而重复全表扫。当前 clientpaymentrecord=0。
- 应收｜供应商付款 request_id 不校验 payload/supplier，并发同 id 可 500：[app/routers/purchase_orders.py](../app/routers/purchase_orders.py#L349-L378)；[app/models.py](../app/models.py#L903) 仅唯一索引。当前 suppliers/PO=0。
- 应收｜并发同 request_id 在锁后不复检 OperationRequest：pos_refund、purchase_receive、库存审核、客户收款会在首笔成功后把第二笔变 400/409，而不是回放（[app/routers/pos_refunds.py](../app/routers/pos_refunds.py#L76-L80), :133；[app/routers/purchase_orders.py](../app/routers/purchase_orders.py#L660-L674)；[app/routers/inventory.py](../app/routers/inventory.py#L274-L335)；[app/routers/clients.py](../app/routers/clients.py#L786)）。对照正确做法 payroll_payments.py:92-95 有锁后 replay。
- 应收｜AP as-of 账龄只按最后一次 received_at 与累计 amount：[app/services/aging.py](../app/services/aging.py#L252-L258)；多次部分收货时早期间被整单跳过；无收货事件表。due_date 用 UTC received_at 对 VE as_of。当前 PO=0。
- 应收｜client_repayment.calculate_amount_usd_eq 单笔分支漏 CASH_BS：[app/services/client_repayment.py](../app/services/client_repayment.py#L73-L77)，旧客户端 currency='CASH_BS' 会 1:1 放大核销；混币分支 :57-66 处理正确。
- 税｜Z 对账可绕过：非空零净额书无 Z 也可锁（can_lock=diff==0），DIFF 状态被过滤/隐藏：[app/services/tax_book_service.py](../app/services/tax_book_service.py#L762-L818), :942-959; Z_REPORT_STATUSES :59 不含 DIFF，而 fiscal_z_report_service.py:42-57 接受 DIFERENCIA→DIFF。
- 税｜锁版后还能改 profile/Z/withholding；detail 每次实时 reconcile，导出用实时 profile/源日期，非快照：[app/routers/accounting_tax_books.py](../app/routers/accounting_tax_books.py#L267-L303), :219-250；[app/services/tax_book_export_service.py](../app/services/tax_book_export_service.py#L362-L369, :609-611)；fiscal_z_report_service.py:563-654, :914-952。
- 税｜row_flags 存 JSON 数组却逗号 split，API 返回坏数组，徽标/关联票提示全失效：[app/services/tax_book_service.py](../app/services/tax_book_service.py#L353-L360), [app/routers/accounting_tax_books.py](../app/routers/accounting_tax_books.py#L159-L163), accounting_format.py:25-30。实测得到 ['"EXEMPT"', ' "CREDIT_NOTE"'] 这种碎片。
- 税｜run_hash 字段覆盖不全且从无校验：[app/services/tax_book_service.py](../app/services/tax_book_service.py#L868-L902) 不含 aliquot、retencion_pct、retencion_role、additional_iva、bcv_rate_audit、party_rif_source、source_order_id；全仓无重算比对。
- 税｜代扣重放可让 VOID 证书复活：[app/services/tax_withholding_service.py](../app/services/tax_withholding_service.py#L484-L525) _apply_metadata 无条件 status=payload.status，_same_core :425-442 不看 status；内存复现 RECEIVED→VOID→replay 又变 RECEIVED。
- 税｜VAT 汇总取 latest 未筛 status：[app/routers/accounting_tax_books.py](../app/routers/accounting_tax_books.py#L191-L207), :521-566；reissue 后 v2 DRAFT 立即顶替 v1 LOCKED。
- 税｜tax_backfill 的估计 RIF 不标来源，开票后当真 SNAPSHOT：[app/services/tax_backfill_service.py](../app/services/tax_backfill_service.py#L187-L193) 只改 order.client_rif；[app/services/tax_book_service.py](../app/services/tax_book_service.py#L547-L548) 判 SNAPSHOT。采购侧有 source 字段，销售侧没有。
- 事务｜commit_idempotent 把任何 commit 期 IntegrityError 都当幂等冲突：[app/services/idempotency.py](../app/services/idempotency.py#L109-L120)，会吞掉业务唯一/外键/CHECK 错误。应只对 operation_requests 主键冲突回放。
- 治理｜operation_requests 无清理策略，result_json 永久保留（现 4 行）；auth/permission 的 '*' 在 report_center/report_export/aging 宽于 deps.has_permission_set（当前 staffuser=0）。
- 报表｜sellers avg_ticket 合计=平均值之和（12月 12,655.26 vs KPI 7,374.31）[app/services/report_analysis.py](../app/services/report_analysis.py#L193, :503, :707)；库存下钻 total_out 把 REFUND 当负流出（product 1031 stock=145, total_in=146, total_out=-49→195≠145；19/427 对不上）且无 cost 权限时 in/out 全清零 [app/services/report_drill.py](../app/services/report_drill.py#L47-L50)。
- 报表｜采购台账按 created_at 而非 received_at、显示日期 UTC 未换算：[app/services/tax_books.py](../app/services/tax_books.py#L180-L190), report_center.py:745-760；现金日期上界写 'YYYY-MM-DD 23:59' 漏最后一分钟：report_center.py:643/840、report_analysis.py:842；financial/analytics 支出未排 voided：reports.py:391-399。
- 口径｜销售分析是毛额：SALES_ORDER_STATUSES 含 REFUNDED（report_center.py:114），12 月 overview revenue=165,286.24/26 单，summary revenue_net=145,579.32/24 单，差 19,706.92 = 2 张 REFUNDED 的 base；daily refunds 22,860 是含税退款（base+tax），所以“毛销售−退款”也不等于净额（还差 tax 3,153.08）。avg_ticket 同名两种值（summary 6,065.81 vs overview 7,374.31），margin 同名：markup vs gross margin。对外文案需要加口径说明或统一。

## 5. 测试基线（重要）

- 第一次全量 pytest：在 737 passed 后遇到 1 个失败即停（--maxfail=1）：tests/test_payroll_advances.py::test_ve_payroll_pdf_shows_dual_net_advance_and_uncalculated_taxes。
- 去掉该病例后继续：4 failed, 1494 passed, 11 skipped, 1 deselected（227 秒）。合计 5 个失败：
  - tests/test_pos_financials.py: test_pos_credit_limit_exceeded
  - tests/test_pos_financials.py: test_pos_credit_limit_exact_float_boundary
  - tests/test_pos_financials.py: test_pos_mayor_partial_payment_counts_against_credit_limit
  - tests/test_permission_endpoint_matrix.py: test_role_templates_cover_all_readonly_guarded_routes（硬编码 115，实际 117）
  - 上述 payroll PDF “Neto USD” 断言失败
- 7 个 tests/test_concurrent_business.py 用例全部 skipped：SKIPPED “FOR UPDATE 语义需真实 PostgreSQL（SQLite 下用例假绿）”，因为 TEST_DB_URL 未设。实际并发结论没有端到端证据。
- 现有测试空白：OPEN shift closed_at is None、UNPAID 退款 summary、退款客户对账单内容、同名客户 statement、IGTF+找零混合渠道、stale CLOSING 后异常、重复手工流水撤销、PO 重复行、旧编码 改名、免税税簿锁版、逐行 Bs 取整锁版等。

## 6. 审计边界、未决与后续

- 本轮是只读审计：未生产访问，未改代码，未修数据。报告文件是唯一新产物。当前快照本地 PostgreSQL 127.0.0.1:8000（v4.12.8），不是客户生产数据；实际生产是否有相同缺陷需要另取只读副本复核。
- 数据快照有 0 条 fiscal_document、tax_book_run/tax_book_entry、purchase_orders、suppliers、clientpaymentrecord、expenses、cash_movements、payroll_payment；这些链路的发现均为代码级/内存复现，不能视为“当前已发生错账”。
- 未验证：真实税控硬件/外部税簿与 Z 报告、浏览器端到端、真实并发（TEST_DB_URL）、数据迁移升级路径、权限矩阵的全量授权测试。
- 待业务确认：信用额度取消（F08）、销售分析毛额 vs 净额（口径）、成本缺失时利润显示 N/D 还是禁用页面、多个报表的保留/下线。
- 未解决数据异常：旧编码 040 的 2 条 UPDATE_STOCK 与 10 个空缺流水号（见上）；成本全 0 的来源（是否历史导入本身无成本）；3 张 header 税差 ±0.02。这些需要原始导入文件/数据库日志证据。

## 7. 建议处置顺序

1. **先停用对外数字**：shift 详情 summary、客户对账单 PDF、利润分析/导出、按支付方式报表。不要用这些签字/催收。
2. **P0 修代码**：F01 closed_at 默认值；F02 退款渠道；F03/F04 对账单；F05/F06 利润/支付口径；F09 stale CLOSING commit；F10 IGTF；F11-F13 库存撤销/采购重复/旧编码；F18 收款 request_id；F19 备份清理；F20 期初幂等；F21 PDF 权限。
3. **业务决策**：F08 信用额度、销售毛额/净额与 avg_ticket/margin 的对外命名、N/D 显示。
4. **备份后做数据修复**：F07 469 张旧单行口径（不要直接 UPDATE，要备份与复核）；回填成本或明确禁止看利润；追 旧编码 040 库存空号。
5. **补测试后再验收**：至少覆盖上面“测试空白”每项；用真实 PostgreSQL（设 TEST_DB_URL）跑并发；验收标准是旧账/新账同一口径、全量对账 0 差异、相关测试全绿。
6. **第二重复核**：修完后用同一份只读快照/重放脚本重新生成 summary、对账单、利润、税簿与 Z 报告，确认差异归零并记录证据。
