# 审计修复记录：2026-12-05（v4.11.3）

> 4.12.0 更新（2026-12-07）：F4 的“`tax_rate >1` 自动 ÷100”已被 #17 取代，现为 **`>1` 直接 400**；CSV 导入 `IVA (%)` 列仍保留百分号换算。其余条目是 v4.11.3 的结论快照。

> 本文件是**结论档案**，不是审计过程记录。审计 prompt 保持无状态，不把本文件内容回灌给审计模型。
> 记录口径：代码在哪、改了什么、怎么验证、怎么回退。

## 一句话结论

六批审计共 **39 项**（F1–F12、G1–G8、P1–P4、T1–T4、W1–W11），**38 项已修，W12 为 INFO 不需修改**；修复过程中 T1 的测试额外暴露并修复 1 个新缺陷（`T1+`）。
SQLite 全量 **762 passed / 9 skipped**，PostgreSQL 全量 **768 passed / 3 skipped**，装机冒烟通过，前端构建通过。**零数据库迁移**，可按代码级发布回滚。

**但这不等于「全部已验证」**：前端 9 项只有 `npm run build` 验证，行为未验。见第三节。

---

## 一、已修清单

### 1.1 金额与账务（批次 1）

| 编号 | 级别 | 文件 | 修复要点 | 验证 | 回滚 |
|---|---|---|---|---|---|
| F1 | HIGH | `app/services/profit_summary.py` | 部分退款计入统一利润口径：营收/成本/实收/毛利/净利全部净额化 | `test_f1_partial_refund_reduces_profit` | `git checkout -- app/services/profit_summary.py` |
| F2 | HIGH | `app/services/client_repayment.py` | 无 target 时核销也按到期日升序 FIFO | `test_f2_fifo_by_due_date` | `git checkout -- app/services/client_repayment.py` |
| F3 | HIGH | `app/services/client_repayment.py` | 玻利瓦尔渠道声明 USD/USDT → 400，不再 1:1 入账 | `test_f3_bs_channel_declared_usd_rejected` | 同上 |
| F4 | HIGH | `app/routers/parts.py`、`app/services/pos_checkout.py` | tax_rate 硬边界 0–1；>1 按百分号 ÷100；结账端二次防御 | `test_f4_*`（3 条） | `git checkout -- app/routers/parts.py app/services/pos_checkout.py` |
| F5 | HIGH | `profit_summary.py`、`routers/reports.py`、`services/financial_export.py` | 成本未录全时 `gross_profit/net_profit=None` + `cost_incomplete`，三个消费端 None 安全 | `test_f5_incomplete_cost_suppresses_profit` | `git checkout -- app/services/profit_summary.py app/routers/reports.py app/services/financial_export.py` |
| F6 | MEDIUM | `app/services/doc_pdf.py`、`app/routers/quotations.py` | A4 行合计改用落库 `subtotal_usd` | `test_f6_pdf_line_total_uses_stored_subtotal` | `git checkout -- app/services/doc_pdf.py app/routers/quotations.py` |
| F7 | MEDIUM | `app/services/receivables.py` | `upper()+coalesce` 处理 NULL/小写状态；无到期日欠单不再消失在应收 | `test_f7_lowercase_status_no_due_date_visible_in_receivables` | `git checkout -- app/services/receivables.py` |
| F8 | MEDIUM | `app/services/fx.py` | 日锁定三重防护：并发不覆盖赢家、不覆盖已有正数锁定值、未锁定缓存不绕过锁定 | `test_f8_concurrent_insert_keeps_winner`、`test_f8_unlocked_cache_does_not_bypass_daily_lock` | `git checkout -- app/services/fx.py` |
| F9 | LOW | `app/routers/pos.py` | IGTF 税基改为服务端归一化后的净外币现金；税控单声明现金但净拆分无现金 → 400 | `test_f9_*`（2 条） | `git checkout -- app/routers/pos.py` |
| **F9+** | **HIGH（我方复核实证）** | `app/routers/pos.py` | **F9 引入的误伤**：门禁只看 `"cash"` 子串，`Cash_Bs` 被当外币现金，Bs 现金税控票直接 400。改为声明语义分两支：外币现金只认 `cashUsd>0`，通用现金 `cashUsd` 或 `cashBs` 任一 >0；无 `payment_splits` 的旧客户端不跑门禁 | `test_f9_fiscal_bs_cash_invoice_is_not_blocked` 等 4 条 | `git checkout -- app/routers/pos.py tests/test_audit_fix_group1.py` |
| F10 | LOW | `app/services/client_repayment.py` | 去掉 1 分钱豁免，实收多少记多少 | `test_f10_one_cent_short_stays_partial` | `git checkout -- app/services/client_repayment.py` |
| F11 | LOW | `app/services/money.py` | 金额列黑名单改全词匹配，`adjustment_value` 显式豁免 | `test_f11_money_column_classification` | `git checkout -- app/services/money.py` |
| F12 | LOW | `app/services/profit_summary.py` | 工资成本按区间重叠天数分摊 | `test_f12_payroll_prorated_by_overlap` | `git checkout -- app/services/profit_summary.py` |

