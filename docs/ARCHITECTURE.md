# ARCHITECTURE — 为什么这么设计

## 分层
Vue → FastAPI main.py → routers/ → deps/schemas → services/ + plugins/ → models.py → PostgreSQL/Alembic
插件：app/plugins/base.py + registry.py；前端 manifest src/plugins/registry.js

## 数据模型
核心：Product、InventoryTransaction、Order/OrderItem、HeldOrder、CashRegisterSession、Client/ClientPaymentRecord、Supplier/SupplierPaymentRecord、PurchaseOrder、QuotationRecord、Expense、AdminUser/StaffUser、AuditLog、SystemSettings
FMCG：fmcg_product_unit、fmcg_product_price、fmcg_wallet、fmcg_wallet_ledger（(ref_type,ref_id) 幂等；sum(amount)==balance）
金额：Numeric/Decimal，不用 Float

## 时区三口径
- A 委内瑞拉业务 VE naive：Order.created_at/due_date、Expense.expense_date、AuditLog.created_at
- B UTC 技术：InventoryTransaction.timestamp、PurchaseOrder.created_at
- C 本地：禁止
前端 toLocaleDateString('en-CA',{timeZone:'America/Caracas'})；payload default_factory 会覆盖模型，两处都改
Expense 双字段：expense_date(VE) + created_at(UTC)，不可合并

## 离线同步
IndexedDB + online event + request_id 幂等。财务交易禁止自动合并。

## 数据库迁移
- HEAD b5d9e3f7a1c8；BASE 8d4738dec4d2；9 个迁移
- 旧链已删
- 老库：alembic stamp 8d4738dec4d2

## 授权（已签字）
机器指纹 MachineGuid+主板+CPU（不用 MAC）→ SHA256 前 16 位
RSA-4096 PSS SHA-256。私钥离线，公钥随 exe。启动强校验，心跳 30 分钟仅告警

## 打印代理：暂停（唯一结论）
2026-10-28 起归档 .archive/print-agent/，main.py 注释注册，PRINT_ENABLED=false
收据走 window.print()。本状态以此为准。

## 字体：Noto Sans SC
SIL OFL 1.1，免费商用。assets/fonts/NotoSansSC-Regular.ttf / -Bold.ttf
STHeiti 必须移除

## 部署
Windows 单机：PyInstaller + NSSM + PG16 + 8000；局域网 4 客户端浏览器
详见 OPERATIONS.md

## 客户分类与定价（2026-11-13 调整）
- **UI 层面**：客户类型下拉框收敛为两档：`Regular`（零售）与 `Mayorista`（批发）。
- **数据兼容**：原有 `Taller` 枚举值在前后端及 `pricing.js` 中保留（作为服务业降级兼容），仅 UI 不再提供选项，历史数据展示文案统一渲染为 `Servicio`（服务业）。

## FMCG 钱包（Monedero）模块下线决策
- **决策时间**：2026-11-14
- **背景**：经业务评估，决定暂停预付费/储值业务，下架该功能。
- **执行方式**：
  1. 前端移除 \`Monedero\` 菜单路由配置（\`registry.js\`），注释渲染入口（\`App.vue\`）。
  2. 后端注释 \`FmcgPlugin\` 中的 \`register_routes\` 方法，停止挂载 \`/api/fmcg/wallets/*\` 路由。
  3. **数据安全**：\`fmcg_wallet\` 及 \`fmcg_wallet_ledger\` 两张数据表、相关数据模型（\`models.py\`）及 Alembic 迁移历史均**完全保留**。若未来恢复业务，只需恢复前后端代码注册即可。
