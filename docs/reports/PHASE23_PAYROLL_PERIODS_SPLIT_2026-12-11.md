# 阶段报告：工资期间路由拆分

核对时间：2026-12-11

## 范围

`app/routers/payroll.py`：**2137 → 1364 行**（本轮 -773）。

新增：

- `app/routers/payroll_periods.py`（494 行）：期间 5 个端点 + 期间私有助手
- `app/services/payroll_periods.py`（345 行）：期间/明细共享领域逻辑

迁出的端点（URL 与权限码不变）：

| 端点 | 权限 |
|---|---|
| `GET /api/payroll/periods` | `payroll:view` |
| `POST /api/payroll/periods` | `payroll:manage` |
| `GET /api/payroll/periods/{period_id}` | `payroll:view` |
| `PUT /api/payroll/periods/{period_id}`（审批/重开） | `payroll:approve` |
| `PUT /api/payroll/periods/{period_id}/items` | `payroll:manage` |

## 关键设计：共享逻辑下沉到 service

期间域和仍留在主路由的付款域共用 5 个函数，**不能**放在任一子路由里（回导主路由会循环导入）。因此下沉到 `app/services/payroll_periods.py`：

- `_resolve_bcv_rate`（期间、预支、结算共用）
- `_period_summary`（期间与付款回显共用）
- `_post_period_cost`（审批过账，付款登记也会调用）
- `_serialize_item_full` / `_serialize_payroll_payment`

只被期间域使用的 `_snapshot_concepts`、`_period_concepts`、`_recalculate_item`、`_reverse_period_cost` 留在期间路由内。

## 验证

- 路由集合：拆分前后 **114 条只读守卫路由完全一致**。
- 全量后端：**1401 passed，11 skipped，0 failed**（3:11）。
- 权限矩阵 + 镜像：383 passed（含全部工资用例）。
- 镜像端注册路由 124 条，与拆分前一致。
- 前端未改动；主套件无工资页面用例，工资接口由后端 HTTP 用例覆盖。

## 拆分中暴露的测试耦合

`test_period_creation_rolls_back_period_and_items_on_engine_error` 用
`monkeypatch.setattr("app.routers.payroll.apply_ve_calculation", ...)` 注入故障；
导入点搬到 `payroll_periods` 后补丁失效，用例变成“成功创建”而失败。
已改成打在真正调用它的模块上，并记进 HANDBOOK。

## 遗留

主 `payroll.py`（1364 行）仍含：预支、福利/结算、付款/逆转、成本列表、汇总 CSV、银行导出。
