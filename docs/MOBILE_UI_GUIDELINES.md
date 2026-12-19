# 移动端 UI 规范

最后核对：2026-12-15 · 适用于 `frontend/src/mobile/`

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
| 分段 / 筛选胶囊 | 高度 32–36px |
| 底部固定栏 | `pb-[calc(12px+env(safe-area-inset-bottom))]` |

## 3. 字号与字重

| 用途 | 写法 |
|---|---|
| 页标题 | `text-lg font-bold` + 18px 图标 `text-accent` |
| 副标题 / 店名 | `text-[11px] font-bold text-muted` |
| 区块标题 | `text-[13px] font-black tracking-wide text-primary` |
| 卡片小标签 | `text-[10px] font-bold uppercase tracking-wider` |
| 主数字 | `font-mono font-black tabular-nums`：首屏 hero `text-[32px]`、卡片 `text-xl`、列表 `text-lg`、次级 `text-sm` |
| 正文 | `text-sm` |
| 辅助说明 | `text-[10px]` ~ `text-[11px] text-muted` |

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
| `MobileSegment` | 分段切换（Todos / Con deuda、订单状态） | `v-model`、`options: [{ key, label, tone }]` |
| `MobileChip` | 筛选 / 周期预设胶囊 | `active`、`tone`（default / warning / danger）、`block`（等宽左右分布）、默认插槽、`@click` |
| `MobileBadge` | 状态徽章 | `tone`（neutral / success / danger / warning / accent / info） |
| `MobileStatCard` | 统计卡（标签 + 数字 + 提示） | `label`、`value`、`hint`、`tone`、`clickable`、`@click`、`#hint`、`#extra`（底部细分行） |
| `MobileSearchInput` | 搜索框（带清除按钮） | `v-model`、`placeholder`、`@input`、`@clear` |
| `MobileSectionTitle` | 区块标题 + 右侧操作 | `title`、`#right` |
| `MobileEmpty` | 空状态 | `text` |
| `MobileDetailSheet` | 全屏详情壳：返回、右滑返回、头部操作、固定底栏 | `open`、`title`、`body-class`、`@close`、`#actions`、`#footer` |

## 7. 页面结构约定

- 顶部固定区：`sticky top-0 z-10 flex flex-col gap-3 border-b border-line bg-surface-raised/90 px-4 pt-6 pb-3 backdrop-blur-xl`，第一个子元素固定是 `MobilePageHeader`；`MobilePageHeader` 统一 `min-h-10`（40px）并垂直居中，与 40px 图标按钮同高，各页标题栏高度保持一致。
- 列表：`px-4 mt-4 space-y-3`；卡片：`rounded-xl border border-line bg-surface p-3 shadow-sm`。
- 详情：统一用 `MobileDetailSheet`；头部图标操作放 `#actions`，底部固定操作放 `#footer`（壳已处理上边框和安全区）。
- 空状态用 `MobileEmpty`；列表到底用 `ListEndHint`。

## 8. 迁移状态

- 已迁移：Ventas（`MobileOrderHistoryView.vue`）、Clientes（`MobileClientsView.vue`）、Inventario（`MobileProductsView.vue`）、Inicio（`MobileDashboardView` + `MobileReportsView`）、Mi Perfil（`MobileSettingsView.vue`）/ `MobilePaymentSheet.vue`
- 待迁移：无；新增移动端页面/弹层统一复用 `frontend/src/mobile/ui/` 组件