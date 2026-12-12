# 阶段报告：PayrollView 工资单发放弹窗拆分

核对时间：2026-12-11

## 完成范围

- 新增 `frontend/src/components/payroll/PayslipHistoryModal.vue`
- 从 `PayrollView.vue` 抽出工资条发放历史弹窗。
- 保留：
  - 员工与工号
  - A4 原件/副本说明
  - 复制号、日期、文档号、操作者和 SHA256
  - 加载与空数据状态

## 验证

- 新弹窗单元测试通过（修正页脚关闭断言后）。
- 前端单元测试：11 passed。
- 前端生产构建：成功。
- 主应用 smoke：5 passed，包含工资页面和建期弹窗。
