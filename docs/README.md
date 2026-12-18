# 文档中心

最后核对：2026-12-13（去汽配化 C 阶段后，提交见 `git log -1`）

> 当前开发分支：`feat/unify-record-modals`（2026-12-10；以 `git branch --show-current` 为准）。`main` 仅作历史发布基线，不要直接在其上开工。

## 目录怎么分

| 目录 | 放什么 | 规则 |
|---|---|---|
| `docs/`（顶层） | **活文档**：改代码前必读、当前口径 | 与代码同步维护，过时即改 |
| `docs/fiscal/` | 账本、法规、申报口径 | 对外合规相关，改动需谨慎 |
| `docs/plans/` | 方案与清单（未开工或进行中） | 落地后正文更新，或移入 `archive/` |
| `docs/reports/` | 验收、冒烟、审计报告 | 一次性产物，带日期 |
| `docs/archive/` | 历史快照 | **只读**，不代表当前状态；不再更新 |
| `docs/samples/` | 演示数据 | 不进正式账套 |

新文档放哪：能长期被引用的放顶层；一次性的放 `reports/`；方案类放 `plans/`；被新版取代的立即移入 `archive/`。

## 阅读顺序

| 你是谁 | 先读 |
|---|---|
| 新接手开发 | `../README.md` → `HANDBOOK.md` → `ARCHITECTURE.md` → `FRONTEND_GUIDELINES.md` |
| 改业务逻辑 / 数据 | `HANDBOOK.md` → `ARCHITECTURE.md` → `LOG.md` |
| 改界面 | `FRONTEND_GUIDELINES.md` → `USER_GUIDE.md` |
| 交付 / 装机 / 运维 | `OPERATIONS.md` → `deploy-guide.md` → `MANUAL_INSTALADOR.md` |
| 业务用户 / 培训 | `USER_GUIDE.md` → `MANUAL_CLIENTE.md` |
| 税控 / 账本 / 合规 | `fiscal/LEGAL_COMPLIANCE_VE.md` → `fiscal/SENIAT_LIBRO_改造报告_v3_2026-12-08.md` → `FISCAL_CONTRACT.md` |
| 终端身份 / 班次 | `plans/DEVICE_IDENTITY_CHECKLIST_2026-12-08.md` |
| 清库 / 注入数据 | `DATA_TOOLS.md` |
| 新开对话继续开发 | `NEW_CHAT_PROMPT.md` |

## 活文档索引

| 文件 | 回答 |
|---|---|
| `../README.md` | 技术栈、环境依赖、本地启动、常用命令 |
| `HANDBOOK.md` | 改代码不搞坏的红线、踩坑、迁移原则 |
| `ARCHITECTURE.md` | 分层、数据模型、时区、迁移、授权、打印、POS/赊账/搜索口径 |
| `FRONTEND_GUIDELINES.md` | Token、组件、金额、日期、国际化、弹层交互 |
| `API.md` | 接口分组、鉴权与 OpenAPI 入口 |
| `USER_GUIDE.md` | 开单、库存、采购、客户、交班、报表、移动端操作 |
| `MANUAL_CLIENTE.md` | 给客户（西语为主，附中文对照）；同目录 PDF 为生成件 |
| `MANUAL_INSTALADOR.md` | 给自己：打包、装机、升级、便携版、救场 |
| `OPERATIONS.md` | 打包、装机、License、备份、服务运维 |
| `RELEASE_NOTES_4.12.4.md` | 4.12.4 发布候选：变更、升级备份、已知限制、构建后待补项 |
| `deploy-guide.md` | Windows 构建、Inno 安装器、试用 License、验收 |
| `DATA_TOOLS.md` | `scripts/dev` 统一入口、GUI、`clear/seed/fresh`、Profile 规模 |
| `CLOUD_MIRROR.md` | 本地唯一写入 + 云端只读镜像（**代码已完成，待部署验证**） |
| `CLOUD_DEPLOY_CHECKLIST.md` | 云端只读镜像上线前检查清单：资源、部署顺序、验收、回滚 |
| `BACKLOG.md` | Windows 交付后待办与验收口径 |
| `LOG.md` | 版本与变更流水（只追加，不复改历史） |
| `NEW_CHAT_PROMPT.md` | 新对话启动提示词 |
| `NOMINA_ISSUES.md` | 工资模块问题清单（**未全部闭环**，不做发薪依据） |
| `WHOLESALE_LOGIC.md` | 批发（Mayor）与挂单池口径 |
| `COPILOT_FULL_AUDIT.md` | 给 Copilot 的全量审计手册与验收清单 |
| `VSCODE_COPILOT_WORKFLOW.md` | 上者的操作版 |

