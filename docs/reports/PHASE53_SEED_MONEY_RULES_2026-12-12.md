# 阶段报告：seed 脚本金额规则收敛

核对时间：2026-12-12

## 背景

审计候选「seed 脚本金额规则」：三个 seed 脚本各自实现金额舍入——
`seed_year_standard.q2/q4` 与 `seed_demo_extras._q2` 是同一段 Decimal 舍入代码的复制，
后续改口径（例如统一到后端 `money.py`）得改多处。

## 本步范围

新增 `scripts/seed_money.py`：

| 函数 | 语义 |
|---|---|
| `to_decimal(value)` | 统一走字符串构造，避免 float 噪声 |
| `q2(value)` | 金额四舍五入到分（ROUND_HALF_UP） |
| `q4(value)` | 汇率/四位精度到 0.0001 |

两个脚本改为复用：

- `seed_year_standard`：删除本地 `q2/q4`，`from scripts.seed_money import q2, q4`（同名，调用点零改动）；
- `seed_demo_extras`：删除本地 `_q2`，`from scripts.seed_money import q2 as _q2`。

与 `app/services/money.py` 保持同一舍入规则；脚本侧对外仍返回 float（批量生成省内存），
内部用 Decimal 保证精度。

## 新增单测（4 条）

`tests/test_seed_money.py`：半分进位、负数、四位汇率、字符串构造，
以及**与后端 `quantize_cent` 逐值一致**的对照断言。

## 验证

- seed 金额单测：4 passed。
- 脚本可执行性：`python -m scripts.db_data --help`、`python -m scripts.seed_year_standard --help` 正常。
- 全量后端：**1453 passed，11 skipped，0 failed**（4:54，含新增 4 条）。
- PostgreSQL 真实库：**1461 passed，3 skipped**（4:14）。

## 事故与核验（必须记录）

验证脚本可执行性时，我用 `python -m scripts.seed_demo_extras --help` 探测——
该脚本**没有 argparse**，`--help` 被忽略，脚本直接在开发库 `tos_erp` 上执行，
最后在 `cash_daily_settlements` 唯一约束上失败退出。

事后核验：

| 检查 | 结果 |
|---|---|
| 近期订单（3 小时内） | 0 |
| 新开班次（3 小时内） | 0 |
| 新现金流水（2 小时内） | 0 |
| `cash_daily_settlements` | 只因已存在的 `2026-12-10/caja2` 而失败，未写入 |
| BCV 汇率 12-08..12-12 | 均为 `official`，脚本按 (日期, kind) 判重后跳过 |
| BCV 汇率 12-05..12-07 | `source=seed`，时间戳为业务日 09:00（历史 seed 遗留，无法区分本次是否新增） |

结论：业务数据未被写入；最多可能补了 1–3 条演示用 BCV 汇率（与 `SystemSettings.bcv_rate` 相同值）。
`seed_cash_ops` 只在函数末尾 commit，异常时整段回滚。

教训：**没有 argparse 的脚本不能用 `--help` 探测**；验证前先看 `__main__` 分支。
