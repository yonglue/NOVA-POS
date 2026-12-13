# Litro / Metro 小数库存方案

- 日期：2026-12-09
- 版本基线：4.12.3
- 状态：已按本方案实施（后端 2026-12-09 完成，前端同步完成；迁移已应用到开发库）
- 范围：商品库存、采购、盘点、POS 销售、退单、报表/导出、商品单位

## 实施状态（2026-12-09）

- 数据库迁移 `d5e6f7a8b9c0_decimal_stock_quantities.py` 已应用到开发库 PostgreSQL；迁移前备份在 `backups/tos_erp_before_decimal_stock_20261209.dump`。
- `Unit.allows_decimal` 已落库，开发库 `Litro` 已开启；`Metro` 可按需在“Unidades”中勾选。
- 后端全量测试：`1021 passed, 11 skipped`；定向新增小数销售、退款、单位开关用例通过。
- 前端构建、i18n 检查通过；E2E `parts-edit.spec.js` 2 项通过，`decimal-stock.spec.js` 2 项通过（含 POS 以 0.5 Litro 结算、部分退款 0.25 Litro 并回滚库存）。
- 旧 E2E 修复保留：`parts-edit.spec.js` 使用当前表单最后一个可编辑字段 `part-input-min-stock` 自动保存。

## 1. 结论先行

建议做“全链路小数库存”，不要只把 `Product.stock` 改成小数。

原因很简单：如果库存能存 `0.5 Litro`，但 POS 数量仍然被 `Math.trunc` 截成整数，采购收货仍然只收整数，退单仍按整数比例分摊，那么库存、订单、退款和报表会各说各话。库存精度不是单个字段的问题，是一条完整链路的口径问题。

推荐口径：

- 数据库统一用 `NUMERIC(14,4)` 存库存数量和基础数量。
- 界面录入和显示最多 3 位小数，去掉末尾无意义的 0；数据库保留 4 位精度。
- `Litro`、`Metro` 允许小数；`Unidad` 仍强制整数。
- `Empaque / packaging_qty` 永远是整数，箱、包、袋不拆成小数。
- 销售、采购、盘点、退单的“基础单位数量”允许小数；包装单位数量仍为整数。
- 现有整数数据全部原样保留，不做四舍五入改写。

## 2. 现有问题

| 位置 | 当前类型/行为 | 结果 |
|---|---|---|
| `app/models.py` `Product.stock` | `int` | 无法存 `1.5 Litro` |
| `Product.min_stock / max_stock` | `int` | 补货点无法设 `0.5` |
| `InventoryTransaction.quantity / balance_after` | `int` | 库存流水会截断 |
| `InitialStockCorrection` | 多个 `int` 数量字段 | 期初修正不能填小数 |
| `OrderItem.quantity / base_quantity` | `int` | POS 销售和 FMCG 折算会截断 |
| `OrderRefundLine.quantity / base_quantity` | `int / float` | 部分退货不能精确按 `0.25 L` 退 |
| `POSItemPayload.quantity / base_quantity` | `int` | API 层直接拒绝小数 |
| `StockLine.quantity / target_stock` | `int` | 库存服务无法处理小数 |
| `app/services/purchase_receive.py` | 明确要求 `d_qty == d_qty.to_integral_value()` | 采购不能收 `2.5 L` |
| `frontend/src/composables/usePosCart.js` | `Math.trunc` | 加购会截断小数 |
| `frontend/src/components/pos/PosCartTable.vue` | `step="1"`、`Math.trunc` | 收银数量只能整数 |
| `frontend/src/components/parts/PartEditForm.vue` | `Math.trunc(stock)`、`step="1"` | 商品表单不能填小数 |
| `frontend/src/components/InventoryAuditView.vue` | `step="1"` | 盘点不能填小数 |
| `frontend/src/components/parts/InitialStockCorrectionModal.vue` | `step="1"` | 期初修正不能填小数 |
| `app/routers/exports.py`、`report_center.py`、`report_drill.py`、`report_filters.py` | `int(stock)` | 报表/导出会静默截断 |

## 3. 推荐边界

### 3.1 哪些单位允许小数

不要按单位名称在代码里硬编码 `if unit == "Litro"`。给 `Unit` 增加一个字段：

```text
Unit.allows_decimal: bool = false
```

