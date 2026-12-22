# 阶段报告：PayrollView 支付弹窗拆分

核对时间：2026-12-11

## 完成范围

- 新增 `frontend/src/components/payroll/PayrollPaymentModal.vue`
- 新增 `frontend/src/components/payroll/PayrollPaymentHistoryModal.vue`
- 从 `PayrollView.vue` 抽出：
  - 注册付款表单
  - 支付金额、币种、方式和参考
  - 支付历史表格
  - 支付逆转入口
- 提交、逆转和刷新逻辑仍由 `PayrollView.vue` 调用。

## 验证

- 支付弹窗组件单元测试已通过。
- 支付历史组件单元测试已通过。
- 前端单元：15 passed。
- 前端生产构建：成功。
- App smoke：5 passed，包含工资页面。
