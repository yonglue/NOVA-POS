# 移动端 UI 规范

最后核对：2026-12-19 · 适用于 `frontend/src/mobile/`

目标：移动端 5 个页面（Inicio / Inventario / Ventas / Clientes / Mi Perfil）共用同一套尺寸、字号、颜色和组件，不再各页手写一套样式。

## 1. 原则

- 一个页面只突出一个主数字；首屏先给“最重要的数字 + 下一步操作”。
- 颜色只用语义 token（同 `docs/FRONTEND_GUIDELINES.md`），不写死颜色、不加 `dark:*`、不造 `-soft`。
- 按钮、分段、筛选胶囊、统计卡、状态徽章、搜索框、详情壳、空状态，一律用 `frontend/src/mobile/ui/` 里的组件，不在页面里手写第二份。

## 2. 尺寸与间距

| 项 | 值 |
|---|---|
| 页面左右边距 | 16px（`px-4`） |
| 区块间距 | 12px（`space-y-3` / `gap-3`） |
| 卡片内边距 | 12px（`p-3`）；紧凑卡 10px（`p-2.5`） |
| 卡片圆角 | 12px（`rounded-xl`） |
| 按钮 / 输入框圆角 | 12px（`rounded-xl`） |
| 弹层顶部圆角 | 24px（`rounded-t-3xl`） |
| 主按钮高度 | 44px（`h-11`）；次要按钮 36px（`h-9`） |
| 图标按钮 | 40×40（`h-10 w-10`），圆形 |
| 分段 / 筛选胶囊 | 高度 32–36px；周期预设 36px（`h-9`），字号 11px |
| 日期选择 | 预设 5 列弹性网格；日历格 40×40（`h-10`） |
| 顶部页头固定高度 | 69px（`--mobile-header-height`）；汇总横幅最小高度 76px（`MobileSummaryBanner`） |
| 底部固定栏 | `pb-[calc(12px+env(safe-area-inset-bottom))]` |

## 3. 字号与字重

| 用途 | 写法 |
|---|---|
| 页标题 | `text-lg font-bold` + 18px 图标 `text-accent` |
| 副标题 / 店名 | `text-[11px] font-bold text-muted` |
| 区块标题 | `text-[13px] font-black tracking-wide text-primary` |
| 卡片小标签 | `text-[10px] font-bold uppercase tracking-wider` |
| 主数字 | `font-mono font-black tabular-nums`：首屏 hero `text-[32px]`、汇总横幅主值 `text-2xl`、卡片 `text-xl`、列表 `text-lg`、次级 `text-sm` |
| 正文 | `text-sm` |
| 辅助说明 | 最小 11px（`text-[11px]`），仅全大写小标签允许 10px；不再使用 9px |

## 4. 颜色语义

| 语义 | 用法 |
|---|---|
| 主操作 | `bg-accent text-white` |
| 危险 / 欠款 | `text-danger`、`bg-danger/10 text-danger` |
| 成功 / 已收 / 库存 | `text-success`、`bg-success/10 text-success` |
| 提醒 / 低库存 | `text-warning`、`bg-warning/10 text-warning` |
| 中性 | 文字 `text-muted` / `text-secondary`；底 `bg-surface`；次级底 `bg-surface-raised` / `bg-surface-muted` |
| 描边 | `border-line`；强调 `border-accent` |

## 5. 金额显示

- 一律走 `frontend/src/utils/money.js`，不手写 `$`、不写 `toFixed`。
- 列表、详情、卡片内的具体金额：`formatMoney(value)`（自带 `$`，随语言本地化）。
- 首页 / 看板的大数字或横向空间有限：`formatCompactMoney(value)`，同时在 `title` 里放完整 `formatMoney`。
- 数字加 `tabular-nums`。
- 同一处不要混用 `$ 123` 和 `$123`；不要再出现 `"$" + formatMoney(x, { withSymbol: false })`。

## 6. 组件清单（`frontend/src/mobile/ui/`）