迁移时只把 `Litro`、`Metro` 置为 `true`；`Unidad` 和自定义单位默认 `false`。以后用户建 `Kg` 时，可以在单位管理里自己打开。

商品使用哪个单位，仍按现有 `Product.base_unit` 字符串匹配；本次不重做单位外键，避免扩大迁移范围。

### 3.2 基础单位与包装单位

- 基础单位：`Product.base_unit`；如果是 `Litro / Metro`，数量允许最多 4 位小数。
- 包装单位：`Product.packaging_unit + packaging_qty`；`packaging_qty` 必须是正整数。
- FMCG：`ProductUnit.qty_per_base` 已经是 `Decimal(12,4)`；包装单位数量仍为整数，基础数量按 Decimal 折算。
- 例：`1 Caja = 12 Unidad`，卖 `2 Caja` 扣 `24 Unidad`；卖 `0.5 Litro` 扣 `0.5` 基础单位，不经过包装。

### 3.3 精度

- DB：`NUMERIC(14,4)`。
- API：接受数字或数字字符串，内部统一 `Decimal(str(value))`。
- 写入前量化到 4 位小数，使用 `ROUND_HALF_UP`。
- 非小数单位如果收到 `1.5`，服务端返回 422/400，不做静默四舍五入。
- 前端显示最多 3 位小数，使用统一 `formatQty()`；不要直接显示 `1.5000`。

## 4. 数据模型与 Alembic

### 4.1 字段改造

统一改为 `Decimal` + `Numeric(14,4)`：

- `Product.stock`
- `Product.min_stock`
- `Product.max_stock`
- `InventoryTransaction.quantity`
- `InventoryTransaction.balance_after`
- `InitialStockCorrection.original_quantity / new_quantity / delta / new_stock_after`
- `OrderItem.quantity / base_quantity / refunded_quantity / refunded_base_quantity`
- `OrderRefundLine.quantity / base_quantity`

保持整数/布尔：

- `Product.packaging_qty` 保持正整数（箱、包、袋不拆小数）
- `ProductUnit.is_base` 保持布尔值
- 订单/退款记录的主键，以及金额字段

新增：

- `Unit.allows_decimal: bool`，默认 `false`

### 4.2 迁移策略

新增一个 Alembic revision，不修改历史 revision：

1. `units` 增加 `allows_decimal`，非空默认 `false`。
2. 把现有 `Litro`、`Metro` 单位回填为 `true`（大小写不敏感）。
3. 把所有数量列从 `INTEGER` 改成 `NUMERIC(14,4)`：
   - PostgreSQL：`ALTER COLUMN ... TYPE NUMERIC(14,4) USING ...::numeric`。
   - SQLite：用 `batch_alter_table`；SQLite 动态类型不会丢整数，但要跑完整测试。
4. 所有列保持 `NOT NULL`，默认值改为 `0` / `0.0000`。
5. 迁移前后做数据校验：
   - 没有负库存；
   - 非小数单位没有历史小数（历史本来全是整数，理论上不会出现）；
   - 所有 `packaging_qty > 0`；
   - 订单 `base_quantity` 为 0 的老数据按 `quantity` 回填。

注意：生产库迁移前必须备份。把 `NUMERIC` 回退成 `INTEGER` 会丢失小数，不提供自动 downgrade。

## 5. 后端改造

### 5.1 统一数量工具

新增类似 `app/services/quantity.py` 的工具：

```text
STOCK_QUANTUM = Decimal("0.0001")
qty(value) -> Decimal
qty_is_integral(value) -> bool
qty_allows_decimal(unit_name, session) -> bool
```

所有入口都走这个工具，禁止各路由自己写 `int()` 或 `float()`。

### 5.2 库存服务

`app/services/stock.py` 与 `app/routers/parts.py` 的库存 CAS：

- `StockLine.quantity: Decimal`
- `target_stock / expected_stock: Decimal | None`
- `StockApplyResult.stock_by_part: dict[int, Decimal]`
- `_money_total(quantity: Decimal, unit_price: float)` 用 Decimal 计算，金额最后量化到分。
- 包装折算：`quantity * Decimal(part.packaging_qty)`。
- 库存比较、余额、负库存判断全部用 Decimal；`expected_stock` 与库内 `stock` 必须按同一精度比较。
- 审计文案里的数量使用统一格式化，避免 `0.5000`。

### 5.3 POS 与退单

`app/services/pos_checkout.py`：

