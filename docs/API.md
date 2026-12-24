# API — 接口分组与鉴权

最后核对：2026-12-10（补 POS 设备身份、别名/换机恢复与 Saldos 逾期字段；其余契约沿用 2026-12-07 的 v4.12.0 对照基线）

## 员工档案（`/api/staff`，`users:manage`）

`GET /api/staff` 返回账号 + 11 个档案字段（`full_name`、`id_number`、`phone`、`email`、`position`、`department`、`hire_date`、`address`、`emergency_contact_name`、`emergency_contact_phone`、`notes`），这些字段是 `Employee` 的只读快照，用于 Users 页展示。

**HR 字段只能通过 `/api/employees` 修改**。`PUT /api/staff/{id}` 只接受账号、角色、权限和密码；payload 中出现任何档案字段会返回 `400`，提示到 `Nómina → Empleados` 维护，避免 StaffUser 与 Employee 两处写入漂移。

## 入口

- 应用：`app.main:app`
- OpenAPI：`GET /openapi.json`（严格安全模式默认关闭；需启用 `TK_ENABLE_API_DOCS=1`）
- Swagger UI：`GET /docs`（严格安全模式默认关闭；需启用 `TK_ENABLE_API_DOCS=1`）
- 健康检查：`GET /api/health`
- 版本：`GET /api/system/version`

所有 `/api/*`（登录、初始化、License 状态、健康检查等公开端点除外）都需要 `Authorization: Bearer <token>`。权限用 `RequirePermission("...")` / `get_current_actor` 实现；常见权限：

`pos:access`、`pos:discount`、`pos:price_override`、`parts:view`、`parts:manage`、`parts:import`、`transactions:history`、`clients:view`、`procurement:view`、`quotations:export`、`financial:view`、`shift:report`、`users:manage`、`settings:manage`、`db:maintenance`、`data:cost_view`、`data:profit_view`。

`pos:discount` 管客户折扣覆盖与低于成本授权；手工改价单独使用 `pos:price_override`，只发给需要授权的管理员/店长。超级管理员天然拥有全部权限。

## 认证与初始化

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/api/auth/login` | 登录，返回 Bearer token |
| GET | `/api/auth/me` | 当前账号与权限 |
| GET | `/api/auth/setup-status` | 是否首次 Setup |
| POST | `/api/auth/setup` | 创建首个超级管理员 |
| POST | `/api/auth/reset-admin` | 用安全 PIN 重置 admin |
| PUT | `/api/auth/password` | 修改自己的密码 |
| POST | `/api/auth/logout` | 主动登出并写审计 `LOGOUT`；不递增 `token_version`，不踢同账号其他端 |
| GET/POST/PUT/DELETE | `/api/staff...` | 员工账号与权限 |

## POS / 销售

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/api/pos/orders` | 创建销售/赊账订单；`request_id` 幂等；`igtf_amount` 仅在 `document_kind=FISCAL_INVOICE` 时有效；服务端按现金美元部分重算 3%，内部销售/送货单必须为 0，否则 400。任何行提交价偏离服务端目录价（容差 0.01）时须带 `price_override_pin`，由拥有 `pos:price_override` 的账号密码确认，否则 403 `PRICE_APPROVAL_REQUIRED`；`price_override_reason` 可选，最长 300 字 |
| GET | `/api/pos/orders` | 销售历史；支持日期/客户/状态/搜索 |
| GET | `/api/pos/orders/paginated` | POS 历史分页 |
| POST | `/api/pos/orders/{id}/refund` | 退货退款 |
| GET | `/api/pos/orders/{id}/delivery-note` | 送货单 PDF（只印数量） |
| GET | `/api/pos/receivables/overdue` | 逾期应收汇总；`as_of` 可选 |
| GET | `/api/pos/shifts/current` | 本人当前 OPEN 班次 + 理论账 + 现金流动；含 `opened_automatically` / `opening_float_pending` |
| GET | `/api/pos/shifts/open` | 后台列出所有 OPEN 班次，供管理员代管选择；`shift:report` 或 `shift:manage` |
| GET | `/api/pos/shifts/cashiers` | 代开班候选收银员；需 `shift:manage`，返回是否已有 OPEN |
| POST | `/api/pos/shifts/open-proxy` | 管理员为指定收银员开班；需 `shift:manage`，`operator` 为目标收银员，`opened_by` 为执行管理员，期初由管理员录入 |
| POST | `/api/pos/shifts/{id}/opening-float` | 代管补录/修改期初备用金；需 `shift:manage`，钱箱归属不变 |
| POST | `/api/pos/shifts/{id}/movements` | 代管登记现金流动；需 `shift:manage` |
| POST | `/api/pos/shifts/{id}/close` | 代管关班；需 `shift:manage`，`closed_by` 记实际操作人，`operator` 保持原收银员 |
| POST | `/api/pos/shifts/open` | 显式开班；每个收银员最多一个 OPEN，各人钱箱独立 |
| POST | `/api/pos/shifts/current/opening-float` | 补录/修改期初备用金；补录后清除 `opening_float_pending` |
| GET/POST | `/api/pos/shifts/current/movements` | 班次现金存入/取出 |
| POST | `/api/pos/shifts/current/close` | 关班：后端重算理论账、写实盘、差异授权、锁定；差异 >0.01 时需 `auth_mode` + `authorization`（管理员密码或员工条码），备用金待补时 409 |
| GET | `/api/pos/day-close?date=` | 按营业日（`opened_at` 日期）汇总各班次；有 OPEN 时返回待处理状态，不生成文件 |
| POST | `/api/pos/day-close?date=` | 生成日汇总 ACTA；需 `shift:manage`，当天仍有 OPEN 或无已关班次时 409，写 `DAILY_CLOSE` 审计 |
| GET | `/api/pos/day-close/pdf?date=` | 日汇总 ACTA PDF（多班次系统/实盘/差额）；有 OPEN 时 409 |
| GET | `/api/pos/shifts` | 后台班次历史；支持日期/状态筛选；`shift:report` 或 `shift:manage` |
| GET | `/api/pos/shifts/mine` | 收银员本人班次历史；按 `operator/opened_by/closed_by` 匹配当前账号，需 `pos:checkout` |
| GET | `/api/pos/shifts/{id}/summary` | 指定班次理论账；`shift:report` 或 `shift:manage` |
| GET | `/api/pos/shifts/{id}/flow` | 班次逐笔流水 JSON（后台报表钻取弹窗）；权限同 `flow.pdf` |
| GET | `/api/pos/shifts/{id}/audit` | 班次只读审计：签账 `system_*` / 重算 / 实盘三列对照，五类单据的归属分布（挂本班、无归属、关账后、其它班次）与检查项；权限同 `flow.pdf`，收银员仅限本人班次 |
| GET | `/api/pos/shifts/{id}/flow.pdf` | 班次逐笔流水 PDF（销售/退款/回款/开支/现金流动）；`pos:checkout`、`shift:report` 或 `shift:manage`，收银员仅限本人班次 |
| POST | `/api/pos/shift-handover` | **已废弃**：有 OPEN 班次时返回 409 |
| GET | `/api/pos/shift-records` | 旧关账历史；支持日期/状态筛选；`shift:report` 或 `shift:manage` |
| GET | `/api/pos/shift-records/{id}/pdf` | 关账 ACTA PDF（含期初、现金流动、授权）；`shift:report` 或 `shift:manage` |
| GET/POST/DELETE | `/api/held-orders...` | 按 `sale_mode` 隔离挂单池：Detal / Mayor / Facturación 各自独立，取单必须带相同 `sale_mode`；只有旧客户端不传 `sale_mode` 时才回退到“全店可见”的兼容行为。新单记录 `sales_channel` 与 `created_by` |

