
### 2026-11-13 闭环检查 #1：采购→入库→库存→应付

**结论**：收货侧（进）基本闭环；付款侧（出）未闭环。

**已确认问题**
1. 结构性：金额列全为 `float`（Supplier.debt_usd / PO.total_amount_usd / paid_amount_usd / Product.cost_price / Client.debt / Order.total_usd），与 ARCHITECTURE「Numeric/Decimal」矛盾；现靠 SQL `ROUND(...,2)` 补丁，绕开该 SQL 的写入点会漏精度。
2. 供应商 `debt_usd` 与 `PurchaseOrder.paid_amount_usd` 是两套并行计数器，无分配台账；`SupplierPaymentRecord` 不记录核销到哪张 PO，FIFO 回放依赖顺序，可发散。
3. `pay_supplier` 无 try/except，`log_action` 在 commit 之后；commit 成功 + 审计抛错 → 返回 500（假失败），用户重试存在重复扣款风险。
4. `receive_purchase_order` 同样 `log_action` 在 commit 后；审计失败 → 500，但库存/AP 已提交，重试得 PO_ALREADY_RECEIVED（假失败）。
5. FIFO 分配 `po.paid_amount_usd += remaining` 为 ORM 读改写，非 SQL 原子；多单 float 累加可能残留尾差被静默丢弃。
6. 状态字面量风格不一致：`PENDING/RECEIVING/CANCELLED` 大写，`received` 小写；现有前后端筛选一致，无当下 bug，新增代码按大写写 `RECEIVED` 会断。
7. 文档债：ARCHITECTURE/HANDBOOK 写 `AutoPart`，代码实为 `Product`（表 `products`）。
8. 加权成本公式依赖 `stock>=0`；负库存（盘点/POS 超卖）会污染 cost_price。
9. `update_supplier_debt` 未加 `synchronize_session=False`，`func.round` 无法在 Python 求值，session 中 supplier 对象可能 stale。

**未触发但需留意**
- `po.paid_amount_usd = 0.0` 收货时强制归零：若流程改为预付定金再收货会覆盖已付。
- `RECEIVING` 为瞬时态，靠 rollback 兜底；若未来单独 commit 将成僵尸态（前端无此分支）。

### 2026-11-13 闭环检查 #2：POS→挂账→还款

**结论**：主路径闭环（原子扣债 + FIFO 核销 + 幂等 request_id 齐全），但台账与异常路径有资损风险。

**已确认问题**
1. **Client 信用额度=0 语义分裂（UI 与后端矛盾）**：后端 `debt > credit_limit` → 0 即禁挂账；前端 `PosView.vue:1164,1523` 用 `Number(c.credit_limit) || 500` → 0 被当 500 展示，用户看到 $500 额度但下单被拒。
2. **`ClientPaymentRecord.reference_no` 双用**：幂等查 `reference_no == X-Request-Id`，写入 `if req_id and not reference_no`。若 payload 同时传业务 reference_no → X-Request-Id 不落库 → 弱网双击双扣。
3. **Client.debt 与 sum(Order 未付) 双计数器无台账**：`ClientPaymentRecord` 不记核销到哪张 Order；FIFO `remaining_pay` 循环结束仍 >0 时静默丢弃，两套账本可发散。与供应商 AP 完全同构。
4. **`log_action` 假失败**：POS 下单/退款/还款三处 commit 后调 log_action，抛错 → 500。POS 下单有 request_id 幂等兜底；还款受 #2 影响可双扣；退款靠状态判定不资损但 UX 差。
5. **退款后 `Order.paid_amount_usd` 未重置**：status=REFUNDED 但 paid 保留原值。`reports.py:416` 明确"毛销售额含 REFUNDED"→ 毛销售额虚高，需业务确认是否预期。
6. **预校验 TOCTOU 错误提示错位**：并发时原子 UPDATE 失败，UI 显示"信用额度不足"而非"额度被并发占用"。

**POS 幂等 ✅**：前端 `PosView.vue:2233` 每次结账都传 `request_id`（`pendingRequestId || makeRequestId()`），链路完整。

### 2026-11-13 闭环检查 #3：销售→库存扣减

**结论**：POS 主路径闭环，但手工调整/导入是薄弱点。

**✅ 闭环点**
- `pos_checkout.prepare_order_items`：`where(stock >= qty).values(stock=Product.stock - qty)` + `rowcount!=1` → 400，原子防超卖 ✅
- 全循环一次 commit，任一项失败全回滚 ✅
- FMCG 插件无独立库存路径（`wallet.py / unit.py / exceptions.py` 无 `.stock` 命中）✅

**❌ 已确认问题**
1. **`parts.py:229 part.stock = stock` 非原子直接赋值**（商品编辑/盘点），与 POS/收货原子路径不一致，并发可丢更新。
2. **`transactions.py:160-184` 手工调整**：
   - `new_stock = old_stock ± qty` 作为 `balance_after` 来源，并发下错误（应为 SQL 层返回或 refresh）
   - **SUBTRACT 分支（179行）无 `stock >= qty` 条件** → 可扣成负数
   - 与 POS/收货路径相反，未做原子守卫
