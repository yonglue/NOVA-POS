# Nómina — 问题清单（仅排查，未改代码）

版本：4.12.4 · 排查日期：2026-12-04 · 复核：2026-12-13（模块已拆，按模块名定位）
范围：`app/routers/payroll_*.py`（8 个子路由）、`app/services/payroll_*.py`、`frontend/src/components/Payroll*`

## 代码位置更正（2026-12-13）

4.12.4 已把原 `app/routers/payroll.py`（2833 行）拆成 8 个子路由 + service，下面条目里的旧行号作废，按下面的位置查：

- 现金付款：`app/routers/payroll_payments.py:59` `register_item_payment`（全文件无 `add_movement`；预支在 `payroll_advances.py:155/223`、离职在 `payroll_settlements.py:316/390` 有）
- 银行 TXT：`app/services/payroll_bank.py:41` `build_payroll_bank_txt`
- BCV 汇率：`app/services/payroll_periods.py:53` `_resolve_bcv_rate`（调用点 65/120），`_post_period_cost` 在 94
- 参数：`app/services/payroll_seed.py:242` `build_engine_parameters`；`app/services/payroll_bridge.py:33` `parameters_from_period`
- 福利/离职：`app/services/payroll_benefits.py:122` `_monthly_normal`、`:222` `create_prestaciones_quarter`、`:277` `calculate_settlement`
- 引擎：`app/services/payroll_ve.py:262` INCES 每期计提

P0-1、P0-4、P1-7 已在 4.12.4 代码上重新确认，**仍然成立**；其余条目未逐条复测。

## 结论

Nómina 目前可以出数，但**不建议在费率与口径确认前直接用于正式发薪/报税**。以下问题按影响排序，P0 涉及钱和账实不符，P1 涉及合规与可审计性。

## P0 — 会造成金额或账实错误

1. **现金发薪不写钱箱流水。** `payroll_payments.register_item_payment` 只设置 `affects_cash` 和 `shift_id`，没有调用 `shifts.add_movement`；写流水的只有预支（`payroll_advances.py:155/223`）和离职结算（`payroll_settlements.py:316/390`）。结果：Caja del día / Cierre Z 看不到工资现金支出，钱箱会凭空多出这笔钱，差异原因无法追溯；冲销付款也不补 `CASH_IN`。
2. **法定费率仍有代码内硬编码兜底，且参数表为空时会静默降级为 LEGACY。** `build_engine_parameters` 在缺少 `IVSS_*`、`FAOV_*`、`INCES_*`、`RPE_*` 行时直接使用 0.04/0.09/0.01/0.02 等默认值（`payroll_seed.py:242–262`）；`create_period` 在 `rule_values` 为空时把 `calculation_mode` 设为 `LEGACY`，不提示用户。新库/漏配参数的库会按旧逻辑或参考费率算薪，和“费率不硬编码”的要求冲突。
3. **福利与离职结算忽略美元工资和工资性奖金。** `payroll_benefits._monthly_normal` 只取 `monthly_base_ves` 或 `base_salary`，没有走 `profile_monthly_inputs`，也不含 `foreign_bonus_usd`（即使 `bonus_is_salarial=True`）。美元发薪员工会得到 0 或偏低的 vacation/bono/utilidades/prestaciones/离职结算。
4. **银行 TXT 不区分已付/未付和部分付款。** `build_payroll_bank_txt` 对期间内所有 `net_ves/net_usd > 0` 的员工全额出账，不检查 `payment_status`，也不扣已付金额；接口允许 `APPROVED` 和 `PAID` 两种状态导出。重复导出或对已部分付款的员工再导出，会造成银行重复发薪。

## P1 — 合规、审计与操作风险

5. **期间参数快照损坏时静默回退默认值。** `parameters_from_period` 用 `except Exception` 包住整个解析，任何字段缺失/类型错误都会走 `build_engine_parameters({})`，用参考费率重算且不报错。工资期一旦重算，金额可能无提示变化。
6. **工资条/明细名称把费率写死。** 组件名称固定为 “IVSS 4%”“RPE 0,5%”“FAOV 1%”“FAOV patronal 2%”“INCES patronal 2%”“Contribución especial 9%”（`payroll_bridge.py` 350–460）。管理员改参数后，金额变了但工资条文字仍旧，审计时对不上。
7. **Nómina 绕过新的 BCV 日锁定。** `payroll_periods._resolve_bcv_rate`（`:53`，调用点 `:65` / `:120`）和 `_post_period_cost`（`:94`）调用 `get_effective_rate()` 时不传 session，拿不到当天锁定行，可能取到实时价；同一工资期不同员工还可能因 `item.bcv_rate` 为空而各自回退到不同值。应统一用 `session=session` 并固定期间汇率。
8. **INCES 周期口径不一致。** 参考概念把 INCES 标为 `QUARTERLY`（`payroll_seed.py:66`），但引擎每个期间都按 `period_normal * inces_employer_rate` 计提（`payroll_ve.py:262`），没有季度累计/结转。按周或双周发薪会重复计提。
9. **Prestaciones 季度台账缺少幂等和资格校验。** `create_prestaciones_quarter` 只按完全相同的 `period_start/period_end` 去重；换一个起止日就能对同一季度重复计提。同时对所有 `ACTIVE` 员工计提，未校验入职时间/资格。
10. **参数界面只读，无法在系统内维护费率版本。** `PayrollParametersView.vue` 只有表格，没有新建/激活入口；API 虽有 `POST /api/payroll/parameters` 和 `activate`，但日常管理员无法操作。且 `PERCENT` 值按小数存储（0.04=4%），接口没有范围校验，直接填 `4` 会变成 400%。
11. **概念（PayrollConcept）与法定参数双轨。** `VE_LEGAL` 只读 `PayrollParameter`，但期间仍保存 `concept_snapshot_json`，前端也可维护概念；改概念费率不会影响法定计算，容易让用户误以为已生效。
12. **离职结算的“未计算项”需要显式展示。** 结算快照已列出 ISLR、LOPCYMAT、不当解雇赔偿、利息未计算，但 PDF/界面若未逐项标注，员工会把它当成最终结算。当前 `calculate_settlement` 只算 vacation/bono/utilidades/prestaciones/待发工资，且预支按当前 BCV 折算，跨币种仍有汇兑口径风险。

## 建议处理顺序（未执行）

1. 先修 P0-1（工资现金流水）和 P0-4（银行导出过滤/扣减），这两项直接影响钱。
2. 再定费率来源：生产库必须有 ACTIVE 参数，缺参数时**阻止创建工资期**，不要静默 LEGACY/默认值。
3. 统一福利/结算的工资基数（VES + 美元折算 + 工资性奖金），并补离职结算的未计算项标识。
4. 最后处理 INCES 季度、Prestaciones 幂等、工资条名称和参数界面。
