# 阶段报告：银行 TXT 迁移与导出留痕回归

核对时间：2026-12-11

## 范围

`app/routers/payroll.py`：**837 → 779 行**；`app/routers/payroll_exports.py`：171 → 226 行。

将 `GET /api/payroll/periods/{period_id}/bank-txt` 迁入 exports 子路由。
这是唯一一个“GET 但会写库”的工资接口：生成文件的同时写入 `PayrollBankExport` 并 `commit()`。

行为完全保留：

- 期间非 `APPROVED/PAID` → 400，**不写留痕**；
- `row_count == 0` → 400，**不写留痕**；
- 成功 → 400ms 级返回 TXT，响应头带 `X-Bank-Txt-SHA256/Count/Skipped/Total/Version`；
- 镜像端仍按 `/api/payroll/periods/*/bank-txt` 排除，不在云端只读镜像注册。

主路由清掉 `Response`、`ve_now`、`build_payroll_bank_txt`、`PayrollBankExport`、`PayrollPeriod` 五个失效导入。

## 新增回归（此前缺）

`tests/test_payroll_80mm_bank.py` 从 9 条增到 12 条：

1. `test_bank_txt_each_export_leaves_its_own_audit_row`
   —— 连导两次产生**两条**留痕，sha256 一致；`bank-exports` 列表按 id 倒序返回两条。
2. `test_bank_txt_draft_rejection_leaves_no_audit_row`
   —— 未审批 400，且留痕表为空。
3. `test_bank_txt_empty_rejection_leaves_no_audit_row`
   —— 无可转账行 400，且留痕表为空。

这三条把“GET 但有副作用”的语义钉死，防止以后被当成纯读接口改掉。

## 验证

- 路由集合：拆分前后 **114 条只读守卫路由完全一致**。
- 银行导出用例：12 passed。
- 全量后端：**1404 passed，11 skipped，0 failed**（3:06，含新增 3 条回归）。
- 镜像端注册路由 124 条（bank-txt 仍被排除）。
