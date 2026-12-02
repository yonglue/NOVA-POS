# TOS ERP 补充审计结果：10.6 / 10.5 / 税控打印

- 日期：2026-12-01
- 基线：`main` `ddd3c09`；后端 `595 passed / 4 skipped`；前端 build 通过；主 E2E `41 passed`；报表 E2E `7 passed`
- 最新回归（2026-12-01）：后端 `601 passed / 4 skipped`；前端 build、`ui:check` 通过；主 E2E `41 passed`、报表 E2E `7 passed`（使用独立 SQLite 后端 + 独立前端端口）
- 范围：初始为静态审计；P1-1/P1-2/P1-3、P2-1、P2-3、P3 已修复并回归；P2-2 按“统一写入口径 + 对账脚本”完成缓解
- 结论：没有发现阻断上线的数据损坏级问题；发现 **3 个 P1 风险**，均已在本次修复；P2-1 已收口，其余为 P2/P3 和现场验收项。

---

## 10.6 数据库、迁移、并发

### P1-1 工资付款并发可超付（已修复）

`app/routers/payroll.py:2458` 用 `session.get(PayrollItem, item_id)` 读取应发/已发，`2470` 计算 `remaining`，`2490` 校验金额，随后直接写 `PayrollPayment` 并累加已发。全程没有 `with_for_update()`，也没有 `request_id` 幂等键或付款流水唯一约束。

两个并发请求同时读到相同 `paid` 时，都会通过 `amount <= remaining` 校验，最终同一员工可能被付两次。`PayrollPayment` 模型也没有防止重复付款的唯一键。

**修复**：`register_item_payment` 先做 `request_id` 幂等回放，再对 `PayrollItem` 加 `with_for_update()` 行锁，拿到锁后二次检查幂等记录；付款结果通过 `commit_idempotent()` 提交。前端打开付款弹窗时生成 `request_id`，提交时一并发送。未带 `request_id` 的老客户端仍兼容，但顺序重试仍可能重复付款，需后续升级客户端。

**验证**：新增 `test_payroll_payment_request_id_is_idempotent`；同键二次提交回放且只生成 1 条付款，同键不同金额返回 409 `IDEMPOTENCY_CONFLICT`。工资/客户相关 5 个测试文件 `30 passed`，后端全量 `596 passed / 4 skipped`。

### P1-2 客户回款 FIFO 核销无行锁（已修复）

`app/routers/clients.py:365` 解析客户，`383` 原子扣减客户总欠款，`386` 再调用 `allocate_payment_to_orders()`。总欠款扣减是原子的，但 `app/services/client_repayment.py:88/105` 读取待核销订单后直接在 Python 里累加 `paid_amount_usd`，没有对订单行加锁。

带不同 `request_id` 的两笔并发回款，可能都按旧 `paid_amount_usd` 计算订单未付额，导致同一订单被重复核销、另一订单少核销；客户总欠款看起来正确，但订单级分配已经错位。

**修复**：`allocate_payment_to_orders()` 改为按 `Order.id` 升序一次性 `with_for_update()` 锁住该客户全部未付清订单，再按到期日重排 FIFO；`target_order_id` 只从已加锁列表里取，且必须属于当前客户。这样既串行化同一客户的核销，也避免不同 target 顺序造成死锁。

**验证**：客户还款/退款/客户逻辑相关测试全部通过；后端全量 `596 passed / 4 skipped`。

### P2-1 审计日志与业务提交不同事务（已修复·全量同事务）

原 `app/services/audit.py` 的 `log_action()` 自己 `session.commit()`，异常只打印并 `rollback()`，不抛出；库存盘点、POS 退款、客户回款、采购收货等都是在业务 `commit_idempotent()` 成功后才写审计日志。高风险业务可能已经成功，但审计日志因数据库/磁盘异常丢失，接口仍返回成功。

**修复口径**：用户确认采用“全量同事务”，92 个 `log_action` 调用点全部迁移。`log_action()` 现在只 `session.add(AuditLog(...))` + `session.flush()`，不 commit、不吞异常；调用方在业务写入后、提交前写审计。业务提交失败或审计写入失败都会整体回滚；`commit_idempotent()` 调用点的审计前移，同键冲突回滚时审计也回滚。纯外部副作用接口（备份/恢复、文件导出）先写审计并显式 commit，再执行外部动作或返回文件。