> 收银员固定自己的钱箱：`pos:checkout` 即可开班、改期初、登记现金流动、查看本人当前班次理论账和关班，并可通过 `/api/pos/shifts/mine` 查看本人历史班次与逐笔流水；不同收银员可同时存在 OPEN 班次，`current` 只返回本人班次。后台 `/api/pos/shifts` 与指定班次汇总可由 `shift:report` 或 `shift:manage` 读取；只有 `shift:manage` 的账号也能独立进入 Caja。关班差异 >0.01 时必须通过 `auth_mode` + `authorization` 输入管理员密码或员工条码，由后端验证并落 `authorized_by`；自由文本 `authorized_by` 不再作为授权凭据，无差异时仅作备注。
>
> 期初备用金以显式开班为准。第一笔销售仍会为该收银员自动开班兜底，但会标记 `opened_automatically=true`、`opening_float_pending=true`，并写 `SHIFT_AUTO_OPEN` 审计；补录期初前 `POST /shifts/current/close` 返回 409。
>
> 关班是两阶段：请求先把班次置为 `CLOSING` 再算账落库，失败自动退回 `OPEN`（`closed_at` 清空）；`CLOSING` 超过 120 秒会被下一次开班/取当前班次自动释放。并发关班时后来者返回 409 `El turno se está cerrando`，已关班再关返回 409 `La caja ya está cerrada`。`CLOSING` 期间该收银员无法再结账，前端显示「Cerrando…」。
>
> 后台代管需要 `shift:manage`（admin/super_admin 角色自动具备）；它同时可读 OPEN 列表、班次历史、理论账、逐笔流水和关账 PDF，并允许只有该权限的账号进入 Caja。只读 `shift:report` 不能代开班、代补、代记、代关或生成日汇总。
>
> 代开班也需 `shift:manage`：目标必须是具备 `pos:checkout` 的账号；钱箱 `operator` 仍是该收银员，`opened_by` 记录实际执行管理员，期初备用金由代开管理员录入并视为已确认。目标已有 OPEN 班次时返回 409。
>
> 日汇总 ACTA 只合并 `opened_at` 落在指定营业日、且已 CLOSED 的班次；不改变钱箱归属，不重新分配现金。每个班次仍保留自己的 Z 与差异授权。日汇总接口不建立全局锁日记录，生成后若当日再开新班次，应重新生成。代管操作写 `*_PROXY` 审计，审计中同时记录钱箱归属收银员和实际执行的管理员。

