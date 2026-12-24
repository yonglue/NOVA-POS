# 前端规范

最后核对：2026-12-23（对照 `frontend/src/`）

## 1. 技术栈与目录

- Vue 3 `<script setup>` + Vite + Tailwind CSS v4 + reka-ui
- 图标：`lucide-vue-next`，必须显式 import
- 图表：ECharts
- 状态：`ref` / `computed` / composables；没有 Pinia
- 核心目录：
  - `components/ui/`：基础组件
  - `components/pos/`：POS 子组件
  - `components/parts/`：商品表单/表格/图片
  - `components/procurement/`：采购
  - `mobile/`：移动端视图
  - `composables/`：鉴权、权限、金额、打印、离线、通知
  - `utils/`：日期、金额、价格、API、搜索、条码
  - `locales/phrasebook.js`：zh/en 短语表

### 1.1 懒加载与请求竞态

- 桌面端重型子视图按需懒加载：`defineAsyncComponent(() => import("./Xxx.vue"))`。已接入：`PayrollView`（档案 / 预支 / 福利 / 结算 / 员工 / 概念 / 参数子视图与付款、付款历史、工资单弹层）、`BackupView`（`UsersView` / `DeviceManagerView` / `FiscalBindingsCard` / `FiscalReportHistory`）、`ProductInventoryView`（`PartsView` / `InventoryAuditView` / `InventoryHistoryView` / `InventoryStockLedger` / `TransactionsView` / `PriceAdjustView` / `ConfiguracionView` / `BulkCreateProductsModal`）。
- 首屏默认视图、`ConfirmDialog` 等轻量公共组件保持同步 `import`，不要懒加载；被 `v-if` 控制的异步弹层必须同时在组件上写 `v-if`（如 `PayrollView` 的付款 / 付款历史 / 工资单弹层），未打开时不挂载，避免隐藏状态下被提前拉取。
- 移动端只保留首屏 `MobileDashboardView` 同步导入；其余 Tab（`MobileProductsView` / `MobileOrderHistoryView` / `MobileClientsView` / `MobileSettingsView`）与 `MobileOfflineSheet` 在 `MobileLayout` 里用 `defineAsyncComponent`。
- 可能并发重入的加载函数必须加请求序号防竞态（`MobileDashboardView` 的 `loadRecentPayments` / `loadRecentOrders` / `loadHeader`）：`const seq = ++paymentsRequestSeq`，`await` 返回后 `if (seq !== paymentsRequestSeq) return;`，错误分支同样丢弃过期响应，`loading = false` 只在序号匹配时赋值，避免慢请求覆盖新结果或错关加载态。

## 2. UI Token

只用语义类，不写死颜色：

| 用途 | 类 |
|---|---|
| 页面底 | `bg-page` |
| 卡片/输入框 | `bg-surface` |
| 浮层/下拉 | `bg-surface-raised` |
| 主文字 | `text-primary` |
| 次文字 | `text-secondary` / `text-muted` |
| 淡文字 | `text-faint` |
| 边框 | `border-line` / `border-line-strong` |
| 主色 | `bg-accent` / `text-accent` / `bg-accent/10` |
| 状态底色（危险/成功/警告/主色） | `bg-danger/10` / `bg-success/10` / `bg-warning/10` / `bg-accent/10` |

状态底色的唯一写法是**半透明叠加** `bg-{token}/10`（更弱的底纹用 `/5`）：

- 它直接复用 `--color-{token}`，亮色/暗色主题自动跟随，不需要第二套十六进制。
- **禁止 `bg-{token}-soft`**：`style.css` 没有定义任何 `-soft` 底色，写了也不会生成 CSS，等于没有底色。`ui-check` 的 `undef-soft-token` 规则会拦。
- 唯一例外是 `wholesale-soft`：它在 `@theme` 的亮色与暗色两套里都真实定义，可以继续用。

禁止：

- `bg-white`、`text-black`、`bg-gray-*`、`dark:*`
- `bg-accent-soft` / `bg-success-soft` / `bg-warning-soft` / `bg-danger-soft` / `bg-info-soft`（未定义，见上）
- 在业务组件里新造颜色变量

