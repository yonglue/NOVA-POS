# 阶段报告：工资预支拆分与主路由装配化

核对时间：2026-12-11

## 范围

`app/routers/payroll.py`：**276 → 38 行**，成为纯装配入口。
新增 `app/routers/payroll_advances.py`（251 行）。

迁出 3 个端点（URL 与权限码不变）：

| 端点 | 权限 |
|---|---|
| `GET /api/payroll/advances` | `payroll:view` |
| `POST /api/payroll/advances` | `payroll:manage` |
| `POST /api/payroll/advances/{advance_id}/void` | `payroll:manage` |

`AdvancePayload`、`AdvanceVoidPayload` 一并迁出。

## 资金语义（保留）

- 现金预支必须绑定本人 OPEN 班次，写 `CASH_OUT` 流水并回写 `advance.shift_id`；
- 作废现金预支写 `CASH_IN` 流水；
- 已被工资扣回（`deducted_amount > 0`）的预支不能作废；
- 汇率缺省走 `_resolve_bcv_rate`。

## 结果

主路由只保留 docstring、导入和 8 个 `include_router`。
工资模块的 9 个子路由 + 1 个共享 service 全部就位。

## 验证

- 路由集合：拆分前后 **114 条只读守卫路由完全一致**。
- 工资 + 权限 + 镜像子集：386 passed。
- 全量后端：**1404 passed，11 skipped，0 failed**（3:04）。
- 镜像端注册路由 124 条，不变。
