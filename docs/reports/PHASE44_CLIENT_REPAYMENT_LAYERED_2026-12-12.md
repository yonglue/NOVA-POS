# 阶段报告：客户回款分层（计划 / 应用）

核对时间：2026-12-12

## 背景

审计候选「客户回款分层」：`allocate_payment_to_orders` 同时做“决定冲哪张单”和
“改订单 + 写核销明细”，规则无法脱离数据库测试，排序与加锁也混在一起。

## 本步范围

`app/services/client_repayment.py` 拆成三层：

| 函数 | 职责 |
|---|---|
| `_ordered_unpaid_orders()` | 指定单优先，其余按到期日 FIFO（无到期日排最后） |
| `plan_allocations()` | 纯计划：手改校验 / FIFO 冲抵，返回 `[(order, amount, type)]`，**不写库** |
| `apply_allocations()` | 写订单实收/状态 + 核销明细，返回实际核销合计 |

`allocate_payment_to_orders` 保留为编排：加锁查询（同单并发不互锁）→ 退款抵扣表 →
计划 → 应用。

## 语义保持

- 手改核销原样落账、不自动补位；重复行、跨客户单、超余额、合计超收款都仍抛 400；
- FIFO 按到期日升序，`target_order_id` 排最前；
- 退款冲掉的欠款（`OrderRefundRecord.reversed_debt_usd`）继续从可冲金额里扣；
- 实收按分精确记录，不豁免 1 分钱（审计批次1 F10）。

排序从“编排层”挪到了“计划层”，调用方即使传入乱序也会得到同一结果。

## 新增单测（7 条，纯函数）

`tests/test_client_repayment_plan.py`：到期日 FIFO、指定单优先、退款抵扣、
已付清跳过、手改超单余额、手改指到外部单、手改合计超收款。

## 验证

- 回款相关用例：22 passed（6 条既有 HTTP + 7 条新增 + 9 条相邻）。
- 全量后端：**1437 passed，11 skipped，0 failed**（3:06，含新增 7 条）。
