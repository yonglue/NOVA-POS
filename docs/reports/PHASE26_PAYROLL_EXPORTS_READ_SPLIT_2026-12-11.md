# 阶段报告：工资汇总 CSV 与银行导出列表拆分

核对时间：2026-12-11

## 范围

`app/routers/payroll.py`：**986 → 837 行**。新增 `app/routers/payroll_exports.py`（171 行）。

迁出 2 个**纯读**端点（`payroll:view`）：

| 端点 | 说明 |
|---|---|
| `GET /api/payroll/periods/{period_id}/summary-csv` | 期间汇总 CSV（含 Excel 公式注入防护与 BOM） |
| `GET /api/payroll/periods/{period_id}/bank-exports` | 银行导出留痕列表 |

主路由随之清掉 `csv`、`io`、`PayrollItem` 三个失效导入。

## 刻意没搬的

`GET /api/payroll/periods/{period_id}/bank-txt` 仍留在主路由。理由：它是 GET 但会
写入 `PayrollBankExport` 并 `commit()`，还会因 `row_count == 0` 抛 400。
这一步只搬纯读接口，把“读的归读、写的单独验证”分开，避免副作用混进无风险的拆分里。

## 验证

- 路由集合：拆分前后 **114 条只读守卫路由完全一致**。
- 工资 + 权限 + 镜像子集：383 passed。
- 全量后端：**1401 passed，11 skipped，0 failed**（3:00）。
- 镜像端注册路由 124 条，汇总 CSV 与导出列表仍正常注册。

## 下一步

`bank-txt` 单独迁移到 `payroll_exports.py`，并补一条“导出留痕且不重复”的回归。
