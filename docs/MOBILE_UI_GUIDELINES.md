# 移动端 UI 规范

最后核对：2026-12-23 · 适用于 `frontend/src/mobile/`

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
| 顶部页头固定高度 | 由内容决定（约 69px，`pt-4 + min-h-10 + pb-3 + border`）；汇总横幅最小高度 76px，紧凑单行变体（`compact`）最小高度 48px（`MobileSummaryBanner`） |
| 底部固定栏 | `pb-[calc(12px+env(safe-area-inset-bottom))]` |

## 3. 字号与字重

| 用途 | 写法 |
|---|---|
| 页标题 | `text-lg font-bold` + 18px 图标 `text-accent` |
| 副标题 / 店名 | `text-[11px] font-bold text-muted` |
| 区块标题 | `text-[13px] font-black tracking-wide text-primary` |
| 卡片小标签 | `text-[10px] font-bold uppercase tracking-wider` |
| 主数字 | `font-mono font-black tabular-nums`：首屏 hero `text-[32px]`、汇总横幅主值 `text-2xl`（紧凑单行 `text-xl`）、卡片 `text-xl`、列表 `text-lg`、次级 `text-sm` |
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
| `MobileButton` | 按钮：主操作 / 描边 / 危险 / 成功淡底 / 相机浮层 / 文字；`stacked` 为图标上、文字下的快捷方块 | `variant`（primary / secondary / danger / success / overlay / ghost）、`size`（md / sm）、`block`、`stacked`、`disabled` |
| `MobileIconButton` | 40×40 图标按钮，也可以当链接 | `tag`（button / a）、`aria-label` 必填、`tone`（plain / accent / success / solid / overlay）、`disabled` |
| `MobileSegment` | 互斥状态筛选（订单状态、库存状态、客户状态） | `v-model`、`options: [{ key, label, tone, count }]`、`stacked`（窄屏/长标签时数量换行到标签下方） |
| `MobileChip` | 非互斥筛选 / 周期预设等轻量胶囊；互斥状态筛选不要再用它 | `active`、`tone`（default / warning / danger）、`block`、默认插槽、`@click` |
| `MobileSummaryBanner` | 各页顶部汇总横幅（统一高度、内边距、圆角和主数字字号） | `tone`（hero / danger / success）、`showMeta`、`compact`（紧凑单行，标签与主值同行，主值 `text-xl`）、默认插槽主指标、`#meta` 右侧分栏 |
| `MobileBottomSheet` | 底部弹层（回款面板、收款历史等）：遮罩、标题、关闭按钮、返回键、滚动锁、安全区 | `open`、`title`、`aria-label`、`panel-class`、`body-class`、`close-disabled`、`#subtitle`、`#footer`、`@close` |
| `MobileBadge` | 状态徽章 | `tone`（neutral / success / danger / warning / accent / info） |
| `MobileStatCard` | 统计卡（标签 + 数字 + 提示） | `label`、`value`、`hint`、`tone`、`clickable`、`@click`、`#hint`、`#extra`（底部细分行） |
| `MobileSearchInput` | 搜索框（带清除按钮；可选 `#trailing` 插槽放搜索框内右侧操作） | `v-model`、`placeholder`、`input-id`、`@input`、`@clear`、`#trailing` |
| `MobileSectionTitle` | 区块标题 + 右侧操作 | `title`、`#right` |
| `MobileEmpty` | 空状态 | `text` |
| `MobileDetailSheet` | 全屏详情壳：返回、右滑返回、头部操作、固定底栏；`immersive` 隐藏顶栏并铺满视口 | `open`、`title`、`body-class`、`immersive`、`@close`、`#actions`、`#footer` |
| `MobileExportSheet` | 导出底部弹层：范围、文件语言、格式 | `open`、`defaultLang`、`defaultFormat`、`allowedFormats`、`showScope`、`scopeOptions`、`defaultScope`、`@cancel`、`@confirm` |

## 7. 页面结构约定

- 顶栏走「布局级固定槽位」，页面不再自己写 `sticky`：`MobileLayout` 在离线条和滚动区之间放了 `#mobile-header-slot`（`shrink-0`，不在滚动容器内），页面用
  `<Teleport defer :to="headerTarget" :disabled="headerTeleportDisabled">` 把 `<header class="flex flex-col gap-3 border-b border-line bg-surface-raised px-4 pb-3 pt-4">` 送进槽位。目标解析用 `defer`，否则首帧挂载时槽位还没进 document。
