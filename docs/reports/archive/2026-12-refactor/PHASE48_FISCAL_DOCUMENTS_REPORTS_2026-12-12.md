# 阶段报告：税控单据与报表拆分（fiscal 收口）

核对时间：2026-12-12

## 范围

`app/routers/fiscal.py`：**1115 → 42 行**，成为纯装配入口。

新增两个子路由：

| 文件 | 行数 | 内容 |
|---|---|---|
| `fiscal_documents.py` | 637 | 待开票队列、已开票列表、补开正单、红字票、两种重打、人工核销 |
| `fiscal_reports.py` | 419 | 支付方式编程、X 报表、编程报告、报表事件 |

加上上一轮的 `fiscal_terminals.py`（760 行），税控域拆成 3 个子路由 + 1 个装配器。

## 迁出端点（11 个，URL/权限不变）

- 单据：`GET pending-invoices`、`GET documents`、`POST documents/{id}/reprint`、
  `POST terminals/{id}/reprint`、`POST documents/{id}/credit-note`、
  `POST documents/{id}/manual`、`POST orders/{id}/request`、`POST orders/{id}/invoice`
- 报表：`POST terminals/{id}/payment-methods`、`POST terminals/{id}/report-x`、
  `POST reports/print`、`GET report-events`

## 边界划分依据

- 单据侧需要 `_fiscal_scope_operator` / `_can_view_fiscal_pii` / `_assert_order_in_fiscal_scope` /
  `_is_generic_client` 与 4 个 payload（Invoice/Reprint/Manual/CreditNote）；
- 报表侧需要 `_admin_approver` / `_default_report_terminal` 与支付方式 payload；
- 两组互不引用，所以没有新增共享 service。

## 测试补丁目标（第三次遇到同一个坑）

拆分后 6 条用例失败，全部是 monkeypatch 打错模块：

- 4 处重打 + 1 处 `get_terminal` → 改为 `app.routers.fiscal_documents.*`
- 1 处 X 报表 → 改为 `app.routers.fiscal_reports.build_driver`

## 验证

- fiscal 全量用例 + 权限矩阵 + 镜像：482 passed。
- fiscal 路径集合：26 条，拆分前逐条一致。
- 全量后端：**1444 passed，11 skipped，0 failed**（2:56）。
- PostgreSQL 真实库：**1452 passed，3 skipped**（2:30）。