## 税控与合规索引

| 文件 | 回答 |
|---|---|
| `fiscal/LEGAL_COMPLIANCE_VE.md` | 委内瑞拉税务/票据法规对照底稿（参考，不代表全部已实现） |
| `fiscal/SENIAT_LIBRO_改造报告_v3_2026-12-08.md` | Libro Compra Venta 改造：法规结论、现状核查、数据/服务/导出方案、决策记录（**当前为准**） |
| `fiscal/SENIAT_LIBRO_交付说明_4.12.3.md` | 4.12.3 税务账本交付说明：升级、首次配置、日常操作、回填与验收 |
| `fiscal/fiscal-rigazsa-brief.html` | RIGAZSA FD-TA55A 现场速查页（2026-11-29，实机未验证） |
| `FISCAL_CONTRACT.md` | 税控接入契约：终端、单据、状态机、幂等、驱动接口；附录 A 为双打印机并存 |
| `FISCAL_PROTOCOLS.md` | 多品牌协议基线、帧/状态解析、真机验收顺序 |
| `FISCAL_RIGAZSA.md` | RIGAZSA FD-TA55A DLL 骨架、探测脚本、串口参数与命令表 |
| `FISCAL_PNP_PROTOCOL.md` | PNP V5.4 官方协议基座（帧、状态位、错误码、9 个命令） |
| `FISCAL_UNDERSTANDING.md` | 税控机版本判定、三层模型、HKA 与 RIGAZSA 差异、四条开发约束 |
| `FISCAL_CUSTOMER_INTAKE.md` | 税控接入前必填的客户与机器信息表 |

## 方案与清单

| 文件 | 状态 |
|---|---|
| `plans/DEVICE_IDENTITY_CHECKLIST_2026-12-08.md` | P0 已落地；班次接管（F）、报告口径（G）、安装器/CI（H）待排期 |
| `plans/NOVA_POS_优化排期_定稿_2026-12-06.md` | 已拍板，部分落地 |

## 报告与样本

