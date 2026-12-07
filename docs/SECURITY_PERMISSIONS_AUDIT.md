# 账号权限颗粒度审计（2026-11-30）

> 4.12.0 追加（2026-12-07）：流水读取/导出恢复 `transactions:history`；关班差异 >0.01 必须管理员密码/员工条码真实授权；税控 `UNKNOWN` 禁止自动重试。本文其余内容是 2026-11-30 / 2026-12-05 的快照。

范围：`frontend/src` 的可见性/门禁、`app/deps.py` 权限模型、`app/routers` 的接口依赖、`frontend/src/utils/staffPermissions.js` 的岗位模板。结论按“能否造成越权、数据泄露、税控合规风险”排序。

## 结论

整体不是“前端裸奔”：后端大多数写接口都有 `RequirePermission`，成本/利润也有序列化裁剪。问题集中在 **少数权限过宽、前后端门禁不一致、税控操作可被非管理员触发**。

| 级别 | 问题 | 位置 | 影响 |
|---|---|---|---|
| P0 | 税控页硬编码“MODO MOCK”，实际调用真机开票（已修） | `frontend/src/components/FiscalInvoiceView.vue` | 收银员以为在打模拟票，实际生成合法 fiscal 凭证 |
| P0 | 税控模式只在 UI，后端接受客户端传 `document_kind`（已修：收银员拦截，店长显式例外） | `app/routers/pos.py`、`app/schemas.py:145` | 税控开启时仍可提交 `INTERNAL_SALE`，绕过税控开票 |
| P0 | `users:manage` 可人工回填 FAILED/UNKNOWN fiscal 文档（已修：改 `fiscal:manual`，店长保留） | `app/routers/fiscal.py` | 手工补真实发票号/控制号，覆盖税控异常 |
| P1 | `pos:access` 可读全部销售流水、客户电话/RIF/地址、逾期应收（已修：`sales:history_all` / `clients:pii` / 催收权限） | `app/routers/pos.py` | 收银员可枚举全店订单和客户资料，不限于本班 |
| P1 | `pos:refund` 权限实际未使用（已修：UI 与接口都要求 `pos:refund`） | `frontend/src/components/PosView.vue`、`app/routers/pos.py` | 有/无 `pos:refund` 都能看到退款入口；权限勾选无效 |
| P1 | 审计日志“查看要 admin、导出只要 users:manage”（已修：统一 `audit:view`） | `app/routers/audit_logs.py`、`app/routers/exports.py`、`app/services/report_center.py` | 店长不能看页面，但可直接导出全部审计日志 |
| P1 | `pos:access` 可读全店待开票队列、税控文档、终端串口（已修：本人/`sales:history_all`/`fiscal:manage`） | `app/routers/fiscal.py`、`app/fiscal/service.py` | 任意收银员可枚举全店待开票订单、发票号、客户名/RIF |
| P1 | 订单/报价单 PDF/图片按 ID/单号直接下载，无归属校验（已修：本人/`sales:history_all`/`quotations:export`） | `app/routers/quotations.py` | 可越权预览、打印、带走别人的客户单据与订单明细 |
| P1 | `clients:view` 可看任意客户档案、对账单/账龄并导出 PII（已修：档案字段需 `clients:pii`；账本需 `financial:view`/`sales:history_all`/`clients:manage`；导出需 `clients:pii`） | `app/routers/clients.py`、`app/routers/exports.py` | 收银员可读全店客户电话/RIF/地址、历史流水与欠款 |
| P1 | `manager` 模板接近管理员（40/42，仅缺 `db:maintenance` 与旧总括 `procurement:manage`） | `frontend/src/utils/staffPermissions.js` | 按用户决定保留店长的用户/税控/工资权限，不拆 manager |
| P2 | 前端从 localStorage 读 role/permissions | `frontend/src/composables/useAuth.js:23-35` | 可改本地 role 解锁 UI；后端多数接口仍拦住，但不是安全边界 |
| P2 | Sidebar 不展开旧总括权限（已修） | `frontend/src/components/Sidebar.vue` | 旧账号菜单比后端实际权限少，功能不一致 |
| P2 | 移动报表权限只算一次，不是 computed（已修） | `frontend/src/mobile/MobileReportsView.vue` | 权限被收回后页面可能继续显示到刷新 |

