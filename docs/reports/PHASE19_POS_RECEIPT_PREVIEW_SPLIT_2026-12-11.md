# 阶段报告：收银小票预览组件拆分

核对时间：2026-12-11

## 完成范围

- 新增 `frontend/src/components/pos/PosReceiptPreviewModal.vue`
- 从 `PosView.vue` 抽出 80mm 小票预览 Modal。
- 保留打印代理降级入口、iframe 预览和关闭/打印事件。

## 同时修复

- `ProcurementCenterView.vue` 在收货弹窗中仍引用旧的 `orderItemKey`。
- 已改为共享 `purchaseItemKey`；采购收货 E2E 修复后通过。

## 验证

- 前端单元：20 passed。
- 前端生产构建：成功。
- 收银打印降级 E2E：1 passed。
- 采购收货 E2E：修复后 1 passed。
- 采购 smoke：6 passed。