金额颜色例外：收入 `text-green-600`、支出 `text-red-600`、净利 `text-foreground`。状态色允许半透明叠加，如 `bg-accent text-white`。

## 3. 组件

优先复用：

- `AppButton` / `ActionButton`
- `BaseInput` / `BaseSelect`
- `BaseSearchInput`
- `BaseModal` / `DialogShell`
- `BaseTable`
- `BaseDateRange`
- `StatusBadge`
- `FormSection`
- `ConfirmDialog`
- `GlobalToast`

新组件放对应目录，不要在业务页面里重复写按钮、输入框、弹层结构。

### 3.1 弹层

- 居中弹窗走 `DialogShell`：遮罩 `z-[200]`、面板 `z-[201]`
- 详情/编辑统一用 `BaseModal` 或 `DialogShell`；不再新增右侧抽屉（`SideDrawer` 已删除）
- 表单分组用 `FormSection`，不要重复写 section 标题和边框
- 日期等 Teleport 浮动层必须高于父弹窗：`BaseDateRange` 默认 `panelZ = 1000`
- 自定义 Teleport 面板要带 `data-erp-floating-layer`，否则父 `DialogContent` 的 Reka UI 外部点击会把它当成“弹窗外”，导致点日期面板 `X` 时连父弹窗一起关闭
- 禁止在页面里直接写 `fixed inset-0 z-*` 造第二套遮罩

### 3.2 详情型页面用右侧常驻面板

`Usuarios`（原 `Personal`，现为 `Sistema` 页签）用「左列表 + 右详情面板」：选中行在右侧常驻展示账号详情，新建/编辑也在该面板内完成。

- 详情与编辑不再使用已删除的 `SideDrawer`；主数据页面用右栏常驻面板，轻量详情/编辑用 `DialogShell` 居中弹窗。
- 右栏 `lg:sticky lg:top-4`，固定高度：独立页 `lg:h-[calc(100vh-14rem)]`，作为页签嵌入时传 `embedded` 改为 `lg:h-[calc(100vh-18rem)]`（多一排页签栏）；内容区 `flex-1 min-h-0 overflow-y-auto`，页脚按钮 `shrink-0` 常驻。
- 关键 testid：`user-detail-panel`、`user-row-{id}`、`user-create-btn`、`user-edit-btn`、`user-delete-btn`、`user-save-btn`。
- 同类「主数据 + 账号/档案详情」页面优先复用这一结构。

### 3.3 配置型页签统一两栏

`Sistema` 下的配置型页签统一左操作、右快速指南：`Empresa` / `Tasas BCV` / `Respaldos` / `Exportación` / `Dispositivos` / `Terminal Fiscal` / `Impresora` / `Seguridad` / `Versión`，外层 `grid grid-cols-1 items-start gap-4 xl:grid-cols-[minmax(0,1fr)_340px]`，左栏配置卡，右栏说明卡。`Usuarios` 沿用 3.2 的左列表 + 右详情，不再套第二层指南。页签顺序与可见性以 `BackupView.vue` 的 `tabs` 计算属性为准；新增配置页签按此结构落地。

## 4. 日期与金额

- 显示时区固定 `America/Caracas`；用 `utils/date.js`
- 传给后端日期始终 `YYYY-MM-DD`
- 金额用 `utils/money.js`：显示 `formatMoney()` / `formatBs()` / `formatBsAmount()` / `formatPercent()` / `formatNumber()` / `formatCompactMoney()`；金额输入解析 `parseMoneyInput()`
- `formatMoney()` 自带 `$`、`formatBs*()` 自带 `Bs.`，模板里不要再拼符号；表格/标签已声明币种时用 `{ withSymbol: false }` 取裸数字（见收银关账、POS 班次右栏）
- 金额输入框一律 `type="text"` + `inputmode="decimal"` + `parseMoneyInput()`，不用 `type="number"`（委内瑞拉写法 `1.234,56` 在 number 里打不进去，小数分隔符也跟随系统语言）
- 百分比走 `formatPercent()`，不要手写 `toFixed(1) + "%"`；西语应为 `0,0%`
- 时间戳显示按语言 `toLocaleDateString` / `toLocaleTimeString`（`es-VE` / `en-US` / `zh-CN`），不要把后端 ISO 串直接渲染
- 输入允许 `1+2*3`：`BaseInput` 的 `:allow-calc="true"`
- 前端中间态保留 4 位小数，提交前截断；后端负责最终 2 位
- 不要用 `parseFloat` 直接算账；不要手写 `toFixed(2)` 散落各页