| 位置 | 内容 |
|---|---|
| `reports/FRONTEND_SMOKE_2026-12-06.md` | 装机当天 5 分钟前端冒烟清单 |
| `reports/2026-12-05-heavy-smoke/` | 清库重度冒烟报告与证据 |
| `reports/ARCHITECTURE_AUDIT_BASELINE_2026-12-11.md` | 全库架构审计可复核基线与源码统计 |
| `reports/PHASE1_MONEY_AND_TESTNET_2026-12-11.md` | 公共金额工具、税务精度收敛与第一阶段验证报告 |
| `reports/PHASE2_FISCAL_FIELD_CODEC_2026-12-11.md` | PP9/HKA80 共用字段编解码与第二阶段验证报告 |
| `reports/PHASE3_TRANSACTION_BOUNDARY_2026-12-11.md` | 服务提交入口收敛与第三阶段验证报告 |
| `reports/PHASE4_POS_PURCHASE_SPLIT_2026-12-11.md` | 收银定价与采购解析拆分与第四阶段验证报告 |
| `reports/PHASE5_FRONTEND_UNIT_TESTS_2026-12-11.md` | 前端 Vitest 基线、组件和金额工具测试报告 |
| `reports/PHASE6_FULL_VALIDATION_2026-12-11.md` | 全量 pytest、前端单元测试与 Playwright smoke 验证报告 |
| `reports/REAL_MACHINE_REGRESSION_CHECKLIST_PP9_HKA80_2026-12-11.md` | PP9/HKA80 真机回归现场准备、矩阵、停止条件与证据模板 |
| `reports/PHASE7_ACCOUNTING_PAYROLL_SPLIT_2026-12-11.md` | 会计与工资纯格式模块拆分与第七阶段验证报告 |
| `reports/PHASE8_PAYROLL_SLIP_RENDER_SPLIT_2026-12-11.md` | A4/80mm 工资条共享格式拆分与第八阶段验证报告 |
| `reports/PHASE9_ACCOUNTING_ROUTE_CONTRACT_SPLIT_2026-12-11.md` | 会计税务请求契约拆分与第九阶段验证报告 |
| `reports/PHASE10_ACCOUNTING_Z_ROUTE_SPLIT_2026-12-11.md` | 会计 Z 报告端点拆分与第十阶段验证报告 |
| `reports/PHASE11_ACCOUNTING_WITHHOLDING_ROUTE_SPLIT_2026-12-11.md` | 会计代扣端点拆分与第十一阶段验证报告 |
| `reports/PHASE12_ACCOUNTING_TAX_BOOK_ROUTE_SPLIT_2026-12-11.md` | 代扣、税务账本与 Z 报告路由域拆分完成报告 |
| `reports/PHASE13_FULL_VALIDATION_COMPLETE_2026-12-11.md` | 全量后端、前端单元、主套件与独立 smoke/reportes 最终验证报告 |
| `reports/PHASE14_PAYROLL_PAYSIP_ROUTE_SPLIT_2026-12-11.md` | 工资条与周期 PDF 路由拆分与第十四阶段验证报告 |
| `reports/PHASE15_REPORT_VIEW_FORMAT_SPLIT_2026-12-11.md` | 报表前端展示格式拆分与第十五阶段验证报告 |
| `reports/PHASE16_PAYROLL_VIEW_MODAL_SPLIT_2026-12-11.md` | PayrollView 工资单发放历史弹窗拆分与第十六阶段验证报告 |
| `reports/PHASE17_PAYROLL_PAYMENT_MODAL_SPLIT_2026-12-11.md` | PayrollView 支付弹窗与支付历史组件拆分与第十七阶段验证报告 |
| `reports/PHASE18_PROCUREMENT_FORMAT_SPLIT_2026-12-11.md` | ProcurementCenter 采购口径拆分与第十八阶段验证报告 |
| `reports/PHASE19_POS_RECEIPT_PREVIEW_SPLIT_2026-12-11.md` | 收银小票预览组件拆分及采购收货回归修复报告 |
| `reports/PHASE20_POS_REFUND_MODAL_SPLIT_2026-12-11.md` | 收银退款授权弹窗组件拆分报告 |
| `reports/OPTIMIZATION_STATUS_DETAILED_2026-12-11.md` | 已优化、部分优化、未优化和验证状态的准确总报告 |
| `reports/PHASE21_PERMISSION_MATRIX_NESTED_ROUTER_2026-12-11.md` | 权限矩阵递归子路由、OpenAPI 覆盖守卫与镜像路由修复报告 |
| `reports/PHASE22_PAYROLL_MASTER_DATA_SPLIT_2026-12-11.md` | 工资档案/参数/概念路由拆分报告 |
| `reports/PHASE23_PAYROLL_PERIODS_SPLIT_2026-12-11.md` | 工资期间/明细/审批路由拆分报告 |
| `reports/PHASE24_PAYROLL_PAYMENTS_SPLIT_2026-12-11.md` | 工资付款与逆转路由拆分报告 |
| `reports/PHASE25_PAYROLL_COSTS_MERGE_2026-12-11.md` | 工资成本列表并入期间域报告 |
| `reports/PHASE26_PAYROLL_EXPORTS_READ_SPLIT_2026-12-11.md` | 工资汇总 CSV 与银行导出列表拆分报告 |
| `reports/PHASE27_PAYROLL_BANK_TXT_2026-12-11.md` | 银行 TXT 迁移与导出留痕回归报告 |
| `reports/PHASE28_PAYROLL_BENEFITS_SETTLEMENTS_SPLIT_2026-12-11.md` | 福利与离职结算路由拆分报告 |
| `reports/PHASE29_PAYROLL_ADVANCES_ASSEMBLY_2026-12-11.md` | 工资预支拆分与主路由装配化报告 |
| `reports/PHASE30_PAYROLL_REFACTOR_ACCEPTANCE_2026-12-11.md` | 工资域重构总验收（后端 1404 / E2E 143） |
| `reports/PHASE31_POS_HELD_ORDERS_2026-12-11.md` | POS 挂单路由拆分报告 |
| `reports/PHASE32_POS_ORDER_HISTORY_2026-12-12.md` | POS 订单历史路由拆分报告 |
| `reports/PHASE33_POS_REFUNDS_2026-12-12.md` | POS 退款路由拆分报告 |
| `reports/PHASE34_POS_ORDER_CALC_AND_ROUTE_2026-12-12.md` | POS 下单算钱下沉与路由拆分报告 |
| `reports/PHASE35_POS_SHIFT_REPORTS_2026-12-12.md` | POS 班次报表拆分报告 |
| `reports/PHASE36_POS_SHIFTS_ASSEMBLY_2026-12-12.md` | POS 班次操作拆分与主路由装配化报告 |
| `reports/PHASE37_LIST_PAGINATION_UNIFIED_2026-12-12.md` | 列表页统一分页（usePagedList）报告 |
| `reports/PHASE38_LIST_PAGINATION_CLOSE_AND_PARTS_IMPORT_2026-12-12.md` | ReportsView 收口与商品导入解析下沉报告 |
| `reports/PHASE39_REPORT_COLUMNS_2026-12-12.md` | 报表列定义收敛与私有接口公开化报告 |
| `reports/PHASE40_MONEY_HELPERS_2026-12-12.md` | 金额助手收敛（多份 _money）报告 |
| `reports/PHASE41_BACKUP_API_CONCENTRATION_2026-12-12.md` | 备份页接口集中（api/ 模块）报告 |
| `reports/PHASE42_Z_IMPORT_PLAN_APPLY_2026-12-12.md` | Z 报告导入计划/应用分离与预览报告 |
| `reports/PHASE43_WHOLESALE_PAYMENT_CALC_2026-12-12.md` | 批发单付款口径统一（规则层）报告 |
| `reports/PHASE44_CLIENT_REPAYMENT_LAYERED_2026-12-12.md` | 客户回款分层（计划/应用）报告 |
| `reports/PHASE45_SUPPLIER_PAYMENT_RULES_2026-12-12.md` | 供应商付款规则出路由报告 |
| `reports/ACCEPTANCE_2026-12-12_MORNING.md` | 2026-12-12 上午整体验收（当时 1444 / E2E 143；最终 1457，见 HANDOFF） |
| `reports/PHASE46_POSTGRES_E2E_2026-12-12.md` | PostgreSQL 真实库全量 E2E（1452 passed） |
| `reports/PHASE47_FISCAL_TERMINALS_SPLIT_2026-12-12.md` | 税控终端与代理拆出子路由报告 |
| `reports/PHASE48_FISCAL_DOCUMENTS_REPORTS_2026-12-12.md` | 税控单据与报表拆分（fiscal 收口）报告 |
| `reports/PHASE49_PARTS_LABELS_BATCH_2026-12-12.md` | 配件路由拆分（标签解析 / 批量调价）报告 |
| `reports/PHASE50_PARTS_STOCK_SUGGESTIONS_2026-12-12.md` | 配件路由拆分（期初库存 / 补货建议）报告 |
| `reports/PHASE51_PARTS_CRUD_2026-12-12.md` | 配件 CRUD 拆分（parts 收口）报告 |
| `reports/PHASE52_I18N_PHRASEBOOK_DEDUPE_2026-12-12.md` | i18n 词条表去重与死键清理报告 |
| `reports/PHASE53_SEED_MONEY_RULES_2026-12-12.md` | seed 脚本金额规则收敛报告 |
| `reports/HANDOFF_2026-12-12.md` | 交接说明：仓库状态、验证命令、剩余人工项、已知债务与坑 |
| `reports/PHASE54_DEGENERIC_PHASE_A_LABELS_2026-12-13.md` | 去汽配化 A 阶段：用户可见文案 |
| `reports/PHASE55_DEGENERIC_PHASE_B_API_2026-12-13.md` | 去汽配化 B 阶段：API 兼容层（code/oem 双写） |
| `reports/PHASE56_DEGENERIC_PHASE_C_DB_2026-12-13.md` | 去汽配化 C 阶段：数据库列 oem→code |
| `reports/PHASE57_DEGENERIC_PHASE_D_CONVENTIONS_2026-12-13.md` | 去汽配化 D 阶段：命名约定与遗留项收口 |
| `reports/PHASE58_DEGENERIC_PHASE_E_RENAME_2026-12-13.md` | 去汽配化 E 阶段：GitHub 仓库改名与目录改名步骤 |
| `samples/iva-2026-10-11/` | 独立演示库的 IVA/台账导出，不写入正式账套 |

