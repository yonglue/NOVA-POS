# 阶段报告：POS 退款路由拆分

核对时间：2026-12-12

## 范围

`app/routers/pos.py`：**2412 → 2262 行**，新增 `app/routers/pos_refunds.py`（178 行）。

迁出 1 个端点（`pos:refund`，URL 不变）：

- `POST /api/pos/orders/{order_id}/refund`

一并迁出 `_refund_may_pay_cash`（无退款渠道时判断是否可能退现金）。

## 退款红线（逐条保留）

1. 岗位权限 `pos:refund` 是入口，管理员密码是第二道红线（`pos_checkout.assert_refund_redline`）。
2. 现金退款必须落到当班钱箱；存在上一营业日未关的钱箱时返回 409，不许继续退现金。
3. 退款汇率优先用原单 `bcv_rate` 快照；无快照时取当天有效汇率，陈旧/不可用直接拒绝。
4. 退款渠道白名单：`Cash_USD / Cash_BS / Card_POS / Biopago / Pago_Movil`。
5. 恢复库存、写退款记录、改订单状态、幂等记录在同一事务提交；重复请求回放首次结果。
6. 部分退款按行数量，全额退款才把订单置 `REFUNDED`。

主路由清掉 `RefundPayload` 与 `commit_idempotent/operation_key/replay_or_conflict` 三个失效导入
（下单幂等走 `payload_fingerprint` + `_idempotent_response`，不经过这三个函数）。

## 验证

- 路由集合：拆分前后 **114 条只读守卫路由完全一致**。
- POS 全量用例（13 文件）+ 权限矩阵 + 镜像：388 passed。
- 全量后端：**1404 passed，11 skipped，0 failed**（3:11）。
- 主 Playwright：**121 passed**（4.2m，无 flaky）。
