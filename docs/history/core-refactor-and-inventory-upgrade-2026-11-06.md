# TOS ERP 核心架构重构与库存财务台账升级记录

**日期**: 2026-11-06
**执行人**: 前后端与架构组
**目标**: 解决底层资金/库存流转的数据契约漏洞，重构核心巨无霸函数，提升系统可维护性与数据一致性。

## 🎯 一、核心架构重构（Service 层抽离）

为了解决之前代码中“路由层混杂大量业务逻辑”的问题，我们对系统中最危险的三个资金/库存巨无霸函数进行了外科手术级的拆分。**所有 Service 层内部严禁 `session.commit()`，事务控制完全交由路由层负责。**

1. **POS 收银结账 (`create_pos_order`)**
   - **现状**: 原 250 行代码，混杂了查客户、算税、扣库存、算优惠等 8 项职责。
   - **重构**: 抽离为 `app/services/pos_checkout.py`。
     - `resolve_client()`: 双键查询客户。
     - `merge_cart_items()`: 纯函数合并购物车。
     - `prepare_order_items()`: 原子扣库存、算税费、生成流水。
     - `validate_totals()`: IGTF 校验与总价计算。

2. **采购收货 (`receive_purchase_order`)**
   - **现状**: 原 144 行代码。
   - **重构**: 抽离为 `app/services/purchase_receive.py`。
     - `parse_po_items()`: 解析并校验明细。
     - `process_part_receive()`: 处理商品入库、计算加权平均成本。
     - `update_supplier_debt()`: 更新供应商应付账款。

3. **客户还款 (`client_repayment`)**
   - **现状**: 原 152 行代码。
   - **重构**: 抽离为 `app/services/client_repayment.py`。
     - `calculate_amount_usd_eq()`: 混合支付汇率折算。
     - `deduct_debt_atomic()`: 原子扣减欠款。
     - `allocate_payment_to_orders()`: FIFO 与定向核销。

## 🛡️ 二、财务与资金安全（数据契约补齐）

1. **幂等防重机制 (`X-Request-Id`)**
   - 前端 `api.js` 每次请求注入 `X-Request-Id`。
   - 后端 `client_repayment` 增加幂等拦截，通过流水表的 `reference_no` 匹配。**彻底杜绝移动端弱网双击导致的重复扣款。**

2. **资金守恒校验 (`validate_payment_splits`)**
   - 在 POS 结账时，后端强制校验前端传来的 `payment_splits` 各明细汇总金额是否等于订单总价（容差 0.05 美元），防止前端算错账。

3. **退款对账逻辑回归状态机驱动**
   - **移除**了向 `ClientPaymentRecord` 写入负向退款的错误逻辑。
   - **规范**：只要订单状态变为 `REFUNDED`，在财务报表（营收统计）中就会被自动剔除，资金自然平账，原始支付凭证 `payment_splits` 得以保留。

## 📦 三、库存台账史诗级升级 (`InventoryTransaction`)

此前流水只靠 `part_oem` 字符串关联，且无结存数量。本次完成以下升级：

1. **模型升级**: 新增 `part_id` (精确关联) 与 `balance_after` (变动后库存结存)。
2. **全链路写入更新**:
   - POS 结账扣减、退货回补。
   - 采购收货入库。
   - 移动端盘点调整。
   - 移动端极速入库。
   *以上操作均已强制写入 `part_id` 和 `balance_after`。*
3. **历史数据回填**: 编写脚本为 20230 条历史流水成功补全 `part_id`。

## ⚙️ 四、数据库工程化与迁移

1. **Alembic 迁移补齐**: 补全了 `payment_splits` 和 `client_id` 字段的自动生成脚本，确保全新环境部署时不会因缺列崩溃。
2. **索引修复**: 重新创建了被 Alembic 误删的 5 个高频查询索引 (`ix_orders_status_created` 等)，并修复了 `models.py` 的 `__table_args__` 声明，防止未来再次误删。
3. **配置修正**: 修正 `config.py` 中 `AUTO_CREATE_TABLES` 的误导性注释。