## 5. 国际化

- 默认西班牙语；`useI18n()` 的 `t` 是页面主文案，`$tv("Texto")` 是短语表
- 新增硬编码西语：必须在 `locales/phrasebook.js` 增加 zh/en 映射
- 新增文案不要放 `App.vue` 全局字典，除非全站共用
- 枚举值、权限码、API 过滤词、数据库字段一律不进 i18n
- 西语口径按**委内瑞拉**（es-VE），不是通用西语或西班牙用法：用 `cajero`（不是 `operador`）、`conteo`（不是 `contado`）、`pedido`（不是 `orden`）、`stock bajo`（不是 `bajo stock`）
- 人称统一 `usted`（`Escanee`、`Indique`、`Suba`、`Complete`），不要 `tú` 命令式
- 句首只大写第一个词：`Detalle de productos`、`Ajustes de cantidad`；SQL 码值、缩写、专名保持原样
- 组件里直接读 raw `t.xxx`（`translations` 原字典）时**不走** `localize()`，源串本身必须写成地道西语
- `phrasebook.js` 每条都要三语齐（`zh` + `en`，`es` 仅在需要覆盖 key 时写）；只写 `es` 会让中英文回退成西语
- 用户可见的动作码不要漏出原始值：新增审计动作要在 `AuditLogsView` 的动作字典里补 zh/en/es

### 5.1 当前 POS 命名

| 位置 | 文案 |
|---|---|
| 侧边栏 / 首页入口 | `Facturación` |
| POS 页面标题 | `Detal` |
| POS 退出按钮 | `Salir de Detal` |
| POS 批发按钮 | `Mayor` |
| 批发退出确认 | `¿Salir de Mayor?` |
| 客户类型显示 | `Normal`（内部 `Regular`）/ `Mayorista` |

内部值不要改：`Regular`、`Mayorista` 是后端定价/客户数据依赖；`Especial/Taller` 仅历史兼容，不要在 UI 新增。`taller_price`、`oem` 是历史字段名。

## 6. 表格与分页

- 统一 `BaseTable`；列定义里 `headerClass` / `cellClass`
- 嵌在已有一层卡片里的表格用 `embedded`（自动关掉自身边框/圆角/阴影），不要手写 `border-0 shadow-none rounded-none flex-1` 抵消类
- `sticky-first-column` 固定的是第一列：第一列必须是身份列（客户名 / 商品名 / 供应商名），编码列放第二列；不要靠 `table-fixed` 挤压列宽，用 `min-width="min-w-[900px]"` 让窄屏横向滚动
- 数字列右对齐、等宽字体、`tabular-nums`
- 操作列固定在右侧，图标按钮加 `aria-label`
- 分页请求用 `page` / `page_size` / `q`；不要前端全量过滤大表
- 空状态用统一 `EmptyState`，不要各页写不同文案

## 7. 权限与敏感数据

- 页面级：`usePermissions().hasPermission("...")`
- 菜单：`frontend/src/plugins/registry.js` 的 `DESKTOP_TAB_GROUPS` / `MOBILE_TAB_GROUPS`
- 成本和利润：`data:cost_view` / `data:profit_view` 同时控制桌面和移动端字段显示
- 前端隐藏不是安全边界；后端序列化层必须同样裁剪

## 8. 日期筛选与 `BaseDateRange`

当前行为（2026-11-21 已验收）：

