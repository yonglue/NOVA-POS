# NOVA POS / TOS ERP 优化现状详细报告

核对时间：2026-12-11

## 结论摘要

本轮已经完成一组低风险、可验证的结构收敛，但**尚未完成原始架构审计中的全部优化**。

- 已完成：审计基线、公共金额工具、税控字段共享、事务边界回归、收银/采购纯规则拆分、会计与工资格式拆分、会计路由拆分、前端部分组件拆分。
- 已部分完成：PP9/HKA80 驱逐重复、工资前端、采购中心前端、收银前端。
- 未完成：大路由完整拆分、列表页统一、页面级全组件测试、PostgreSQL 真实库 E2E、真正 PP9/HKA80 真机验收。
- 已重跑：全量后端 1401 passed；主 Playwright 121、Smoke 18、Reportes 4 全部通过。
- 全量后端已全绿（1401 passed / 11 skipped）。原先唯一失败是权限矩阵漏解析拆到子路由的 4 条工资条接口，已按根因修复（见 `PHASE21_PERMISSION_MATRIX_NESTED_ROUTER_2026-12-11.md`），不是改常量。

## 工作区基线

- 当前分支：`feat/unify-record-modals`
- 工作区不是干净状态；本轮形成的源码、测试、文档和配置仍未提交。
- 截至 2026-12-11 22:30 复核：`git status --porcelain` 共 80 条（29 个已跟踪文件修改 + 51 个未跟踪新增），含本轮试验证报告、子路由、共享服务和前端组件。
- 本报告不代表“修复全部候选”，只代表截至核对时间的可验证状态。

## 已完成项

### 1. 架构审计基线

已落地：

- `scripts/audit_architecture_baseline.py`
- `docs/reports/ARCHITECTURE_AUDIT_BASELINE_2026-12-11.md`
- 对应 JSON 基线

核验口径：

- 已跟踪文件
- 源码口径文件与行数
- 服务提交数量
- Broad exception 数量
- 前端 fetch/console.log 数量
- pytest/Playwright 文件数量
- `/api/capabilities` 测试引用

置信度：高。

### 2. `/api/capabilities` 测试

已落地：

- `tests/test_capabilities_api.py`
- 正常模式与镜像只读模式测试

置信度：高。

### 3. 事务提交边界

已落地：

- `app/services/pos_checkout.py` 不提交回归
- `app/services/purchase_receive.py` 不提交回归
- `app/services/client_repayment.py` 不提交回归
- `EXPLICIT_COMMIT_SERVICE_FUNCTIONS` 提交入口 allowlist
- [ARCHITECTURE.md](/Users/elias/tos-erp/docs/ARCHITECTURE.md) 补充提交边界

验证：

- 事务与提交相关重点回归曾达到 52 passed
- 全量后端中本项未发现独立失败

置信度：高。

### 4. 公共金额工具

已落地：

- `app/services/money.py` 新增：
  - `quantize_cent`
  - `quantize_rate`
  - `parse_decimal_amount`
  - `quantize_decimal`
- 原 `quantize_money` 保留用于 Float 历史列写入
- 统一接入：
  - `tax_book_service`
  - `tax_book_export_service`
  - `tax_withholding_service`
  - `fiscal_z_report_service`
- 报表前端改用公共美金/Bs格式入口

置信度：高。

### 5. PP9/HKA80 字段编解码收敛

已落地：

- `app/fiscal/field_codec.py`
- PP9 和 HKA80 的定长字段编码委托共享实现
- 品牌前缀、最大值、税率标记、状态位、串口参数和命令码仍保留在各驱动

验证：

- PP9/HKA80 协议重点回归曾达到 75 passed
- 后续全量后端未发现该部分独立失败

未完成：

- 真机 PP9/HKA80 验收
- `fiscal_try.py` 尚未合并进共享协议层
- 状态解析、帧、命令序列和完整驱动流程未合并

置信度：源码与离线测试高；真机验收低。

### 6. 收银和采购纯规则拆分

已落地：

- `app/services/pos_pricing.py`
  - 折扣归一化
  - 档位归一化
  - Detal/Fiscal/Mayor目录价
- `app/services/purchase_receiving_math.py`
  - 采购明细解析
  - 数量、单价校验
  - 行总额和订单总额

验证：