### 1.2 库存与并发（批次 2）

| 编号 | 级别 | 文件 | 修复要点 | 验证 | 回滚 |
|---|---|---|---|---|---|
| G1 | HIGH | `app/schemas.py`、`app/routers/parts.py`、`frontend/src/components/PartsView.vue` | 编辑商品库存改 CAS：`expected_stock` 不匹配 → 409；库存变化强制写流水 | `test_g1_stale_edit_rejected_409`、`test_g1_fresh_edit_writes_ledger_row` | `git checkout -- app/schemas.py app/routers/parts.py frontend/src/components/PartsView.vue` |
| G2 | MEDIUM | `app/routers/exports.py` | 导入 `update_stock` 加 `FOR UPDATE`，杜绝陈旧快照覆盖并发销售 | `test_g2_*`（2 条） | `git checkout -- app/routers/exports.py` |
| G3 | MEDIUM | `app/routers/transactions.py` | 手工出入库补 `request_id` 幂等 | `test_g3_manual_tx_idempotent_replay` | `git checkout -- app/routers/transactions.py` |
| G4 | MEDIUM | `app/routers/transactions.py` | 撤销流水改为「保留原行 + 等额反向流水」，不再物理删除 | `test_g4_reversal_keeps_ledger` | 同上 |
| G5 | MEDIUM | `app/routers/purchase_orders.py` | 取消采购单改原子条件更新（`WHERE status='PENDING'`） | `test_g5_cancel_after_receive_rejected` | `git checkout -- app/routers/purchase_orders.py` |
| G6 | LOW | `app/routers/purchase_orders.py` | 供应商应付增量 = Σ行级含税成本，消 1–2 分尾差 | `test_g6_supplier_debt_equals_ledger_sum` | 同上 |
| G7 | LOW | `app/routers/inventory.py`、`app/routers/transactions.py` | 数量入参加 `le=10_000_000`，防 PG int 溢出 500 | `test_g7_huge_quantity_rejected_422` | `git checkout -- app/routers/inventory.py app/routers/transactions.py` |
| G8 | LOW | `app/services/pos_checkout.py` | 扣库存前按 `part_id` 统一锁序，消反序死锁 | `test_g8_stock_deduction_ordered_by_part_id` | `git checkout -- app/services/pos_checkout.py` |

### 1.3 权限（批次 3）

| 编号 | 级别 | 文件 | 修复要点 | 验证 | 回滚 |
|---|---|---|---|---|---|
| P1 | HIGH | `app/routers/pos.py` | `shift-handover` 写接口权限 `shift:report` → `shift:manage` | `test_p1_shift_report_cannot_write_handover` | `git checkout -- app/routers/pos.py` |
| P2 | MEDIUM | `app/routers/pos.py` | 纯报表角色 `GET cash-close` 不再自动开钱箱 | `test_p2_report_viewer_does_not_create_drawer` | 同上 |
| P3 | MEDIUM | `app/routers/pos.py` | 带 `client_id` 查询须有 `fiado:pay`/`financial:view`/全店历史，否则仍叠加本人范围 | `test_p3_client_id_respects_operator_scope` | 同上 |
| P4 | LOW | `app/deps.py`、`app/routers/auth.py` | 员工通配符 `"*"` 只对 manager/accountant 生效；发权限禁止 `"*"` | `test_p4_staff_wildcard_no_longer_omnipotent`、`test_p4_admin_cannot_grant_wildcard` | `git checkout -- app/deps.py app/routers/auth.py` |

### 1.4 税控（批次 4）