3. **`exports.py:246 existing.stock = stock_val` 导入覆盖**：非原子、无视并发、不写 InventoryTransaction，admin 批量导入可静默丢失其他路径的并发扣减。
4. **`reports.py:416` 毛销售额含 REFUNDED**：业务口径，叠加 #2.5 的 `paid_amount_usd` 不清零 → 报表数字可能被业务误读。需产品确认口径。
5. **盘点负调整**（`transactions.py:179` 允许负库存）→ 后续收货的加权成本公式 `(stock*cost + qty*price)/(stock+qty)` 在 stock<0 时污染 cost_price（#1 已登记，此处为触发源）。

**时区口径 ✅**：`due_date` VE naive、汇率快照 `RateSnapshot` dataclass frozen。

### 2026-11-13 闭环检查 #4：费用 / 汇率时点

**结论**：汇率入口三重分裂，Expense 双字段在报表侧被误用。

**❌ 已确认问题**
1. **汇率 4 处不同源**：
   - POS 下单 `pos.py:127` 直接采信前端 `payload.bcv_rate`，违反 fx.py「绝不采信客户端」铁律
   - 报价 `quotations.py:61` 用 `bcv.get_official_rate()` 在线抓取，绕过 DB 手动设置、无缓存
   - 还款 `clients.py:260` 用 `clients.get_local_rate()` 仅读 DB、无在线兜底、硬编码 36.50
   - 报表用 `fx.get_effective_rate()` 权威入口（唯一正确）
   - 后果：同一笔生意销售单/报价单/还款/报表的汇率可四值不同，账实不符。
2. **汇率精度虚标**：`settings.py:75 settings.bcv_rate = round(payload.rate, 2)` 只存 2 位，但 `fx.RateSnapshot` 声称 `quantize(0.0001)`。
3. **Expense 双字段误用**：写入时 `expense_date`(VE) + `created_at`(UTC) 均落库 ✅；列表 `expenses.py:48` 按 `expense_date` 过滤 ✅；**报表 `reports.py:477` 按 `created_at`(UTC) 过滤** ❌ → 委内瑞拉 20:00 后创建的开支在报表中归入次日/次月，与列表口径分裂。

**✅ 闭环点**
- `Order.created_at` VE naive，报表用 VE 零点（`reports.py:85` 明确注释）✅
- `fx.to_usd` 金额 0.01 / 汇率 0.0001 精度声明 ✅
- `RateSnapshot` frozen dataclass 防篡改 ✅

### 2026-11-13 闭环检查 #5：审计闭环

**结论**：主要资金路径有审计，但审计与业务非原子、报价单完全无审计。

**✅ 设计点**
- `log_action` 内部 commit + 吞异常 + rollback，有意让审计独立事务不阻断业务（源码注释明确）

**❌ 已确认问题**
1. **审计与业务非原子**：业务 commit 成功后 log_action 独立 commit，失败只 print。业务成功+审计失败 = 审计静默丢失，无告警、无兜底队列。
2. **报价单完全无审计**：`quotations.py` 3 commit、0 log_action。报价→转收银资金链关键节点无审计痕迹。
3. **`categories.py` / `units.py` 零审计**：低价值但一致性缺失。
4. **部分 commit 缺审计**：purchase_orders.py 供应商 CRUD（L76/104/128）、parts.py L154 创建商品、pos.py held_orders（L400/415）、inventory.py 缺 1 处、auth.py 缺 4 处（登录失败/登出/改密等）。
5. **log_action rollback 污染 session 的脆弱契约**：现所有调用点在 return 前，安全；新增代码若在 log_action 后继续用 session 会 PendingRollbackError。

### 2026-11-13 闭环检查 #6：授权 / 离线

**结论**：离线只支持 POS 订单（比要求更严格），License 校验完备；但存在权限越权漏洞。

**✅ 闭环点**
- 离线队列仅 POS 订单，财务交易（还款/付款/退款）均不入队，比 ARCHITECTURE「财务交易禁止自动合并」更严格
- 幂等链完整：local_id → request_id，4xx 坏单跳过、5xx 中止重试
- License：is_frozen() 开发跳过、strict_verify() 打包强校验、心跳 30 分钟重验

**❌ 已确认问题**
1. **`expenses.py` 写操作挂只读权限 `financial:view`**（L58 创建，更新/删除同）：任何能看财务报表的用户可创建/删除开支。源码注释自认「后续可换 financial:manage」→ 未完成。
2. **离线 4xx 坏单永久卡住**：sync_error 标记后 continue，UI 若无清理入口，坏单永远 pending（需查前端 OfflineIndicator）。

### 2026-11-13 闭环修复记录

**已修复**
- 还款幂等键独立落库：`39b4eba`。
- 开支写权限收紧为 `financial:manage`：`4818d1f`。
- POS、报价、还款统一使用权威汇率：`d7f842a`。
- 手工库存调整和商品编辑使用原子更新：`ad8e46e`。
- 费用报表改按委内瑞拉业务日期过滤：`b8674cf`。
- 报价创建、更新、删除增加审计；离线 4xx 死信提供清理入口：`96a8a4a`。
- 文档模型名统一为 `Product`；采购单收货状态统一为 `RECEIVED`，并新增旧值数据迁移。

**仍待处理**
- 信用额度为 0 的语义待产品确认；AR/AP 核销台账需另行专项处理。
