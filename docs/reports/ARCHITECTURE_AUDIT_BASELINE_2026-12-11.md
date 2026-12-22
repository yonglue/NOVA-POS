# 全库架构审计基线

核对时间：2026-12-12T01:41:27+00:00

## 统计口径

- 统计对象：`git ls-files` 的已跟踪文件。
- 源码口径：扩展名为 `.py/.vue/.js/.ts/.tsx/.jsx/.html/.css/.scss/.json/.md/.sh/.ps1/.bat/.iss`。
- 排除目录：`.git`、`__pycache__`、`node_modules`、`dist`、`build`、`release`、`vendor`。
- 行数按 LF/CRLF 实际文本行数统计，不等价于有效代码行。

## 可复核统计

- 已跟踪文件：909
- 源码口径文件：825
- 源码口径文本行：201197
- 工作区状态：`M app/fiscal/drivers/hka80.py
 M app/fiscal/drivers/pp9.py
 M app/routers/accounting.py
 M app/routers/payroll.py
 M app/services/doc_pdf.py
 M app/services/fiscal_z_report_service.py
 M app/services/money.py
 M app/services/pos_checkout.py
 M app/services/purchase_receive.py
 M app/services/tax_book_export_service.py
 M app/services/tax_book_service.py
 M app/services/tax_withholding_service.py
 M docs/ARCHITECTURE.md
 M docs/README.md
 M frontend/e2e/reportes-global-setup.js
 M frontend/package-lock.json
 M frontend/package.json
 M frontend/playwright.config.js
 M frontend/playwright.main-local.config.js
 M frontend/playwright.reportes.config.js
 M frontend/playwright.smoke.config.js
 M frontend/src/components/ReportsView.vue
 M tests/test_audit_p3_hardening.py
 M tests/test_fiscal_protocol.py
 M tests/test_operational_redlines.py
 M tests/test_payroll_payslip.py
?? app/fiscal/field_codec.py
?? app/routers/accounting_tax_books.py
?? app/routers/accounting_withholdings.py
?? app/routers/accounting_z_reports.py
?? app/routers/payroll_payslips.py
?? app/services/accounting_contract.py
?? app/services/accounting_format.py
?? app/services/payroll_format.py
?? app/services/payroll_slips.py
?? app/services/pos_pricing.py
?? app/services/purchase_receiving_math.py
?? docs/reports/ARCHITECTURE_AUDIT_BASELINE_2026-12-11.json
?? docs/reports/ARCHITECTURE_AUDIT_BASELINE_2026-12-11.md
?? docs/reports/archive/2026-12-refactor/PHASE10_ACCOUNTING_Z_ROUTE_SPLIT_2026-12-11.md
?? docs/reports/archive/2026-12-refactor/PHASE11_ACCOUNTING_WITHHOLDING_ROUTE_SPLIT_2026-12-11.md
?? docs/reports/archive/2026-12-refactor/PHASE12_ACCOUNTING_TAX_BOOK_ROUTE_SPLIT_2026-12-11.md
?? docs/reports/archive/2026-12-refactor/PHASE13_FULL_VALIDATION_COMPLETE_2026-12-11.md
?? docs/reports/archive/2026-12-refactor/PHASE14_PAYROLL_PAYSIP_ROUTE_SPLIT_2026-12-11.md
?? docs/reports/archive/2026-12-refactor/PHASE1_MONEY_AND_TESTNET_2026-12-11.md
?? docs/reports/archive/2026-12-refactor/PHASE2_FISCAL_FIELD_CODEC_2026-12-11.md
?? docs/reports/archive/2026-12-refactor/PHASE3_TRANSACTION_BOUNDARY_2026-12-11.md
?? docs/reports/archive/2026-12-refactor/PHASE4_POS_PURCHASE_SPLIT_2026-12-11.md
?? docs/reports/archive/2026-12-refactor/PHASE5_FRONTEND_UNIT_TESTS_2026-12-11.md
?? docs/reports/archive/2026-12-refactor/PHASE6_FULL_VALIDATION_2026-12-11.md
?? docs/reports/archive/2026-12-refactor/PHASE7_ACCOUNTING_PAYROLL_SPLIT_2026-12-11.md
?? docs/reports/archive/2026-12-refactor/PHASE8_PAYROLL_SLIP_RENDER_SPLIT_2026-12-11.md
?? docs/reports/archive/2026-12-refactor/PHASE9_ACCOUNTING_ROUTE_CONTRACT_SPLIT_2026-12-11.md
?? docs/reports/REAL_MACHINE_REGRESSION_CHECKLIST_PP9_HKA80_2026-12-11.md
?? frontend/src/components/ui/AppButton.test.js
?? frontend/src/components/ui/AppSegmented.test.js
?? frontend/src/test/
?? frontend/src/utils/money.test.js
?? frontend/vitest.config.js
?? scripts/audit_architecture_baseline.py
?? tests/test_capabilities_api.py`