| 编号 | 级别 | 文件 | 修复要点 | 验证 | 回滚 |
|---|---|---|---|---|---|
| T1 | MEDIUM | `app/fiscal/service.py` | 部分退款后补开正单：单据头 base/tax/igtf/total 全按退后净额 | `test_t1_real_invoice_totals_net_of_refunds` | `git checkout -- app/fiscal/service.py` |
| **T1+** | — | 同上 | **修复中新发现**：`_payment_entries` 支付明细按净额比例缩放，否则机器拒收 `FISCAL_PAYMENT_MISMATCH` | 同 T1 测试 | 同上 |
| T2 | MEDIUM | 同上 | 税控号段断层（≠上张+1）写 `FISCAL_SEQUENCE_GAP` 告警，不阻断 | `test_t2_sequence_gap_writes_event`、`test_t2_no_gap_event_on_sequence` | 同上 |
| T3 | LOW | 同上 | Mock 序号回退改为「已有最大 MOCK 号 +1」 | `test_t3_mock_sequence_falls_back_to_existing_max` | 同上 |
| T4 | LOW | `app/routers/fiscal.py` | 终端探测权限 `pos:access` → `fiscal:manage` | 权限矩阵测试覆盖同类 | `git checkout -- app/routers/fiscal.py` |

**税控不可变条件（本轮确认未破）**：四道防重线、UNKNOWN 禁自动重发、SENDING 先落库、fiscal 号不出现在关单前、手工回填查重 + 专权限、全额收款门禁、RIF 必填、IGTF 特殊纳税人门禁、X/Z 双密码门。

### 1.5 前端关键路径（批次 5）

| 编号 | 级别 | 文件 | 修复要点 | 验证 | 回滚 |
|---|---|---|---|---|---|
| W1 | **BLOCKER** | `frontend/src/components/pos/WholesaleOrderView.vue` | 批发单 `request_id` 组件级复用，成功后重置 | **仅构建** | `git checkout -- frontend/src/components/pos/WholesaleOrderView.vue` |
| W2 | HIGH | 同上 | 批发合计应用客户档案折扣，与后端同口径 | **仅构建** | 同上 |
| W3 | HIGH | `app/routers/pos.py`、`PosView.vue`、`WholesaleOrderView.vue` | 挂单保留 `unit_code/base_quantity`，取回补水税率与单位 | **仅构建** | `git checkout -- app/routers/pos.py frontend/src/components/PosView.vue frontend/src/components/pos/WholesaleOrderView.vue` |
| W4 | HIGH | `frontend/src/composables/useOfflineQueue.js`、`OfflineIndicator.vue` | 失败单改「重试 + 导出 JSON 追索 + 删除二次确认」 | **仅构建** | `git checkout -- frontend/src/composables/useOfflineQueue.js frontend/src/components/OfflineIndicator.vue` |
| W5 | MEDIUM | `frontend/src/composables/usePosPrint.js` | 热敏预览改 camelCase，TOTAL 不再为 0 | **仅构建** | `git checkout -- frontend/src/composables/usePosPrint.js` |
| W6 | MEDIUM | `app/routers/pos.py` | 退款待退金额 IGTF 分摊改 base+tax+IGTF 分摊口径，与实退一致 | `test_w6_refundable_amounts_match_backend_formula` | `git checkout -- app/routers/pos.py` |
| W7 | MEDIUM | `WholesaleOrderView.vue` | 批发收款提交前重拉权威汇率 | **仅构建** | 同 W1 |
| W8 | LOW | `frontend/src/utils/money.js` | `parseMoneyInput("1.000.000")` → 1000000（千分位启发式） | node 手测 6 组，**未入测试套件** | `git checkout -- frontend/src/utils/money.js` |
| W9 | LOW | `frontend/src/components/PosView.vue` | 退款幂等键与订单绑定，重开弹窗复用 | **仅构建** | `git checkout -- frontend/src/components/PosView.vue` |
| W10 | LOW | 同上 | settings 失败时 IGTF 率显示「未知」并拦结账，不猜 0.03 | **仅构建** | 同上 |
| W11 | LOW | 同上 | 离线 202 入队即打印「PENDIENTE DE SINCRONIZAR」凭证 | **仅构建** | 同上 |

`W12` INFO：客户创建按钮对无 `clients:manage` 的用户可见（点击 403），纯 UI 优化，未动。

### 1.6 测试缺口（批次 6）

| 项 | 内容 | 文件 |
|---|---|---|
| ⑥-1 | 真实 JWT 鉴权链 403 矩阵（P1/P2/P3 走 `real_auth_client`） | `tests/test_audit_fix_group5.py` |
| ⑥-2 | 手工回填发票号查重 409 | 同上 |
| ⑥-3 | 3% IGTF 资金恒等式 + token_version 吊销 401 | 同上 |
| ⑥-4 | 并发用例 `pytestmark` 打标「须 PG」，SQLite 本地不再假绿 | `tests/test_concurrent_business.py` |
| ⑥-5 | e2e 后端断言（UI 操作后经 API 断言库存/订单落库） | **未做** |

