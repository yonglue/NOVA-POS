# 阶段报告：列表分页收口 + 商品导入解析下沉

核对时间：2026-12-12

## A. ReportsView 迁入 usePagedList

`ReportsView` 是最后一个未迁移的列表页（服务端分页，状态名叫 `page`）。
用组合式函数的**远程模式**接管：

- `totalPages` / `page` / `pageSize` 由 `usePagedList` 提供；
- `changePage` 保留“越界不刷新”的原语义，内部走 `goToPage` 收敛；
- `pageInfo` 改用 `rangeStart/rangeEnd`，不再手算 start/end。

至此 9 个列表页的分页状态全部统一。

## B. 商品导入解析下沉（审计候选：CSV 导入在路由）

`app/routers/exports.py` 里的 `POST /api/import/parts` 一直把“读文件 + 推断分隔符 +
校验表头”写在路由内。本步把这层抽到 `app/services/parts_import.py`：

- `parse_parts_file(contents, filename)`：CSV（逗号/分号/制表符自动推断，`utf-8-sig`）
  与 XLSX 解析、表头别名归一、最小表头校验；
- 表头别名常量与 `norm_key` 一并下沉，路由只保留 `_norm_key` 的别名导入；
- 错误码沿用 `EXPORT_*` 系列，前端提示不变；
- 解析失败统一包成 400 `EXPORT_PARSE_FAILED`。

`exports.py` 916 → 864 行。

**没有动的**：逐行校验、去重、库存差额、初始库存流水、审计与提交——仍在路由里，
下一刀再把“落库计划”下沉，先保证解析层行为完全一致。

## 新增单测（6 条）

`tests/test_parts_import_parse.py`：分号 + 旧 `legacy_code/商品名称` 表头、逗号 + 新 `Código/Nombre`、
XLSX 首个工作表、缺名称表头 400、`.xls` 拒绝、空 CSV 返回空列表。

## 验证

- 导入相关后端用例：25 passed（19 既有 + 6 新增）。
- 全量后端：**1419 passed，11 skipped，0 failed**（3:09，含新增 6 条）。
- 报告页 E2E：Reportes/Cashier **4 passed**、Smoke **18 passed**。
