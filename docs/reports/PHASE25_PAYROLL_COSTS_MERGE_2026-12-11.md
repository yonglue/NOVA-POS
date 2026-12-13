# 阶段报告：工资成本列表并入期间域

核对时间：2026-12-11

## 范围

`app/routers/payroll.py`：**1041 → 986 行**。

- `GET /api/payroll/costs`（`financial:view`）迁到 `app/routers/payroll_periods.py`。
- `_serialize_cost` 下沉到 `app/services/payroll_periods.py`，与 `_post_period_cost` 同模块：
  成本的写入模型和读取模型放在一起，避免出现第二个“谁负责成本”的入口。
- 主路由随之清掉 `PayrollCost` 与 `_validate_dates` 两个失效导入。

URL、权限码、查询参数（`start_date` / `end_date`）与返回结构均未变化。

## 验证

- 路由集合：拆分前后 **114 条只读守卫路由完全一致**。
- 工资 + 权限矩阵子集：378 passed。
- 全量后端：**1401 passed，11 skipped，0 failed**（3:11）。
- 镜像端注册路由 124 条，`/api/payroll/costs` 仍正常注册。

## 下一步

汇总 CSV + `bank-exports` 列表（纯读）→ 新建 `payroll_exports.py`；
之后单独处理 `bank-txt`（GET 但写 `PayrollBankExport`）。
