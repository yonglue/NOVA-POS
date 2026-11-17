# ARCHITECTURE — 为什么这么设计

## 分层架构
Vue → FastAPI main.py → routers/ → deps/schemas → services/ + plugins/ → models.py → PostgreSQL/Alembic[cite: 6]
插件：app/plugins/base.py + registry.py；前端 manifest src/plugins/registry.js[cite: 6]

## 数据模型
* **核心表**：Product、InventoryTransaction、Order/OrderItem、HeldOrder、CashRegisterSession、Client/ClientPaymentRecord、Supplier/SupplierPaymentRecord、PurchaseOrder、QuotationRecord、Expense、AdminUser/StaffUser、AuditLog、SystemSettings[cite: 6]
* **FMCG 模块（已下线封存）**：fmcg_product_unit、fmcg_product_price、fmcg_wallet、fmcg_wallet_ledger（(ref_type,ref_id) 幂等；sum(amount)==balance）。钱包模块于 2026-11-14 决定下架，代码与数据库表完全保留，仅注销路由与菜单[cite: 5, 6]。
* **金额精度**：统一使用 `Numeric/Decimal`，严禁使用 `Float`[cite: 6]。

## 时区三口径
* **A 委内瑞拉业务 VE naive**：Order.created_at/due_date、Expense.expense_date、AuditLog.created_at[cite: 6]
* **B UTC 技术**：InventoryTransaction.timestamp、PurchaseOrder.created_at[cite: 6]
* **C 本地**：禁止[cite: 6]
前端统一使用 `toLocaleDateString('en-CA',{timeZone:'America/Caracas'})`；payload default_factory 会覆盖模型，两处需同步修改[cite: 6]。Expense 保持双字段：`expense_date(VE) + created_at(UTC)`，不可合并[cite: 6]。

## 离线同步与授权
* **离线同步**：IndexedDB + online event + request_id 幂等。财务交易禁止自动合并[cite: 5, 6]。
* **商业授权（已签字）**：硬件指纹采用 `MachineGuid + 主板 + CPU` → SHA256 前 16 位。采用 RSA-4096 PSS SHA-256[cite: 5, 6]。

## 打印与授权策略
* **打印代理**：自 2026-10-28 起归档 `.archive/print-agent/`，`PRINT_ENABLED=false`[cite: 5, 6]。
* **A4 打印**：历史订单/报价单统一走后端 ReportLab 生成 A4 PDF，前端通过 `apiFetch` 获取 Blob 后通过 `window.open` 预览，解决 Token 鉴权问题[cite: 5]。
* **字体**：Noto Sans SC（SIL OFL 1.1，免费商用）[cite: 5, 6]。

## 客户分类与定价
* **UI 层面**：收敛为两档：`Regular`（零售）与 `Mayorista`（批发）[cite: 6]。
* **数据兼容**：`Taller` 降级兼容，历史数据统一渲染为 `Servicio`[cite: 6]。
