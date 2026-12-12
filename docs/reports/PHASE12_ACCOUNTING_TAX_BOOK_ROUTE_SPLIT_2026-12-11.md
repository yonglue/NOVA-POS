# 阶段报告：代扣与税务账本路由拆分

核对时间：2026-12-11

## 完成范围

- 新增 `app/routers/accounting_withholdings.py`
- 新增 `app/routers/accounting_tax_books.py`
- 主 `app/routers/accounting.py` 收敛为子路由装配器。
- 保留旧 URL：
  - `/api/accounting/withholdings*`
  - `/api/accounting/tax-profile`
  - `/api/accounting/tax-periods`
  - `/api/accounting/tax-books*`
  - `/api/accounting/vat-summary`
  - `/api/accounting/z-reports*`

## 验证

- 会计、税务账本、代扣、Z报告、导出回归：52 passed。
- 新增子路由和主装配路由语法编译通过。

## 剩余工作

- 建议运行完整后端 pytest 和完整 47 个 Playwright E2E。
- 真机税控窗口仍需人工和硬件。