## 归档（只读，不代表当前状态）

| 文件 | 原用途 |
|---|---|
| `archive/PROJECT_HANDOFF_2026-11-20.md` | 4.5.0 时期项目交接快照 |
| `archive/AUDIT_10_5_10_6_FINDINGS.md` | 2026-12-01 补充审计（已被 12-05 覆盖） |
| `archive/ui-audit-2026-11-24.md` | UI/布局核查，结论已落地 |
| `archive/ui-audit-2026-11-30.md` | 768–1023px UI 审计，P0/P1 已修 |
| `archive/FISCAL_HANDOFF.md` | 2026-11-29 税控交接（“无真机”已过时） |
| `archive/TECH_BRIEF_FOR_GEMINI.md` | 4.12.0 版外部 AI 简报 |
| `archive/NOVA_POS_优化总纲_2026-12-06.md` | 被“排期定稿”取代的分析稿 |
| `archive/SENIAT_LIBRO_改造报告_初稿_2026-12-08.md` | Libro 报告初稿，已被 fiscal 下 v3 取代 |
| `archive/pendientes-proxima-version.md` | 2026-12-02 现场遗留问题原始记录 |
| `archive/payroll/*.md` | 工资模块试跑报告与章节收尾（DEV COMPLETE / PROD PENDING） |
| `archive/audits/AUDIT_2026-12-05_FINDINGS.md` | 2026-12-05 审计修复记录（v4.11.3 快照） |
| `archive/audits/SECURITY_PERMISSIONS_AUDIT.md` | 2026-11-30 权限审计（含 4.12.0 追加） |
| `archive/plans/DECIMAL_STOCK_2026-12-09.md` | 小数库存方案，已实施 |
| `archive/plans/DEVICE_IDENTITY_P0_2026-12-08.md` | 设备身份 P0 落地记录 |
| `archive/plans/P2_DATA_IMPACT_2026-12-08.md` | P2 数据影响分析（小数库存已实施） |

