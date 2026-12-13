# 阶段报告：供应商付款规则出路由

核对时间：2026-12-12

## 背景

审计候选「采购规则在路由（余）」：`purchase_orders.py` 的 `pay_supplier` 约 230 行，
凭证校验、币种折算、欠款上限、核销模式判断都写在路由里，汇率分支无法脱离数据库测试。

## 本步范围

新增 `app/services/supplier_payment.py`，把纯规则抽出来：

| 函数 | 职责 |
|---|---|
| `require_attachment()` | 凭证必传且必须在 `/uploads/` 下 |
| `validate_request_id()` | 幂等号格式与长度 |
| `resolve_payment_amount()` | CNY 必须给汇率；BS/VES 可用手工锁汇；其余走 `fx.to_usd` 并返回快照 |
| `validate_payment_amount()` | 正数校验 + 不超供应商当前欠款 |
| `normalize_allocation_mode()` | AUTO / MANUAL，MANUAL 必须选单 |

路由保留事务编排：幂等回放、供应商行锁、建付款记录、核销分配、审计。

## 语义保持

- CNY 缺汇率 → 400「La tasa CNY/USD es obligatoria」；
- BS/VES 带汇率时按手工汇率折算，不带时走 `fx.to_usd`；
- 超欠款仍返回 `PO_PAYMENT_EXCEEDED` 并带金额/欠款；
- MANUAL 未选单仍返回「Seleccione al menos una orden de compra」。

## 新增单测（7 条）

`tests/test_supplier_payment_rules.py`：凭证路径、幂等号、CNY 汇率必填、
手工锁汇、USD 忽略汇率、欠款上限正负边界、核销模式。

## 验证

- 采购/供应商相关用例：19 passed（既有）。
- 新增规则单测：7 passed。
- 全量后端：**1444 passed，11 skipped，0 failed**（3:01，含新增 7 条）。