## 已证实

- 后端服务层 `session.commit()`：12 处。
- 后端服务层 `HTTPException`：145 处。
- 全库裸异常模式：171 处，位于 59 个 Python 文件。
- 前端原生 `fetch(`：2 处。
- 前端 `console.log`：0 处。
- 后端 pytest 文件：180 个。
- Playwright spec 文件：47 个。
- capabilities 测试引用：2 处。

## Broad exception 文件明细

- `agent/nova_print_agent.py`: 9
- `alembic/versions/c6d7e8f9a0b1_add_fiscal_permissions.py`: 1
- `alembic/versions/c8f4a2d6e1b3_payroll_profiles_and_payments.py`: 2
- `alembic/versions/e8f9a0b1c2d3_add_sales_audit_permissions.py`: 1
- `alembic/versions/f3b2c1d0e9a8_add_data_visibility_permissions.py`: 1
- `app/deps.py`: 2
- `app/fiscal/drivers/agent.py`: 1
- `app/fiscal/drivers/transport.py`: 1
- `app/fiscal/service.py`: 7
- `app/license/fingerprint.py`: 4
- `app/license/trial.py`: 5
- `app/license/verifier.py`: 4
- `app/main.py`: 4
- `app/models.py`: 1
- `app/routers/auth.py`: 3
- `app/routers/backup.py`: 1
- `app/routers/clients.py`: 1
- `app/routers/exports.py`: 2
- `app/routers/fiscal.py`: 1
- `app/routers/inventory.py`: 2
- `app/routers/master_data_import.py`: 3
- `app/routers/parts.py`: 8
- `app/routers/payroll.py`: 6
- `app/routers/pos.py`: 4
- `app/routers/printer.py`: 2
- `app/routers/purchase_orders.py`: 3
- `app/routers/settings.py`: 2
- `app/routers/transactions.py`: 1
- `app/security.py`: 2
- `app/services/backup.py`: 4
- `app/services/bcv.py`: 3
- `app/services/db_restore.py`: 7
- `app/services/doc_pdf.py`: 3
- `app/services/fiscal_z_report_service.py`: 1
- `app/services/fx.py`: 4
- `app/services/housekeeping.py`: 2
- `app/services/license_state.py`: 3
- `app/services/payroll_bridge.py`: 1
- `app/services/payroll_seed.py`: 1
- `app/services/pos_checkout.py`: 1
- `app/services/quotation_pdf.py`: 1
- `app/services/ratelimit.py`: 2
- `app/services/report_center.py`: 1
- `app/services/shift_summary.py`: 2
- `app/services/shifts.py`: 5
- `app/services/sync_state.py`: 2
- `app/services/tax_withholding_service.py`: 1
- `desktop_lock.py`: 1
- `launcher.py`: 17
- `scripts/backfill_tax_books.py`: 2
- `scripts/backfill_tax_data.py`: 2
- `scripts/build_manual_pdf.py`: 1
- `scripts/dev_console.py`: 7
- `scripts/make_license.py`: 2
- `scripts/normalize_product_codes.py`: 4
- `scripts/pp9_probe.py`: 1
- `scripts/seed_year_standard.py`: 1
- `tests/concurrent_helpers.py`: 1
- `tools/fiscal-field-kit/fiscal_try.py`: 4

## 服务提交明细

- `app/services/aging.py`: 1
- `app/services/audit.py`: 1
- `app/services/config_service.py`: 1
- `app/services/fx.py`: 1
- `app/services/idempotency.py`: 2
- `app/services/payroll_seed.py`: 3
- `app/services/shifts.py`: 3

## 置信度说明

- 高：源码直接匹配或现有测试已证明。
- 中：源码存在重复或风险，但未运行真机或完整业务回归。
- 低：报告中的数字不可独立复核或依赖主观判断。
