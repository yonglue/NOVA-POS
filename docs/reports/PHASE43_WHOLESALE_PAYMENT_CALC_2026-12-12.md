# 阶段报告：批发单付款口径统一（规则层）

核对时间：2026-12-12

## 背景

审计候选「批发单付款面板重复」：`WholesaleOrderView` 的当场收款面板与 Detal 的
`PosPaymentPanel` 各写一套逻辑，注释里也写着“版式与 Detal 对齐”。

## 本步范围

**只统一规则，不合并 UI**：

- `WholesaleOrderView` 的实收/余额/找零改为复用 `utils/pos/calc` 的
  `paidTotalUsd` / `balanceUsd`（Detal 已经在用同一组函数）；
- 删掉批发页里手写的“汇率未就绪只认美元现金”“逐渠道折算再一次舍入”逻辑，
  口径与 Detal、与后端完全一致；
- 新增 `frontend/src/utils/pos/calc.test.js`（5 条）锁定这两条口径：
  汇率缺失、多 Bs 渠道一次舍入、分币精度、余额正负。

## 刻意没做的

**没有**把批发收款弹窗合并进 `PosPaymentPanel`。原因：

- Detal 面板有 40+ props（IGTF 上限、税控、折扣审批、找零现金覆盖、打印代理），
- 批发收款语义不同（余额自动转挂账、无需现金抽屉校验），
- 合并需要给面板加 mode 并拆分状态所有权，属高风险改动，而当前 E2E 只覆盖
  批发开单/报价/打印，对弹窗内的键盘与找零交互没有回归网。

因此本轮把“会算错钱”的部分统一了，UI 重复保留，并在报告里记为已知债务。

## 验证

- Vitest：15 文件 **43 passed**（新增 5 条）。
- 前端生产构建：通过。
- Wholesale / 分档定价 / Detal E2E：**11 passed**。
