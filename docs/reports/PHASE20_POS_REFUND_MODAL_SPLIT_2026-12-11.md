# 阶段报告：收银退款授权弹窗拆分

核对时间：2026-12-11

## 完成范围

- 新增 `frontend/src/components/pos/PosRefundApprovalModal.vue`
- 从 `PosView.vue` 抽出退款授权弹窗：
  - 退款商品与数量
  - 全选/取消全选
  - 退款总额
  - 退款方式
  - 可选参考号
- `PosView.vue` 保留退款 API、密码提交、行归一和请求幂等逻辑。

## 验证

- 前端单元：22 passed。
- 前端生产构建：成功。
- 收银打印降级 E2E：1 passed。