## 第一刀落地（2026-11-30）

- **税控页真假标识** `FiscalInvoiceView` 从默认终端 `driver_key` 派生 `MOCK / FISCAL REAL / SIN TERMINAL`；真机必须勾选额外确认，未知终端直接禁止确认，不再硬编码 `MODO MOCK`。
- **后端 fiscal 强制** `POST /api/pos/orders` 在 `fiscal_mode_enabled=true` 时拒绝 `INTERNAL_SALE`；收银员没有 `fiscal:internal_sale` 不能绕过。店长保留该显式例外，仍可走内部销售单。
- **权限码拆分** 新增 `fiscal:manage`（税控模式/终端）、`fiscal:manual`（人工补票）、`fiscal:internal_sale`（税控期内内部单）。manager 模板与已有 manager 账号通过迁移 `c6d7e8f9a0b1` 补齐三项；`settings:manage`/`users:manage` 不再自动附带税控高危能力。
- **门禁替换** 终端探测/注册/设默认改 `fiscal:manage`；人工补票改 `fiscal:manual`；税控模式开关仍走 `settings:manage` 入口，但字段级要求 `fiscal:manage`。
- **验证** 后端全量 `544 passed / 4 skipped`；前端 `npm run build` 通过。

## 第二刀落地（2026-11-30）

- **销售历史范围** `GET /api/pos/orders`、`GET /api/pos/orders/paginated` 默认只查 `Order.operator == 当前账号`；只有 `sales:history_all` 才返回全店。分页接口的 `today_stats`（销售额、单量、待收）同步按本人/全店收口，不再给收银员全局营业额。
- **客户 PII** 历史里的 `client_phone`、`client_rif`、`delivery_address`、`client_ref` 只有 `clients:pii` 才下发；`clients:manage` 自动隐含 `clients:pii`（能编辑客户档案的人本来就看得到）。逾期应收从 `pos:access` 改为 `fiado:pay` / `financial:view` / `sales:history_all` 三者任一。
- **退款** `POST /api/pos/orders/{id}/refund` 与 `PosView` 退款入口都要求 `pos:refund`；它只代表“可发起”，管理员密码 `assert_refund_redline` 仍是第二道红线。收银员默认无此权限，看不到退款按钮。
- **审计日志** 查看、导出、报表中心 `audit` 统一为 `audit:view`；manager 模板与迁移回填保留该权限，避免“能导出但看不到页面”的错位。
- **Dashboard** `dashboard-summary`、`trend-7days` 要求 `financial:view`；`dashboard/stats` 对无财务权限的账号移除营业额/客单价/零售额字段，只保留单量等业务量；Dashboard tab 也按 `financial:view` 显示。
- **前端门禁** `can-view-sales-history` 改为 computed；`MobileReportsView` 两个权限布尔改为 `computed`；`Sidebar` 使用 `expandLegacyPermissions` 展开旧总括权限。
- **权限码** 新增 `sales:history_all`、`clients:pii`、`audit:view`；manager 模板 40/42（仅缺 `db:maintenance`、旧总括 `procurement:manage`），accountant 补 `sales:history_all`、`clients:pii`。已有账号由迁移 `e8f9a0b1c2d3` 回填。
- **验证** 后端全量 **550 passed / 4 skipped**；前端 `npm run build` 通过；`ui:check` 仅保留 `PartLabelModal.vue` 两处历史 `bg-white`。

## 第三刀落地（2026-12-01）