- 点击触发器打开日期面板
- 点击面板外部：`document` capture `pointerdown` 关闭日期面板
- 按 `Esc`：`window` capture `keydown` 关闭日期面板，并阻止同一次 Esc 继续关闭父弹窗
- 点面板右上角 `X`：只关闭日期面板，父弹窗保留
- 点父弹窗里的退出/返回按钮：日期面板关闭，按钮动作继续执行
- 日期面板 `panelZ=1000`，高于 `DialogShell` 的 200/201
- Teleport 外层 `pointer-events-none`，面板 `pointer-events-auto`

修改这个组件后必须验证三条路径：`X`、`Esc`、点外部；并且至少在一个真实 `BaseModal` 里验证，不能只看独立页面。

## 9. POS 表单

- 新商品：`PartEditForm.vue` 允许填写初始库存，提交后生成 `IN` 流水（`Se registra como carga inicial (IN).`）
- 编辑商品：库存只读，调整走“库存变动”/盘点，不直接改 `Product.stock`
- 负库存、负价格、低于成本价都必须由后端拒绝；前端只做提示
- POS 收款面板五个渠道：`cardPos`、`biopago`、`pagoMovil`、`cashBs`、`cashUsd`；与 `useShiftCount.js` 的 `SHIFT_CHANNELS` 同序，关账点钞也按这五个
- 客户回款弹窗 `ClientRepayModal` 七个渠道：上面五个 + `TRANSFER_BS`、`ZELLE`；后端 `payment_splits` 另接受 `USDT`（共八键）
- 渠道字符串（`payment_method` 与 `splits[].method`）只有一套规范值：`CASH_USD` / `CASH_BS` / `PAGO_MOVIL` / `CARD_POS` / `BIOPAGO` / `TRANSFER_BS` / `ZELLE` / `USDT`；单笔与混合支付必须同源，经 `ClientRepayModal` 的 `normalizeChannel()` 出站。币种由 `currency` 字段表达，不靠 method 后缀区分
- 金额变化默认把整单写入 `cardPos`，用户可再拆分
- 赊账必须有客户；额度/到期日由后端校验和计算

### 9.1 Detal / Mayor 模式辨识

- 两种模式的 `artículos` 摘要直接在 `PosGridFooter.vue` 内联：固定 `text-[11px]`、`font-black`、`tabular-nums`，只允许模式色不同；禁止各页各写一套字号和高度。
- 顶栏必须有常驻模式徽标：当前模式用浅色底，可切换模式用实心按钮。规则是“浅色 = 当前，实心 = 可切换”，不能只靠页面标题区分。
- Detal 用蓝色；Mayor 用独立 `wholesale` token（琥珀色），不得复用 `warning`，避免“批发模式”被误读成“警告”。
- 预览区必须显式写 `Precio al detal` / `Precio al mayor`，并显示当前选中行单价；不能只给总额，让操作员猜适用价格层级。
- Detal 有商品时切 Mayor 必须二次确认，说明 Detal 购物车保留、批发订单单独处理；禁止静默清空或混用购物车。
- Mayor CTA 固定为 `Confirmar pedido a crédito`；Detal 固定为 `Cobrar y facturar`。
- 模式级规则应放在对应控件旁，不再额外堆一条横贯屏幕的提示条占用操作区高度。
- 文案括号只用于币种、单位、税率、技术缩写或必要状态（如 `USD`、`Bs.`、`%`、`RIF`、`FIFO`、`A4`）；不得写纯别名解释（如 `Fiado`、`Distribuidor`、`Minorista`）。
- 关键 testid：`pos-footer-article-count`、`pos-mode-indicator`、`pos-preview-price-mode`、`pos-open-checkout`。

## 10. 移动端

- 底部 tab：`Inicio`、`Productos`、`Compras`、`Pedidos`、`Clientes`
- `Mi Perfil` 只做头像入口，不占底部主 tab
- 移动端权限与桌面共用 `usePermissions`
- 移动端隐藏成本/利润字段同样依赖 `data:cost_view` / `data:profit_view`
- 触控目标至少 44px；不要只靠 hover

