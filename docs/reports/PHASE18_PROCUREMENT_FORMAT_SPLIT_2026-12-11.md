# 阶段报告：ProcurementCenter 采购口径拆分

核对时间：2026-12-11

## 完成范围

- 新增 `frontend/src/utils/procurementFormat.js`
- 抽取采购纯口径：
  - 明细 JSON 解析
  - 商品行 key
  - 已收/待收数量
  - 已收/待收金额
  - 未付金额
  - 收货进度
  - 明细数量
  - 日期格式
- 修复拆分后遗漏的 `orderItemKey` 引用，改用共享 `purchaseItemKey`。

## 验证

- 前端单元：19 passed。
- 前端生产构建：成功。
- 采购收货 E2E：修复后 1 passed。
- 采购 smoke：6 passed。
