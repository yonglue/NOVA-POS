# 阶段报告：通用化 B 阶段（API 兼容层）

核对时间：2026-12-13

## 目标

在不改数据库列、不破坏旧客户端的前提下，让 API **同时接受和输出**通用命名 `code`，
为 C 阶段的物理改名铺路。

## 改动

1. **入参兼容**：6 个 payload 的 `legacy_code` 字段加 `validation_alias=AliasChoices("legacy_code","code")`
   - `PartCreate` / `PartUpdate`（商品新增/修改）
   - `POSItemPayload`（收银下单）
   - `PurchaseItemPayload` / `ReceivePurchaseOrderItem`（采购建单/收货）
   - `QuotationItemPayload`（报价）
   新客户端可只传 `{"code": "..."}`，旧客户端传 `legacy_code` 仍然有效。
2. **出参双写**：`serialize_product()` 与补货建议在保留 `legacy_code` 的同时输出 `code`（同值）。
3. **导入表头**：`parts_import` 早已同时接受 `Código/SKU/旧编码`，无需改动。

## 为什么先做兼容层

`legacy_code` 同时是数据库列、唯一索引、CSV 模板和历史 API 字段。直接改名会让旧客户端与旧库升级同时断裂；
先用别名让客户端可以迁移，再在 C 阶段动物理列。

## 测试

新增 `tests/test_parts_code_alias.py`（2 条）：

- 用 `code` 创建 → GET 列表同时返回 `legacy_code` 与 `code`
- 用旧 `legacy_code` 创建 → 行为不变

## 验证

- 新增单测：2 passed
- 商品/标签/建议既有用例：64 passed
- 全量后端：见下