## 单一事实源

- 技术栈 / 启动命令 → `../README.md`
- 测试结果 → CI（`.github/workflows/ci.yml`），文档不写死通过数量
- 数据一致性 / 踩坑 → `HANDBOOK.md`
- 架构决策 → `ARCHITECTURE.md`
- 交付 / 运维 → `OPERATIONS.md` + `deploy-guide.md`
- 业务操作 → `USER_GUIDE.md`
- 数据清空 / 注入 → `DATA_TOOLS.md`
- 版本 / 变更 → `LOG.md`
- 接口 → 启用后的 `/docs`、`/openapi.json`；分组见 `API.md`
- 税控协议口径 → `FISCAL_RIGAZSA.md` §9/§10、`FISCAL_PROTOCOLS.md`
- 账本 / 申报口径 → `fiscal/SENIAT_LIBRO_改造报告_v3_2026-12-08.md`
- 定价规则实现 → `frontend/src/utils/pricing.js`，口径见 `ARCHITECTURE.md`

## 当前 UI 命名约定（重要）

- 侧边栏 / 首页入口：`Facturación`
- 进入 POS 后的页面标题：`Detal`；顶部批发入口按钮：`Mayor`
- 客户类型可见值：`Normal`（内部 `Regular`）/ `Mayorista`；`Especial/Taller` 仅历史兼容
- 退出文案：`Salir de Detal`；批发：`¿Salir de Mayor?`
- 系统入口 `Sistema`（原 `Respaldos`）；页签按权限过滤
- 账号管理在 `Sistema → Usuarios`（内部 key 仍为 `staff`、`/api/staff`）
- POS 小票默认走本地 `print-agent`（127.0.0.1:8899）；不可用时降级浏览器打印
- `Nómina` 是独立侧栏菜单，只做工资台账与 A4 工资单

## 维护约定

- 改代码动到迁移 head、时区口径、授权、插件注册、路由、数据脚本参数、UI 命名或弹层交互 → 同一次提交更新对应文档。
- 文档只写“当前结论 + 核对日期”；推导过程留在 commit message。
- 新版取代旧版时，旧版立即 `git mv` 到 `archive/`，并在本索引登记，不留在顶层。
- `LOG.md`、`archive/` 不重写事实，只在顶部标注“历史快照”。
