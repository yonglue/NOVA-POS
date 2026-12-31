# 移动端 UI 规范

最后核对：2026-12-30 · 适用于 `frontend/src/mobile/`

目标：移动端 5 个页面（Inicio / Inventario / Ventas / Clientes / Mi Perfil）共用同一套尺寸、字号、颜色和组件，不再各页手写一套样式。

## 1. 原则

- 一个页面只突出一个主数字；首屏先给“最重要的数字 + 下一步操作”。
- 颜色只用语义 token（同 `docs/FRONTEND_GUIDELINES.md`），不写死颜色、不加 `dark:*`、不造 `-soft`。
- 按钮、分段、筛选胶囊、统计卡、状态徽章、搜索框、详情壳、空状态，一律用 `frontend/src/mobile/ui/` 里的组件，不在页面里手写第二份。

## 2. 尺寸与间距

| 项 | 值 |
|---|---|
| 页面左右边距 | 12px（`px-3`） |
| 区块间距 | 12px（`space-y-3` / `gap-3`）；列表卡片之间 8px（`space-y-2`） |
| 卡片内边距 | 12px（`p-3`）；紧凑卡 10px（`p-2.5`） |
| 卡片圆角 | 12px（`rounded-xl`）；弹层内表单分组卡 16px（`rounded-2xl`） |
| 按钮 / 输入框圆角 | 12px（`rounded-xl`） |
| 弹层顶部圆角 | 24px（`rounded-t-3xl`） |
| 主按钮高度 | 44px（`h-11`）；次要按钮 36px（`h-9`） |
| 图标按钮 | 40×40（`h-10 w-10`），圆形；与周期胶囊同排的辅助操作可 36×36（`!h-9 !w-9`）对齐胶囊高度；导出、报表、刷新、打印等右上角辅助操作统一用 `tone="outline"` 描边白底胶囊 |
| 分段 / 筛选胶囊 | 高度 32–36px；周期预设 36px（`h-9`）、字号 11px，固定使用紧凑本地化文字：中文 `1天 / 7天 / 本月 / 全部 / 自定义`，西语 `1d / 7d / 1m / Todo / Rango`，英语 `1d / 7d / 1m / All / Custom`（完整文案放 `aria-label` / `title`，本月为自然月至今）；等宽弹性列 `flex: 1 1 0; min-width: max-content`，空间足够时铺满整行，不足时才横向滚动且不压缩截断文字 |
| 日期选择 | 预设单行横向滚动；日历格 40×40（`h-10`）；自定义面板固定底部弹层，`Cancelar / Aplicar` 固定在底部不随日历滚动 |
| 顶部页头固定高度 | 由内容决定（约 60px，`pt-2.5 + min-h-10 + pb-2 + border`，不含安全区）；汇总横幅统一固定高度 92px（`MobileSummaryBanner`，所有页面与弹层中的主横幅尺寸一致） |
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
| 辅助说明 | 最小 11px（`text-[11px]`）；全大写小标签可以用 `text-[10px]`；不再使用 `text-[9px]` |
| 输入框 / 下拉 / 文本域 | 移动端路由激活时由 `MobileLayout` 给 `<html>` 挂 `.mobile-client`，`style.css` 统一字号 16px（iOS 聚焦不自动放大）；金额/汇率等刻意大号控件（`text-lg`/`text-xl`/`text-2xl`）保留原字号 |
| 屏幕端字号换算 | `style.css` 的 `@media screen` 会把 `text-[9px]`→10px、`text-[10px]`→11px、`text-[11px]`→12px、`text-xs`→13px；源码写法与视觉值按此换算 |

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
| `MobileButton` | 按钮：主操作 / 描边 / 危险 / 成功淡底 / 相机浮层 / 文字；`stacked` 为图标上、文字下的快捷方块 | `variant`（primary / secondary / danger / success / overlay / ghost）、`size`（md / sm）、`block`、`stacked`、`disabled` |
| `MobileIconButton` | 40×40 图标按钮，也可以当链接 | `tag`（button / a）、`aria-label` 必填、`tone`（plain / outline / accent / success / solid / overlay）；`outline` 为描边白底胶囊，用于导出、报表、刷新、打印等辅助操作、`disabled` |
| `MobileSegment` | 互斥状态筛选（订单状态、库存状态、客户状态） | `v-model`、`options: [{ key, label, tone, count }]`、`stacked`（窄屏/长标签时数量换行到标签下方） |
| `MobileChip` | 非互斥筛选 / 周期预设等轻量胶囊；互斥状态筛选不要再用它 | `active`、`tone`（default / warning / danger）、`block`、默认插槽、`@click` |
| `MobileSummaryBanner` | 各页顶部汇总横幅（统一高度、内边距、圆角和主数字字号） | `tone`（hero / danger / success）、`showMeta`、默认插槽主指标、`#meta` 右侧分栏；固定高度 92px，不提供矮版变体 |
| `MobileBottomSheet` | 底部弹层（回款面板、收款历史等）：遮罩、标题、关闭按钮、返回键、滚动锁、安全区 | `open`、`title`、`aria-label`、`panel-class`、`body-class`、`close-disabled`、`before-close`（返回 false 时拦截关闭并保留返回标记）、`#subtitle`、`#footer`、`@close` |
| `MobileBadge` | 状态徽章 | `tone`（neutral / success / danger / warning / accent / info） |
| `MobileStatCard` | 统计卡（标签 + 数字 + 提示） | `label`、`value`、`hint`、`tone`、`clickable`、`@click`、`#hint`、`#extra`（底部细分行） |
| `MobileSearchInput` | 搜索框（带清除按钮；可选 `#trailing` 插槽放搜索框内右侧操作） | `v-model`、`placeholder`、`input-id`、`@input`、`@clear`、`#trailing` |
| `MobileSectionTitle` | 区块标题 + 右侧操作 | `title`、`#right` |
| `MobileEmpty` | 空状态 | `text` |
| `MobileDetailSheet` | 全屏详情壳：返回、右滑返回、头部操作、固定底栏；`immersive` 隐藏顶栏并铺满视口 | `open`、`title`、`body-class`、`immersive`、`before-close`（返回 false 时拦截关闭并保留返回标记）、`@close`、`#actions`、`#footer` |
| `MobileExportSheet` | 导出底部弹层：范围、文件语言、格式 | `open`、`defaultLang`、`defaultFormat`、`allowedFormats`、`showScope`、`scopeOptions`、`defaultScope`、`@cancel`、`@confirm` |