## 11. 打印

- 80mm 小票：`utils/print/receipt.js::renderThermalHtml()`；`usePosPrint` 优先走本地 `print-agent`（`ws://127.0.0.1:8899`，`PRINT_ENABLED=true`）静默打印，代理不可用时降级 `window.print()`
- A4：后端 `app/services/doc_pdf.py` 出 PDF，前端只预览/打印/下载，不自绘
- **默认出纸按模式区分**：`Facturación`（`fiscalCheckout=true`）结账只出税控票，历史提示到 `Facturas emitidas` 用 `Reimprimir`；`Presupuestos` 下 Detal 结账默认只出 80mm，Mayor 结账默认只出 A4。两边的历史都保留 80mm + A4 两种补发入口。`PosHistoryModal` 用 `fiscalCheckout` 切换，不得按 `mode` 砍掉入口。
- A4 统一走 `utils/print/orderA4.js::printOrPreviewOrderA4()`；本地 agent 的 `pdfPrinterReady=true` 时优先静默打印 PDF，否则桌面壳隐藏 iframe、浏览器预开窗口或下载 PDF。`previewOnly` 只预览，组件不要重复实现。
- 关键 testid：`pos-preview-thermal-btn`、`pos-reprint-thermal-btn`、`pos-preview-a4-btn`、`pos-reprint-a4-btn`、`pos-thermal-preview-modal`、`pos-wholesale-view`
- 不要另起第二套打印代理或后端打印端点调用；统一走 `usePrintAgent` / `usePosPrint`
- 浏览器打印降级用隐藏 iframe，`contentWindow.focus()` 会抢走 activeElement；打印后必须把焦点还给页面，否则全局快捷键（F1/F2/F3…）全部失效，直到用户点一下页面。改 `usePosPrint.printHtml` 时不要删掉 `restorePageFocus`。

## 12. 测试与验收

```bash
cd frontend
npm run ui:check   # 静态 UI 自查；历史手写 toFixed 告警会让它返回非 0，目标是“不新增”
npm run build      # 必须过
```

- 交互改动加 `data-testid`，E2E 不依赖样式类名
- 日期/弹层改动至少做一次真实浏览器验证
- 构建通过不等于视觉正确；关键页面要截图或人工看一次

## 13. 禁止事项

- 不提交 `console.log` 调试残留
- 不在 `v-for` 里用 `v-if` 做重逻辑
- 不把业务计算塞进模板表达式
- 不新造全局事件总线；已有 `window` 事件要先搜再改
- 不为了“看起来统一”批量替换所有 `Facturación`：菜单入口保留 `Facturación`，POS 页面才叫 `Detal`

## 14. 变更记录

- 2026-10-XX：UI 主干重构、Token 化
- 2026-11-18：文档和测试收口
- 2026-11-21：日期弹层层级与关闭行为修复；`Detal` / `Mayor` 显示命名；首页入口恢复 `Facturación`；新增 `data-erp-floating-layer` 约定；新增 9.1 Detal / Mayor 模式辨识规则（共享摘要、模式徽标、价格标签、切模确认）
- 2026-12-03：客户页合并收款流水为三页签（`Clientes` / `Saldos` / `Cobros`），侧栏移除独立 `Cobros` 入口；§4 改写金额/日期规范（`format*` 系列、`parseMoneyInput`、禁止 `type=number` 收金额）；§5 补 es-VE 用词、`usted` 口径与句首小写规则
- 2026-12-04：状态底色统一为 `bg-{token}/10`；删除 `-soft` 写法并加 `undef-soft-token` 检查规则，`wholesale-soft` 例外；`Terminal fiscal` 页签改为左操作 / 右说明两栏；新增 §3.3，`Sistema` 配置型页签统一两栏。
- 2026-12-23：新增 §1.1 懒加载与请求竞态（桌面重型子视图 / 移动端 Tab 按需加载、异步弹层 `v-if`、请求序号防竞态）；最后核对日期更新为 2026-12-23。