- **税控队列与文档** `GET /api/fiscal/pending-invoices`、`GET /api/fiscal/documents` 默认按 `Order.operator == 当前账号` 过滤；只有 `sales:history_all` 或 `fiscal:manage` 看全店。无 `clients:pii` 时 `client_rif` 返回 null。`POST /api/fiscal/orders/{id}/request`、`/invoice` 和文档重试都校验订单归属，收银员不能给别人的订单补开票。
- **报价单/订单下载** `GET /api/quotations/download/{record_id}`、`/api/quotation/pdf/download`、`/api/quotation/image/download` 都按 `Order.operator` / `QuotationRecord.operator` 校验；`sales:history_all` 或 `quotations:export` 才允许跨人。删除“无单号时返回最新 PDF”的全局兜底；`mark-converted` 也校验报价单和订单归属。
- **客户账本** 客户对账单 PDF/JSON、对账单图片、账龄、未结清订单查询改为 `RequireAnyPermission("sales:history_all","financial:view","clients:manage")`；客户导出改为 `clients:pii`。前端 `ClientsView` 对无账本权限的账号隐藏“Estado de cuenta”入口，并停止自动拉账龄。
- **设备面** `/api/fiscal/serial-ports` 收紧为 `fiscal:manage`；`/api/fiscal/terminals` 保留 `pos:access` 只读，供收银页判断 Mock/真机。
- **验证** 后端全量 **554 passed / 4 skipped**；前端 `npm run build` 通过。新增 `tests/test_fiscal_quotation_scope.py` 覆盖税控队列/文档归属、跨人补开票、报价单/订单 PDF/图片/转单 IDOR、客户账本与导出。

## 第四刀落地（2026-12-01）

- **客户档案字段级脱敏** `GET /api/clients`、`GET /api/clients/paginated`、`GET /api/clients/{id}` 统一走 `_client_payload`：没有 `clients:pii` 时 `phone`、`address`、`rif_or_cedula`、`notes` 返回空字符串，`search_words` 始终不下发。`clients:manage` 仍通过 `clients:pii` 隐含看到完整档案。
- **POS 开票最小资料** 新增 `GET /api/clients/{id}/invoice-profile`，只返回 `id/name/store_name/rif_or_cedula`，不返回电话和地址；POS 选中客户后按需拉取 RIF，不再依赖客户列表里的完整字段。
- **脱敏后的搜索便利** 新增 `GET /api/clients/lookup`，按名称/编号/店铺/电话/RIF 匹配，但只返回 `id/client_code/name/store_name/client_type/discount_percent/payment_terms/debt`，不返回电话/地址/RIF；无 `clients:pii` 时客户列表和 POS 选客改走该接口，避免脱敏后按电话/RIF 找不到人。
- **前端** `PosView` 在 `quoteClientId` 变化时拉取开票最小资料；客户选择器搜索提示改为“nombre, código o tienda”，不再承诺按电话/RIF 搜索（这两项已从基础列表脱敏）。
- **验证** 后端全量 **555 passed / 4 skipped**；前端 `npm run build` 通过。`test_fiscal_quotation_scope.py` 增加客户档案脱敏与 invoice-profile 最小字段断言。

## P0 详述

### 1. “MODO MOCK”与实际开票不一致

`FiscalInvoiceView` 顶部固定显示 `MODO MOCK`，确认弹窗标题是 `Emitir factura Mock`，提示文字明确写“no se conecta a una máquina fiscal real y no consume numeración SENIAT”。但 `confirmIssue()` 调用的是 `/api/fiscal/orders/{order_id}/invoice`，没有 mock 分支。

只要默认终端是真机，这张“Mock 票”就是真票。入口在 `FiscalCashierView`，任何有 `pos:access` 的收银员都能打开队列，有 `pos:checkout` 就能确认。这是当前最危险的误操作，不是权限颗粒度能补救的。

