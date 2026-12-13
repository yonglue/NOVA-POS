# 阶段报告：POS 班次报表拆分（班次域 1/2）

核对时间：2026-12-12

## 范围

`app/routers/pos.py`：**1721 → 1292 行**。

新增：

- `app/routers/pos_shift_reports.py`（423 行）：班次历史、流水/审计、PDF、关账记录导出
- `app/services/pos_shift_view.py`（60 行）：`shift_totals` / `can_read_shift` / `shift_payload`

迁出 8 个端点：

| 端点 | 权限 |
|---|---|
| `GET /api/pos/shifts` | `shift:report/manage/view` 之一 |
| `GET /api/pos/shifts/mine` | 本人班次 |
| `GET /api/pos/shifts/{id}/summary` | 班次可见范围 |
| `GET /api/pos/shifts/{id}/audit` | 班次可见范围 |
| `GET /api/pos/shifts/{id}/flow`、`flow.pdf` | 班次可见范围 |
| `GET /api/pos/shift-records/{id}/pdf` | 班次可见范围 |
| `GET /api/pos/shift-records`、`shift-records/export` | `shift:report/manage` |

## 为什么先拆这一半

班次域内部有两组互相依赖的助手：写操作（开班/交接/关账）要 `shift_payload`、
`shift_totals`，报表侧要 `can_read_shift`，两边互相需要。因此先把这三个纯读
助手提到 `services/pos_shift_view.py`，再拆报表侧，**避免两个路由互相导入**。

写操作（开班/交接/日结/关账共 24 个端点）仍留在 `pos.py`，下一刀再拆成
`pos_shifts.py`，届时候 `pos.py` 只剩装配 + 收款设备与应收逾期。

## 验证

- 路由集合：拆分前后 **114 条只读守卫路由完全一致**。
- POS + 单测 + 权限 + 镜像：397 passed。
- 全量后端：**1413 passed，11 skipped，0 failed**（3:12）。
- 主 Playwright：**121 passed**（4.0m，含关账/班次流程）。
