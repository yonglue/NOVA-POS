# 阶段报告：列表页统一分页（usePagedList）

核对时间：2026-12-12

## 背景

审计候选「列表页重复取数/分页/筛选」：9 个列表页各写一套 `currentPage` /
`pageSize` / `totalPages` / `slice()`，行为还有细微差异（越界处理、筛选后回落）。

## 本步范围

新增 `frontend/src/composables/usePagedList.js`：

- **本地模式**：传入过滤后的 computed 数组，内部切片；
- **远程模式**：传 `total` ref，切片由后端完成（`InventoryHistoryView`）；
- 统一 `goToPage` 越界收敛、`resetPage`、`rangeStart/rangeEnd`、
  页数变少自动回落到最后一页。

迁移 8 个视图：

| 视图 | 模式 | 原来 |
|---|---|---|
| PartsView | 本地 20/页 | 手写 slice + 跳页 clamp |
| ClientsView | 本地 20/页 | 手写 slice |
| GastosView | 本地 20/页 | 手写 slice + handlePageChange |
| AuditLogsView | 本地 10/页 | 手写 slice + 跳页 clamp |
| QuotationListView | 本地 20/页 | 手写 slice + 自带 totalPages watch |
| FinancialView | 本地 20/页 | 手写 slice |
| SuppliersView | 本地 10/页 | 手写 slice |
| InventoryHistoryView | 远程 50/页 | total + offset 手工拼 |

净变化 8 个文件 +71/−81，重复的边界代码消失。

## 过程中抓到的真实回归

FinancialView 第一次迁移后，P&L E2E 超时——组件在 setup 阶段访问了尚未初始化的
`dailyAuditList`（composable 调用写在了 computed 定义之前，TDZ ReferenceError），
页面挂载失败。已把调用移到数据源之后，并复查其余 7 个视图的声明顺序。

**教训**：组合式函数必须在数据源之后调用；`vite build` 通过不代表运行时能挂载。

## 验证

- Vitest：11 文件 **27 passed**（新增 `usePagedList` 5 条：切片/越界/自动回落/重置/远程）。
- 前端生产构建：通过。
- 主 Playwright：**121 passed**（含列表翻页、筛选、财务 P&L、库存历史翻页）。
- Smoke Playwright：**18 passed**。
- 定向复验：`financial-pl`、`suppliers`、`inventory-history`、`parts-edit` 全绿。

## 遗留

- `ReportsView` 仍是服务端分页且用 `page` 命名，下一步迁移；
- 「筛选逻辑」本身（关键词、日期、状态下推）仍未统一，是这一档的下一个切面。