## POS 设备身份

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/api/pos/device/enroll` | 首次启动公开注册；同一 `install_id` 幂等返回同一 `device_id` |
| GET | `/api/pos/devices/options` | 当前设备状态 + 可领取的空闲 caja；`pos:access` |
| GET | `/api/pos/devices` | 设备列表、已占用 caja、pending 数；`settings:manage` 或 `users:manage` |
| POST | `/api/pos/devices/{device_id}/claim` | 当前收银员给本机领取空闲 caja；`pos:access`，只能操作本机 |
| PATCH | `/api/pos/devices/{device_id}` | 修改设备别名；管理员 |
| POST | `/api/pos/devices/{device_id}/replace` | 换机：旧设备 caja 转给新设备，旧设备停用；管理员 |
| POST | `/api/pos/devices/{device_id}/recovery-request` | 新设备申请接管旧设备占用的 caja；`pos:access`，只能操作本机 |
| POST | `/api/pos/devices/{device_id}/recovery-approve` / `recovery-cancel` | 管理员批准 / 取消恢复申请 |
| POST | `/api/pos/devices/{device_id}/bind` / `release` / `disable` | 管理员绑定 caja / 释放 / 停用设备 |

> 新客户端用 `X-Device-Id` + `X-Install-Id` 标识设备，服务端按注册指纹校验；未注册、待分配、已停用或指纹不匹配会被拦截。老客户端没有 `X-Device-Id` 时继续走原有 `X-Terminal-Id`，升级不阻断。`?t=caja1` / `?caja=caja1` 只用于固定终端号，不能替代设备身份。

## 商品 / 库存

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/parts`、`/api/parts/paginated` | 商品列表 / 分页 |
| GET | `/api/parts/search` | POS/全局搜索（前缀 + 打分） |
| POST | `/api/parts/json` | 新建商品 |
| PUT | `/api/parts/{id}/json` | 编辑商品 |
| POST | `/api/parts/{id}/images` | 图片合并上传（`keep_paths` + `files`） |
| DELETE | `/api/parts/{id}` | 删除商品 |
| POST | `/api/parts/batch-price` | 批量调价 |
| GET | `/api/parts/price-history` | 价格调整历史 |
| GET/POST | `/api/categories`、`/api/units` | 分类 / 单位 |
| GET | `/api/procurement/suggestions` | 补货建议 |
| POST | `/api/inventory/batch-movements` | 批量出入库 |
| POST | `/api/inventory/audit` | 库存盘点调整 |
| POST | `/api/inventory/stock-in` | 扫码入库 |
| GET/POST/DELETE | `/api/transactions...` | 库存流水；GET 需 `transactions:history`（`parts:view` 不再放行） |

## 采购 / 供应商

| 方法 | 路径 | 说明 |
|---|---|---|
| GET/POST/PUT/DELETE | `/api/suppliers...` | 供应商 CRUD；`rif_or_cedula` 用于 Libro de Compras 和搜索 |
| POST | `/api/suppliers/{id}/pay` | 供应商付款 |
| POST | `/api/suppliers/payments/{payment_id}/void` | 作废/红冲供应商付款（仅管理员）；body `{ "reason": "..." }`（3–255 字）；保留记录不物理删除，同事务恢复供应商欠款、冲回采购单核销与付款状态并写审计；已作废返回 `409`；付款汇总/对账单/应付账龄按 `voided_at IS NULL` 排除 |
| GET | `/api/suppliers/{id}/statement` | 对账单 |
| GET | `/api/suppliers/aging-report` | 供应商账龄 |
| GET/POST | `/api/purchase-orders` | 采购单列表 / 新建；新建可带 `iva_amount_usd`、`igtf_amount_usd`，采购总额 = 底价合计 + IVA + IGTF，两者均不可抵扣、计入库存成本和应付 |
| PUT | `/api/purchase-orders/{id}` | 编辑待收货（`PENDING`）采购单（`procurement:create` + `data:cost_view`）；非 PENDING 返回 `400 PO_MUST_BE_PENDING`，同编码+品牌重复行返回 `400 PO_DUPLICATE_ITEM` |
| POST | `/api/purchase-orders/{id}/return` | 采购退货/收货冲销（`procurement:receive`）；仅已收货或部分收货订单；body `items`（至少 1 行）+ 可选 `reason`、幂等 `request_id`；原子扣减库存、流水、已收金额与供应商欠款 |
| PUT | `/api/purchase-orders/{id}/cancel` | 取消采购单 |
| POST | `/api/purchase-orders/{id}/receive` | 收货 |
| GET | `/api/purchase-orders/{id}/pdf` | 采购单 A4 PDF |
| GET | `/api/purchase-orders/{id}` | 采购单 JSON 明细（报表行钻取，金额受成本权限裁剪） |

## 客户 / 应收

