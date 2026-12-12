# 阶段报告：POS 订单历史拆分

核对时间：2026-12-12

## 范围

`app/routers/pos.py`：**2800 → 2412 行**，新增 `app/routers/pos_order_history.py`（421 行）。

迁出 2 个端点（`pos:access`，URL 不变）：

- `GET /api/pos/orders`（收银历史，含 X-Total-Count 分页与搜索）
- `GET /api/pos/orders/paginated`（移动端流水：服务端过滤 + 今日聚合 + client_phone）

一并迁出 5 个助手：`_serialize_order_items`、`_can_view_all_sales`、
`_can_view_client_pii`、`_scope_pos_orders`、`_scope_condition`。

## 数据范围纪律（逐条保留）

1. 没有 `sales:history_all` 只能看本人开的单。
2. 客户账单（`client_id`）**不会**自动扩大范围：只有 `fiado:pay`、`financial:view`
   或全店历史权限才能跨收银员查看，普通收银员带 `client_id` 仍叠加本人范围。
3. 客户 PII（电话 / RIF / 地址）需要 `clients:pii`；成本价需要成本权限。
4. 今日聚合（销售额/笔数/待付/应收）同样叠加数据范围条件。

拆分后 `test_pos_history_scope.py` 全部通过，权限边界没有被削弱。

## 顺手修掉的测试耦合

`tests/test_pos_multi_unit.py` 直接 `from app.routers.pos import get_pos_orders`，
拆分后导入失败导致整个文件收集错误。已改为从 `app.routers.pos_order_history` 导入
（与 HANDBOOK 第 27 条同一个坑：拆完路由要扫一遍测试里的导入/补丁目标）。

## 验证

- 路由集合：拆分前后 **114 条只读守卫路由完全一致**。
- POS 全量用例（13 文件）+ 权限矩阵 + 镜像：388 passed。
- 全量后端：**1404 passed，11 skipped，0 failed**（3:09）。
- 主 Playwright：**120 passed + 1 flaky**（`Cierre Z` 首跑超时、重试通过；
  用 `--retries=0` 单独重跑 `pos-shortcuts.spec.js` 为 **30 passed**，判定为时序抖动，非回归）。
- 镜像端注册路由 124 条，不变。
