# NOVA-POS 数据闭环审计修复记录（第一批）

- 日期：2026-12-18
- 分支：fix/data-loop-audit-20261218，基于 main 47d923c8（未 commit）
- 基线/证据：[第一轮审计报告](2026-12-18-data-closed-loop-audit.md)
- 改动范围：58 个已跟踪文件修改，7 个新测试文件；未写业务数据库、未改生产
- 测试：后端全量 1578 passed, 11 skipped, 0 failed；前端 vitest 79 passed；frontend vite build 成功；git diff --check / compileall 通过

## 已修复（高优先 + 评审补漏）

### 班次 / 退款
- 去掉 CashRegisterSession.closed_at 的 now() 默认值；OPEN 班次 summary/scope 不受 closed_at 截断，不再把 OPEN 当已关班（app/models.py、shifts.py、pos_shift_reports.py、report_center.py、report_analysis.py）。
- 已退款未付款订单不再被当已收而落入 other 渠道（真实班次 3：sales 22,860 / refund 22,860 / expected_total 1 / other 0）；total_wholesale_credit_usd 正确冲减。
- 非现金退款也挂发生班次；NULL 的 company-account 支出不再按时间窗计入每个班次；shift_flow 退款、shift_audit 毛/净比较、历史汇率快照、terminal reclaim 后日终、day-close 的 CLOSING 保护、旧日 CLOSING 释放后的日期校验一并修。
- release_stale_closing 不再在 checkout 中 session.commit()，仅 flush 交给调用方事务；并补旧日结算 guard。

### 客户对账 / 回款
- 对账单 PDF 不再把已退款单列为欠款，且扣 reversed_debt_usd；orders/payments 同名回退增加 client_id IS NULL；debt-drift 不再因全额退款误报。
- backfill_allocations 跳过 REFUNDED、扣退款和 change_usd、early-exit 不再因 supplier 表为空失效；单笔 CASH_BS 币种识别修复。
- 前端收款 request_id 改为一次表单生命周期一个，重试复用；AP 账龄不再放行仅 procurement:view。

### 报表 / 利润 / 支付
- 缺成本的各利润出口统一按 compute_profit_summary 的 N/D 规则：report_analysis、financial-daily、financial_export、financial/analytics、sales overview、dashboard（原来报 revenue=profit）。report_analysis 的行成本改为 cost_price_usd×quantity（原来误乘 base_quantity，箱装成本会放大 12–480 倍），并补箱装回归。
- 按支付方式只算 COMPLETED + 实收>0 + 实收金额，并在部分退款时扣 returned_paid_usd；12 月 current 已复核为 168,634.60（= collected），假 Pago_Mixto 23,097.40 消失。
- low-stock 筛选统一为 stock>0 且 <= max(min_stock,5)（444→22）；financial-daily 走字段级 permission sanitize；多报表导出 orders/sessions 不再 unknown_report；采购显示时区、23:59 边界、voided 支出、avg_ticket 合计、库存下钻 total_in/out 一并修；top_products / sales overview 的商品金额统一取 base_subtotal（为 0 时回退 subtotal），不再新单含税、旧单税前的混榜。

### 销售 / 库存 / 采购
- IGTF 改为真不动点（total 与 normalized splits 循环自洽；不会 paid>total），前端 autoIgtfUsd 同算法并加 JS 回归；手工改价按整行总额容差，0.01×大数量不再免审批；POS refund 与 client repayment 在等锁/冲突回滚后重新 replay 同 request_id 结果，不再把幂等并发重试误报 400/409。
- 幂等回放响应与首次同构（补齐 gross/terms/debt/shift 等字段）。
- 手工流水撤销：行锁 + 单次 reversal guard + 幂等/重复409；改用 tx.part_id，改 旧编码 后不假成功/不找错商品。
- PO 创建拒绝同 (legacy_code,brand) 重复行；历史重复行按 key 合并；不改收/收货锁后 replay；
- 不传 expected_stock 时加锁并用真实前后差写流水；旧库存日期按 VE 营业日；移动端 stock-in 补 batch_no/锁序。
- 供应商付款 request_id 纳入 supplier_id+完整 payload 指纹，并发同 id 回放不再 500。

### 税 / 事务 / 安全
- 免税行不再与 base 双计；新增逐行 Bs 分位差额分配，避免税簿锁版 TOTAL_MISMATCH（不放宽 validate）。
- row_flags 正确 JSON 反序列化；Z DIFF 可见并阻断锁版，非空无 Z 不得锁；withholding VOID 不可被 replay 复活；run_hash 补字段并校验；对升级前 LOCKED 书保留 v1 hash 兼容验证。
- 备份 SQL 用 mkstemp 0600 + finally 删除；失败路径清理 zip/enc/sql；列表/下载不再暴露 backup_*.sql（含 /api/backup、/api/backup/download、export 候选）。
- /uploads/resumen_caja_*.pdf 要 shift 权限且 owner；期初库存幂等 payload 加 part_id；commit_idempotent 不再吞掉非 OperationRequest 主键的 IntegrityError。
- 新回归测试：tests/test_data_loop_fix_*.py 79 passed；frontend calc tests + existing 79 passed。