| 方法 | 路径 | 说明 |
|---|---|---|
| GET/POST/PUT/DELETE | `/api/clients...` | 客户 CRUD |
| GET | `/api/clients/paginated` | 客户分页 |
| POST | `/api/clients/repay` | 客户还款；FIFO / 指定订单 |
| GET | `/api/clients/analytics/debt-summary` | 欠款汇总 |
| GET | `/api/clients/{client_name}/unpaid-orders` | 未付订单 |
| GET | `/api/clients/{id}/statement` | 对账单 PDF |
| GET | `/api/clients/{id}/statement-data` | 对账单数据 |
| GET | `/api/clients/{id}/aging` | 客户账龄 |
| GET | `/api/clients/movements` | 跨客户应收流水（开票赊账 / 下单已付 / 客户还款 / 退货冲欠）；支持客户名、编号、电话、单号、收款号模糊搜索，搜单号会带出冲过该单的还款；支持 `start`/`end`/`method`/`operator`；需 `clients:view` |
| GET | `/api/finance/aging-summary` | 应收/应付账龄汇总；`side=ar` 的每个 entity 额外返回 `total_overdue` / `max_overdue_days`，`as_of` 可选，供 `Saldos` 的 `Vencido` / `Días vencidos` 使用 |

## 报价

| 方法 | 路径 | 说明 |
|---|---|---|
| GET/POST | `/api/quotations`、`/api/quotations/generate` | 列表 / 生成 |
| DELETE | `/api/quotations/{id}` | 删除 |
| POST | `/api/quotations/{id}/mark-converted` | 标记已转销售 |
| GET | `/api/quotation/pdf/download`、`/api/quotations/download/{id}` | 报价 PDF |

> 报价列表 `GET /api/quotations` 与删除 `DELETE /api/quotations/{id}` 需要 `quotations:export`；生成与 `mark-converted` 仍按 `pos:access`。

## 财务 / 报表 / 导出

| 方法 | 路径 | 说明 |
|---|---|---|
| GET/POST/PUT/DELETE | `/api/expenses...` | 费用 |
| GET | `/api/dashboard/stats`、`/api/dashboard/collections` | 首页统计 / 回款 |
| GET | `/api/financial/analytics` | 财务分析 |
| GET | `/api/sales/overview` | 销售汇总 |
| GET | `/api/reports/dashboard-summary` | 报表中心汇总 |
| GET | `/api/reports/trend-7days` | 趋势 |
| GET | `/api/reports/daily-close` | 旧版自然日理论值（兼容）；班次关账请用 `/api/pos/shifts` |
| GET | `/api/reports/available`、`/api/reports/center/{section}` | 报表中心目录/数据；支持 `operator,supplier_id,status,payment_status,category,brand,stock_status,client_type,debt_status,payment_method,username,action`，销售口径为已完成 + 之后退款的订单 |
| GET | `/api/reports/center/{section}/operators` | 所选期间内实际有单据的操作员/收银员列表；`sales` 按销售单、`cash` 按关班记录 |
| GET | `/api/reports/center/{section}/filters` | 当前模块的筛选定义与选项（采购/库存/客户/供应商/支出/审计各自的主筛选维度；税务台账无额外筛选） |
| GET | `/api/reports/center/sales_book` | **Libro de Ventas**：按营业日列出销售发票与红字贷项；返回客户 RIF、底税、IVA、IGTF、USD/Bs 双币与合计 |
| GET | `/api/reports/center/purchases_book` | **Libro de Compras**：按委内瑞拉营业日列出已收货且登记供应商发票号的采购发票；待收货单和无发票号的收货单不计入；返回供应商 RIF、底税、IVA、总额、USD/Bs 双币与合计 |
| GET | `/api/reports/center/vat_summary` | **Resumen IVA**：按月汇总销售与采购底税、IVA、IGTF、USD/Bs；采购 IVA 不可抵扣，单列不冲减销售 IVA |
| GET | `/api/reports/center/inventory/{product_id}/movements` | 商品库存流水（报表行钻取；无成本权限时隐藏成本与金额） |
| GET | `/api/export/reportes` | 报表导出；与列表共用同一组筛选参数，导出继承当前筛选；`section=sales_book` / `purchases_book` / `vat_summary` 支持 XLSX/CSV/PDF |
| GET | `/api/export/...` | 财务、流水、报价、审计、商品、客户导出 |
| POST | `/api/import/parts` | 商品导入 |
| GET/POST | `/api/import/template/...`、`/api/import/clients`、`/api/import/suppliers` | 导入模板与客户/供应商导入 |

## 工资 / Nómina

