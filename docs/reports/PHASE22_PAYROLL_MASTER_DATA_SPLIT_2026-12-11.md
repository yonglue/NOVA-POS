# 阶段报告：工资主数据路由拆分

核对时间：2026-12-11

## 范围

`app/routers/payroll.py`：**2833 → 2137 行**。新增 `app/routers/payroll_master_data.py`（736 行）。

迁出 9 个端点，URL 与权限码全部不变：

| 域 | 端点 |
|---|---|
| 薪资档案 | `GET /api/payroll/profiles`、`PUT /api/payroll/profiles/{employee_id}` |
| 法定参数 | `GET /api/payroll/parameters`、`POST /api/payroll/parameters`、`POST /api/payroll/parameters/{id}/activate` |
| 工资概念 | `GET/POST /api/payroll/concepts`、`PUT/DELETE /api/payroll/concepts/{id}` |

## 共享助手

- `_now` 与 `_text` 上收到 `app/services/payroll_format.py`（`now_label()` / `text()`），
  主路由和主数据模块共用同一实现，不再各复制一份。
- `_resolve_employee`、`_profile_employee`、`_profile_applies`、`_serialize_concept`、
  `_concept_applies` 留在主数据模块，主路由反向导入（与会计子路由同一模式）。
- 子路由**不回导** `payroll.py`，避免循环导入。
- 拆分后清理了主路由里失效的 `PayrollProfileVersion`、`PayrollParameter`、
  `ensure_employee_for_user` 导入和未使用的 `date`。

## 验证

- 路由集合：拆分前后逐条比对，**114 条只读守卫路由完全一致**，无增无减。
- 全量后端：**1401 passed，11 skipped，0 failed**。
- 权限矩阵：292 passed；镜像：5 passed。
- 云端只读镜像注册路由 124 条，与拆分前一致（档案仍在 deny 名单；参数/概念照常只读注册）。

## 遗留

主 `payroll.py` 仍含期间、明细、付款/逆转、成本、结算、福利、银行导出，约 2100 行。
下一步按「期间与状态 → 付款与逆转」继续拆。