## 用户决定已落实（2026-12-18）

1. **信用额度按“暂时取消”**：不恢复拦截；`tests/test_pos_financials.py` 的 3 条旧断言改为验证“超额度仍可挂账、欠款和库存如实记录”。对应测试：test_pos_credit_limit_temporarily_not_enforced / ..._past_boundary / ..._partial_payment_with_credit_limit_temporarily_disabled，均已通过。只读路由数硬编码也从 115 更新为 117（新增 2 条只读路由，角色矩阵 298 passed）。
2. **成本为 0 继续显示 N/D，不伪造利润，界面提示“成本未录入”**：
   - `report_center` summary 补上 `cost_incomplete` 字段；
   - ReportsView 三语提示改为“成本未录入…利润暂显示 N/D”，并在 `cost_incomplete` 时显示；
   - FinancialView 顶部净资产卡显示 N/D、日表 profit/margin 显示 N/D（修复 Number(null)||0 的归零）、趋势图利润线置空、加“成本未录入”横幅；
   - MobileReportsView 同样 N/D 与横幅，phrasebook 加入中/西/英提示；
   - 没有回填或伪造成本。
3. **报表中心改读 TaxBook（法定报表）**：
   - `report_center` 的 sales_book / purchases_book / vat_summary 不再读订单，改为 TaxBookRun + TaxBookEntry；
   - 只取 LOCKED，按 (profile, book, period_start, period_end) 取最高 version；DRAFT/REISSUED 不显示；
   - 无锁版/只锁一边 -> 空行 + NO_LOCKED_RUN / PARTIAL_LOCKED + 明确提示；不会伪装成零销售；
   - 列改为官方字段（base_bs/exempt_bs/iva_bs/igtf_bs/total_bs/aliquot/retencion…/bcv_rate_audit/row_flags/lineage），USD 派生 = Bs ÷ bcv_rate_audit（修正了初版误乘的方向，并按新口径改测试）；
   - report_export 的 xlsx/csv/pdf 列、合计、PDF KPI 同步新字段，并支持无锁版提示；
   - test_report_center 的旧三类税表测试重写为 TaxBook 夹具（LOCKED 优先、DRAFT 不可见、期间重叠、无锁版提示、201 行 PDF、三类导出）。

## 非阻塞项清尾（本轮）

- **payroll PDF 既有失败已修**：VE_LEGAL 工资表头 “Neto USD” 因列宽过窄被换行成 “Neto\nUSD”，测试断言不到；调整列宽后 test_ve_payroll_pdf_shows_dual_net_advance_and_uncalculated_taxes 通过。
- **PG 并发测试已实跑**：建专用测试库 nova_pos_test_audit_20261218，设 TEST_DB_URL 跑 tests/test_concurrent_business.py，7 passed（1.95s）；测后已 DROP，未碰业务库。默认全量里这 7 条仍因未设 TEST_DB_URL 显示 skipped。
- **权限通配符收紧**：report_center.actor_allowed / collect_section / AR aging 不再把任意 role 的 “*” 当 admin；改用 deps.has_permission_set（只有 manager/accountant 的通配符有效）。新增测试：staff/cashier/warehouse 带 * 也拒绝，manager/accountant 正常；权限矩阵 313 passed。

## 仍待处理 / 未决

- **历史数据迁移未经确认**：469 张 MIGRACION 旧单、3237 行 subtotal 口径差 712,287.25；3,237 行 base_quantity=0；全库 cost=0（用户已确认界面按 N/D，不回填）；旧编码 040 的 2 条 UPDATE_STOCK 与 10 个空流水号。未改业务数据。
- **剩余中等项**：锁定后的 TaxProfile/Z 快照、税账毛额/净额对外命名、部分采购 as-of 账龄、tax_backfill 的 RIF 来源标记等；这些涉及 schema/业务口径，未在本次自助清理中改动。
- 修改仍未 commit；使用当前分支 fix/data-loop-audit-20261218 复核。

## 最终验证

~~~text
.venv/bin/python -m pytest -q
# 1578 passed, 11 skipped, 0 failed
.venv/bin/python -m pytest tests/test_data_loop_fix_*.py -q
# 79 passed
cd frontend && npm run test:unit   # 79 passed
cd frontend && npm run build -- --outDir /tmp/nova-ui-build3 --emptyOutDir  # success
git diff --check                    # clean

**当前分支 fix/data-loop-audit-20261218，未 commit；三项用户决定 + 剩余非阻塞项清尾均完成，全量 1578 passed / 0 failed。**
