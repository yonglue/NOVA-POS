# Reports 索引

本目录存放一次性验收、冒烟、审计与重构报告。`PHASE1`–`PHASE58` 重构阶段报告已归档至 `archive/2026-12-refactor/`。

| 位置 | 内容 |
|---|---|
| `PAYPOS_COMPETITIVE_ANALYSIS_2026-12-29.md` | PayPos 竞品分析报告（四份官方教程与版本对比） |
| `FRONTEND_SMOKE_2026-12-06.md` | 装机当天 5 分钟前端冒烟清单 |
| `2026-12-05-heavy-smoke/` | 清库重度冒烟报告与证据 |
| `ARCHITECTURE_AUDIT_BASELINE_2026-12-11.md` | 全库架构审计可复核基线与源码统计 |
| `archive/2026-12-refactor/PHASE1_MONEY_AND_TESTNET_2026-12-11.md` | 公共金额工具、税务精度收敛与第一阶段验证报告 |
| `archive/2026-12-refactor/PHASE2_FISCAL_FIELD_CODEC_2026-12-11.md` | PP9/HKA80 共用字段编解码与第二阶段验证报告 |
| `archive/2026-12-refactor/PHASE3_TRANSACTION_BOUNDARY_2026-12-11.md` | 服务提交入口收敛与第三阶段验证报告 |
| `archive/2026-12-refactor/PHASE4_POS_PURCHASE_SPLIT_2026-12-11.md` | 收银定价与采购解析拆分与第四阶段验证报告 |
| `archive/2026-12-refactor/PHASE5_FRONTEND_UNIT_TESTS_2026-12-11.md` | 前端 Vitest 基线、组件和金额工具测试报告 |
| `archive/2026-12-refactor/PHASE6_FULL_VALIDATION_2026-12-11.md` | 全量 pytest、前端单元测试与 Playwright smoke 验证报告 |
| `REAL_MACHINE_REGRESSION_CHECKLIST_PP9_HKA80_2026-12-11.md` | PP9/HKA80 真机回归现场准备、矩阵、停止条件与证据模板 |
| `archive/2026-12-refactor/PHASE7_ACCOUNTING_PAYROLL_SPLIT_2026-12-11.md` | 会计与工资纯格式模块拆分与第七阶段验证报告 |
| `archive/2026-12-refactor/PHASE8_PAYROLL_SLIP_RENDER_SPLIT_2026-12-11.md` | A4/80mm 工资条共享格式拆分与第八阶段验证报告 |
| `archive/2026-12-refactor/PHASE9_ACCOUNTING_ROUTE_CONTRACT_SPLIT_2026-12-11.md` | 会计税务请求契约拆分与第九阶段验证报告 |
| `archive/2026-12-refactor/PHASE10_ACCOUNTING_Z_ROUTE_SPLIT_2026-12-11.md` | 会计 Z 报告端点拆分与第十阶段验证报告 |
| `archive/2026-12-refactor/PHASE11_ACCOUNTING_WITHHOLDING_ROUTE_SPLIT_2026-12-11.md` | 会计代扣端点拆分与第十一阶段验证报告 |
| `archive/2026-12-refactor/PHASE12_ACCOUNTING_TAX_BOOK_ROUTE_SPLIT_2026-12-11.md` | 代扣、税务账本与 Z 报告路由域拆分完成报告 |
| `archive/2026-12-refactor/PHASE13_FULL_VALIDATION_COMPLETE_2026-12-11.md` | 全量后端、前端单元、主套件与独立 smoke/reportes 最终验证报告 |
| `archive/2026-12-refactor/PHASE14_PAYROLL_PAYSIP_ROUTE_SPLIT_2026-12-11.md` | 工资条与周期 PDF 路由拆分与第十四阶段验证报告 |
| `archive/2026-12-refactor/PHASE15_REPORT_VIEW_FORMAT_SPLIT_2026-12-11.md` | 报表前端展示格式拆分与第十五阶段验证报告 |
| `archive/2026-12-refactor/PHASE16_PAYROLL_VIEW_MODAL_SPLIT_2026-12-11.md` | PayrollView 工资单发放历史弹窗拆分与第十六阶段验证报告 |
| `archive/2026-12-refactor/PHASE17_PAYROLL_PAYMENT_MODAL_SPLIT_2026-12-11.md` | PayrollView 支付弹窗与支付历史组件拆分与第十七阶段验证报告 |
| `archive/2026-12-refactor/PHASE18_PROCUREMENT_FORMAT_SPLIT_2026-12-11.md` | ProcurementCenter 采购口径拆分与第十八阶段验证报告 |
| `archive/2026-12-refactor/PHASE19_POS_RECEIPT_PREVIEW_SPLIT_2026-12-11.md` | 收银小票预览组件拆分及采购收货回归修复报告 |
| `archive/2026-12-refactor/PHASE20_POS_REFUND_MODAL_SPLIT_2026-12-11.md` | 收银退款授权弹窗组件拆分报告 |
| `OPTIMIZATION_STATUS_DETAILED_2026-12-11.md` | 已优化、部分优化、未优化和验证状态的准确总报告 |
| `archive/2026-12-refactor/PHASE21_PERMISSION_MATRIX_NESTED_ROUTER_2026-12-11.md` | 权限矩阵递归子路由、OpenAPI 覆盖守卫与镜像路由修复报告 |
| `archive/2026-12-refactor/PHASE22_PAYROLL_MASTER_DATA_SPLIT_2026-12-11.md` | 工资档案/参数/概念路由拆分报告 |
| `archive/2026-12-refactor/PHASE23_PAYROLL_PERIODS_SPLIT_2026-12-11.md` | 工资期间/明细/审批路由拆分报告 |
| `archive/2026-12-refactor/PHASE24_PAYROLL_PAYMENTS_SPLIT_2026-12-11.md` | 工资付款与逆转路由拆分报告 |
| `archive/2026-12-refactor/PHASE25_PAYROLL_COSTS_MERGE_2026-12-11.md` | 工资成本列表并入期间域报告 |
| `archive/2026-12-refactor/PHASE26_PAYROLL_EXPORTS_READ_SPLIT_2026-12-11.md` | 工资汇总 CSV 与银行导出列表拆分报告 |
| `archive/2026-12-refactor/PHASE27_PAYROLL_BANK_TXT_2026-12-11.md` | 银行 TXT 迁移与导出留痕回归报告 |
| `archive/2026-12-refactor/PHASE28_PAYROLL_BENEFITS_SETTLEMENTS_SPLIT_2026-12-11.md` | 福利与离职结算路由拆分报告 |
| `archive/2026-12-refactor/PHASE29_PAYROLL_ADVANCES_ASSEMBLY_2026-12-11.md` | 工资预支拆分与主路由装配化报告 |
| `archive/2026-12-refactor/PHASE30_PAYROLL_REFACTOR_ACCEPTANCE_2026-12-11.md` | 工资域重构总验收（后端 1404 / E2E 143） |
| `archive/2026-12-refactor/PHASE31_POS_HELD_ORDERS_2026-12-11.md` | POS 挂单路由拆分报告 |
| `archive/2026-12-refactor/PHASE32_POS_ORDER_HISTORY_2026-12-12.md` | POS 订单历史路由拆分报告 |
| `archive/2026-12-refactor/PHASE33_POS_REFUNDS_2026-12-12.md` | POS 退款路由拆分报告 |
| `archive/2026-12-refactor/PHASE34_POS_ORDER_CALC_AND_ROUTE_2026-12-12.md` | POS 下单算钱下沉与路由拆分报告 |
| `archive/2026-12-refactor/PHASE35_POS_SHIFT_REPORTS_2026-12-12.md` | POS 班次报表拆分报告 |
| `archive/2026-12-refactor/PHASE36_POS_SHIFTS_ASSEMBLY_2026-12-12.md` | POS 班次操作拆分与主路由装配化报告 |
| `archive/2026-12-refactor/PHASE37_LIST_PAGINATION_UNIFIED_2026-12-12.md` | 列表页统一分页（usePagedList）报告 |
| `archive/2026-12-refactor/PHASE38_LIST_PAGINATION_CLOSE_AND_PARTS_IMPORT_2026-12-12.md` | ReportsView 收口与商品导入解析下沉报告 |
| `archive/2026-12-refactor/PHASE39_REPORT_COLUMNS_2026-12-12.md` | 报表列定义收敛与私有接口公开化报告 |
| `archive/2026-12-refactor/PHASE40_MONEY_HELPERS_2026-12-12.md` | 金额助手收敛（多份 _money）报告 |
| `archive/2026-12-refactor/PHASE41_BACKUP_API_CONCENTRATION_2026-12-12.md` | 备份页接口集中（api/ 模块）报告 |
| `archive/2026-12-refactor/PHASE42_Z_IMPORT_PLAN_APPLY_2026-12-12.md` | Z 报告导入计划/应用分离与预览报告 |
| `archive/2026-12-refactor/PHASE43_WHOLESALE_PAYMENT_CALC_2026-12-12.md` | 批发单付款口径统一（规则层）报告 |
| `archive/2026-12-refactor/PHASE44_CLIENT_REPAYMENT_LAYERED_2026-12-12.md` | 客户回款分层（计划/应用）报告 |
| `archive/2026-12-refactor/PHASE45_SUPPLIER_PAYMENT_RULES_2026-12-12.md` | 供应商付款规则出路由报告 |
| `ACCEPTANCE_2026-12-12_MORNING.md` | 2026-12-12 上午整体验收（当时 1444 / E2E 143；最终 1457，见 HANDOFF） |
| `archive/2026-12-refactor/PHASE46_POSTGRES_E2E_2026-12-12.md` | PostgreSQL 真实库全量 E2E（1452 passed） |
| `archive/2026-12-refactor/PHASE47_FISCAL_TERMINALS_SPLIT_2026-12-12.md` | 税控终端与代理拆出子路由报告 |
| `archive/2026-12-refactor/PHASE48_FISCAL_DOCUMENTS_REPORTS_2026-12-12.md` | 税控单据与报表拆分（fiscal 收口）报告 |
| `archive/2026-12-refactor/PHASE49_PARTS_LABELS_BATCH_2026-12-12.md` | 商品路由拆分（标签解析 / 批量调价）报告 |
| `archive/2026-12-refactor/PHASE50_PARTS_STOCK_SUGGESTIONS_2026-12-12.md` | 商品路由拆分（期初库存 / 补货建议）报告 |
| `archive/2026-12-refactor/PHASE51_PARTS_CRUD_2026-12-12.md` | 商品 CRUD 拆分（parts 收口）报告 |
| `archive/2026-12-refactor/PHASE52_I18N_PHRASEBOOK_DEDUPE_2026-12-12.md` | i18n 词条表去重与死键清理报告 |
| `archive/2026-12-refactor/PHASE53_SEED_MONEY_RULES_2026-12-12.md` | seed 脚本金额规则收敛报告 |
| `HANDOFF_2026-12-12.md` | 交接说明：仓库状态、验证命令、剩余人工项、已知债务与坑 |
| `archive/2026-12-refactor/PHASE54_DEGENERIC_PHASE_A_LABELS_2026-12-13.md` | 通用化 A 阶段：用户可见文案 |
| `archive/2026-12-refactor/PHASE55_DEGENERIC_PHASE_B_API_2026-12-13.md` | 通用化 B 阶段：API 兼容层（code/legacy_code 双写） |
| `archive/2026-12-refactor/PHASE56_DEGENERIC_PHASE_C_DB_2026-12-13.md` | 通用化 C 阶段：数据库列 legacy_code→code |
| `archive/2026-12-refactor/PHASE57_DEGENERIC_PHASE_D_CONVENTIONS_2026-12-13.md` | 通用化 D 阶段：命名约定与遗留项收口 |
| `archive/2026-12-refactor/PHASE58_DEGENERIC_PHASE_E_RENAME_2026-12-13.md` | 通用化 E 阶段：GitHub 仓库改名与目录改名步骤 |
| `2026-12-08-pr7/` | PR7 相关验收报告与证据 |
| `2026-12-10-cierre/` | 2026-12-10 阶段收口与回归证据 |