| 方法 | 路径 | 权限 | 说明 |
|---|---|---|---|
| GET | `/api/employees` | `payroll:view` | 员工主数据列表；`include_inactive=false` 只看在职；含 `employee_code`、可选 `user_id`、`linked_username` |
| POST | `/api/employees` | `payroll:manage` | 新建员工；`employee_code` 可省略自动生成 `EMP-0001`，`user_id` 可选关联登录账号，一个账号只能关联一个员工 |
| PUT | `/api/employees/{id}` | `payroll:manage` | 修改员工档案；HR 字段同步到关联账号，保持 Users 页一致 |
| DELETE | `/api/employees/{id}` | `payroll:manage` | 仅无薪资档案/工资明细/付款时允许删除；已有工资数据须改为 `INACTIVE` |
| GET | `/api/payroll/profiles` | `payroll:view` | 员工主数据列表 + 薪资档案（含未配置行）；可选 `period_start`/`period_end`，返回 `eligible` 标记 |
| PUT | `/api/payroll/profiles/{employee_id}` | `payroll:manage` | 新增/更新薪资档案：类型、默认金额、币种、频率、收款信息、有效期、启停；旧客户端传 StaffUser ID 自动解析到员工 |
| GET/POST | `/api/payroll/concepts` | `payroll:view` / `payroll:manage` | 法定扣款与雇主缴费项目：`kind`、`calculation`、`base_type`、费率/固定值、基数上限、有效期、启停 |
| PUT/DELETE | `/api/payroll/concepts/{id}` | `payroll:manage` | 修改或删除概念；修改只影响之后新建的期间，已有期间使用创建时快照 |
| GET | `/api/payroll/costs` | `financial:view` | 按 `start_date`/`end_date` 查询已过账工资成本（`POSTED`），供 Finanzas 汇总；冲销版本为 `REVERSED` |
| GET | `/api/payroll/periods` | `payroll:view` | 期间列表（人数、已付人数、USD/VES 合计、已付合计、成本状态与总成本） |
| POST | `/api/payroll/periods` | `payroll:manage` | 建期间；`employee_ids` 可选，只快照勾选且在职/启用/有效的档案，默认金额带入；旧参数 `staff_ids` 仍兼容；空选、未知员工、无档案或日期重叠拒绝 |
| GET | `/api/payroll/periods/{id}` | `payroll:view` | 期间 + 员工明细 + 档案快照 + 概念计算明细 + 付款流水 + 剩余应付 |
| PUT | `/api/payroll/periods/{id}` | `payroll:approve` | `DRAFT→APPROVED` 审批并按权责发生制过账 `PayrollCost`；`APPROVED→DRAFT` 重开需 `reason` 且无付款，当前成本置 `REVERSED`；`PAID` 由逐人付款自动完成 |
| PUT | `/api/payroll/periods/{id}/items` | `payroll:manage` | 仅 `DRAFT` 可批量写明细，一次 commit；`gross = base + bono`，`neto = gross − 法定扣款 − manual_deductions`，成本含雇主缴费 |
| POST | `/api/payroll/periods/{id}/items/{item_id}/payment` | `payroll:pay` | 登记付款，可传 `amount`、`payment_method`、`bcv_rate`、`shift_id`、`reference`；支持部分付款，现金必须绑定本人 OPEN 班次 |
| POST | `/api/payroll/periods/{id}/items/{item_id}/payments/{payment_id}/reverse` | `payroll:pay` | 反转单笔工资付款，`reason` 必填；只允许 `ACTIVE` 流水；按剩余 `ACTIVE` 流水重算余额，付清状态失效时期间从 `PAID` 退回 `APPROVED`；现金付款反转后自动退出班次汇总 |
| GET | `/api/payroll/periods/{id}/items/{item_id}/payslip` | `payroll:view` | 单员工 A4 工资条，一页上下两份（ORIGINAL 员工 / COPIA 公司）；组件超过 14 条时原件/副本各一页且不截断；每次下载写发放审计并返回 `X-Payslip-Copy / X-Payslip-SHA256` |
| GET | `/api/payroll/periods/{id}/items/{item_id}/payslip80` | `payroll:view` | 单员工 80mm 窄版工资条，纸张高度随组件数自适应、不截断；返回 `X-Payslip-Template: 80MM_V1`，同样写发放审计 |
| GET | `/api/payroll/periods/{id}/items/{item_id}/payslip/issues` | `payroll:view` | 工资条发放/补打历史：副本号、时间、单号、操作员、PDF SHA256；可传 `template=A4_2UP_V2\|80MM_V1` 只看某一版式 |
| GET | `/api/payroll/periods/{id}/bank-txt?currency=VES\|USD` | `payroll:view` | 银行付款 TXT（通用分号格式）；仅 `APPROVED/PAID` 期间；只含转账类且有银行账号的员工，现金/缺资料计入 `OMITIDOS`；**当前实现按全额出账，不排除已付/部分付款（见 `docs/NOMINA_ISSUES.md`）**；返回 `X-Bank-Txt-SHA256 / Count / Skipped / Total`，并写 `payroll_bank_export` 审计 |
| GET | `/api/payroll/periods/{id}/bank-exports` | `payroll:view` | 银行 TXT 导出历史：币种、文件名、笔数、合计、SHA256、操作员、时间 |
| GET | `/api/payroll/periods/{id}/pdf` | `payroll:view` | A4 工资台账（全员），含审批人、合计、付款状态；`uploads/payroll_{id}.pdf` |

口径：员工主数据 `Employee` 与登录账号解耦，`Employee.user_id` 只是可选登录关联；没有系统账号的员工同样可以建档、建期、审批、付款和出工资单。

工资采用两层闭环，不写 `Expense`。**成本层**在审批时过账 `PayrollCost`（工资总额 + 雇主缴费），只进 Finanzas 利润表和财务导出；**付款层**在逐人付款时写 `PayrollPayment`，现金扣本人班次现金渠道，银行/移动支付扣对应渠道，只减现金/银行和应付。法定项目由 `PayrollConcept` 配置，建期快照，不硬编码费率。`payroll:manage` 只负责档案、草稿和概念；审批、付款拆成 `payroll:approve` / `payroll:pay`。

## 系统 / 备份 / License

