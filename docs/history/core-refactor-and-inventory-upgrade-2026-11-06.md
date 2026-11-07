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