- `resolve_base_qty()` 返回 Decimal。
- `POSItemPayload.quantity / base_quantity` 改为 `Decimal`。
- 合并同商品时用 Decimal 累加，不再用 int。
- 订单行 `OrderItem.quantity` 存销售单位数量；`base_quantity` 存实际扣库存的基础数量。
- 售价金额仍按分四舍五入；数量不参与金额的整数截断。
- 退单 `RefundItemSelection.quantity` 改为 Decimal；按 `remaining_base / ordered_base` 的比例分摊，不能再用 `max(1, int(...))`。
- 包装单位退货必须是整数；基础单位可按小数退。

### 5.4 采购与盘点

`app/services/purchase_receive.py`：

- 删除“数量必须是整数”的硬校验。
- 先按 OEM 查商品和 `base_unit`，再判断是否允许小数；包装采购仍要求整数。
- 加权平均成本中的 `quantity` 用 Decimal，SQL 表达式用 `cast(..., Numeric(18,6))`，避免 SQLite/PostgreSQL 差异。
- 新商品建档的初始 `stock` 用 Decimal。

`app/routers/inventory.py`：

- `BatchMovementItem.quantity`
- `StockInItem.quantity`
- `AuditItemPayload.expected_stock / actual_stock`
- 期初修正的 `new_quantity`
- 全部改为 Decimal；`Field(ge=0)` 保留，增加最大精度校验。

`app/services/initial_stock.py` 与 `InitialStockCorrection` 同步改为 Decimal。

### 5.5 商品入参、报价与采购单 JSON

以下 Pydantic 字段改为 Decimal：

- `PartCreate.stock / min_stock / max_stock`
- `PartUpdate.stock / expected_stock / min_stock / max_stock`


- `QuotationItemPayload.quantity`
- `PurchaseItemPayload.quantity`
- `ReceivePurchaseOrderItem.quantity`
- `RefundItemSelection.quantity`

采购单和报价单的明细存在 JSON 字符串里，读取时要兼容历史整数和新的小数字符串；写出时统一转成字符串或数字，避免 `0.1 + 0.2` 的浮点误差。

### 5.6 报表与导出

去掉以下位置的 `int()` 截断：

- `app/routers/exports.py`
- `app/services/report_center.py`
- `app/services/report_drill.py`
- `app/services/report_filters.py`
- 库存估值、低库存、缺货统计、CSV/Excel 导出

统一用 Decimal 聚合，输出时用 `formatQty()`；金额仍用现有 money 工具。

## 6. 前端改造

### 6.1 商品表单

`PartEditForm.vue`：

- `stockQty` 不再 `Math.trunc`。
- 库存输入根据 `effectiveBaseUnit` 是否允许小数决定 `step`：
  - 小数单位：`step="0.001"`、`min="0"`、`inputmode="decimal"`。
  - 整数单位：`step="1"`。
- `stockBoxText` 的箱数用 `Math.floor(stock / packQty)`；余数保留小数，例如 `2 Caja + 0.5 Litro`。
- 库存只读展示和详情页统一用 `formatQty()`。
- `min_stock / max_stock` 同步小数输入。
- 初始化默认库存仍为 0。

### 6.2 盘点与期初修正

- `InventoryAuditView.vue`：实际库存、系统库存的输入和展示改为 `formatQty`，按商品单位决定 step。
- `InitialStockCorrectionModal.vue`：`new_quantity` 用 Decimal/字符串传递；不要用 `Number` 直接构造后再丢精度。
- 校验信息明确写“该单位只允许整数”或“最多 3 位小数”。

### 6.3 POS 购物车

- `usePosCart.js`：删除 `Math.trunc`；基础单位为小数单位时允许 `0.001` 步进。
- `PosCartTable.vue`：
  - 数量输入 `step` 根据 `unit_code` / 商品基础单位决定。
  - `+ / -` 对小数单位按 `0.001` 或 `0.01` 递增；包装单位按整数递增。
  - 行金额用“分”计算后四舍五入，避免 `price * 0.333` 产生浮点尾差。
  - 清空数量、最小数量、库存不足提示都按 Decimal 处理。
- `PosView.vue` 里手动数量输入同步。

### 6.4 列表、报表、导出