- 收银/采购相关重点回归曾达到 43 passed，1 skipped
- 修复拆分后遗漏的前端 `orderItemKey` 后：
  - 采购收货 E2E 1 passed
  - 采购 smoke 6 passed

置信度：高。

### 7. 会计与工资格式拆分

已落地：

- `app/services/accounting_format.py`
- `app/services/accounting_contract.py`
- `app/services/payroll_format.py`
- `app/services/payroll_slips.py`
- 会计路由拆成：
  - `accounting_tax_books.py`
  - `accounting_withholdings.py`
  - `accounting_z_reports.py`
- 主 [accounting.py](/Users/elias/tos-erp/app/routers/accounting.py) 已收敛为装配器
- Z、代扣、税务账本旧 URL 保留

验证：

- 会计/税务重点回归曾达到 52/43/36 等分组通过
- 最终全量后端中会计和税务没有独立失败

置信度：高。

### 8. 前端公共格式拆分

已落地：

- `frontend/src/utils/reportFormat.js`
- `frontend/src/utils/procurementFormat.js`
- 报表页和采购中心已接入共享口径
- 修复采购收货前端误删共享商品 key 后的问题

验证：

- 当前前端单元：10 个测试文件、22 个测试通过
- 前端生产构建通过

置信度：高。

### 9. 前端工资组件拆分

已落地：

- `frontend/src/components/payroll/PayslipHistoryModal.vue`
- `frontend/src/components/payroll/PayrollPaymentModal.vue`
- `frontend/src/components/payroll/PayrollPaymentHistoryModal.vue`
- [PayrollView.vue](/Users/elias/tos-erp/frontend/src/components/PayrollView.vue) 从中移除对应弹窗模板

验证：

- 当前前端单元：22 passed
- App smoke 曾含工资页面和建期弹窗，5 passed
- 建议在完整主套件中再次覆盖支付弹窗和逆转弹窗

置信度：中高。

### 10. 收银弹窗拆分

已落地：

- `frontend/src/components/pos/PosReceiptPreviewModal.vue`
- `frontend/src/components/pos/PosRefundApprovalModal.vue`
- [PosView.vue](/Users/elias/tos-erp/frontend/src/components/PosView.vue) 已移除对应模板，保留提交逻辑

验证：

- 收银打印降级 E2E 1 passed
- 退款组件单元与前端全单元通过
- 收银退款业务真实 E2E 尚未专项重跑

置信度：中高。

## 已验证范围

### 当前全量后端 pytest

最新一次：

- 1401 passed
- 11 skipped
- 0 failed

上一轮唯一失败已定位并修复：

- `tests/test_permission_endpoint_matrix.py::test_role_templates_cover_all_readonly_guarded_routes`
- 根因：FastAPI 0.143 的 `include_router()` 只留 `_IncludedRouter` 占位，矩阵不递归；
  工资条拆到子路由后，4 条 `payroll:view` GET 静默退出矩阵
- 修复：矩阵遍历递归下钻 + 新增 OpenAPI 覆盖守卫测试；同时修掉镜像端整段丢失子路由的问题
- 详见 `docs/reports/PHASE21_PERMISSION_MATRIX_NESTED_ROUTER_2026-12-11.md`

置信度：高。

### 前端单元

最新已知结果：

- 10 个测试文件
- 22 个测试通过
- 包含金额、报表、采购、工资支付和收银退款组件

置信度：高。

### 前端构建

最新已知结果：

- Vite生产构建成功

置信度：高。

### Playwright

当前工作区完整重跑（2026-12-11 22:43–22:51，所有拆分完成后）：

- 主套件：121 passed（4.0m，`playwright.main-local.config.js`，8011/5176）
- Smoke：18 passed（42.7s，`playwright.smoke.config.js`，8010/5180）
- Reportes/Cashier：4 passed（17.7s，`playwright.reportes.config.js`，8010/5180）
- 分组合计：143 个用例全部通过

三套配置各自拉起 SQLite 测试库和后端，不依赖本地手工环境。
早前的定向验证（App smoke 5、采购 smoke 6、采购收货 1、打印降级 1、报表 2）已被这次完整重跑覆盖。

置信度：高（当前工作区完整重跑）。

## 尚未完成项

### P0（已完成）：只读守卫路由矩阵失败

结论：

- 110 不是真实路由数，是矩阵没递归进子路由
- 4 条工资条 GET 路由退出覆盖；权限本身仍在，属测试盲区
- 已修复遍历并新增 OpenAPI 覆盖守卫；全量 pytest 转绿（1401 passed）
- 连带修复镜像端不注册子路由只读接口的问题