新增测试文件：`tests/test_audit_fix_group1.py`（8）、`test_audit_fix_group2.py`（9）、`test_audit_fix_group34.py`（10）、`test_audit_fix_group5.py`（13）；冒烟脚本 `scripts/install_smoke.py`。

---

## 二、验证证据

| 验证 | 结果 |
|---|---|
| 新增测试（组 1/2/3/4） | 27 passed |
| 新增测试（组 5） | 13 passed |
| SQLite 全量 | 762 passed / 9 skipped（5 条并发用例按「须 PG」跳过） |
| SQLite 全量（F9+ 修后复跑，2026-12-05） | **766 passed / 9 skipped**（+4 条 F9 门禁用例） |
| PostgreSQL 全量（`TEST_DB_URL`） | 768 passed / 3 skipped |
| 装机冒烟（真实 PG + JWT） | 通过：清库→迁移→建超管→登录→CSV 导入→卖单（base 77.58 / tax 12.42 / total 90.00）→部分退款（退 10.00，库存 95→96）→改商品（CAS 生效、过期 409、写 8 条 OUT）→利润恒等式（revenue 68.96 / collected 80.00 / cost 36.00 / gross 32.96 / 欠款 0 / stock==最新 balance_after） |
| 前端构建 | `npm run build` ✓ |

**零数据库迁移**：F11 不动表结构，G4 用既有表写反向行，G1 只加请求字段。回滚只需 `git checkout`。

---

## 三、只有构建验证的项（**不视为已验证**）

W1、W2、W3、W4、W5、W7、W9、W10、W11 —— 这 9 项前端改动，`npm run build` 只能证明「能编译」，证明不了运行时行为。

原因：项目无前端单元测试框架（已知技术债）。因此 W1（唯一 BLOCKER）的修复**没有自动化证据**。

处置：上线前必须用真人动作验，见第四节；一周内补前端测试框架后回补用例。

---

## 四、上线前必须做的 4 个动作

在**本机演练库**上做，不碰客户生产库。

| # | 动作 | 验的是 | 通过标准 |
|---|---|---|---|
| 1 | 用**玻利瓦尔现金**开一张税控票 | F9+ 门禁（**已在 2026-12-05 修复**：`Cash_Bs` 不再被当成外币现金）现场复核 | 能正常开票、IGTF=0、`total_usd` = 底价+税；报 `IGTF_CASH_CHANNEL_MISMATCH` 说明部署的是旧包 |
| 2 | 卖一单 → 只退 1 件 → 看 Finanzas | F1 是否真的净额化（最静默的一项） | 营收、实收、毛利、净利同步减少 |
| 3 | 批发页提交时断网 → 重试 | W1（唯一 BLOCKER） | 订单列表只有 1 张，库存只扣 1 次 |
| 4 | 查 `staffuser.permissions_json` 是否有 `"*"` | P4 上线后是否让现有员工静默降权 | 无 `"*"`；若有，先改数据再上线 |

补充手工项（各 2 分钟）：金额框输 `1.000.000`（W8）、打开历史单预览看 TOTAL（W5）、拦掉 `/api/settings` 看税控结账是否被正确拦（W10）、箱装单挂单后本机取回看库存扣 12 倍（W3）。

---

## 五、未修 / 已降级项

| 项 | 状态 | 原因 / 后续 |
|---|---|---|
| e2e 后端断言（⑥-5） | 未做 | Playwright 只点页面不断言数据。建议下一轮加一条「UI 结账后经 API 断言 stock-1」 |
| F9 彻底方案（日结盘盈红字提示） | 只上服务端部分 | 盘盈复核提示列入一周内可选增强 |
| W4 根因（离线汇率快照入队） | 只做了兜底 | 需后端接受客户端汇率快照，属设计决策，单独评审。**在此之前：离线开单不作为支持场景** |
| W12 | 未动 | 纯 UI 隐藏优化 |

---

## 六、硬约束（发给下一位开发 / 审计）

1. **`build` 通过 ≠ 已验证。** 验收只认三样：可证伪测试、PG 回归、真人动作。
2. **审计 prompt 保持无状态**，不要把本文件的结论回灌给审计模型，会形成锚定偏差。
3. **文档与代码同 commit。** `docs/FISCAL_CONTRACT.md`、`docs/SECURITY_PERMISSIONS_AUDIT.md`、`docs/API.md` 落后于代码，比没有文档更危险。
4. **SQLite 下的并发用例一律跳过**（已打标），本地全绿不代表 PG 语义正确。
5. 新增写接口：必须挂 `RequirePermission`；必须考虑幂等键。
