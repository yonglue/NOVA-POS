# 阶段报告：配件路由拆分（标签解析 / 批量调价）

核对时间：2026-12-12

## 范围

`app/routers/parts.py`：**1244 → 1021 行**，新增两个子路由：

| 文件 | 行数 | 内容 |
|---|---|---|
| `app/routers/parts_labels.py` | 24 | `POST /api/parts/labels/parse` |
| `app/services/part_label_list.py` | 128 | 名单解析纯函数（Excel/CSV、表头识别、数量校验） |
| `app/routers/parts_batch.py` | 137 | 批量调价 + 调价历史 |

## 拆分要点

**标签解析**：只读文件、不写库，整段（常量 + 3 个内部助手 + 端点）搬出。
表头别名集合与原实现逐项比对过（`_LABEL_CODE_HEADERS` / `_LABEL_QTY_HEADERS` /
`_LABEL_BRAND_HEADERS`），确保匹配行为不变——这一点第一版写错过，已用脚本核对。

**批量调价**：把“按类型算新价”抽成 `compute_new_price()` 纯函数，
路由保留选品、落库、`PriceAdjustmentLog` 与审计。

## 顺带清理

`parts.py` 里 `ZoneInfo`、`csv`、`math`、`shutil`、`io`、`unicodedata`、`or_`、
`get_current_actor`、`serialize_product`、`format_qty`、`load_workbook`、`datetime`、
`Category` 等一批失效导入删掉。

## 测试补丁目标

`tests/test_batch_price_custom.py` 直接导入 `app.routers.parts.BatchPricePayload`，
拆分后改为 `app.routers.parts_batch`。

## 验证

- 配件 + 标签 + 调价 + 权限矩阵：60 passed。
- 全量后端：**1444 passed，11 skipped，0 failed**（3:03）。
- PostgreSQL 真实库：**1452 passed，3 skipped**（2:30）。
