# HANDBOOK — 改代码前必读与踩坑指南

## 数据一致性核心铁律
1. **多步写只能一次 commit**，需要主键时使用 `flush()`[cite: 7]。
2. **数值变动必须 SQL 级原子更新**，严禁先读后写[cite: 7]。
3. **下限钳制**：跨方言禁用 `func.max`，统一用 SQLAlchemy 的 `case`[cite: 7]。
4. **`log_action()` 内部自带 commit**：严禁放在多步逻辑中间[cite: 1, 7]。

## 核心踩坑防范
1. **购物车回写丢单位**：按 `OEM + unit_code` 作为唯一键合并[cite: 4]。
2. **整箱价格**：必须等于 `基础价 × 换算率`[cite: 4]。
3. **浮点数误杀**：SQL 比较信用额度前必须强制 `ROUND(..., 2)`[cite: 4]。
4. **找零与超收**：实收大于应收修正为 `min(tendered, total)`，单记 `change_usd`[cite: 4]。
5. **软删除**：有流水的商品禁止物理删除，用 `is_active` 归档[cite: 4]。