**验证**：新增 `tests/test_audit_transactional.py`，模拟审计写入异常，确认业务写入回滚、不落库。后端全量 `597 passed / 4 skipped`。

**残余边界**：真实税控开票在发命令前先提交 SENDING 状态，避免进程崩溃丢失“可能已出票”的现场；最终结果审计仍与最终状态同事务提交。少数无业务 DB 写入的导出接口采用“写审计 + 显式 commit”。

### P2-2 金额字段普遍使用 Float（已缓解）

`app/models.py` 的订单、订单行、客户欠款、供应商应付、工资等金额字段基本是 `float`。当前计价层大量使用 `Decimal` 并按 2 位/4 位舍入，短期不会出明显偏差，但数据库层没有定点小数约束，长期对账、导出、跨币种折算仍有精度风险。

**已做**：新增 `app/services/money.py`，在 ORM `before_flush` 阶段把所有非比率/非数量的 Float 金额列统一到 4 位小数（`ROUND_HALF_UP`），覆盖所有新增与修改写入；新增 `scripts/audit_money_precision.py` 扫描存量尾差，并校验订单、订单行、采购单、工资单的核心勾稽关系。当前业务库扫描结果 `OK`。

**残余**：历史金额列仍是数据库 `Float`，尚未逐列迁移到 `Numeric(18, 4)`；新表/新字段继续要求 `Numeric`。全表迁移需单独评估锁表、回滚与导出兼容。

### P2-3 工资期重叠校验没有数据库唯一约束（已修复）

`app/routers/payroll.py:2133` 先查日期重叠再创建，`PayrollPeriod` 没有 `(period_start, period_end, period_type)` 唯一约束。两个并发创建请求都可能通过查询，生成重叠期间。

**修复**：`PayrollPeriod` 增加 `uq_payroll_period_range_type` 唯一约束，迁移 `d2e3f4a5b6c7` 同步落库；应用层日期重叠校验保留，数据库作为最终防线。新增回归测试确认重复期间提交触发 `IntegrityError`。

### P3 其他（已修复）

- `operation_key` 超过 96 字符时保留 operation 前缀并追加完整输入 SHA-256 摘要，既不溢出 `OperationRequest.key`，也保持同输入稳定、不同输入不碰撞。
- `b6d4e2f1a9c3` 迁移改为自带归一化函数，不再 import 运行时 `app.utils.search_text`；已有库无需重跑。
- SQLite 外键默认改为开启（`TK_SQLITE_FK` 默认 `1`）。新增迁移 `e3f4a5b6c7d8` 修复历史遗留的 `inventorytransaction` / `order_items` 仍指向 `autopart` 的外键；历史迁移本身保留旧引用，避免降级链断裂。
- `App.vue` 的报表入口已移除 `users:manage`，只有用户管理权限的账号不再看到 Reports 菜单。

### 迁移结论

- 77 个 revision，单 head `e3f4a5b6c7d8`。
- 存在 merge revision `9c1d2e3f4a5b`，合并 `e8f9a0b1c2d3` 与 `f9a0b1c2d3e4`。
- 75 个迁移全部有 `downgrade()`；未发现缺失 `down_revision`；未发现 `nullable=False` 且无 `server_default` 的 `add_column`。
- 未发现需要立即回滚的迁移结构问题。

---

## 10.5 前端 UI 与交互

### P1-3 POS 正单使用 Mock 税控时，小票仍打印为 FACTURA（已修复）

`app/fiscal/service.py:163` 在没有默认终端时自动创建/返回 `MOCK-01`；`app/models.py:681` 的 `fiscal_mode_enabled` 默认是 `true`。也就是说新库默认就是税控模式，且自动落到 Mock 终端。

`frontend/src/components/PosView.vue:2632` 只要拿到 `fiscalDoc` 就把标题设为 `FACTURA`，`2640` 的 `non_fiscal` 只在没有 `fiscalDoc` 时为真。`app/fiscal/service.py:1201` 明明已经返回 `mock` 标记，但 POS 打印数据没有使用它。

