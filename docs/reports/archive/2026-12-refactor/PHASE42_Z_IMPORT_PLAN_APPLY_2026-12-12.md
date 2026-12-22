# 阶段报告：Z 报告导入拆分为「计划 / 应用」并支持预览

核对时间：2026-12-12

## 背景

审计候选「Z 报表导入与应用一体」：`POST /api/accounting/z-reports/import` 在同一个
请求里解析 CSV/XLSX 并直接落账，财务没有办法先核对文件再入库。

读代码后确认：原实现**已经是两段式**（先全量校验、有错就整体拒绝，再用
`begin_nested()` savepoint 批量写），所以不存在“半途改库”的问题。真正的缺口是
**没有预览入口**。

## 本步范围

`app/services/fiscal_z_report_service.py` 拆成三层：

| 函数 | 职责 |
|---|---|
| `plan_z_report_import()` | 归一化 + 校验 + 冲突/重复检测，产出计划，**不写库** |
| `apply_z_import_plan()` | 按终端 + 业务时间升序建单（savepoint 内） |
| `import_z_reports(..., dry_run=False)` | 组合两者；`dry_run=True` 只返回计划摘要 |

接口层：

- `POST /api/accounting/z-reports/import` 新增表单字段 `dry_run`（默认 false）；
- 预览返回 `status="preview"`、`would_create`、`skipped`，**不提交、不写审计**；
- 真正导入的审计明细保持不变。

## 语义保证

- 预览与真正导入走**同一份计划逻辑**，不会出现“预览通过、导入失败”的口径差；
- 预览不改库：接口层遇到 `preview` 直接 `rollback()`，也不写 `IMPORT_Z_REPORTS` 审计；
- 任何一行有错，计划即返回错误，预览与导入都不会落任何一条。

## 新增测试（4 条，HTTP 层）

`tests/test_accounting_z_import_api.py`：

1. `dry_run` 预览：`status=preview`、`would_create=1`、库里没有记录、无审计；
2. `dry_run` 遇到坏行：`status=error`、逐行错误、库里没有记录；
3. 先预览再导入：预览 `would_create=1`，导入 `created=1`，行内容与预览一致；
4. 文件内重复 Z：`Z_IMPORT_DUPLICATE_IN_FILE`，不落库。

## 验证

- Z / 会计相关用例：15 passed（含新增 4 条）。
- 全量后端：**1430 passed，11 skipped，0 failed**（3:01，含新增 4 条）。
