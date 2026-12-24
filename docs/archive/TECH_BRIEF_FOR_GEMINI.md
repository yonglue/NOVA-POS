# TOS ERP — 技术上下文简报（给 Gemini）

最后更新：2026-12-07
代码版本：`4.12.0`
仓库：`github.com/yonglue/TOS-ERP`，主分支 `main`（基线 `b4ce752`）

## 1. 产品是什么

面向委内瑞拉市场的通用零售/批发 ERP，单套代码同时提供桌面端与移动端 Web。

核心能力：

- POS：Detal 零售、Mayor 批发、赊账、混合收款、挂单、退货
- 商品、库存、采购收货、供应商、客户与欠款
- 报价、销售单、送货单、对账单
- 现金班次、日结 ACTA、费用、工资台账
- 财务报表、库存报表、导出中心
- 细粒度权限、审计日志、备份恢复、License 授权
- 80mm 热敏小票、A4 PDF、TCP/WebSocket 打印代理

界面语言以西班牙语为主，内部代码和文档以中文/英文为主。

## 2. 技术栈

| 层 | 技术 |
|---|---|
| 前端 | Vue 3.5、Vite 8、Tailwind CSS 4、reka-ui、ECharts 6、lucide-vue-next |
| 后端 | FastAPI 0.143、SQLModel 0.0.48、SQLAlchemy 2.1、Pydantic 2.14 |
| 数据库 | PostgreSQL 16；开发兼容 SQLite，但 SQL 必须跨方言 |
| 迁移 | Alembic，当前 95 个版本，BASE `8d4738dec4d2`，HEAD `ab12cd34ef56` |
| 桌面壳 | pywebview + PyInstaller onedir |
| Windows 服务 | NSSM |
| 授权 | RSA-4096 PSS SHA-256 + 机器指纹 |
| 测试 | 测试结果以最新 CI 运行为准；不在简报中固定通过数量 |

## 3. 分层与请求流

```text
Vue 3 SPA
  → FastAPI app/main.py
  → app/routers/*.py         HTTP、鉴权、参数契约
  → app/services/*.py        结账、库存、采购、还款、搜索、PDF、报表
  → app/models.py            SQLModel 数据表
  → PostgreSQL 16 / Alembic
```

- `app/main.py`：应用装配、中间件、静态 SPA、路由注册。
- `app/deps.py`：Bearer Token、实时查库校验账号、`Actor`、细粒度权限。
- `app/schemas.py`：请求体契约。
- `app/plugins/`：插件注册；当前 FMCG 钱包前端已下线，后端 wallet 路由保留但未挂载。
- 前端没有 Vue Router；页面切换用 `App.vue` 的 `activeTab`，桌面组件与 `frontend/src/mobile/` 移动视图共用业务 API。
- 当前 OpenAPI 以运行后的 `/openapi.json` 为准；本轮未固定路径数。

## 4. 核心数据模型

- 商品/库存：`Product`、`InventoryTransaction`、`Unit`、`Category`、`PriceAdjustmentLog`
- 销售：`Order`、`OrderItem`、`OrderRefundRecord`、`HeldOrder`
- 客户/应收：`Client`、`ClientPaymentRecord`、`ClientPaymentAllocation`
- 采购/应付：`Supplier`、`PurchaseOrder`、`SupplierPaymentRecord`、`SupplierPaymentAllocation`
- 报价：`QuotationRecord`
- 现金：`CashRegisterSession`、`CashMovement`
- 财务/工资：`Expense`、`PayrollPeriod`、`PayrollItem`、`PayrollCost`、`PayrollPayment`
- 系统：`AdminUser`、`StaffUser`、`AuditLog`、`SystemSettings`

金额后端一律 `Numeric/Decimal`，禁止 Float；前端中间态用 `toMoney()`，提交前截到 4 位，后端落账按 2 位。

### 时区三口径

- 业务日：委内瑞拉本地日期，naive 存储，如 `Order.created_at`、`due_date`、`Expense.expense_date`
- 技术时间：UTC，如 `InventoryTransaction.timestamp`
- 禁止使用服务器本地时区做业务判断

前端固定按 `America/Caracas` 显示，传输日期用 `YYYY-MM-DD`。

## 5. 关键业务规则

### 客户与价格

- 客户类型 UI/内部值：`Regular`（显示 `Normal`）、`Mayorista`；历史 `Especial/历史客户类型` 仅后端兼容，UI 不再新增，展示统一按 `Normal`。
- 目录价：`Regular → price`；`Mayorista → mayorista_price`；历史 `Especial/历史客户类型 → precio_mayor2_legacy`（`Precio Mayorista 2`，仅历史/数据兼容）；类型价 ≤ 0 时回退零售价。
- 服务端目录价是唯一真相，包装单位按 `base_price × base_qty / quantity` 换算。
- 手工改价：提交价偏离目录价超过 `0.01` 时，必须带管理员/授权店长密码，权限为 `pos:price_override`，否则 403 `PRICE_APPROVAL_REQUIRED`。
- 手工改价在成本红线之前校验；低于成本仍走原 `pos:discount` 授权。
- 订单记录 `has_manual_price`、授权人、原因；明细记录 `catalog_price_usd`、`is_price_override`，审计动作 `POS_MANUAL_PRICE_APPROVED`。
- 客户折扣：档案折扣为默认，临时覆盖需 `pos:discount`。