## ✅ 五、验证与回归

- **E2E 测试**: 全量 35 个 Playwright 测试用例全部绿灯通过。
- **防重验证**: 通过脚本模拟双击还款，第二次请求正确返回 `idempotent: True`，欠款仅扣减一次。
- **对账验证**: 通过 SQL 直接查库，确认退单在营收统计中被完美剔除。


## 📈 六、日结对账 API 与 UI 上线 (Daily Close)
- **API 层**: 上线 `/api/reports/daily-close?date=YYYY-MM-DD`，自动按渠道聚合每日销售、退款、还款与开支，计算出理论现金箱的结余。
- **UI 层**: 在 PC 端 `FinancialView.vue` 顶部注入“Cierre de Caja (Arqueo)”卡片。完美支持日期切换与各币种（USD现金、Bs现金、刷卡、转账）的理论余额展示。

## 🎨 七、全局深色模式（Dark Mode）彻底修复
- **病因**: 全站多个组件硬编码了 `bg-white`、`text-black`、`bg-gray-50` 等固定颜色，导致深色模式下出现刺眼的“大白块”。
- **手术**: 编写脚本批量扫描 `src/components`，将硬编码颜色全部安全替换为系统主题变量 (`bg-surface`, `text-primary` 等)。
- **保护**: 单独保留并修复了打印预览组件（如 `PartsView` 的条码打印），确保屏幕上是深色，打印出来依然是纯白底黑字。

## 🛡️ 八、系统稳定性与测试加固
- **模型修复**: 恢复了因批量正则替换误删的 `AdminUser`、`StaffUser` 等核心账号模型，确保系统鉴权正常。
- **时间字段收尾**: 将 `Expense` (日常开支) 的 `created_at` 从字符串强转为 `TIMESTAMP`，彻底打通所有财务表的时间聚合能力。
- **测试加固**: 修复了 `pos-offline.spec.js` 离线入队用例的脆弱性，避免因为网络拦截导致搜不到商品时的超时假死。

**最终状态**: 全量 35 个 Playwright E2E 用例通过，PC端与移动端全栈闭环完成。

## 🎨 九、全站 UI/UX 美化与深色模式深度修复
针对全站复杂的深浅色模式适配，进行了多轮“排雷”与重构：
- **深色模式扫盲**: 彻底清理了遗留的 `bg-white`、硬编码色块以及 `text-black`，全部替换为统一的 `bg-surface` 主题变量。
- **表格净化**: 清除了报价单、审计日志等列表中突兀的蓝色斑马纹（`dark:bg-accent/20`），改为透明的 `hover:bg-surface-raised`。
- **智能徽章系统**: 重写了审计日志（`Rol`、`Acción`）和日常开支（`Gastos` 分类）的颜色逻辑。废弃了死板的硬边框和浅色底，全面升级为现代的半透明微底色（`bg-xxx-500/10`）与自动深浅色适配文字。

## 🏦 十、财务大闭环：日结数据自动注入交班系统
- **痛点解决**: 原本的 `PosView.vue` 在交接班时，理论金额全是由前端自己瞎算，且提交给后端时遗漏了 `system_*` 和 `bcv_rate` 字段，导致财务报表的历史理论值全是 0。
- **自动化打通**: 现在点击“交班”时，前端自动静默请求 `/api/reports/daily-close`，将后端算出的权威理论值自动填入 `shiftStats` 和 `actualCounts` 输入框中。收银员只需修改实盘差异，实现真正意义上的“一键对账”。

## ✅ 十一、最终全栈验收
经过底层数据契约重构、混合支付、日结闭环与全站 UI 换血，进行了最终回归测试：
- **后端 (Pytest)**: `55 passed, 2 skipped`
- **前端 (Playwright E2E)**: `35 passed`

**结论**: 系统不仅具备极高的资金/库存严谨度，同时在视觉与交互上达到了商业级 SaaS 标准。