修复：从后端返回的 default terminal / driver_key 派生 `isMock`，不要硬编码；真机确认弹窗必须显示“REAL / 税控号 / 当前终端”，并把“Emitir factura Mock”改为“Emitir factura fiscal real”。

### 2. 税控模式只是 UI 开关

`settings.fiscal_mode_enabled` 只影响前端 tab 和打印路径；后端 `POST /api/pos/orders` 直接接受 `payload.document_kind`，默认 `INTERNAL_SALE`，没有在 fiscal mode 下强制 `FISCAL_INVOICE`。有 `pos:checkout` 的用户可以构造请求绕过税控。

同时 `settings:manage` 可以：
- `POST /api/settings` 把 `fiscal_mode_enabled` 设为 false；
- `POST /api/fiscal/terminals/{id}/default` 把 `MOCK-01` 设回默认（接口注释明确允许）。

店长模板包含 `settings:manage`，所以店长可以关税控、切 Mock。对“所有销售必须合法税控开票”的门店，这是合规漏洞。

修复（已执行）：税控模式开关、默认终端切换、终端注册/探测改为独立 `fiscal:manage`；`pos/orders` 在 fiscal mode 下默认拒绝 `INTERNAL_SALE`，只有显式拥有 `fiscal:internal_sale` 的店长可走内部单。`settings:manage` 不再自动附带税控高危能力。

### 3. 手工回填 fiscal 文档权限错位

`POST /api/fiscal/documents/{id}/manual` 的注释写“管理员人工回填”，实际依赖是 `RequirePermission("users:manage")`。店长有 `users:manage`，可以给 FAILED/UNKNOWN 文档写入真实发票号/控制号。

修复（已执行）：改为 `RequirePermission("fiscal:manual")`；manager 模板与已有 manager 账号通过迁移补齐，保留店长能力，但不再由 `users:manage` 间接获得。

## P1 详述

### 4. `pos:access` 的销售数据范围过宽

`GET /api/pos/orders` 和 `/api/pos/orders/paginated` 都只要求 `pos:access`，查询没有按 `operator` 或当前 shift 过滤：
- 返回全店订单，不限本收银员；
- 返回 `client_phone`、`client_rif`、`delivery_address`、`payment_reference`；
- 返回 `today_stats.sales` 全店今日销售额；
- `/api/pos/receivables/overdue` 也只要 `pos:access`，返回全店逾期客户。

前端还把 `can-view-sales-history` 硬编码为 `true`。结果是收银员不仅能卖货，还能看全店销售和客户资料。

修复：新增 `sales:history`/`sales:read_all`；默认只返回 `operator=actor.username` 或当前 shift，跨人查询要求 `sales:history`；电话/RIF/地址做字段级裁剪；逾期应收改为 `fiado:pay` 或 `financial:view`。

### 5. `pos:refund` 是死权限

`PosView.vue` 中 `canRefundOrders = hasPermission("pos:access")`，不是 `pos:refund`；后端退款接口也只要求 `pos:access`，真正拦截靠 `assert_refund_redline()` 的管理员密码。因此：
- 没有 `pos:refund` 的收银员照样看到退款按钮；
- 有 `pos:refund` 的店长也不能自己授权退款，仍要 admin 密码；
- 权限矩阵里的“Procesar devoluciones”是空开关。

修复：入口用 `pos:refund`；后端 `RequirePermission("pos:refund")`；如果仍要保持“所有退款必须 admin 密码”，那就删掉这个权限或改成“可发起退款”的明确语义，避免 UI 欺骗。

### 6. 审计日志门禁不一致

`GET /api/audit-logs` 是 `require_admin`，`GET /api/export/audit-logs` 是 `users:manage`，报表中心 `audit` 也是 `users:manage`。店长看不到审计页面，却可以直接导出全量审计 CSV/XLSX/PDF。

修复：统一为 admin；如果确实要让店长看，就把查看接口也改成 `users:manage`，不要一边禁一边放。