| 组件 | 用途 | 关键接口 |
|---|---|---|
| `MobilePageHeader` | 顶栏：图标 + 标题 + 副标题 + 右侧操作 | `title`、`icon`、`subtitle`、`#right`、`#leading`（返回按钮） |
| `MobileButton` | 按钮：主操作 / 描边 / 危险 / 成功淡底 / 文字 | `variant`（primary / secondary / danger / success / ghost）、`size`（md / sm）、`block`、`disabled` |
| `MobileIconButton` | 40×40 图标按钮，也可以当链接 | `tag`（button / a）、`aria-label` 必填、`tone`（plain / accent / success / solid）、`disabled` |
| `MobileSegment` | 互斥状态筛选（订单状态、库存状态、客户状态） | `v-model`、`options: [{ key, label, tone, count }]`、`stacked`（窄屏/长标签时数量换行到标签下方） |
| `MobileChip` | 非互斥筛选 / 周期预设等轻量胶囊；互斥状态筛选不要再用它 | `active`、`tone`（default / warning / danger）、`block`、默认插槽、`@click` |
| `MobileSummaryBanner` | 各页顶部汇总横幅（统一高度、内边距、圆角和主数字字号） | `tone`（hero / danger / success）、`showMeta`、默认插槽主指标、`#meta` 右侧分栏 |
| `MobileBottomSheet` | 底部弹层（回款面板、收款历史等）：遮罩、标题、关闭按钮、返回键、滚动锁、安全区 | `open`、`title`、`aria-label`、`panel-class`、`body-class`、`close-disabled`、`#subtitle`、`#footer`、`@close` |
| `MobileBadge` | 状态徽章 | `tone`（neutral / success / danger / warning / accent / info） |
| `MobileStatCard` | 统计卡（标签 + 数字 + 提示） | `label`、`value`、`hint`、`tone`、`clickable`、`@click`、`#hint`、`#extra`（底部细分行） |
| `MobileSearchInput` | 搜索框（带清除按钮） | `v-model`、`placeholder`、`@input`、`@clear` |
| `MobileSectionTitle` | 区块标题 + 右侧操作 | `title`、`#right` |
| `MobileEmpty` | 空状态 | `text` |
| `MobileDetailSheet` | 全屏详情壳：返回、右滑返回、头部操作、固定底栏 | `open`、`title`、`body-class`、`@close`、`#actions`、`#footer` |

## 7. 页面结构约定

- 顶部固定区：`sticky top-0 z-20 flex flex-col gap-3 border-b border-line bg-surface-raised/90 px-4 pt-4 pb-3 backdrop-blur-xl`（总高 69px），第一个子元素固定是 `MobilePageHeader`；`MobilePageHeader` 统一 `min-h-10`（40px）并垂直居中，与 40px 图标按钮同高，各页标题栏高度保持一致。
- 顶部固定区不能放在 `overflow-hidden` 祖先内，否则会破坏 `sticky` 吸顶；首页流水区吸顶偏移用 `top-[var(--mobile-header-height,69px)]`，不要写死像素。
- 页面顶部汇总统一用 `MobileSummaryBanner`：首页、订单、报表用 `hero`，客户用 `danger`，库存用 `success`；主指标放默认插槽，右侧辅助指标放 `#meta`。
- 互斥状态筛选用 `MobileSegment`（订单、库存、客户保持同一视觉）；时间预设、非互斥筛选继续用 `MobileChip`。
- 弹层统一用 `MobileBottomSheet`（底部）或 `MobileDetailSheet`（全屏）；不要手写 `Teleport` + 固定 `z-[9999]`。
- 层级统一用 `style.css` 中的 `--mobile-z-*` 变量：底部导航 40 < 快捷菜单遮罩 41 < FAB 42 < 快捷菜单 43 < 详情壳 100 < 底部弹层 120 < 图片放大 180 < 确认框 200。
- 列表：`px-4 mt-4 space-y-3`；卡片：`rounded-xl border border-line bg-surface p-3 shadow-sm`。
- 详情：统一用 `MobileDetailSheet`；头部图标操作放 `#actions`，底部固定操作放 `#footer`（壳已处理上边框和安全区）。
- 空状态用 `MobileEmpty`；列表到底用 `ListEndHint`。

## 8. 迁移状态

- 已迁移：Ventas（`MobileOrderHistoryView.vue`）、Clientes（`MobileClientsView.vue`）、Inventario（`MobileProductsView.vue`）、Inicio（`MobileDashboardView` + `MobileReportsView`）、Mi Perfil（`MobileSettingsView.vue`）/ `MobilePaymentSheet.vue` / `MobileClientStatementSheet.vue`
- 库存单位展示统一用 `utils/packaging.js` 的 `formatStockUnit(unit, qty)` / `formatStockBreakdown(part)`，西语/英语按数量自动单复数。
- 待迁移：无；新增移动端页面/弹层统一复用 `frontend/src/mobile/ui/` 组件