# 阶段报告：PP9/HKA80 共享字段编解码

核对时间：2026-12-11

## 完成范围

- 新增 `app/fiscal/field_codec.py`，统一定长字段编码。
- PP9 与 HKA80 的 `_fixed_digits` 改为委托共享实现。
- 保留品牌前缀、最大值、税率标记、状态位、串口参数和命令码差异。
- 架构文档补充税控字段协议边界。

## 验证

- `tests/test_fiscal_protocol.py`
- `tests/test_fiscal_pp9.py`
- 75 passed。
- PP9/HKA80 的负数、NaN/Infinity、四舍五入、数量、金额和溢出测试通过。

## 未完成

- 没有合并状态解析、帧、命令序列或真机流程。
- 没有运行真实 PP9/HKA80 硬件验收。
- `tools/fiscal-field-kit/fiscal_try.py` 仍是独立试验工具，不属本轮合并范围。