详见 `docs/reports/PHASE21_PERMISSION_MATRIX_NESTED_ROUTER_2026-12-11.md`。

### P1：工资后端路由拆分（进行中）

已完成：

- 工资条 / 周期 PDF → [payroll_payslips.py](/Users/elias/tos-erp/app/routers/payroll_payslips.py)
- 档案 + 参数 + 概念 → [payroll_master_data.py](/Users/elias/tos-erp/app/routers/payroll_master_data.py)
  （9 个端点，URL 与权限码不变）
- 期间 + 明细 + 审批/重开 → [payroll_periods.py](/Users/elias/tos-erp/app/routers/payroll_periods.py)
  （5 个端点；共享逻辑下沉 [services/payroll_periods.py](/Users/elias/tos-erp/app/services/payroll_periods.py)）
- 付款 + 逆转 → [payroll_payments.py](/Users/elias/tos-erp/app/routers/payroll_payments.py)（2 个端点）
- 成本列表并入期间域（读模型与过账写入同模块）
- 汇总 CSV、bank-exports 列表与 `bank-txt` → [payroll_exports.py](/Users/elias/tos-erp/app/routers/payroll_exports.py)
  （`bank-txt` 为 GET 但写留痕，已补“两次导出两条留痕 / 400 不留痕”回归）
- 福利 → [payroll_benefits.py](/Users/elias/tos-erp/app/routers/payroll_benefits.py)（3 个端点）
- 离职结算 → [payroll_settlements.py](/Users/elias/tos-erp/app/routers/payroll_settlements.py)（8 个端点）
- 主路由 2833 → 276 行（只剩预支 + 装配）；拆分前后逐条比对，114 条只读守卫路由完全一致

- 预支 → [payroll_advances.py](/Users/elias/tos-erp/app/routers/payroll_advances.py)（3 个端点）
- 主路由 2833 → **38 行**，只做装配；每一步逐条比对，114 条只读守卫全程不变

工资域拆分已完成并整体验收：后端 1404 passed，三套 Playwright 合计 143 passed。
详见 `PHASE30_PAYROLL_REFACTOR_ACCEPTANCE_2026-12-11.md`。

详见 `PHASE22_PAYROLL_MASTER_DATA_SPLIT_2026-12-11.md`、
`PHASE23_PAYROLL_PERIODS_SPLIT_2026-12-11.md`。

置信度：高。

### P1：继续收银后端拆分

剩余：

- [pos.py](/Users/elias/tos-erp/app/routers/pos.py)约2896行
- [pos_checkout.py](/Users/elias/tos-erp/app/services/pos_checkout.py)约1035行
- 收银、挂单、退款、收款、班次、打印等仍集中

建议拆分：

1. 退款授权与退款事务
2. 购物车定价与审批
3. IGTF/付款拆分
4. 班次、挂单、历史只读路由

停止条件：

- 不移动数据库模型
- 不改变幂等键
- 不改变班次/退款/库存事务语义
- 真机或完整并发回归前不合并提交入口

置信度：高。

### P1：继续前端大页面拆分

剩余当前行数：

- [PosView.vue](/Users/elias/tos-erp/frontend/src/components/PosView.vue)：约3728行
- [PayrollView.vue](/Users/elias/tos-erp/frontend/src/components/PayrollView.vue)：约1426行
- [ProcurementCenterView.vue](/Users/elias/tos-erp/frontend/src/components/ProcurementCenterView.vue)：约2144行
- [ReportsView.vue](/Users/elias/tos-erp/frontend/src/components/ReportsView.vue)：约1416行

建议拆分：

1. PosView：
   - 创建期间或收银弹窗
   - 收银退款授权已拆
   - 小票预览已拆
   - 剩余主要为结账、退款、挂单、历史、客户和打印状态机
2. PayrollView：
   - 新建期间弹窗
   - 支付弹窗已拆
   - 支付历史已拆
   - 工资条发放历史已拆
   - 剩余期间主列表、编辑、审批和逆转
3. ProcurementCenterView：
   - 创建采购单弹窗
   - 收货弹窗
   - 供应商模态已部分复用
   - 纯采购口径已拆
4. ReportsView：
   - 展示格式已拆
   - 数据加载、筛选、分页和导出仍集中
   - 建议抽取查询 composable 和导出弹窗