| 方法 | 路径 | 说明 |
|---|---|---|
| GET/POST | `/api/settings` | 公司资料、采购价格阈值 |
| GET/POST | `/api/settings/bcv-rate` | BCV 当日锁定汇率；GET 返回 `locked / lock_date / reference_rate / reference_at`，POST 手工覆盖当日值并记录操作人 |
| GET | `/api/settings/bcv-rate/history?days=30` | BCV 历史锁定值（1–365 天，按业务日倒序）：日期、汇率、来源 `official/manual`、填写人、更新时间 |
| POST | `/api/settings/cleanup` | PostgreSQL VACUUM 压缩；只回收内部空间，不删除销售、客户或库存 |
| GET | `/api/audit-logs` | 操作日志（`super_admin`；服务端筛选 `start_date` / `end_date` / `q` / `role` / `action` 与分页）；登录/登出审计动作：`LOGIN_SUCCESS` / `LOGIN_FAILED` / `LOGIN_LOCKED` / `LOGIN_SUPERADMIN_DENIED` / `LOGOUT` |
| POST | `/api/backup/trigger` | 立即备份 |
| GET | `/api/backup/list`、`/api/backup/status`、`/api/backup/restore-status` | 备份列表/状态 |
| GET | `/api/backup/download/{filename}` | 下载加密备份 |
| POST | `/api/backup/upload-restore`、`/api/backup/restore/{filename}` | 恢复 |
| GET | `/api/license/status`、`/api/license/machine_id` | 授权状态 / 机器码 |
| POST | `/api/license/activate` | 激活 License |

## 打印机（后端兼容端点）

`app/routers/printer.py` 注册 `/api/printer/status`、`/api/printer/test`、`/api/printer/receipt`，仅为兼容保留。前端小票主路径是本地 `print-agent`（`ws://127.0.0.1:8899`，`PRINT_ENABLED=true`），不经这些端点；代理不可用时降级浏览器 `window.print()`。不要在新代码中依赖这些端点。

## 约定

- 金额：JSON 用字符串/数字均可，后端按 `Decimal` 校验；前端传值前截断到 4 位。
- 幂等：下单必须带 `request_id`；重复请求返回已存在订单。
- 错误：业务错误返回 `detail`；422 由前端统一转为可读提示。
- 分页：`page` / `page_size` / `q`；列表用 `search_clauses`，搜索面板用打分接口。

## 2026-12-05 契约变更（v4.11.3）

本节是 2026-12-05 审计修复后**新增或改变**的请求/响应契约。旧客户端只在标注“必填”处受影响；其余字段可选，不传走原行为。

### 商品 / 库存

| 方法 | 路径 | 变更 |
|---|---|---|
| PUT | `/api/parts/{id}/json` | 新增可选 `expected_stock`。传了就走 CAS：以 `WHERE id=? AND stock=expected_stock` 条件 UPDATE，命中 0 行返回 `409`（detail 为“El stock cambió mientras editaba el producto…”，无 error code），不再“读了再写”静默覆盖别人刚入的货。不传 `expected_stock` 的旧客户端保留差值语义，但同样受 `stock + delta >= 0` 约束，负数返回 `400`。库存实际变化由后端写 `InventoryTransaction`，不再由表单直接改字段 |
| POST | `/api/parts/json`、`PUT /api/parts/{id}/json` | `tax_rate` 严格只接受 `0 ≤ rate ≤ 1`；`>1` 或 `<0` 返回 `400 PART_FIELD_INVALID`，不再静默 ÷100。CSV 导入的 `IVA (%)` 列是唯一允许百分号换算的入口（`16 → 0.16`）；POS 结账对历史脏值 `tax_rate=16` 也直接 400，避免 `line/(1+rate)` 把 IVA 放大 |
| POST | `/api/transactions` | 新增可选 `request_id` 幂等键；同一 `request_id` 重复提交返回原流水，不再重复加减库存 |
| DELETE | `/api/transactions/{id}` | 不再物理删除，改为写一条 `REVERSAL` 反向流水冲销原记录；原记录保留可追溯 |
| POST | `/api/inventory/audit`、`/api/inventory/batch-movements` | 负库存一律 `400`；不再有“先变成负数再修”的路径 |

### POS / 销售

| 方法 | 路径 | 变更 |
|---|---|---|
| POST | `/api/pos/orders` | IGTF 税基改为**服务端归一化后的净外币现金**（`cashUsd − changeUsd` 中归到美元现金的部分），不再用 `collected_usd × 3%` 粗算。税控单声明了现金但净拆分里没有外币现金时返回 `400 IGTF_CASH_CHANNEL_MISMATCH` |
| GET | `/api/pos/orders/paginated` | 带 `client_id` 查询时**叠加**原来的本人/全店范围，不再因为给了客户 ID 就跳出 `_scope_pos_orders`；跨人查客户历史需 `sales:history_all` / `financial:view` / `fiado:pay` 之一 |
| POST | `/api/pos/orders/{id}/refund` | 响应 `refundable_amount_usd` = 行底价 + 行税 + 该行分摊 IGTF − 已退金额；此前实退含税而可退额不含，出现“可退 10.00、实退 10.30”。退款仍走 `pos:refund` + 管理员密码双红线 |
| GET | `/api/pos/cash-close` | 改为只读：不再在 GET 里 `ensure_daily_shift` + `commit`。只有报表权限、没有 `pos:checkout` 的账号拿到空载荷，不会被静默开出一个空班次 |
| POST | `/api/pos/shift-handover` | 已废弃；有 OPEN 班次时 `409`。权限从 `shift:report` 收紧到 `shift:manage`（只读报表角色不能再触发关班交接） |