### 7. `manager` 模板接近 admin

`ROLE_TEMPLATES.manager` 含 37 个权限码，覆盖 POS、库存、客户、采购、财务、工资、设置、用户、税控配置；只缺 `db:maintenance` 和 `procurement:manage`（后者被 6 个采购叶子权限覆盖），功能上接近 38/39。这意味着“店长”可以：
- 管理用户、重置员工密码；
- 改税控模式和默认终端；
- 手工补 fiscal 票；
- 导出审计日志；
- 发工资/批工资；
- 改公司配置和 BCV 汇率。

如果这是 owner 想要的“店长=全权”，那是产品选择；如果不是，当前颗粒度不够。建议拆成 `store_manager`（日常运营）、`finance_manager`（财务/工资）、`fiscal_admin`（税控）三个角色。

## P2 说明

- **localStorage 角色**：`useAuth.readStoredUser()` 直接信任本地存的 `role/permissions`，`usePermissions` 对 `admin` 直接全放行。改 localStorage 可以解锁 UI，但 token 对应的数据库角色不会变，后端大多数接口仍会 403。不要把它当安全边界；前端只做体验，服务端必须继续以 DB 为准。
- **Sidebar 旧权限**：`usePermissions` 会展开 `procurement:manage` 等旧总括权限，Sidebar 只看原始数组。旧账号会出现“后端能做、菜单看不到”的不一致。
- **移动报表**：`canViewFinancial`/`canViewInventory` 是普通常量，权限热刷新后不会重新计算，直到组件重挂载。

## 建议修复顺序

1. 先修 `FiscalInvoiceView` 的 Mock/Real 文案和真机确认，避免误开真票。
2. 后端强制 fiscal mode 与 `document_kind`，把税控开关/默认终端/Mock 回退收归 admin。
3. `fiscal/manual` 改 admin-only。
4. 给销售历史加 `sales:history` 或按 operator/shift 过滤，裁掉客户电话/RIF/地址。
5. 接通 `pos:refund`，统一审计日志门禁。
6. 再决定是否拆 manager 角色；这一步影响面最大，最后做。

审计后已执行第一刀（税控）与第二刀（销售历史/PII/退款/审计/Dashboard）；P2 的前端缓存与移动报表响应式已同步处理。

## 2026-12-01 更新：Auditoría 只对 super_admin

- 后端 `GET /api/audit-logs` 与 `GET /api/export/audit-logs` 已改为 `require_super_admin`；普通 `admin`、manager 和仍带 `audit:view` 的历史账号统一 403。
- 前端 `Sidebar.vue` / `App.vue` 继续按 `role === "super_admin"` 隐藏入口；`UsersView` 与 manager 模板已移除 `audit:view` 权限颗粒。
- 本机数据库已创建 `superadmin` 账号，并把 `admin` 的角色从 `super_admin` 降为 `admin`。部署到其他环境时需要同步角色，否则库里角色仍是 `super_admin` 的 admin 仍会被放行。
- 忘记密码：`POST /api/auth/reset-admin` 支持可选 `username` 与 `new_password`，用安全 PIN 可重置指定管理员；默认仍重置 `admin`。


## 2026-12-01 Copilot 全量审计复核

- 报表中心的审计 section 和 `all` 导出已补 `super_admin` 硬门禁；普通 admin 不再能旁路。
- 客户对账单 PDF 与图片下载已要求 `clients:pii`；`statement-data` 不含 PII，仍按原权限提供。
- 全局未处理异常与采购收货异常不再向客户端返回异常原文。
- License 激活重复定义已删除，正式 License 会作废试用。
- License 到期只读期允许 `reset-admin`，保证忘记密码可恢复。
- 已完成第二轮收口：IGTF 服务端权威计算、严格模式 JWT 提示与阻断分离、盘点/批量出入库幂等、备份 uploads 部分成功状态、打印降级 E2E。详见 `docs/LOG.md` 2026-12-01 第二轮条目。