- 组合式函数 `ui/useMobileHeaderSlot.js` 已封装 `target` / `disabled` / `visible`：内部用 `onActivated` / `onDeactivated` 控制可见性，解决 KeepAlive 切页时槽位里残留上一页顶栏。新页面直接 `const { target: headerTarget, disabled: headerTeleportDisabled } = useMobileHeaderSlot();` 即可。
- 槽位是布局层的固定层，页面内容永远从它下面开始滚动，所以**不要再给页面头部或容器加 `sticky` / `top-[69px]` 之类的偏移**；页面内需要跟着滚的二级吸顶（如首页「流水」标题）用 `sticky top-0`，它会自然吸在槽位下沿。
- `MobilePageHeader` 统一 `min-h-10`（40px）并垂直居中，与 40px 图标按钮同高，各页标题栏高度保持一致。顶栏不要用 `backdrop-blur`，真机滚动时每帧重算模糊会明显掉帧，用不透明背景即可。
- Tab 页由 `KeepAlive` 保留，切回页面时不要无条件重置列表：30 秒内直接复用现有列表和滚动位置；超时静默刷新只拉第一页并与已加载的后续页按 id 合并（保持条数和滚动位置），不要用第一页 20 条覆盖已加载的 60/80 条。
- 长列表不要用 `content-visibility: auto` / `contain` 做“优化”：iOS Safari 的离屏渲染实现不完整，滚动/切回页面时反而容易掉帧，已回退。
- 页面顶部汇总统一用 `MobileSummaryBanner`：首页、订单、报表用 `hero`，客户用 `danger`，库存用 `success`；主指标放默认插槽，右侧辅助指标放 `#meta`。只有一个主指标（如库存价值，商品计数已在下方筛选）时用 `compact` 单行并关闭 `showMeta`，不要把同一计数重复放进 `#meta`。
- 互斥状态筛选用 `MobileSegment`（订单、库存、客户保持同一视觉）；时间预设、非互斥筛选继续用 `MobileChip`。
- 弹层统一用 `MobileBottomSheet`（底部）或 `MobileDetailSheet`（全屏）；不要手写 `Teleport` + 固定 `z-[9999]`。
- 详情返回不做整屏滑出动画：`MobileDetailSheet` 的返回按钮、系统返回、右滑超阈值都立即 `emit close`，避免 iPhone 上满屏 fixed 图层 transform + 阴影掉帧以及定时器与动画不同步造成的卡顿。`MobileBottomSheet` 只允许遮罩淡入淡出、面板自身 translateY，不要对全屏 fixed 根节点写 `transition: all`。
- 层级统一用 `style.css` 中的 `--mobile-z-*` 变量：底部导航 40 < 快捷菜单遮罩 41 < FAB 42 < 快捷菜单 43 < 详情壳 100 < 底部弹层 120 < 图片放大 180 < 确认框 200。
- 列表：`px-4 mt-4 space-y-3`；卡片：`rounded-xl border border-line bg-surface p-3 shadow-sm`。列表间距由 `space-y-3` 统一控制，卡片自身不再追加 `mb-*`。
- 库存页信息层级：从左到右、从上到下固定为「紧凑库存价值 → 状态筛选 → 搜索 + 扫码 → 快捷操作一行 → 商品列表」；顶部只保留 69px 标题栏吸顶，价值卡、筛选、搜索和快捷操作全部随内容滚动。
- 库存页快捷操作只保留一行四个等宽方块「流水 / 盘点 / 调价 / 更多」（`MobileButton stacked`，图标在上、文字在下，西语长词最多两行）；分类、单位、批量新建、标签、导出、已归档按「商品设置 / 批量与打印 / 数据与归档」分组收进 `MobileInventoryMoreSheet`，无权限的入口直接隐藏，不保留死按钮。顶栏只放新建商品 `+`。
- 库存商品卡保持三段信息：首行编码（非 GENERAL 品牌才显示高亮徽章）+ 右侧语义色库存；第二行加粗商品名；第三行 `标签 + 金额` 的内联价格。不要给库存数字再加内嵌边框盒，卡内不加分隔线；低库存用 `warning`，售罄用 `danger`，正常用 `success`。
- 详情：统一用 `MobileDetailSheet`；头部图标操作放 `#actions`，底部固定操作放 `#footer`（壳已处理上边框和安全区）。
- 商品详情底栏：有入库/出库/盘点权限时第一行放三个库存作业按钮；有 `parts:manage` 时最下方放「Eliminar（danger 红）+ Editar（primary 深色主按钮）」，头部只保留标签打印图标。删除沿用后端规则：有库存先拦截并提示归零；有历史流水/销售则自动归档，无历史才物理删除；离线禁止删除。
- 库存流水页（`MobileInventoryHistorySheet`）：右上角导出按钮需 `transactions:history` + `data:cost_view`，用 `MobileExportSheet` 按当前周期/类型/搜索条件导出 xlsx/csv/pdf；仅手工入库/出库（`batch_no` 为空或 `MANUAL-` 开头且来源不是系统前缀）且具备 `parts:stock_adjust` 时在卡片底部显示红色「Anular」，确认后调用 `DELETE /api/transactions/{id}` 生成反向流水并刷新列表；离线禁止导出和作废。
- 期初库存更正：商品详情库存卡在具备 `parts:stock_adjust` 时显示文字入口「Corregir carga inicial」，打开 `MobileInitialStockCorrectionSheet`；先读 `/api/products/{id}/initial-stock`（无期初记录或已归档直接提示），再填新期初数量（整数/小数受商品基础单位控制）与必填原因；实时展示差额，提交 `/api/products/{id}/initial-stock/correction` 带 `request_id`，成功后更新详情库存、列表与统计并提示旧→新数量；离线禁止打开和提交。
- 商品详情成本与毛利：`data:cost_view` 显示成本卡（warning 色）和「Margen」毛利率标签（需同时有 `data:profit_view` 且成本 > 0，按 `grossMarginPct` 计算）；`data:profit_view` 显示「Ganancia」单件毛利（`profit_usd`，负值 danger）和「Margen s/ costo」成本加成率（`profit_margin_pct`）；常规价与三档特价均显示各自毛利率，成本或权限缺失时隐藏百分比，不得用 0 成本推算。
- 空状态用 `MobileEmpty`；列表到底用 `ListEndHint`。
- 催收工作台（`MobileCollectionsSheet`）：首页「Por cobrar」卡进入，用 `MobileDetailSheet` 全屏壳，数据取 `GET /api/clients/collections`（金额以 `Client.debt` 为准，逾期天数/到期日来自应收账龄）。顶部 `MobileSummaryBanner` 有逾期时用 `danger` 显示逾期额，没有逾期时用 `hero` 显示总欠款（不要用红底配 $0,00）；筛选固定为「Todas / Vencidas / Por vencer」三项 `MobileSegment`；卡片右侧是欠款额，底部三个动作靠右：WhatsApp 催收链接（无电话或离线时禁用并在卡片下方说明）、WeChat（微信没有带号码+预填文案的官方链接，只做「复制文案 + 隐藏 iframe 唤起 weixin://」，复制成功后 toast 提示，无电话客户也可用）、「Cobrar」（复用 `MobilePaymentSheet`，保存后刷新列表与首页汇总）。点卡片主体打开 `MobileClientStatementSheet` 看对账单。
- 库存列表批量删除：`parts:manage` 在「更多 → 批量与打印」显示「Seleccionar productos」进入多选模式；进入后隐藏库存价值、筛选、搜索和快捷入口，顶栏改为「Seleccionar」+ 全选/取消，下方选择栏显示已选数量与红色 `Eliminar (n)` 按钮；卡片左侧显示复选框并高亮选中项，点按卡片切换选中而不打开详情。确认框说明将跳过有库存商品；提交按顺序逐个调用 `DELETE /api/products/{id}`（与 PC 一致），统计物理删除/自动归档/失败数量并提示，完成后退出多选并刷新列表；离线禁止批量删除。

## 8. 迁移状态

- 已迁移：Ventas（`MobileOrderHistoryView.vue`）、Clientes（`MobileClientsView.vue`）、Inventario（`MobileProductsView.vue`）、Inicio（`MobileDashboardView` + `MobileReportsView`）、Mi Perfil（`MobileSettingsView.vue`）/ `MobilePaymentSheet.vue` / `MobileClientStatementSheet.vue`
- 库存单位展示统一用 `utils/packaging.js` 的 `formatStockUnit(unit, qty)` / `formatStockBreakdown(part)`，西语/英语按数量自动单复数。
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
