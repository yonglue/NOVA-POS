# 阶段报告：公共金额工具与税务精度收敛

核对时间：2026-12-11

## 完成范围

- 在 `app/services/money.py` 增加公共 Decimal 量化入口：
  - `quantize_decimal`
  - `quantize_cent`
  - `quantize_rate`
  - `parse_decimal_amount`
- 保留原有 `quantize_money`，继续负责 Float 字段写入前的 4 位定点化。
- 收敛以下重复金额实现：
  - `tax_book_service`
  - `tax_book_export_service`
  - `tax_withholding_service`
  - `fiscal_z_report_service`
- 报表前端不再自行拼美元/Bs 文案，改用公共 `formatMoney`、`formatBsAmount` 和 `formatNumber`。
- 在架构文档中明确事务提交边界和公共金额口径。

## 兼容口径

- 普通金额：两位小数，`ROUND_HALF_UP`。
- 汇率及精度字段：四位小数，`ROUND_HALF_UP`。
- Float 历史列写入：四位小数，再转 float。
- 导入金额支持：
  - `1.234,56`
  - `1,234.56`
  - `1 234,56`
  - 负数括号格式
  - 可选字段空值保留领域语义

## 验证

- 金额、税务账本、代扣、Z 报告、事务边界回归：60 passed。
- PP9/HKA80 黄金字段与协议回归：75 passed。
- 前端生产构建：成功。
- 新增或更新的 Python 文件：语法编译通过。

## 剩余工作

- 真机 PP9/HKA80 回归尚未执行。
- PP9/HKA80 驱动及试验工具仍有重复字段逻辑，尚未合并。
- 服务提交入口仍有非纯领域提交，尚未统一其公共边界。
- 收银、采购、会计、工资条和大列表页拆分尚未实施。
- 前端组件级单元测试框架仍需确认和补齐。
- 完整后端测试及 Playwright E2E 尚未运行。