结果：Mock 发票号 `MOCK-00000001` 会被打印成一张没有“MOCK / 不作正式发票”标识的 FACTURA。`FiscalInvoiceView` 有 `MODO MOCK` 提示，但收银小票没有。

**修复**：POS 打印数据带 `is_mock`，`receipt.js` 在 Mock 时输出 `MOCK · NO VÁLIDO COMO FACTURA`，非税单仍输出 `NO VÁLIDO COMO FACTURA`；`usePosPrint` 的历史补打/预览也带 `is_mock`；`print-agent` 的 ESC/POS 在 Mock 时加 `*** MOCK - NO VALIDO COMO FACTURA ***`，并把固定 `Factura:` 改为 `document_title`。前端 build 通过，构建产物已包含 Mock 文案。

**后续可选**：把新库默认 `fiscal_mode_enabled` 改为 `false`，由管理员显式开启；这会改变新装机的默认收银模式，本轮未动，等现场确认后再做。

### P2-1 标签 A4 排格

已核对三套预设的 A4 网格：
- 30×50：6 列 × 5 行，宽 `6*30 + 5*2.8 = 194mm`，正好等于 A4 可用宽度；
- 40×60：4 × 4，宽 178mm；
- 50×70：3 × 3，宽 162mm。

高度均在 281mm 内，没有越界。80mm 热敏是 `@page size: 80mm 标签高`，依赖浏览器/驱动接受自定义纸张高度，必须现场打印确认，不能只看 Chrome 预览。

### P3 UI 一致性

- `npm run ui:check` 仅剩 `PartLabelModal.vue` 2 处写死 `bg-white`，属于标签纸底色，可保留。
- 原生 `<table>` 9 个文件、原生 `<button>` 124 处，属于组件迁移债，不是本轮 bug。
- `App.vue` 的 `canAccessReports` 曾把 `users:manage` 也算作报表入口；已从 `REPORT_PERMISSIONS` 移除，只有用户管理权限的账号不再看到 Reports 菜单。

### 截图验收点

1. `superadmin` 侧栏有 Auditoría；`admin` 侧栏无 Auditoría；直接请求审计接口 403。
2. `shift:report` 账号能进 Cierre，但关账按钮必须要求管理员密码/员工条码。
3. POS 大额 USD/Bs 不穿出左栏，Cobrar 按钮尺寸不塌。
4. 标签 30×50 / 40×60 / 50×70 预览与 A4 排格；无条码时名称垂直居中。
5. 80mm 热敏单张居中、不被裁切；这是物理验收项。

---

## 税控 / 打印补充审计

### 已验证

- HKA80 驱动支持 `probe / get_status / issue_invoice / report_x`；`report_z` 默认禁用，必须显式 `allow_z=True`，避免误关 fiscal 日。
- 真实终端开票会先读状态，检查 `ready` 与 `fiscal_transaction`；超时/未知状态进入 `UNKNOWN`，不做自动重发。
- POS 打印优先走本地 print-agent；失败提示后降级浏览器打印。
- print-agent 只监听 `127.0.0.1:8899`，不对外网开放。

### 风险

1. **Mock 小票标识缺失**：见 P1-3，是税控与打印交叉的最高优先级。
2. **新库默认税控模式 + 自动 Mock 终端**：如果没有真实税控机，系统会默认用 Mock 出“发票”。必须显式提示，不能把 Mock 当正式发票。
3. **HKA80 仅验证 S1/X，SENIAT 未联调**：真票、Z 报告、SENIAT 上传仍未完成，属于现场/外部联调项。
4. **print-agent 无鉴权**：仅本机监听，风险有限；如果未来改成局域网共享，必须加 token。
5. **代理连接超时 2.5 秒**：未安装代理时每单会先等 2.5 秒再降级浏览器打印，收银体验会变慢；可缓存“已知离线”状态，减少重复等待。

---

## 建议修复顺序

1. **P1-3 Mock 小票标识**（已修复）
2. **P1-1 工资付款并发**（已修复）
3. **P1-2 客户回款核销并发**（已修复）
4. **P2-1 审计日志口径**（已修复：全量同事务）
5. 其余 P2/P3 和现场验收