## 2026-12-05 第五刀（审计批次 3：P1–P4）

这一轮不是“扩大权限面”，而是把**写接口错挂只读权限**和**通配符兜底过宽**两类问题收掉。四条都已改代码并有测试，回滚命令见 `docs/AUDIT_2026-12-05_FINDINGS.md`。

### P1 `POST /api/pos/shift-handover` 用只读权限就能写关账台账

这是一个写接口：给定已关班的现金流，落一条 `CLOSED` 钱箱记录。原来挂 `RequirePermission("shift:report")`——而 `shift:report` 的定位是“只读报表”。等于给只读岗位发了伪造关账台账的能力。

修复：改 `RequirePermission("shift:manage")`。接口本身已 `deprecated=True`，有 OPEN 班次时返回 409，正常路径不该再调用它。

### P2 `GET /api/pos/cash-close` 的 GET 里开钱箱

原来 GET 一进来就 `shifts.ensure_daily_shift()` + `commit()`：只读报表角色（`shift:report`）打开一次日结页，就凭空多出一个 `OPEN` 钱箱。幽灵钱箱会一直挂着到有人关它，日汇总也会被它挡住。

修复：GET 保持只读语义。

- 已有本人当日钱箱 → 返回它；有 OPEN 班次 → 返回该班次。
- 只有 `pos:checkout` 的账号才允许“当天第一次打开时自动建日结钱箱”，并写 `SHIFT_AUTO_DAILY` 审计。
- 纯报表角色拿到空载荷（含 `created=false`），不产生任何写副作用。

### P3 `GET /api/pos/orders/paginated` 带 `client_id` 就跳出范围

原逻辑 `if client_id is not None: base.where(...)`——一旦带客户 ID，就**不叠加** `_scope_pos_orders`。收银员可以拿客户 ID 逐个枚举全店流水，绕开本人/全店范围。

修复：`client_id` 分支也叠加范围，除非有 `fiado:pay` / `financial:view` / `sales:history_all`。保留客户对账需要的“看该客户全部单据”能力，但只给本来就该看全店的岗位。

### P4 通配符 `"*"` 只对管理岗位生效

`has_permission_set` 原来只要权限数组里有 `"*"` 就全放行。一个 cashier 的权限 JSON 被误写成 `["*"]`（迁移回填、手工 SQL、旧备份恢复都可能），这个账号立刻变成全权限。

修复（两侧同时收）：

- **判定侧**：只有 `super_admin` / `admin` 走角色直通，或 `manager` / `accountant` 的权限里含 `"*"` 才全放行；cashier / warehouse 等员工角色即使数据库里写了 `"*"`，也走逐项权限判定。
- **写入侧**：`_validate_staff_grants` 拒绝 `"*"` 与权限目录外的字符串，返回 `400 Permiso inválido: *`。admin 也不能再发通配符。

> 现场注意：如果某个历史账号的权限 JSON 里确实写着 `"*"` 而角色是 cashier / warehouse，升级后它会**静默降权**——之前能进的页面会开始 403。这是预期行为，不是新 bug。装机时按岗位模板重新勾一遍权限，不要靠 `"*"` 兜底。

### 本轮明确不做

- **不拆 manager 角色**。manager 仍是 40/42 的“店长=全权”定位，这是产品选择，不是权限缺口。真要分权，按 `store_manager` / `finance_manager` / `fiscal_admin` 三拆，影响面最大，放交付后做。
- **不动前端 localStorage 信任模型**。前端只做体验，服务端继续以 DB 角色为准；这条从 2026-11-30 起就没变。
- **不放宽任何一条既有红线**：退款仍要 `pos:refund` + 管理员密码，审计日志仍只对 `super_admin`，人工补票仍走 `fiscal:manual`。