### 销售 / 批发 / 赊账

- Detal 与 Mayor 共用 `Order` / `OrderItem` 和 `POST /api/pos/orders`。
- 批发字段：账期、交货日期、地址、客户参考号；批发整单进应收，送货单只印数量不印价格。
- 赊账状态只有 `PAID / PARTIAL / UNPAID`；逾期由 `due_date + 余额` 推导，不另存状态。
- 收款四渠道：`cardPos`、`pagoMovil`、`cashBs`、`cashUsd`；支持拆分。IGTF 手工录入，上限 3%。
- 汇率来自 BCV，订单保存下单时汇率快照。

### 库存 / 采购

- 库存变动统一走 `InventoryTransaction`，不直接改 `Product.stock`。
- 采购收货更新库存与成本；采购单金额使用 `PurchaseOrder.bcv_rate` 快照。
- 库存报表、毛利、周转等均从流水和订单派生。

### 现金班次

- 每个收银员最多一个 OPEN 班次，钱箱独立；可自动开班。
- 现金存入/取出写 `CashMovement`。
- 关班由后端重算理论账，记录实盘与差额，锁定班次。
- 日结 ACTA 按营业日汇总已关班次；仍有 OPEN 时不允许生成。

### 搜索

同一套规则两处实现：

- 后端：`app/services/search.py`、`app/utils/search_text.py`
- 前端：`frontend/src/utils/searchUtils.js`

改搜索必须同步两边。规则：小写、去重音、标点转空格、字母段/数字段切词、前缀优先、编码完全匹配最高、同分优先有库存。

## 6. 打印与单据

- 80mm 热敏票：唯一渲染器 `frontend/src/utils/print/receipt.js`；Detal 只用 80mm，离线也必须能出票。
- A4：唯一 PDF 源 `app/services/doc_pdf.py`；报价、销售单、采购单、送货单、对账单、关账 ACTA、报表汇总。
- Mayor 只走 A4 送货单/订单 PDF，不提供 80mm 补打。
- 本地打印代理 `print-agent/`：`ws://127.0.0.1:8899`，ESC/POS 42 列 CP850；不可用时前端降级 `window.print()`。

## 7. 权限、审计与授权

- `AdminUser` 是管理员；`StaffUser` 是员工，角色 `staff/cashier/warehouse/manager/accountant`。
- Token 里带 `token_version`，每次请求实时查库；账号删除或版本变化立即失效。
- 管理员天然 `["*"]`；员工按 `permissions_json` 逐项校验。
- 关键动作写 `AuditLog`，包含操作人、动作、对象、详情。
- License：机器指纹（MachineGuid + 主板 + CPU）→ RSA-4096 PSS；缺失自动 30 天试用，到期只读；私钥不入库、不入安装包。

## 8. 前端约定

- 西班牙语 UI，金额/日期/单位集中在 `utils/money.js`、`utils/date.js` 和 phrasebook。
- 组件优先复用 `components/ui/`：`AppButton`、`BaseTable`、`BaseModal`、`BaseDateRange` 等。
- 深色/浅色主题；桌面 PWA 风格；移动端只读与轻操作。
- 离线：IndexedDB 队列 + `online` 事件 + `request_id` 幂等；财务交易不自动合并。
- UI 文案不得出现限定行业词；`历史客户类型`、`mayorista_price`、`precio_mayor2_legacy`、`legacy_code` 是历史内部字段，不改名。

## 9. 构建、测试与部署

```bash
# 后端
cd /Users/elias/tos-erp
.venv/bin/python -m pytest -q

# 前端
cd frontend
npm run build
npm run ui:check

# 数据库
alembic upgrade head
```

Windows 交付：PyInstaller onedir + Inno/NSSM + PostgreSQL 16，默认 `8000`，局域网浏览器访问。

## 10. AI 修改代码时必须遵守

1. 不改历史 Alembic revision；只在 HEAD 后追加迁移。
2. 金额禁止 Float，禁止自创舍入规则。
3. 目录价与手工改价必须以后端校验为准，不能只改前端。
4. 新权限必须同时改后端 `RequirePermission`、员工模板和 `UsersView`。
5. 搜索规则前后端同步；打印模式路由不得混用。
6. 改动结账/库存/应收必须补 pytest；前端改动跑 build 与 `ui:check`。
7. 不提交 `.env`、`.jwt_secret`、`.backup_key`、`license.json`、私钥、`release/`。
8. 业务日期保持委内瑞拉口径，技术时间保持 UTC。

## 11. 当前开发库状态

- 业务流水已清空：订单、明细、库存流水、现金班次均为 0；审计仅剩登录记录。
- 基础档案保留：约 2140 个商品、1 个管理员、系统设置；客户与员工当前为空。
- 已知边界：`POST /api/quotations/generate` 尚未接入手工改价审批；FMCG 钱包前端已下线，后端保留。