### 挂单池

`GET/POST/DELETE /api/held-orders` 按 `sale_mode` 分池：Detal、Mayor、Facturación 互相看不到对方的挂单；前端每次列表、取单、删除都要带同一个 `sale_mode`。不传 `sale_mode` 只为旧客户端保留“全店可见”，新代码不得依赖。

`items_json` 每行带快照字段，用于取回时正确还原购物车：

- `unit_code`：下单时选的销售单位（`base` = 主单位）
- `base_quantity`：折算到主单位的数量，取回后库存与改单校验以它为准
- `tax_rate`：挂单当时的税率快照

取回时前端按 `row.tax_rate ?? 商品当前税率 ?? 0.16`、`row.unit_code || null`、`row.base_quantity || null` 补齐；旧挂单缺这些字段时按主单位、系数 1 处理，不报错。此前箱装单挂单再取回会按主单位少扣库存，这个字段就是补它的。

### 客户 / 应收

| 变更 | 说明 |
|---|---|
| 币种与渠道冲突 | `POST /api/clients/repay` 声明 `USD` / `USDT` 却走 Bs 渠道（`BS` / `VES` / `PAGO_MOVIL` / `TRANSFER_BS` / `CASH_BS`）返回 `400`，detail 为 “Canal de pago en bolívares no puede declararse en USD/USDT”。此前一笔 Bs 转账按 1:1 冲成美元，欠款会被按汇率倍数核销掉 |
| 核销顺序 | FIFO 分支按 `(due_date 为空, due_date, id)` 升序核销——先冲到期日早的，不是先冲建单早的；无到期日的排最后 |
| 分币残差 | 结账残差 `0 < debt ≤ 0.009` 直接折入最大现金渠道，不留 1 分钱欠款（既有行为，本次未改，写在这里避免被当成 bug） |

### 税控

| 方法 | 路径 | 变更 |
|---|---|---|
| POST | `/api/fiscal/terminals/{id}/probe` | 权限从 `pos:access` 收紧到 `fiscal:manage`（探测会占用串口，收银员不应能触发） |
| POST | `/api/fiscal/documents/{id}/credit-note` | 新增全额 `Nota de crédito`：`fiscal:manage`，body `{ "reason": "..." }`；复制原发票行生成负数红字单，引用原票号/日期/税控机注册号。只冲税控凭证，不自动回库存、不自动退款；原发票保持 `ISSUED`，列表返回 `credit_note_status`。 |

> **2026-12-05 修正（F9 门禁）**：门禁判据原来只看 `"cash" in payment_method`，`Cash_Bs` 也被当成外币现金，玻利瓦尔现金开税控票被误拦成 400。现在按声明语义分两支：
>
> - 声明外币现金（方法名含 `usd` / `divisa` / `dolar`）→ 净 `cashUsd` 必须 > 0，否则 400。这一支保留，防的是「声明美元现金、拆分里没有美元现金」从而规避 3% IGTF。
> - 声明通用现金（方法名含 `cash` / `efectivo` / `billete`，但不含外币字样）→ 净 `cashUsd` 与 `cashBs` 至少一个 > 0，否则 400。**Bs 现金开税控票现在能正常结账，IGTF = 0。**
> - 不带 `payment_splits` 的旧客户端不跑门禁，仍按「声明 Cash_USD 即全额现金」计 IGTF。
>
> 回归用例：`test_f9_fiscal_bs_cash_invoice_is_not_blocked`、`test_f9_fiscal_usd_cash_declared_without_usd_cash_still_rejected`、`test_f9_fiscal_generic_cash_declared_with_only_card_rejected`、`test_f9_fiscal_cash_without_splits_keeps_legacy_full_cash`。

### 权限

- 员工账号写入（`_validate_staff_grants`）**拒绝** `"*"` 与权限目录之外的字符串，返回 `400 Permiso inválido: *`；`"*"` 只存在于管理员账号（`admin` / `super_admin` 走角色直通）与角色模板内部，不能再发给具体员工。
- 校验侧同样收口：`has_permission_set` 只在 `role in (super_admin, admin)` 或 `role in (manager, accountant)` 时认 `"*"`；cashier / warehouse 等员工角色即使数据库里被误写 `"*"`，也只按逐项权限判定。
- 只读报表角色（`shift:report`）不再能触发任何写操作；详见 `docs/archive/audits/SECURITY_PERMISSIONS_AUDIT.md` 的 2026-12-05 一节。

## 2026-12-05 首装与救场账号（v4.11.4）

客户机第一次打开的语义改成「客户自己设账号」，安装器额外留一个随机密码的 `superadmin` 用于救场。