- `UnitsView.vue` 增加“允许小数”开关；`app/routers/units.py` 的 `UnitPayload` 同步。
- 商品列表 `PartsView`、详情 `PartReadView`、库存历史 `InventoryHistoryView` 用统一 `formatQty`。
- `ProcurementCenterView.vue` 的采购/收货数量输入按商品单位决定 step；包装单位仍为整数。
- CSV/Excel 导出保留 3 位以内小数，不显示 `0.5000`。
- 低库存/缺货判断用 Decimal 比较，不先转 int。

## 7. API 兼容策略

- 旧客户端继续传整数：完全兼容。
- 新客户端传小数：仅对 `Unit.allows_decimal = true` 的商品接受；否则返回 422 或 400，错误信息明确到商品和单位。
- 旧前端收到 Decimal 序列化后的数字：显示层统一格式化，不需要一次性升级所有客户端。
- 响应保持数字类型（不改成字符串），避免破坏现有 `Number(...)` 逻辑；内部计算使用 Decimal，响应序列化时按 4 位小数输出。
- 幂等键 payload 里如果含 Decimal，统一转成字符串保存，避免 JSON 浮点误差。

## 8. 发布顺序

1. 备份数据库。
2. 先发 Alembic 迁移：字段扩宽 + `Unit.allows_decimal` 默认 false；此时所有商品仍然是整数行为。
3. 发后端代码：所有读写兼容 Decimal；旧前端仍可正常使用。
4. 把 `Litro`、`Metro` 的 `allows_decimal` 打开。
5. 发前端：商品表单、盘点、POS、期初修正、报表显示。
6. 跑回归后再让客户使用；不建议数据库迁移和前端上线分成不同日期太久，避免中间状态被误用。

回滚原则：应用可以回滚到旧版本；数据库列不建议降级。若必须降级，先导出现有数据并确认没有小数库存。

## 9. 测试矩阵

### 后端

- `qty()` 量化、整数单位拒小数、4 位精度边界。
- 库存服务：入库 `1.5`、出库 `0.75`、余额 `0.75`；包装 `2 Caja × 12 = 24`。
- POS：卖 `0.5 Litro`、`0.25 Litro` 退款；库存不足；订单金额按分四舍五入。
- 采购：收 `2.5 Litro`；包装采购仍必须整数；加权成本正确。
- 盘点：`expected_stock=1.5000`、`actual_stock=1.2500`，CAS 冲突。
- 期初修正：`0.5` 差额，流水余额正确。
- 报表/导出：库存估值、低库存、CSV 不截断。
- 迁移：SQLite + PostgreSQL 各跑一遍，老数据整数不变。
- 全量现有 pytest 回归。

### 前端 / E2E

- 新建 `Litro` 商品，库存 `1.5`，保存后详情显示 `1.5 Litro`。
- 编辑 `Litro` 商品，库存 `1.25`，保存；列表、详情、历史一致。
- POS 加购 `0.5 Litro`，结账后库存变 `0.75`。
- 退 `0.25 Litro`，库存回到 `1.0`。
- `Unidad` 商品输入 `1.5` 被拦截，提示明确。
- `Caja` 包装仍只能整数；`2 Caja` 正确折算基础数量。
- 现有 `parts-edit.spec.js` 继续通过。

## 10. 分阶段与估时

建议拆成 4 个 PR，避免一次改太多：

| 阶段 | 内容 | 粗估 |
|---|---|---|
| PR1 | `Unit.allows_decimal`、数量工具、Alembic、模型/schema | 1 天 |
| PR2 | 库存服务、盘点、期初修正、采购收货 | 1.5–2 天 |
| PR3 | POS 销售、订单、退单、报价 | 2 天 |
| PR4 | 前端表单/购物车/盘点、报表导出、E2E | 2 天 |

合计约 6–7 个开发日，不含客户现场数据验证和完整回归。实际风险主要在退单比例、采购加权成本和报表聚合。

## 11. 需要你确认的 4 个点

1. **是否按“全链路小数”做？** 推荐是；只改库存会出现 POS 截断和报表不一致。
2. **精度是否按 DB/API 4 位、界面 3 位？** 推荐是；`0.001 Litro` 足够，数据库多留一位。
3. **是否用 `Unit.allows_decimal` 控制，先只开 `Litro` / `Metro`？** 推荐是；不要按单位名称硬编码。
4. **包装数量是否始终整数？** 推荐是；箱、包、袋不拆小数，只有基础单位允许小数。

确认这 4 点后，我再按 PR1 开始改模型和迁移；在确认前不动数据库。
