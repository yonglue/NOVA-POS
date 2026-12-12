# 阶段报告：会计 Z 报告路由拆分

核对时间：2026-12-11

## 完成范围

- 新增 `app/routers/accounting_z_reports.py`
- 移入：
  - `GET /api/accounting/fiscal-terminals`
  - `GET /api/accounting/z-reports`
  - `POST /api/accounting/z-reports`
  - `POST /api/accounting/z-reports/import`
- 主会计路由挂载 Z 子路由，URL 和契约保持不变。

## 验证

- 会计 API、Z报告、税务报告回归：20 passed。
- 主会计路由和 Z 子路由语法编译通过。

## 未完成

- 未拆分代扣、税务账本生成/锁版/导出端点。
- 未拆分完整会计路由文件。
