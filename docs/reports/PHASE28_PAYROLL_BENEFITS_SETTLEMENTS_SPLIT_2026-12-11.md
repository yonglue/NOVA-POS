# 阶段报告：福利与结算路由拆分

核对时间：2026-12-11

## 范围

`app/routers/payroll.py`：**779 → 276 行**（只剩预支 + 装配）。

新增：

- `app/routers/payroll_benefits.py`（88 行）：福利汇总、福利台账、季度 prestaciones
- `app/routers/payroll_settlements.py`（470 行）：离职结算 8 个端点

迁出的端点（URL 与权限码不变）：

| 域 | 端点 | 权限 |
|---|---|---|
| 福利 | `GET /benefits`、`GET /benefits/ledger` | `payroll:view` |
| 福利 | `POST /benefits/prestaciones` | `payroll:manage` |
| 结算 | `GET /settlements`、`POST /settlements/preview`、`GET /settlements/{id}/payments` | `payroll:view` |
| 结算 | `POST /settlements`、`POST /settlements/{id}/void` | `payroll:manage` |
| 结算 | `POST /settlements/{id}/confirm` | `payroll:approve` |
| 结算 | `POST /settlements/{id}/payment`、`.../payments/{pid}/reverse` | `payroll:pay` |

## 资金语义（逐条保留）

1. 结算现金付款/逆转必须绑定操作员自己的 OPEN 班次，并写 `CASH_OUT`/`CASH_IN` 班次流水。
2. `confirm` 只改状态，不产生任何现金流水。
3. 有付款记录的结算不能作废（必须先逆转）。
4. 逆转后按 `ACTIVE` 付款行重算 `paid_ves/paid_usd/paid_equiv_ves`，未付清则回到 `CONFIRMED`。
5. 汇率缺省走 `_resolve_bcv_rate`（与期间/预支同一入口）。

主路由清掉 `Employee`、`PayrollBenefitLedger`、`PayrollSettlement`、`PayrollSettlementPayment`
以及 `payroll_benefits` 服务的 8 个导入。

## 验证

- 路由集合：拆分前后 **114 条只读守卫路由完全一致**。
- 工资 + 权限 + 镜像子集：386 passed。
- 全量后端：**1404 passed，11 skipped，0 failed**（2:59）。
- 镜像端注册路由 124 条，福利/结算只读端点仍正常注册。

## 工资模块最终形态

| 文件 | 行数 | 职责 |
|---|---|---|
| `payroll.py` | 276 | 装配 + 预支 |
| `payroll_master_data.py` | 736 | 档案/参数/概念 |
| `payroll_periods.py` | 523 | 期间/明细/审批/成本 |
| `payroll_payments.py` | 356 | 付款/逆转 |
| `payroll_settlements.py` | 470 | 离职结算 |
| `payroll_exports.py` | 226 | 汇总 CSV / 银行 TXT / 留痕 |
| `payroll_payslips.py` | 231 | 工资条 |
| `payroll_benefits.py` | 88 | 福利 |
| `services/payroll_periods.py` | 370 | 期间与付款共用逻辑 |