置信度：高。

### P1：真实税控验收

未完成：

- PP9/HKA80 真机开票
- 贷项、重打、X/Z、付款串联
- IGTF
- HKA80解除限制后的开票
- 原始帧日志和票据编号证据

已有：

- 离线协议测试
- 字段共享编解码
- 真机回归清单

置信度：离线高，真机未验证。

### P2：完整前端测试

已完成：

- 10 个 Vitest 测试文件、22 个测试
- 公共金额、报表、采购、工资、收银基础组件测试
- 完整主 Playwright 121、Smoke 18、Reportes 4 在当前工作区重跑通过

未完成：

- 所有页面级组件测试
- PostgreSQL 真实数据库 E2E（当前仍以 SQLite 测试库为主）

置信度：高。

### P2：其余重复实现

仍需核对：

- 多份 `_money`
- 报表私有导入 `_value_label`
- 报表列定义和导出列重复
- CSV导入放在路由
- 列表页取数/分页/筛选重复
- 会计口径是否继续留在前端 computed
- 工资条页面结构是否继续重复
- i18n 和种子脚本中的重复规则

置信度：中：部分已由之前审计发现，需要逐项形成复核清单。

## 原架构候选表修正版状态

| 候选 | 状态 | 说明 |
|---|---|---|
| 服务提交纪律 | 已收敛约定，未完全重构 | 纯服务禁止提交已有测试；允许提交入口已建立 allowlist |
| 报表重复格式/私有越界 | 部分完成 | 前端展示格式已拆；私有 `_value_label` 越界未重构 |
| 前端单元测试 | 部分完成 | 已有基础测试，未覆盖全部组件 |
| 收银下单 | 未完整拆分 | 纯定价已拆，主服务和路由仍大 |
| fiscal 路由提交/幂等 | 未完整拆分 | 协议字段已共享，路由骨架未拆完 |
| CSV 导入在路由 | 未完成 | 会计代扣导入已拆域，但通用主路由仍有导入逻辑 |
| 列表页重复取数分页筛选 | 未完成 | 只有采购口径和报表格式抽取 |
| 会计口径在 computed | 部分完成 | 后端格式收敛，前端仍需逐页核对 |
| 工资条 68/80mm | 部分完成 | 共享格式已抽，但页面布局仍分开 |
| PP9/HKA80协议三份实现 | 部分完成 | 定长字段已共享，完整驱动未合并 |
| 多份 `_money` | 部分完成 | 主要税务模块已收敛；其他模块未逐一统一 |
| 客户回款分层 | 未完成 |
| 批发单付款面板重复 | 未完成 |
| 采购规则在路由 | 部分完成 | 服务拆纯规则，路由仍负责流程 |
| 采购中心复杂度 | 部分完成 | 前端纯口径已抽 |
| 会计路由六域 | 已拆分域路由 | Z/代扣/税务账本已拆，主路由装配器化 |
| 班次公开入口 | 未完整拆分 |
| Z报表导入与应用一体 | 未完整拆分 |
| 备份页接口集中 | 未完成 |
| i18n 与词条表 | 未完成 |
| seed脚本金额规则 | 未完成 |

## 建议执行顺序

1. ~~修复只读守卫路由矩阵失败~~（已完成）。
2. ~~重跑全量 pytest~~（已完成，1401 passed）。
3. 重跑完整 Playwright 三套配置。
4. 完成 PostgreSQL E2E。
5. 继续拆 payroll 路由的档案/期间/付款域。
6. 继续拆 pos 路由和 pos_checkout 事务域。
7. 完成 PosView 剩余弹窗、采购弹窗和历史组件。
8. 真机 PP9/HKA80 验收。
9. 处理低优先级重复规则和种子脚本。

## 最终准确结论

- 本轮优化不是空方案，已有明显落地成果。
- 已验证的后端、前端和定向E2E大多数通过。
- 当前全量后端已全绿；上一轮的唯一失败源于拆分子路由后权限矩阵不再递归。
- 完整后端与三套 Playwright 已在 2026-12-11 晚所有拆分完成后同步重跑并通过。
- 真机税控验证没有完成。
- 因此不能准确说“全部优化完成”，只能说：
  - 基础设施收敛已完成一部分
  - 高风险核心模块拆分刚开始
  - 大量原候选仍待完成
