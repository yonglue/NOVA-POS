# 阶段报告：工资付款与逆转路由拆分

核对时间：2026-12-11

## 范围

`app/routers/payroll.py`：**1364 → 1041 行**。新增 `app/routers/payroll_payments.py`（356 行）。

迁出 2 个端点（URL 与权限码不变，均为 `payroll:pay`）：

| 端点 | 说明 |
|---|---|
| `POST /api/payroll/periods/{period_id}/items/{item_id}/payment` | 登记付款 |
| `POST /api/payroll/periods/{period_id}/items/{item_id}/payments/{payment_id}/reverse` | 逆转付款 |

`PaymentPayload`、`PaymentReversalPayload` 与 `_recompute_item_payment_state` 一并迁出。

## 事务语义（未改动，逐条保留）

1. 同一工资项付款用 `with_for_update()` 行锁串行化，拿锁后**二次**校验幂等记录。
2. 幂等键 `operation_key("payroll_payment", request_id)`，载荷含 period/item 与请求体。
3. 现金付款必须绑定操作员自己的 OPEN 班次；非现金不碰钱箱。
4. 逆转只把付款置 `REVERSED` 并重算员工状态；全部逆转后期间回到 `APPROVED`。

拆分没有引入新的 service：所需共享逻辑已经在 `app/services/payroll_periods.py`，
其余全部来自 `payroll_format`、`shifts`、`idempotency`，子路由不回导主路由。

## 验证

- 路由集合：拆分前后 **114 条只读守卫路由完全一致**。
- 全量后端：**1401 passed，11 skipped，0 failed**（3:09）。
- 工资/权限/镜像子集：383 passed。
- 镜像端注册路由 124 条，与拆分前一致。

## 遗留

主 `payroll.py`（1041 行）仍含：预支、福利/结算、成本列表、汇总 CSV、银行导出。