## 7. 页面结构约定

- 顶栏走「布局级固定槽位」，页面不再自己写 `sticky`：`MobileLayout` 在离线条和滚动区之间放了 `#mobile-header-slot`（`shrink-0`，不在滚动容器内），页面用
  `<Teleport defer :to="headerTarget" :disabled="headerTeleportDisabled">` 把 `<header class="flex flex-col gap-2 border-b border-line bg-surface-raised px-3 pb-2 pt-2.5">` 送进槽位。目标解析用 `defer`，否则首帧挂载时槽位还没进 document。
- 组合式函数 `ui/useMobileHeaderSlot.js` 已封装 `target` / `disabled` / `visible`：内部用 `onActivated` / `onDeactivated` 控制可见性，解决 KeepAlive 切页时槽位里残留上一页顶栏。新页面直接 `const { target: headerTarget, disabled: headerTeleportDisabled } = useMobileHeaderSlot();` 即可。
- 槽位是布局层的固定层，页面内容永远从它下面开始滚动，所以**不要再给页面头部或容器加 `sticky` / `top-[60px]` 之类的偏移**；页面内需要跟着滚的二级吸顶（如首页「流水」标题）用 `sticky top-0`，它会自然吸在槽位下沿。
- `MobilePageHeader` 统一 `min-h-10`（40px）并垂直居中，与 40px 图标按钮同高，各页标题栏高度保持一致。顶栏不要用 `backdrop-blur`，真机滚动时每帧重算模糊会明显掉帧，用不透明背景即可。
- Tab 页由 `KeepAlive` 保留，切回页面时不要无条件重置列表：30 秒内直接复用现有列表和滚动位置；超时静默刷新只拉第一页并与已加载的后续页按 id 合并（保持条数和滚动位置），不要用第一页 20 条覆盖已加载的 60/80 条。
- 长列表不要用 `content-visibility: auto` / `contain` 做“优化”：iOS Safari 的离屏渲染实现不完整，滚动/切回页面时反而容易掉帧，已回退。
- 页面顶部汇总统一用 `MobileSummaryBanner`：首页、订单、报表用 `hero`，客户用 `danger`，库存用 `success`；主指标放默认插槽，右侧辅助指标放 `#meta`；所有页面、弹层中的横幅统一固定高度 92px，不得出现不同高度。没有辅助指标时不放 `#meta`，不要把下方筛选已有的计数重复放进来。
- 滚动位置策略：切换底部 Tab 时保持各 Tab 各自的滚动位置（`MobileLayout` 的 `tabScrollPositions` + KeepAlive）；筛选、搜索、状态、周期等上下文变化时调用 `resetMobileScrollTop()` 立即回到主滚动容器顶部并清除该 Tab 旧位置；再次点击当前已选中的底部 Tab 会平滑回到顶部；点击顶部标题/安全区也可回到顶部。
- 互斥状态筛选用 `MobileSegment`（订单、库存、客户保持同一视觉）；时间预设、非互斥筛选继续用 `MobileChip`。
- 长列表主页面（订单、客户、库存）统一使用「状态筛选 + 搜索」吸顶工具栏：容器类 `sticky top-0 z-10 flex flex-col gap-2 border-b border-line/60 bg-surface-raised px-3 pb-2 pt-2 shadow-xs`，内部为 `MobileSegment`（36px）+ 8px 间距 + `MobileSearchInput`（40px），整体约 101px；摘要横幅、周期选择和库存快捷操作留在工具栏上方/下方随内容滚动；不做“只吸搜索框”；库存多选模式隐藏该工具栏。
- 弹层统一用 `MobileBottomSheet`（底部）或 `MobileDetailSheet`（全屏）；不要手写 `Teleport` + 固定 `z-[9999]`。
- 系统返回与未保存守卫：带表单的弹层必须写 `:before-close="guardClose"` 并单独用 `@close` 处理真正关闭（emit close），不要写 `@close="requestClose"`。`guardClose` 在提交中/未保存时返回 `false`；`MobileBottomSheet` 的按钮关闭、遮罩点击、Esc、边缘右滑和系统返回都会走同一守卫，返回 `false` 时 `overlay.js` 会把消耗的 history 标记补回，弹层与返回键处理保持不变；确认丢弃后再 emit close。
- 详情返回不做整屏滑出动画：`MobileDetailSheet` 的返回按钮、系统返回、右滑超阈值都立即 `emit close`，避免 iPhone 上满屏 fixed 图层 transform + 阴影掉帧以及定时器与动画不同步造成的卡顿。`MobileBottomSheet` 只允许遮罩淡入淡出、面板自身 translateY，不要对全屏 fixed 根节点写 `transition: all`。
- 层级统一用 `style.css` 中的 `--mobile-z-*` 变量：底部导航 40 < 快捷菜单遮罩 41 < FAB 42 < 快捷菜单 43 < 详情壳 100 < 底部弹层 120 < 全局提示 130 < 图片放大 180 < 确认框 200。
- 列表：`px-3 mt-2.5 space-y-2`；卡片：`rounded-xl border border-line bg-surface p-3 shadow-sm`（弹层内表单分组卡用 `rounded-2xl`）。列表间距由 `space-y-2` 统一控制，卡片自身不再追加 `mb-*`。
- 库存页信息层级：从左到右、从上到下固定为「紧凑库存价值 → 状态筛选 + 搜索/扫码（吸顶工具栏） → 快捷操作一行 → 商品列表」；顶部标题栏固定，库存价值卡与快捷操作随内容滚动，状态筛选 + 搜索/扫码固定吸顶。
- 库存页快捷操作只保留一行四个等宽方块「流水 / 盘点 / 调价 / 更多」（`MobileButton stacked`，图标在上、文字在下，西语长词最多两行）；分类、单位、批量新建、标签、导出、已归档按「商品设置 / 批量与打印 / 数据与归档」分组收进 `MobileInventoryMoreSheet`，无权限的入口直接隐藏，不保留死按钮。顶栏只放新建商品 `+`。
- 库存商品卡保持三段信息：首行编码（非 GENERAL 品牌才显示高亮徽章）+ 右侧语义色库存；第二行加粗商品名；第三行 `标签 + 金额` 的内联价格。不要给库存数字再加内嵌边框盒，卡内不加分隔线；低库存用 `warning`，售罄用 `danger`，正常用 `success`。
- 详情：统一用 `MobileDetailSheet`；头部图标操作放 `#actions`，底部固定操作放 `#footer`（壳已处理上边框和安全区）。
- 商品详情底栏：有入库/出库/盘点权限时第一行放三个库存作业按钮；有 `parts:manage` 时最下方放「Eliminar（danger 红）+ Editar（primary 深色主按钮）」，头部只保留标签打印图标。删除沿用后端规则：有库存先拦截并提示归零；有历史流水/销售则自动归档，无历史才物理删除；离线禁止删除。
- 客户详情底栏：第一行保留「Estado de cuenta / Registrar cobro」；有 `clients:manage` 时最下方按商品详情样式放「Eliminar（danger 红）+ Editar（primary 深色主按钮）」。编辑走全屏 `MobileClientEditSheet`，先读 `GET /api/clients/{id}/edit-profile` 完整档案再 `PUT /api/clients/{id}`（字段与校验对齐 PC `ClientFormModal`，避免脱敏数据回写清空电话/地址/备注/RIF）；删除先弹确认框再调用 `DELETE /api/clients/{id}`，沿用后端有欠款/历史订单不可删除规则；离线禁止编辑和删除，保存或删除成功后刷新详情与列表。
- 库存流水页（`MobileInventoryHistorySheet`）：右上角导出按钮需 `transactions:history` + `data:cost_view`，用 `MobileExportSheet` 按当前周期/类型/搜索条件导出 xlsx/csv/pdf；仅手工入库/出库（`batch_no` 为空或 `MANUAL-` 开头且来源不是系统前缀）且具备 `parts:stock_adjust` 时在卡片底部显示红色「Anular」，确认后调用 `DELETE /api/transactions/{id}` 生成反向流水并刷新列表；离线禁止导出和作废。
- 期初库存更正：商品详情库存卡在具备 `parts:stock_adjust` 时显示文字入口「Corregir carga inicial」，打开 `MobileInitialStockCorrectionSheet`；先读 `/api/products/{id}/initial-stock`（无期初记录或已归档直接提示），再填新期初数量（整数/小数受商品基础单位控制）与必填原因；实时展示差额，提交 `/api/products/{id}/initial-stock/correction` 带 `request_id`（同一商品 + 同一数量 + 同一原因的重试必须复用同一个 `request_id`，仅在成功或关闭时清空），成功后更新详情库存、列表与统计并提示旧→新数量；离线禁止打开和提交。
- 商品详情成本与毛利：`data:cost_view` 显示成本卡（warning 色）和「Margen」毛利率标签（需同时有 `data:profit_view` 且成本 > 0，按 `grossMarginPct` 计算）；`data:profit_view` 显示「Ganancia」单件毛利（`profit_usd`，负值 danger）和「Margen s/ costo」成本加成率（`profit_margin_pct`）；常规价与三档特价均显示各自毛利率，成本或权限缺失时隐藏百分比，不得用 0 成本推算。
- 空状态用 `MobileEmpty`；列表到底用 `ListEndHint`，分页列表必须传 `:has-more` / `:loading`，只在没有下一页且不在加载时显示「No hay más :(」。
- 弹层键盘适配：`MobileBottomSheet` / `MobileDetailSheet` / `MobileConfirmDialog` 通过 `overlay.js` 的 `useVisualViewportFrame()` 跟随 visualViewport，键盘弹起时底部按钮保持可见；不要另写第二套 visualViewport 监听。
- 催收工作台（`MobileCollectionsSheet`）：首页「Por cobrar」卡进入，用 `MobileDetailSheet` 全屏壳，数据取 `GET /api/clients/collections`（金额以 `Client.debt` 为准，逾期天数/到期日来自应收账龄）。顶部 `MobileSummaryBanner` 有逾期时用 `danger` 显示逾期额，没有逾期时用 `hero` 显示总欠款（不要用红底配 $0,00）；筛选固定为「Todas / Vencidas / Por vencer」三项 `MobileSegment`；卡片右侧是欠款额，底部三个动作靠右：WhatsApp 催收链接（无电话或离线时禁用并在卡片下方说明）、WeChat（微信没有带号码+预填文案的官方链接，只做「复制文案 + 隐藏 iframe 唤起 weixin://」，复制成功后 toast 提示，无电话客户也可用）、「Cobrar」（复用 `MobilePaymentSheet`，保存后刷新列表与首页汇总）。点卡片主体打开 `MobileClientStatementSheet` 看对账单。
- 库存列表批量删除：`parts:manage` 在「更多 → 批量与打印」显示「Seleccionar productos」进入多选模式；进入后隐藏库存价值、筛选、搜索和快捷入口，顶栏改为「Seleccionar」+ 全选/取消，下方选择栏显示已选数量与红色 `Eliminar (n)` 按钮；卡片左侧显示复选框并高亮选中项，点按卡片切换选中而不打开详情。确认框说明将跳过有库存商品；提交按顺序逐个调用 `DELETE /api/products/{id}`（与 PC 一致），统计物理删除/自动归档/失败数量并提示，完成后退出多选并刷新列表；离线禁止批量删除。
- 报表中心（`MobileReportCenterSheet`）：打开时就请求 `/api/reports/center/{section}/reports` 加载远端目录（失败回退本地 `SECTION_REPORTS`），切换 section 时重置筛选并重新加载目录；下钻（如卖家行 → items）必须保留已有 `operator` 等筛选条件，不调用会清空 `activeFilters` 的 `selectSubreport` 重置；切换报表不使用 `placeholderData` 旧数据，首次加载显示骨架；销售分析行存在 `margin === null` 时显示缺成本警告，overview 在 `summary.cost_incomplete` 或有 `summary.cost_missing_count` 时显示成本不完整警告。行点击与 PC 对齐：卖家行下钻 items，采购行打开 `MobilePurchaseOrderSheet`（`GET /api/purchase-orders/{id}`），往来客户行打开 `MobileClientStatementSheet`，供应商行在具备 `financial:view` 或 `procurement:pay` 时打开 `MobileSupplierUnpaidDocsSheet`（`GET /api/suppliers/aging-report?as_of=`，按 `supplier_id` 匹配），其余行保留通用详情弹层。
- Gastos（`MobileExpensesSheet` + `MobileQuickActions`）：入口只需 `financial:view`（只读用户进入显示列表但隐藏登记/编辑/作废按钮）；写操作需店长角色或 `financial:manage`，且只有在线可用，离线时显示只读提示并禁用写按钮；新增/编辑/作废的离线提示与失败文案分开，作废接口失败使用专用「No se pudo anular el gasto.」；周期切换按请求序号只采用最后一次响应，旧请求晚到不能覆盖新周期；日期统一走 `formatMobileDateOnly(value, currentLang)`。
- 首页与其他 KeepAlive 页面：`onDeactivated` 除清理选中详情外，还要清除 `activateRefreshTimer` 等延迟定时器并置空，避免页面失活后定时器仍在触发刷新。

## 8. 迁移状态

- 已迁移：Ventas（`MobileOrderHistoryView.vue`）、Clientes（`MobileClientsView.vue`）、Inventario（`MobileProductsView.vue`）、Inicio（`MobileDashboardView` + `MobileReportsView`）、Mi Perfil（`MobileSettingsView.vue`）/ `MobilePaymentSheet.vue` / `MobileClientStatementSheet.vue`
- 库存单位展示统一用 `utils/packaging.js` 的 `formatStockUnit(unit, qty)` / `formatStockBreakdown(part)`，西语/英语按数量自动单复数。
- 已迁移补充：移动报表中心及下钻弹层（`MobileReportCenterSheet`、`MobileSupplierUnpaidDocsSheet`、`MobilePurchaseOrderSheet`）、Gastos（`MobileExpensesSheet`、`MobileQuickExpenseSheet`）、退款（`MobileRefundSheet`）。
- 待迁移：无；新增移动端页面/弹层统一复用 `frontend/src/mobile/ui/` 组件
## 9. 离线与扫码库存作业约定

- **只读缓存走统一入口**：移动端 GET 请求使用 `frontend/src/mobile/offline.js` 的 `fetchMobileCached(url, { timeoutMs })`。成功写 IndexedDB 快照（按账号隔离），断网/超时回退最近快照；4xx 不缓存、不回退。写操作不要走快照缓存。快照写入必须异步补写，不能 `await` 后再返回数据——Safari 的 IndexedDB 事务会堵住页面渲染。
- **离线收款队列**：回款提交统一走 `MobilePaymentSheet` 的幂等 `request_id`；网络异常时调用 `queueMobilePayment(payload, { clientName })` 暂存本机，联网后 `flushMobilePayments()` 用同一个 `request_id` 自动补传，防止重复收款。待同步记录在客户详情以 `paymentPending` / `paymentFailed` 徽章展示，可在 `MobileOfflineSheet` 重试或删除。
- **离线状态条**：`MobileLayout` 顶部的 `mobile-offline-bar` 仅在离线、存在待同步收款或同步中显示；点击打开 `MobileOfflineSheet`。不要在单个页面里再写一套离线横幅。
- **Service Worker**：`frontend/public/sw.js` 只缓存应用壳与静态资源，不缓存 `/api/` 响应（避免跨账号数据泄露）；导航请求网络优先、3.5 秒超时回退缓存页面。构建时 `vite.config.js` 生成 `dist/sw-assets.json`（`dist/assets` + `public` 下的词库/图标），SW 安装时按清单预缓存并忽略 `Vary` 头匹配；发版改静态资源后同步更新 `CACHE_VERSION`。启动期版本/会话检查（`/api/system/version`、`/api/auth/me` 等）必须传 `{ silent: true }`，离线打开 PWA 只显示离线状态条，不弹全局红色网络错误。
- **扫码库存作业**：商品查询入口在 `MobileProductsView` 搜索框右侧扫码按钮（扫描后把条码填入搜索并刷新列表；精确命中编码时直接打开商品详情，多条模糊结果留在列表供选择），商品详情底栏「Entrada / Salida / Conteo」进入库存作业（需 `parts:stock_adjust`）。扫码组件统一用 `MobileBarcodeScanner`（`MobileDetailSheet immersive` 全屏沉浸 + `@zxing/browser`）：**相机铺满整个扫码页**，顶部只保留关闭和手电筒；相册按钮与「手动输入」入口悬浮在底部，手动输入面板默认收起，点击后才从底部弹出并自动聚焦输入框（面板打开期间忽略相机识别），关闭面板回到取景。相机异常状态在黑色背景上使用标准卡片展示原因、相册选择与重试；相册尺寸/类型校验与失败提示统一在扫码页内展示。查询页与库存作业共用 `frontend/src/mobile/scanLookup.js` 的 `searchByBarcode`，在线搜索失败或离线时回退 `cached_parts`，无结果时给出明确提示（不再显示笼统的筛选空态）。库存作业的入库/出库/盘点为**连续扫码模式**（`:continuous="isScanContinuous"`），命中后保持相机打开，由顶部悬浮胶囊显示已添加反馈（不再叠加全局 toast）；同一码需离开画面约 500ms（`CAMERA_ABSENCE_RESET_MS`）后才允许再次触发；**非连续模式另有 1.5 秒同码冷却**，避免一次对焦抖出两次结果。未命中或出现多个匹配时关闭扫码层让用户查看结果/选择。码制白名单集中在 `frontend/src/mobile/scanFormats.js`（`SCAN_FORMATS`）：EAN-13 / EAN-8 / UPC-A / UPC-E / CODE-128 / CODE-39 / ITF（外箱 ITF-14）/ QR_CODE / DATA_MATRIX；CODABAR、PDF_417、AZTEC 不开，避免每帧多试格式拖慢解码。
- **接口契约**：入库 `POST /api/inventory/stock-in`；出库 `POST /api/inventory/batch-movements`（`direction: "OUT"` + `reason`）；盘点 `POST /api/inventory/audit`（提交时带 `expected_stock`，有差异必须填原因）。三者都带 `request_id`，提交期间禁用重复点击；盘点草稿按账号保存在本机，提交成功后清除。
- **权限与离线限制**：无 `parts:stock_adjust` 仅显示「Consultar」；离线可查询缓存商品并准备盘点草稿，但提交库存变动需要网络，按钮禁用并在弹层内说明原因。
- **扫码匹配逻辑**：集中在 `frontend/src/mobile/inventoryOps.js`（`normalizeBarcodeValue` 做 NFKC、去控制字符与大写归一，`barcodeEquivalent` 兼容空格/连字符与 UPC-A / EAN-13 前导 0，商品编码 / 内部编码 / 交叉引用精确匹配优先）；`scanLookup.js` 负责在线变体重试与离线回退，页面只做交互，不要复制匹配规则。扫码文本过长或为空时不触发查询。

## 10. 懒加载与请求竞态

- `MobileLayout` 只同步导入首屏 `MobileDashboardView`；其余 Tab（`MobileProductsView` / `MobileOrderHistoryView` / `MobileClientsView` / `MobileSettingsView`）与 `MobileOfflineSheet` 用 `defineAsyncComponent`，减轻弱网首屏包体积。
- 移动端弹层统一走 `ui/asyncSheet.js` 的 `defineMobileAsyncSheet(() => import("./Xxx.vue"))`：延迟 120ms 才显示 `MobileSheetLoading` 轻量加载层（`data-testid="mobile-sheet-loading"`，层级用 `--mobile-z-bottom-sheet`），快网不闪烁、慢网点后不显得没反应。`MobileProductsView` 的库存作业、历史、盘点、编辑、单位、分类、调价、归档、批量新建、标签、扫码与期初更正弹层，以及 `MobileInventoryOps` 的扫码弹层都已接入；新弹层不要再直接写裸 `defineAsyncComponent`。
- 首页 `MobileDashboardView` 的 `loadRecentPayments` / `loadRecentOrders` / `loadHeader` 用请求序号防竞态：`const seq = ++paymentsRequestSeq`，`await` 返回后 `if (seq !== paymentsRequestSeq) return;`，成功与错误分支都丢弃过期响应，`loading = false` 只在序号匹配时赋值，避免慢请求覆盖新数据或提前关掉加载态。
- `MobileExpensesSheet` 的账期列表加载同样用 `loadSeq = ++loadSeq`：请求返回、错误分支与 `finally` 都只在 `seq === loadSeq` 时更新列表/标记和关闭 loading，周期切换时丢弃过期响应。

## 11. 禁止页面缩放

- 移动端（`isMobileLayout()`，桌面安装壳与客显排除）禁止页面级缩放：`frontend/index.html` 的 viewport 设置 `minimum-scale=1.0, maximum-scale=1.0, user-scalable=no`；`main.js` 启动时调用 `mobile/zoomLock.js` 的 `installMobileZoomLock()`，给 `<html>` 挂 `.mobile-zoom-lock`，拦截 Safari 手势和多指触摸，并在窗口尺寸变化或桌面桥就绪后重新同步。
- `style.css` 在 `.mobile-zoom-lock` 下统一 `touch-action: pan-x pan-y` 和 `text-size-adjust: 100%`；保留单指滚动、横向滚动和弹层滑动手势，禁止双指捏合与双击放大。不要给页面根节点写 `touch-action: none`，会连正常滚动一起禁掉。
- 输入框/文本域/下拉/可编辑区在移动端统一 16px，避免 iOS Safari 聚焦自动放大整页；登录页也在禁缩放范围内。
