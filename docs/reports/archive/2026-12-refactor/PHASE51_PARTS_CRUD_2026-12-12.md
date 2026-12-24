# 阶段报告：商品 CRUD 拆分（parts 收口）

核对时间：2026-12-12

## 范围

`app/routers/parts.py`：**911 → 141 行**，只保留列表/单位/归档/恢复/搜索 + 装配。

新增 `app/routers/parts_crud.py`（772 行）：新增/更新（JSON 与 multipart 双入口）、
图片上传、删除，以及它们共用的 6 个校验/文件助手。

## 迁出内容

| 类型 | 内容 |
|---|---|
| 助手 | `_to_decimal`、`_log_low_margin`、`_normalize_tax_rate`、`_ensure_unique_code_brand`、`_save/_remove/_parse` 图片相关 |
| 端点 | `POST /api/parts/json`、`POST /api/parts/with-images`、`PUT /api/parts/{id}/json`、`PUT /api/parts/{id}/with-images`、`POST /api/parts/{id}/images`、`DELETE /api/parts/{id}` |
| 实现 | `_create_part_impl`（143 行）、`_update_part_impl`（209 行），两个入口共用 |

## 语义保持

- 价格红线、税率归一、旧编码+品牌唯一性、条码生成、图片落盘与回滚语义原样搬移；
- 上传后缀白名单 `ALLOWED_EXTENSIONS` 与 `UPLOAD_DIR` 随 CRUD 一起搬，测试通过模块级补丁仍可注入；
- 顺手删掉 `parts.py` 里重复定义的 `CategoryPayload`（`categories.py` 才是真正的归属）。

## 测试补丁目标（第四次）

- `tests/test_parts_atomic_images.py` 用 `parts_router.UPLOAD_DIR` 注入临时目录 → 改 `parts_crud`
- `tests/test_inventory_ledger.py` 用 `parts_router._ensure_unique_code_brand` 制造并发 → 改 `parts_crud`

## 验证

- 商品/图片/并发/标签/调价/建议 + 权限：70 passed（局部批次）。
- 全量后端：**1449 passed，11 skipped，0 failed**（2:57）。
- PostgreSQL 真实库：**1457 passed，3 skipped**（2:26）。

## 商品域最终形态

| 文件 | 行数 | 职责 |
|---|---|---|
| `parts.py` | 141 | 列表/单位/归档/恢复/搜索 + 装配 |
| `parts_crud.py` | 772 | 新增/更新/图片/删除 |
| `parts_initial_stock.py` | 84 | 期初查询与修正 |
| `parts_batch.py` | 139 | 批量调价与历史 |
| `parts_labels.py` | 24 | 标签名单解析接口 |
| `services/part_label_list.py` | 117 | 名单解析纯函数 |
| `services/procurement_suggestions.py` | 50 | 补货规则纯函数 |