| 方法 | 路径 | 变更 |
|---|---|---|
| GET | `/api/auth/setup-status` | 判据从「库里有没有管理员」改为**标记优先**：`instance/setup_required` 存在 → 恒为 `{"setup_needed": true}`，即使安装器已预置 `superadmin`。标记不存在时才回退到旧判据 |
| POST | `/api/auth/setup` | 标记存在时允许在已有 `superadmin` 的库上再建一个账号（客户自己的）；标记不存在时仍是「初始化过就 400」。用户名重复（包括与 `superadmin` 重名）返回 `400 Ese nombre de usuario ya existe`；空用户名、密码 < 8 位仍拒绝。成功即删除标记 |

`superadmin` 的来源与边界：

- 密码由安装器（`deploy/post_install.bat`）每次装机随机生成，写进 `.env` 的 `TK_SUPERADMIN_PASSWORD` 和安装目录的 `superadmin.txt`，**不进打包物**。
- 后端启动时只在 `superadmin` 账号缺失时创建；已存在不覆盖，避免界面改过密码后被 `.env` 旧值打回。覆盖升级会重写 `.env`/`superadmin.txt`，但不会覆盖已存在 `superadmin` 的密码；升级后以旧密码为准，必要时用 `reset-admin` + 新 `.env` 的 `TK_MASTER_PIN` 重置。
- 它只是救场用；客户日常账号由首装 Setup 建，角色同为 `super_admin`。
- 安装器同时写 `instance\setup_required`，所以首次打开一定进 Setup，不看 `.env` 有没有 `TK_ADMIN_PASSWORD`。
- **登录限制（v4.12.0）**：账号名等于 `TK_SUPERADMIN_USER`（默认 `superadmin`）时，只允许从服务器本机登录。判据复用首装那套——真实连接地址必须是回环，且 `X-Forwarded-For` 的首段也必须是回环；否则 `POST /api/auth/login` 直接返回 `403`，`detail` 为 `AUTH_SUPERADMIN_LOCAL_ONLY`（西语：La cuenta superadmin solo puede entrar desde la computadora del servidor.）。密码错误仍是原来的 `401`，不会因为账号受限而泄露账号存在。客户自己的 `super_admin` 账号不受影响。

## 2026-12-07 契约变更（v4.12.0）

- **税控 `UNKNOWN`**：Agent 连接错误、超时、机器拒绝等“可能已经出票”的异常统一归 `UNKNOWN`，`retryable=false`；系统不提供发票重试接口，`UNKNOWN` 必须先做状态查询或人工回填真实外部号，不得自动重发/切机重打。
- **税控 failover**：主终端失败切备用终端时新建第二张 `FiscalDocument`，主机 `FAILED` 记录保留并写 `FISCAL_FAILOVER` 事件；不得把两次尝试合并成一张单据。
- **关班差异授权**：差异绝对值 `>0.01` 时，`POST /api/pos/shifts/current/close` 必须带 `auth_mode=password|barcode` + `authorization`，由后端验证管理员密码或员工条码并拥有 `shift:manage`；`authorized_by` 自由文本不再放行。无差异时 `authorized_by` 仅作为备注。
- **流水读取/导出权限**：`GET /api/transactions`、`GET /api/inventory/transactions`、`GET /api/export/transactions` 统一要求 `transactions:history`；只有 `parts:view` 的账号返回 `403`。
- **库存与归档**：CAS 编辑的 `expected_stock` 与目标库存都不允许为负；`Activo=No` 不能归档仍有库存的商品。`Anular` 反冲前先对原单行 `FOR UPDATE` 锁行，避免并发重复冲销。
- **税控号段与多终端**：终端探测同步 `last_invoice_no` 前，若机器回传号不等于上一张 +1，写 `FISCAL_SEQUENCE_GAP`；同一操作员同一营业日 ≥3 个终端开班写 `SHIFT_MULTI_TERMINAL_WARNING`。
- **迁移**：`ab12cd34ef56` 将旧 `INTERNAL_SALE + PENDING` 孤儿单重置为 `NOT_REQUIRED`，不修改 `FISCAL_INVOICE + PENDING`。

### 2026-12-07 追加（v4.12.1：终端号漂移认领）

- **当前班次**：`GET /api/pos/shifts/current`、`GET /api/pos/cash-close` 在本终端没有 OPEN 班次、但同一操作员在另一终端有 OPEN 抽屉时，返回 `other_terminal`：`shift_id`、`operator`、`terminal_id`、`terminal_label`、`opened_at`、`opening_float_usd`、`opening_float_bs`；否则为 `null`。只查同一操作员，不暴露其他收银员的钱箱。
- **认领**：`POST /api/pos/shifts/current/reclaim` 要求 `pos:checkout`；无当前终端头返回 `400`，无本人 OPEN 班次返回 `404`，本终端已有班次则幂等返回。成功后把本人 OPEN 抽屉的 `terminal_id` 改绑到当前终端，写 `SHIFT_TERMINAL_RECLAIM` 审计；无店长二次审批，前提是一收银员一账号。
- **固定终端号**：前端支持 `?t=caja1` / `?caja=caja1`，非空时写回 `localStorage["novapos_terminal_id"]`；`X-Terminal-Id` 继续随请求发送。
- **迁移**：无；`terminal_id`/`terminal_label` 为既有字段。
