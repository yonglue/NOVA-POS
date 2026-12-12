# 阶段报告：金额助手收敛（多份 _money）

核对时间：2026-12-12

## 盘点

全库还有 5 处税务相关 `_money`，语义分三档：

| 位置 | 实现 | 语义 |
|---|---|---|
| `tax_book_export_service` | `quantize_cent(value, default=0.00)` | 容错归零 |
| `tax_book_service` | 同上 | 容错归零（与上完全重复） |
| `tax_withholding_service` | `parse_decimal_amount(default=None)` + 领域错误包装 | 空值 None |
| `fiscal_z_report_service` | `parse_decimal_amount(default=0.00)` + 领域错误包装 | 空值 0 |
| `tax_books` | `round(float(value or 0), 2)` | float 报表口径，未动 |

## 本步收敛

`app/services/money.py` 新增两个入口：

- `amount_or_zero(value)`：等同 `quantize_cent(default=ZERO)`，替换两处完全重复的实现；
- `require_amount(value, *, field_name, error_type, code, default)`：统一「解析金额 +
  领域错误」的包装，错误消息格式收敛为一处。

四个服务改为复用：两个直接别名导入 `amount_or_zero as _money`（调用点零改动），
两个保留同名包装函数但内部只调 `require_amount`。

顺手清掉随之失效的导入（`quantize_cent`、`parse_decimal_amount`、
`InvalidOperation`、`ROUND_HALF_UP`）。

## 刻意保留的

- `tax_books._money` 是 float 报表口径（`round(float, 2)`），与 Decimal 金额不是同一件事，
  不强行合并；
- `doc_pdf.money`（打印格式化）、`pos_checkout.money`（下单分位）、
  `payroll_format.money`（带字段名的工资校验）、`accounting_format.money` 属于不同层，
  不在本次范围。

## 新增单测（4 条）

`tests/test_money_helpers.py`：数值归一（含四舍五入与负数）、脏值归零、
空值 default、解析异常包装成领域错误（monkeypatch 触发）。

## 验证

- 金额助手单测：4 passed。
- 税务/报表相关用例：46 passed。
- 全量后端：**1426 passed，11 skipped，0 failed**（3:03，含新增 4 条）。
