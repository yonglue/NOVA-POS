# 阶段报告：POS 挂单路由拆分（POS 首个切面）

核对时间：2026-12-11

## 背景

POS 路由 `app/routers/pos.py` 2896 行、39 个端点，是审计报告里剩下的最大单文件。
按工资域同样的方法先画调用图，再按「低耦合 → 高风险」顺序切：

1. 挂单（本步）
2. 订单历史只读（`get_pos_orders` / `paginated` + 序列化与数据范围助手）
3. 退款授权与退款事务
4. 下单主流程（`create_pos_order`，492 行）
5. 班次 / 日结 / 交接（内部再分域）

## 本步范围

`app/routers/pos.py`：**2896 → 2800 行**，新增 `app/routers/pos_held_orders.py`（120 行）。

迁出 3 个端点（`pos:hold`，URL 不变）：

- `GET /api/held-orders`
- `POST /api/held-orders`
- `DELETE /api/held-orders/{order_id}`

挂单需要保留销售单位、手选档位与换算数量快照，这部分逻辑原样搬走；
主路由清掉 `HeldOrder`、`HeldOrderCreatePayload`、`CashMovement`、`InventoryTransaction`、
`ROUND_HALF_UP` 五个失效导入（后两个在本步之前就已是死导入）。

## 验证

- 路由集合：拆分前后 **114 条只读守卫路由完全一致**。
- POS 全量用例（13 个文件）+ 权限矩阵 + 镜像：388 passed。
- 全量后端：**1404 passed，11 skipped，0 failed**（3:02）。
- 主 Playwright：**121 passed**（4.1m，覆盖 pos-detal / pos-shortcuts 等挂单路径）。
- 镜像端注册路由 124 条，不变。

## 为什么先切挂单

- 它只依赖 `HeldOrder`/`Product` 与数量换算服务，没有订单/班次/现金耦合；
- 结账取回挂单的路径由 POS E2E（`pos-detal`/`pos-shortcuts` 等）覆盖，改动可验证；
- 先建立 POS 子路由的目录与委托关系，后续切订单历史时不用再动主路由的装配方式。
