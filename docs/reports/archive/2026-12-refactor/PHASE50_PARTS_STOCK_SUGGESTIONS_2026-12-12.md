# 阶段报告：配件路由拆分（期初库存 / 补货建议）

核对时间：2026-12-12

## 范围

`app/routers/parts.py`：**1021 → 911 行**。

新增：

| 文件 | 行数 | 内容 |
|---|---|---|
| `app/routers/parts_initial_stock.py` | 90 | 期初查询 + 修正单（幂等、审计、回滚） |
| `app/routers/procurement_suggestions.py` | 34 | `GET /api/procurement/suggestions` |
| `app/services/procurement_suggestions.py` | 47 | 补货规则纯函数 `build_suggestions` |

## 拆分要点

- **期初库存**：整块搬出（payload + 两个端点），幂等键 `initial_stock_correction`、
  修正单不碰原始 INIT 流水、异常回滚语义原样保留。
- **补货建议**：把“安全库存兜底 / 目标库存 / 至少补 20 / 只用成本价估算”抽成纯函数，
  路由只剩筛选与序列化。

## 新增单测（5 条）

`tests/test_procurement_suggestions.py`：min_stock 优先、threshold 兜底、高于安全库存不提示、
小目标也至少 20、成本价估算且按库存升序。

## 验证

- 配件相关 + 新增单测：65 passed。
- 全量后端：**1449 passed，11 skipped，0 failed**（3:02）。
- PostgreSQL 真实库：**1457 passed，3 skipped**（2:34）。
