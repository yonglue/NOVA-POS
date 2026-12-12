# 阶段报告：报表列定义收敛与私有接口公开化

核对时间：2026-12-12

## 背景

审计候选「报表列定义和导出列重复 / 私有 `_value_label` 越界」：

- `report_export.PDF_DETAIL_COLUMNS` 自己写了一份列定义（键、标签、宽度、金额标记），
  与 `report_center.COLUMNS` 平行维护，新增列时容易只改一边；
- `report_export` 与 `report_analysis` 都从 `report_center` 导入私有的 `_value_label`。

## 本步范围

1. **列键与金额口径对齐 + 测试锁定**
   - `PDF_DETAIL_COLUMNS` 保留 PDF 专用的紧凑标签（横向排版需要，如 `Base Bs.`），
     但新增 `tests/test_report_columns.py` 锁定：每个 PDF 列键必须存在于
     `COLUMNS[section]`、金额标记必须与 `kind == "money"` 一致（`bcv_rate` 例外，
     按数字渲染）、每个列都必须有三语标签、同一节列键不重复。
   - 这样“新增列只改了表定义、忘了导出”会直接失败，而不是悄悄少一列。

2. **`_value_label` 公开化**
   - 更名为 `value_label`，`report_export` 与 `report_analysis` 改为公开导入；
   - 顺手删掉两处死导入（`_format_value`、`value_label` 在 analysis 里实际未使用）
     和 `report_export` 未使用的 `_VENEZUELA_TZ`。

## 尝试过但回退的

第一版直接把 PDF 列完全从 `COLUMNS` 派生（标签也复用），被 `test_report_center`
的 PDF 文本断言抓住：PDF 一直使用紧凑标签（`Base Bs.` vs `Base (Bs.)`），
改了就是可见的排版变化。于是回退为「键/顺序/口径统一，标签允许紧凑变体」——
重构不改变用户看到的内容。

## 验证

- 报表相关用例：44 passed（含新增 3 条列定义守卫）。
- 全量后端：**1422 passed，11 skipped，0 failed**（3:02，含新增 3 条）。
