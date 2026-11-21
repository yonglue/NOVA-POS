# 前端 UI 规范（现行版）

> 本文件取代 `.archive/docs-20261112/FRONTEND_GUIDELINES.md`。
> 所有新增/重构页面的样式决策以本文为准；与本文冲突的历史写法视为技术债，按"迁移清单"逐步清理。

---

## 1. 色彩：只用语义 token

唯一色彩来源：`src/style.css` 的 `@theme` / `.dark` 两块。**改颜色只改这里，不改组件。**

| 用途 | 类名 | 对应 token | 禁止的写法 |
|---|---|---|---|
| 卡片/页面底 | `bg-surface` | `--color-surface` | `bg-white` |
| 次级底（输入框、工具栏） | `bg-surface-raised` | `--color-surface-raised` | `bg-slate-50/100` |
| 更沉（表头、悬浮态） | `bg-surface-muted` | `--color-surface-muted` | `bg-gray-100` |
| 主文字 | `text-primary` | `--color-primary` | `text-slate-900`、`text-black` |
| 次文字 | `text-secondary` | `--color-secondary` | `text-slate-600` |
| 弱化文字 | `text-muted` | `--color-muted` | `text-gray-500` |
| 普通边框 | `border-line` | `--color-line` | `border-slate-200` |
| 强调边框 | `border-line-strong` | `--color-line-strong` | `border-slate-300` |
| 品牌色 | `bg-accent` / `text-accent` | `--color-accent` | `bg-blue-600`、`#1d4ed8` |
| 危险/成功/警告/信息 | `bg-danger` 等 | `--color-*` | `bg-rose-600`（语义色禁止直用调色板） |

### 深色模式规则

- **默认零 `dark:` 变体**：`bg-surface`、`text-primary` 这类 token 类在 `.dark` 下自动切换，写 `dark:bg-xxx` 属于重复劳动，且是历史上暗色错乱的主因。
- **唯一允许的例外**：状态色的半透明叠加（如徽章 `bg-emerald-500/10`）在浅/深两套背景下需要不同透明度，可以成对写 `dark:` 变体（`bg-emerald-500/10 dark:bg-emerald-950/30`），且必须成对出现。
- **绝对禁止**：`dark:bg-white`、`dark:text-black`、以及为 `bg-surface` / `text-primary` / `border-line` 再叠 `dark:` 变体。

**旧调色板在暗色下的处理（style.css 第 5 节）**：存量页面直接用了 `bg-blue-50` / `bg-slate-100` / `text-emerald-700` 这类旧色，暗色下会变成"亮白底 + 深灰字"。这类问题不再逐页打补丁，而是在 CSS 里按色相整族翻译：
- `bg-{色}-50/100/200` → 同色 500 档 12%/18%/26% 半透明叠加（保留语义色，不再是白块）
- `text-{色}-600/700/800` → 同色 300 档；`text-{色}-500` → 400 档
- `slate/gray` 灰阶 → `surface` / `line` token
- 同上，`hover:` 态一并翻译，避免悬停时突然闪出浅色

新增代码仍然**禁止**直用旧调色板，一律走 token；这一层只是给存量兜底，Step 3 迁移完后整块删除。

### 打印 / 小票

小票、条码、标签这类"必须白纸黑字"的区域，加 `receipt-paper` 类（`style.css` 第 5 节），否则暗色模式下会变成深底。

**打印单据只允许两种实现（2026-11-19）**：
1. 80mm 小票：`utils/print/receipt.js` 的 `renderThermalHtml()`，经隐藏 iframe 打印；不得在页面里再拼一套小票 DOM，也不得依赖后端出票（离线要能打）。
2. A4 单据：后端 `app/services/doc_pdf.py` 生成 PDF，前端拉流后开窗打印；不得在前端用 `@media print` 自绘 A4 表格。
金额在小票里走 `utils/money.js`（`formatMoney` / `formatBsAmount`），不要在渲染器里另写千分位。

客户端预览单据 PDF 统一用 `components/ui/PdfPreviewModal.vue`（iframe 预览 + Imprimir / Descargar），不要再 `window.open` 后直接 `print()`。

列表/弹窗里的模糊搜索统一用 `utils/searchUtils.js`：`filterBySmartSearch` 直接返回「过滤 + 按匹配分排序」的结果（推荐）；只有需要纯布尔判断时才用 `matchSmartSearch`。不要在组件里另写 `includes`/`filter` 规则，也不要在前端另拼一套归一化逻辑。

服务端分页列表（客户/供应商/商品分页/单据）的搜索参数统一走后端 `app/services/search.py`："分页 + count" 用 `search_clauses`，需要排名时用 `search_products` / `order_search_clauses`。

---

## 2. 圆角：只有两档

| 档位 | 值 | 类名 |
|---|---|---|
| 控件 | 6px | `rounded-md`（或历史遗留的 `rounded-lg`，同为 6px） |
| 容器 | 10px | `rounded-xl`（`rounded-2xl` / `rounded-3xl` 已归并到 10px） |

- `rounded-full` 仅用于头像、圆形图标按钮、进度点。
- 不要引入第三档；`style.css` 已通过 `@theme --radius-*` 统一，不再是 `!important` 覆盖。

---

## 3. 密度基线（ERP 高密度）

| 项目 | 值 | 实现位置 |
|---|---|---|
| 表格行高 | 32px | `@layer base` `tbody tr` |
| 表头字号 | 11px，大写、0.5px 字距、`text-muted` | `@layer base` `thead th` |
| 正文字号 | 13px | `@layer base` `tbody td` |
| 单元格纵向内边距 | 表头 8px / 正文 4px | `@layer base` |
| 控件高度 | 34px（输入框、下拉框、中号按钮对齐同一基线） | `--erp-control-height` |

- **表头/单元格不要再写 `py-*`**，纵向密度由 base 层统一（已从 20 个文件里移除 289 处，视觉与旧版一致）。
- 行内含 24px 操作按钮时，行高实测 33px（32px 基线 + 1px 边框），这是全站统一结果，不要单页去压。
- 横向内边距（`px-3` / `px-4`）仍是各页面可调的，但同一张表内必须一致，默认 12px。

---

## 4. 组件：优先用共享组件，不要手写

| 组件 | 用途 | 关键 props |
|---|---|---|
| `AppButton` | 所有按钮 | `variant` primary/secondary/ghost/danger/success/link、`size` xs(24，仅表格行内)/sm(28)/md(34)/lg(40)、`icon`、`iconOnly`、`loading`、`block` |
| `AppCard` | 卡片/面板 | `padding` none/sm/md/lg、`bordered`、`shadow`、`flat` |
| `AppSpinner` | 唯一加载态 | `size` sm/md/lg、`label` |
| `AppEmptyState` | 唯一空状态 | `icon`、`title`、`description`、默认插槽放操作按钮 |
| `BaseTable` | **只读**数据表 | `columns`、`data`、`selectable`、`sortKey`、`emptyText`、`emptyIcon`、`embedded`（嵌卡片时关自身边框）、`rowAttrs`（如 data-testid）|
| `BaseModal` | 弹窗 | `visible`、`title`、`size` sm/md/lg/xl |
| `BaseInput` / `BaseSelect` / `BaseSearchInput` / `BaseDateRange` | 表单控件 | 见各自文件 |
| `PageHeader` | 页面标题区 | `icon`、`title`、`subtitle`、`variant` |
| `AppSegmented` | 筛选分段控件（Tab 式过滤） | `v-model`、`items[{ value, label, count? }]`、`size` sm(24)/md(28) |
| `StatusBadge` | 状态标签 | `type` success/warning/danger/gray |

**页面级约束**：
- 一个页面只允许一个 `variant="primary"` 按钮（主操作唯一）。
- 图标尺寸只有 4 档：12（内联）、16（按钮/表格操作）、20（标题/区块）、24（空状态/大图标）。禁止 10/14/18/22 这类中间值。
- 页面容器内边距统一 `space-y-6`；卡片内边距统一 `p-4`，仅详情类大面板可用 `p-6`。
- 分尺：同一个视觉层级只能有一个尺寸 —— 工具栏 `sm`(28)、弹窗底部动作区 `md`(34)、全屏主 CTA / 大面积确认 `lg`(40)、表格行内图标 `xs`(24)/`sm`(28)。行内动作比底部动作小一档是刻意的，不是不一致。
- **禁止手写筛选 Tab**：状态筛选一律 `AppSegmented`（原来有 `slate-800` / `emerald-600` / `rose-600` 三种选中色，现已统一 `bg-accent`）。
- 图标按钮必须带 `:tooltip`（同时落到 `aria-label` + `title`），禁止裸 `title`。
- **颜色名不承载状态**：`Historial` 不再用 indigo、`Cotizaciones` 不再用 amber、弹窗标题图标一律 `text-muted`；状态色只留给"钱和库存的异常"（欠款、超限、缺货、退款）。

---

### 表格的适用范围（重要）

`BaseTable` 是**只读展示表**。下面这类"录入型网格"**不迁移**，保持原生 `<table>`，但要遵守统一规范：

| 文件 | 原因 |
|---|---|
| `InventoryAuditView.vue`（调整库存） | 每行有输入框 + 键盘上下/回车导航 + 单元格内联想下拉 |
| `BatchInventoryModal.vue`（批量出入库） | 同上，且嵌在弹窗内 |
| `PosCartTable.vue`（POS 购物车） | 与扫码枪、快捷键强耦合 |
| `MobileOrderHistoryView.vue` 小票区 | 打印用白纸黑字布局 |
| `ProcurementCenterView.vue` 的 `a4-table` | A4 采购单打印件，纸面尺寸与分页在打印时才成立 |
| `ClientStatementModal.vue` 的 `statement-print-area` 内表格 | 客户对账单打印件，8 列宽度按 A4 横向排版，套 `BaseTable` 反而会破坏分页 |

录入网格的规范（与只读表不同的三点）：
- **不要竖线分隔**：`border-r` 会让它看起来像 Excel，横线分隔即可
- **控件 34px、行高约 43px**：比只读表高，因为每行是输入控件
- **占位符用 `placeholder-muted` + `placeholder:font-normal`**：加粗占位符会与真实值混淆


## 5. 金额与数字

- 显示统一走 `src/utils/money.js`，这是**唯一实现处**：
  - `formatMoney(v)` → `$ 1,234.56`（美元）
  - `formatBs(usd, rate)` → `Bs. 1,234.56`（按汇率换算）
  - `formatBsAmount(v)` → `Bs. 1,234.56`（已经是玻利瓦尔金额，不再换算）
  - `formatNumber(v)` → `1,234.56`（纯数字，无符号）
  - `formatPercent(v)` → `12%`
- 符号与数字之间**留一个空格**（`$ 20.00`）；玻利瓦尔统一写 `Bs.`（带句点），禁止 `Bs`、`Bs.9.000` 这类混写。
- 千分位固定 `en-US`（逗号分组、点号小数）。**不要**在个别页面用 `es-VE`（会变成 `9.000,00`），同一个列表里出现两种分组是最容易被看出来的破绽。
- 计算中间态用 `toMoney()` 归一，**不要在计算过程里 `toFixed()` 转字符串**。
- 禁止在模板里手写 `$ {{ x.toFixed(2) }}`，也禁止组件内再定义自己的 `formatMoney` / `formatNumber`（`npm run ui:check` 的 `dup-money-fmt` 规则会拦）。
- 例外只有两类：**打印件/小票**（POS 小票、A4 采购单、客户对账单）按纸张宽度排版，允许 `printData.xxx.toFixed(2)`；**图表与 CSV 导出**里的数字串。

## 6. 日期

统一 `src/utils/date.js`（固定 `es-VE`），禁止在各组件里另写格式化。

## 7. 无障碍底线（新增代码必须满足）

- 图标按钮必须有 `aria-label`（`AppButton` 用 `tooltip` 自动补）。
- 图片必须有 `alt`（装饰图用 `alt=""`）。
- 弹窗必须有标题（`BaseModal` 已内置 `DialogTitle`）。
- 表单控件必须有可见 label（`BaseInput` 的 `label` prop）或 `aria-label`。

## 8. 国际化

- 源文案为西班牙语，集中在 `src/locales/phrasebook.js` 做 zh/en 映射，未收录的会回退西语原文。
- 新增界面文案必须同步补 phrasebook 词条，否则中文模式下会漏出西语。

---

## 9. 迁移状态（2026-11）

已完成（Step 10，三处收尾瑕疵，2026-11-17）：
- **复选框/单选框自绘外观**：原生 `input[type=checkbox]` 在深色主题下沿用系统浅底，表格全选处会出现"米色方块"。`style.css @layer base` 改为 `appearance:none` + `border: 1px solid var(--color-line-strong)` + `background: var(--color-surface-raised)`，选中态用 `--color-accent` 填充并自绘对勾/圆点，禁用态 `opacity .45`。全站复选框/单选框现在随主题走，不再需要 `text-accent` 之类的无效修饰。
- **`DEUDA PROVEEDOR` 表头不再整列标红**：表头回归 muted（与其他表头一致），红色留给单元格数值（`cellClass: "px-3 text-danger font-semibold"`），避免"表头一行红字像报警"。
- **表格空态高度收紧**：`AppEmptyState` 的 `py-10` 改为按尺寸——`sm` 用 `py-6`（表格空态约 110px，原来 137px），`md` 仍 `py-10`（独立空页面）。

已完成（Step 9，弹窗接管 BaseModal，2026-11-17）：
- **11 个弹窗由手写遮罩/头脚改为 `BaseModal`**：`ChangePasswordModal`、`PaymentSuccessModal`、`SupplierUnpaidDocsModal`、`AuditLogsView`（提示弹窗）、`GastosView`（新增开销）、`ProcurementCenterView`（新建 PO + 新建供应商 2 个）、`LoginView`（找回密码）、`BackupView`（导入报告）、`App.vue`（新增客户 + 安全密钥 2 个）。收益：Esc 关闭、打开时焦点锁在弹窗内、关闭后焦点归还、遮罩层统一、头脚间距统一。
- **`BaseModal` 补齐 `headerClass` prop**（追加到 header 的 class 数组），保留"成功态绿色头"（`bg-success/10`）这类例外，不必再为了一个背景色放弃组件。
- **弹窗内表单统一 34px 控件高 + 6px 圆角**：`ChangePasswordModal`、`LoginView` 内的输入框 `py-2.5 rounded-xl` → `h-[34px] rounded-md`，与 `erp-input` 一致。
- **消除手写关闭按钮**：弹窗头部的 X 现在只来自 `BaseModal`（`DialogClose`），不会出现"两个 X"或"X 点了没反应"。
- **`BaseModal` 新增 `panelClass` 用法示例**：新建 PO（`w-[90vw] max-w-[1000px] h-[85vh]`）、找回密码（`max-w-[420px]`）通过 `panelClass` 保持原尺寸，不再各自维护一套面板样式。
- **保留为手写（规范例外，理由充分）**：`PartLabelModal` / `ClientStatementModal`（打印件，需自行控制 portal 与打印上下文）、`BatchInventoryModal`（有 `embedded` 内嵌模式）、`pos/PosHelpModal`、`PosHistoryModal`、`QuotationHistoryModal`、`PosView` 全屏面板（POS 全屏工作区，不是普通对话框）、`mobile/*` 底部抽屉、`ImageGalleryModal`（全屏查看器）、`GlobalSearchModal`（命令面板）、`SideDrawer`（抽屉）、`BackupView` 的两处全屏进度遮罩（不可关闭，故意不用对话框）。

已完成（Step 8，弹窗骨架/表格密度/徽章/图标，2026-11-17）：
- **弹窗骨架统一**：所有自写弹窗的头部统一 `px-6 py-4 + border-b + bg-surface-raised/50`、底部统一 `px-6 py-4 + border-t + bg-surface-raised/50`，面板圆角统一 10px（`rounded-3xl/2xl` 全部降为 `rounded-xl`），分割线统一 `border-line`（原来混着 `/60` 半透明）。涉及 `App.vue`、`PaymentSuccessModal`、`ClientStatementModal`、`SupplierUnpaidDocsModal`、`PartLabelModal`、`BatchInventoryModal`、`ProcurementCenterView`（2 个）、`PosView`（4 处）、`PosHelpModal`、`PosHistoryModal`、`QuotationHistoryModal`。
- **删掉 13 处 `overlay-class` 覆盖**：`bg-surface-sunken/40`、`bg-surface-sunken/60` 这类每页自定义遮罩全部去掉，回落到 `erp-modal-overlay`（遮罩深浅不再逐页漂移）。
- **表格密度归位（本轮最大视觉收益）**：`BaseTable` 的 `cellClass/headerClass` 里 256 处 `px-6 py-4`、`px-4 py-3`、`py-3 px-4` 覆盖被归一成 `px-3`（纵向一律交回 `style.css`）。审计日志、客户、费用、交易、财务、员工、供应商、采购、报价、收款等表行高从 65–106px 回到 **32–42px**。日期/编号列补 `whitespace-nowrap`（否则 `QT-20261116-4544`、"2026-11-16 15:54:53" 会折成两三行把行高撑开）；`Auditoría` 表宽 900→1120、明细列 `min-w-[320px]`。
- **徽章口径统一**：`StatusBadge` 内部从 `px-2.5 py-1 rounded-md text-xs`（约 30px 高）改为 `px-2 py-0.5 rounded-sm text-[11px]`（约 20px，与业务里主流的紧凑徽章一致）；另外 8 处手写徽章（费用分类、客户类型、审计动作、财务支付方式、员工角色/权限、采购状态、对账单状态）同步成同一档；全部补 `whitespace-nowrap`（21 处），避免徽章换行把行高顶开。
- **图标尺寸收进 4 档**：`18→16`、`22→20`、`26→28`，现在全站只有 14 / 16 / 20 / 28（+ 移动端导航 20–24）。
- **修掉 7 处 `$ $` 双前缀**：`formatMoney()` 自带 `$ `，模板里又手写了一个 `$`（PO 明细行、PO 合计、移动端客户欠款、库存总额等）。
- **`ui:check` 新增两条规则**：`cell-py-override`（`cellClass/headerClass` 里再写 `py-*` 就报错）、`modal-hardcoded-scrim`（`fixed inset-0` 又写死 dark 遮罩就报错），防止这两类问题回潮。

已完成（Step 7，弹窗/调色板/徽章/无障碍/移动端，2026-11-17）：
- **弹窗遮罩统一**：新增 `--color-scrim`（浅色 `rgba(15,23,42,.55)`、深色 `rgba(2,6,23,.72)`），`erp-modal-overlay` 只认这个 token（原来写死实色 `#0f172a`，浅色主题下弹窗背景是"整块不透明深底"）。16 个自写遮罩（`bg-slate-900/50`、`bg-black/60`、`bg-slate-950/60`…）全部换成 `erp-modal-overlay`，`backdrop-blur` 强度也随之统一；`SideDrawer` 抽屉遮罩此前完全不压暗，一并修好。
- **`BaseModal` 升级**：关闭按钮改 `AppButton ghost sm icon-only`；新增 `header-actions` 插槽、`bodyClass`（默认 `p-6`）、`panelClass`；Esc 关闭 / 点遮罩关闭 / 焦点锁由 reka-ui `DialogRoot` 原生保证（实测 Esc 可关，0 报错）。
- **旧调色板清零**：`text-rose/emerald/amber/blue/slate/gray` 等 357 处按语义映射为 `danger/success/warning/accent/surface-muted/line`；同时删掉 69 处与 token 冲突的 `dark:` 变体（token 自动切换，不需要成对写）。渐变头图（登录侧栏、Resumen 横幅、采购/钱包卡）统一 `from-accent to-accent-hover`；`shadow-amber-500/50`、`accent-blue-600`、`:text-slate-200` 这类坏 token 一并修掉。
- **新增 `--color-hero`**：移动端 Resumen 顶部信息卡原来是 `slate-900` 写死深底（明暗都深），换成 `bg-hero`（两主题都保持深底浅字），避免被 token 浅色化变成"浅底白字"。
- **金额双前缀修复**：`MobileDashboardView` 里 `$ {{ formatMoney(...) }}` 会渲染成 `$ $ 0.00`（`formatMoney` 自带 `$ `），一并改掉。
- **无障碍**：`img` 的 alt 补齐到 100%（多行写法里 `:alt` 在下一行的也不再漏判）；图标按钮统一由 `AppButton` 的 `tooltip` 输出 `aria-label + title`。
- **移动端**：按拍板保留 44–56px 触屏尺度与 `active:scale` 反馈，只做颜色/圆角 token 化，不套桌面 34px 密度。

已完成（Step 6，全站按钮收口，2026-11-17）：
- 原生 `<button>` 从 **334 → 116** 处，`<AppButton>` **224** 处；桌面端（含 POS）的"动作按钮"已全部走原语，剩下的都是规范内例外。
- 新增 `AppSegmented` 落地到 4 个页面级筛选：POS 历史状态、应收账款 USD/BS、客户对账单两 Tab、采购中心"待处理/历史"与"交易 全部/出/入"。
- 修掉一个隐藏性很坏的 bug：`ClientsView` 模板里用了 30+ 个 `<AppButton>`，但 `<script setup>` 里**没有 import** —— Vue 把未知标签当原生元素渲染，按钮退化成"无边框无底色的纯文本"、图标按钮整列空白，而 `npm run build` 与 console（error 级）都不报错。已补 import；并在第 10 节加了对应的 grep 自查。
- 顺带修的样式缺陷：`BasePagination` 当前页边框写死 `blue-600`（改 `border-accent`）；`App.vue` 顶栏"修改密码 / 退出登录"从 8px 边长手写图标按钮改为 `ghost sm icon-only`；`ConfirmDialog`（全局确认框）改用 `AppButton`，危险动作用 `danger` 变体而不是手写 `bg-red-600`。
- 迁移文件（本轮）：`AuditLogsView`、`BackupView`、`LoginView`、`ClientsView`、`SuppliersView`、`PartsView`、`GastosView`、`TransactionsView`、`FinancialView`、`ChangePasswordModal`、`CashRegisterView`、`ClientStatementModal`、`ImageGalleryModal`、`StaffManagementView`、`QuotationListView`、`InventoryHistoryView`、`SupplierUnpaidDocsModal`、`ProcurementCenterView`、`procurement/ProcurementSuggestions`、`parts/PartLabelModal`、`parts/PartEditForm`、`UpdateBanner`、`PaymentSuccessModal`、`BatchInventoryModal`、`DashboardView`、`OfflineIndicator`、`SideDrawer`、`ConfirmDialog`、`App.vue`。

原生 `<button>` 的**允许例外**（共 116 处，改之前先确认是否真属于下面某一类）：
1. **移动端布局**（`mobile/MobileProductsView` 24、`MobileClientsView` 21、`MobileScannerModal` 13、`MobileOrderHistoryView` 13、`MobileSettingsView` 3、`MobileLayout` 1，共 75）：触屏目标 44–56px、`active:scale` 反馈，与桌面 34px 密度不是一套尺度，**不套 AppButton**，只要求颜色/圆角走 token。
2. **页面级 Tab 条**（下划线或带图标）：`ProductInventoryView` 8、`ProcurementCenterView` 3、`CashRegisterView` 3、`QuotationListView` 2、`InventoryStockLedger` 2、`PriceAdjustView` 2、`BackupView` 1、`FinancialView` 1（日历日期格）。Tab 不是动作按钮，用 `aria-current` 表达选中。
3. **导航 / 布局控件**：`Sidebar` 2（折叠开关 + `v-for` 导航项）、`App.vue` 2（移动端汉堡菜单、回到顶部 FAB）、`ThemeSwitcher` 1、`PosTopBar` 2（48px 客户信息瓦片）。
4. **状态胶囊**：`OfflineIndicator` 1（在线/离线指示，点了才 flush）。
5. **原语自身**：`ui/BasePagination` 3、`ui/BaseSelect` 2、`ui/BaseSearchInput` 1、`ui/BaseDateRange` 1、`ui/ActionButton` 1、`ui/AppButton` / `ui/AppSegmented` 各 1（组件内根节点）。
6. **内联文本链接**：`StaffManagementView` 1（权限组"全选/清空"10px 链接）。

另外两类"允许的硬编码"：①分类徽章的紫色（`bg-purple-500/10` 5 处）是"客户类型/支出分类"的区分色，不是状态色；②深色信息头用 `bg-hero`，不要用 `bg-primary`（`primary` 在深色主题会翻成浅色）。

已完成（Step 5，POS 按钮一致性，2026-11-17）：
- 新增 `AppSegmented`：容器 `bg-surface-raised + border-line + p-0.5`，选中项 `bg-accent text-white`，未选中 `text-secondary hover:bg-surface-muted`，内项 4px 圆角。
- POS 全域（`PosView` 14 + `pos/PosHistoryModal` 10 + `PosRecallModal` 3 + `PosHelpModal` 2 + `PosShiftReportModal` 2 + `PosCartTable` 1 + `PosItemPreview` 1 + `PosPaymentPanel` 3 + `QuotationHistoryModal` 8 + `PosHeader` 6）原生 `<button>` **清零**（仅 `PosTopBar` 保留 2 个 48px 客户信息瓦片，属复合信息块，不是动作按钮）。
- 历史弹窗：`Hoy` / `Todo el Historial` 走 `secondary sm`，状态筛选改 `AppSegmented`，行内 A4/打印/退款走 `sm icon-only`（退款 `ghost + text-danger`）。
- 客户弹窗：`Elegir` 由"装饰性按钮（靠冒泡触发）"改为真按钮 `primary sm`；`Cliente General / Contado` 保留绿色语义但改用 `success/10 + ring-success/25` 组合。
- POS 头部工具栏从 6 种描边色收敛为 `secondary sm` 一组，仅"挂起单"保留 `text-warning`、"退出"保留 `text-danger`；去掉了 `hover:scale-[1.02]` 这类非 ERP 动效。
- 帮助弹窗：4 个分组标题从蓝/紫/绿/琥珀四色改为统一 11px uppercase muted；键帽统一 `bg-surface-muted + border-line + text-primary`。
- 空状态统一走 `AppEmptyState`（历史弹窗原来是一行裸文本）。

已完成（Step 4，金额统一，2026-11-17）：
- `money.js` 定为唯一金额实现：`Bs.` 统一带句点、新增 `formatBsAmount()`（已是玻利瓦尔金额时用）。
- 12 个高频页面的金额全部改走共享实现：`DashboardView`（Resumen）、`FinancialView`、`CashRegisterView`、`ClientsView`、`GastosView`、`TransactionsView`、`part/PartReadView`、`SuppliersView`、`ProcurementCenterView`、`pos/PosPaymentPanel`、`pos/PosShiftReportModal`、`pos/PosItemPreview`、`PaymentSuccessModal`、`SupplierUnpaidDocsModal`，以及 3 个移动端视图。
- 删掉 5 个组件内私有的 `formatMoney` / `formatNum` / `formatAmount` 实现（同一套逻辑原来有 5 份，四舍五入与分组各不相同）。
- `ui:check` 新增 `dup-money-fmt` 规则（本地重复实现千分位），并对 `utils/money.js` 自身豁免。
- `toFixed(2)` 从 206 处降到 115 处，剩余全部是打印件（POS 小票、A4 采购单）、图表 tooltip / CSV 导出、以及纯数值计算。

已完成：
- `style.css` 重建：单一 token 源、圆角走 `@theme`、表单/表格改 `@layer base`（移除全部 `!important` 劫持）、删除重复与死代码。
- 删除不生效的 `tailwind.config.js`（Tailwind v4 只读 CSS 里的 `@theme`）。
- `bg-white` 全部改为 `bg-surface`（小票/标签走 `receipt-paper`）。
- 清理 49 处残缺 class token（` /30` 之类）与 157 处重复 token。
- 新增 `AppButton` / `AppCard` / `AppSpinner` / `AppEmptyState` 与 `utils/money.js`。

已完成（Step 3 A/B/C 批，2026-11-17）：
- A 批：`StaffManagementView`（6 列）、`FmcgWalletView`（5 列，视图已停用，仅编译验证）、`procurement/ProcurementSuggestions`（6 列，表头全选经 `header-<key>` 插槽保留）、`parts/PriceAdjustView`（录入网格视觉统一，16 处竖线移除）。
- B 批：`CashRegisterView`（3 张表全部迁移：今日赊账、Z 结账历史、结算渠道明细由 `selectedRecord` 派生为行数组）、`FinancialView`（7 列审计表，利润列 USD+Bs 改单行以维持 32px 行高）、`ProcurementCenterView`（PO 列表 8 列迁移，A4 打印表保持原生）。
- C 批：`PaymentSuccessModal`（3 列分摊表）、`SupplierUnpaidDocsModal`（5 列欠款明细）迁移；`ClientStatementModal` 判定为打印件，保留原生表格但配色归一到 token。
- `BaseTable` 全选语义修正：按当前页判断全选、勾选/取消只影响本页并保留跨页选择（原来会整体清空）。
- 顺带修掉两处真实数据缺陷：赊账列表的订单号/客户名读的是 `order_no`/`client_name`，而 POS 接口返回 `orderId`/`clientName`，导致「ORDEN」列空白、客户名恒为「Cliente General」。
- 行内删除操作统一改为 `variant="ghost"` + `text-danger hover:bg-danger/10`，实心红只用于模态框确认按钮。

已完成（Step 3 第三批，录入网格规范化）：
- `InventoryAuditView`、`BatchInventoryModal`：去掉 26 处竖线分隔、输入框 40→34px、占位符与差异徽章换 token、提交按钮换 `AppButton`。
- 明确"只读表用 `BaseTable`、录入网格保持原生 `<table>`"的边界，并把 4 个例外文件写进规范（见第 4 节末）。

已完成（Step 3 第二批，简单表）：
- `CategoriesView`、`UnitsView`、`InventoryHistoryView`：原生表格 → `BaseTable`，操作按钮 → `AppButton`（`xs` 行内）。
- 暗色系统性修复：旧调色板整族翻译进 style.css 第 5 节（此前 39 处浅灰底 + 约 70 处浅彩底在暗色下是白块/亮底浅字）。
- 修掉一个数据缺陷：`/api/categories` 原本不返回 `product_count`，分类页"已登记产品数"永远为空；后端已按 `Product.category` 聚合补齐。
- 新增自查命令 `npm run ui:check`（见第 10 节）。

已完成（Step 3 第一批，样板页）：
- `SuppliersView`：原生表格 → `BaseTable`（selectable / 行激活高亮 / 操作列插槽 / 金额走 `formatMoney`）。
- `PartsView`：原生表格 → `BaseTable`（保留 `data-testid="part-row-{oem}"` 以兼容 E2E，空状态与图片列走插槽）。
- `BaseTable` 升级：`embedded`、`rowAttrs`、空状态用 `AppEmptyState`、选中行高亮。
- `AppButton` 增加 `xs`(24px) 尺寸，专供表格行内操作。

待办（按收益排序）：
1. 只读表迁移已收口（原生 `<table>` 9 个文件，全是例外）；按钮迁移也已收口（原生 `<button>` 334 → 116，剩下的 6 类例外见第 9 节 Step 6）。后续主线转为：弹窗统一 `BaseModal`、旧调色板直用清理、图标尺寸收敛、`img` alt 与图标按钮 aria-label。
2. 表头横向内边距收敛到统一 12px；弹窗 header 统一 `px-6 py-4`；卡片内边距统一 `p-4`。
3. 旧调色板直用（`text-rose` 158、`text-emerald` 131、`bg-slate` 103、`text-blue` 22、`text-gray` 20）逐个换 token（暗色已由第 5 节兜底，视觉不再出错，属清理项）。
4. 金额展示：界面已统一（见 Step 4）；剩余 115 处 `toFixed(2)` 只允许留在打印件、图表与数值计算里，新增界面金额一律走 `money.js`。
5. 图标尺寸收敛到 4 档；`StatusBadge` 替换手写徽章（41 处）。
6. 无障碍补齐：`img` 的 alt（9 处全缺）、图标按钮 aria-label。

---

## 10. 自查与验收（每次改完 UI 都跑）

**静态自查（30 秒）**

```bash
cd frontend
npm run ui:check     # 白底/任意值颜色/text-black/表格 py-*/手写金额 + 迁移进度
npm run build        # 编译
```

`ui:check` 只挡已知高危写法；样式类问题最终要在真实页面上看。

**必查：模板用了组件但没 import（build 不报错）**

```bash
cd frontend/src
# 列出「模板里有 <AppButton/> 但脚本里没有 import」的文件，输出为空才正常
grep -rl '<AppButton' --include=*.vue . | while read f; do grep -q 'import AppButton' "$f" || echo "缺 import: $f"; done
grep -rl '<AppSegmented' --include=*.vue . | while read f; do grep -q 'import AppSegmented' "$f" || echo "缺 import: $f"; done
```

未注册的组件会被 Vue 当作未知自定义元素渲染：**按钮变成无边框纯文本、图标按钮变成空白**，`npm run build` 通过、console 也没有 error，只有截图或人工点一遍才能发现。

**暗色模式人工验收（3 分钟）**

1. `cd frontend && npm run dev`（后端 `uvicorn main:app --reload` 同时开着）
2. 右上角主题按钮切到深色（持久化到 `localStorage.tostiyk_theme = dark`，刷新后仍是深色）
3. 依次过这几类页面，重点看"按钮/徽章/表格行/弹层"：
   - 概览（卡片、图表、统计数字）
   - 库存 → 产品 / 存在量 / 部门 / 单位 / 历史
   - 客户、供应商、采购、费用、财务
   - 收银（POS）与"关闭收银"，以及任意弹窗 + 下拉展开态
4. 判定标准：不该出现"白底/浅灰底大色块"；文字与背景对比清晰；悬停时不变亮；小票预览仍为白纸黑字。

**如果自己写了脚本**：Playwright 里用
`addInitScript(() => localStorage.setItem('tostiyk_theme','dark'))` + `colorScheme:'dark'`
即可强制暗色截图，无需点主题按钮。

---

## 11. 商品图片（2026-11-18）

图片是商品的增值信息，不是可选项；三处入口（桌面新建/编辑、移动端新建/编辑、POS 预览）必须同一套规则，否则会出现"能存不能看"或"加一张把旧图冲掉"。

**数据格式**

`Product.image_url` 是**字符串字段**，历史上有两种形态，读的一律走 `utils/image.js` 的 `parseImages()`：

- 旧数据：`/uploads/xxx.png`（单张纯路径）
- 新数据：`["/uploads/a.png","/uploads/b.png"]`（JSON 数组）

```js
import { parseImages, firstImagePath } from "@/utils/image";
const list = parseImages(part.image_url);        // 一律得到数组
const src  = apiUrl(firstImagePath(part.image_url)); // 单图场景取首图并补前缀
```

**不要**直接 `:src="part.image_url"`，也不要自己 `JSON.parse`（纯路径会抛异常）。目前 `PartsView` / `PartReadView` / `MobileProductsView` / `PosItemPreview` 都用同一实现。

**上限与压缩**

| 项 | 值 | 位置 |
|---|---|---|
| 单商品张数 | 5 | 前后端各校验一次（后端 `MAX_IMAGES_PER_PART`） |
| 单张大小 | 8MB（后端兜底） | `MAX_IMAGE_BYTES` |
| 上传前压缩 | 长边 1600px、JPEG q=0.82 | `compressImage()`，<300KB 与 GIF 跳过 |
| 允许格式 | `.jpg/.jpeg/.png/.webp/.gif` | 后端扩展名白名单 |

手机原图 3–5MB，5 张就是 20MB，不压会拖慢列表加载、白占服务器空间。压缩在前端做，后端仍保留 8MB 硬上限。

**写入语义（关键）**

`POST /api/parts/{id}/images` 是**合并**，不是整表替换：

- `files`：本次新上传（0..N）
- `keep_paths`：Form 字段，JSON 数组字符串，表示"要保留的旧图"

最终结果 = `keep_paths` + 新上传。因此：

- 只加图 → 传 `keep_paths=全部旧图` + `files=新图`
- 删单张 → 传 `keep_paths=剩下的旧图`，不带 files
- 清空 → `keep_paths=[]`，不带 files
- **从没碰过图 → 不要调这个接口**（否则容易把旧图冲掉）

早期实现是"整表替换"，加一张会把旧图全删；改代码时不要退回这种写法。

**落盘**

文件名用 `uuid4().hex + 扩展名`，**不要**用客户端 `file.filename`（可被构造出 `../` 造成路径穿越/覆盖他人图片）。

**UI 惯例**

- 图片区块放在表单最上方（先图后字，符合建档习惯），标题 `Imágenes` 11px uppercase muted，右上角 `n/5` 计数
- 已有图缩略图 + 新图预览（新图带 `Nueva` 角标）；每张右上角 ✕ 单独移除，不要"只能全删"
- 空位用虚线「Añadir」方块，点击打开文件选择（支持多选）
- 移动端 3 列网格、桌面一行 5 个方块；触摸目标 ≥44px，`active:scale`
- 图片一律 `object-cover`（缩略图）/ `object-contain`（详情大图），容器 `bg-surface-muted + border-line`，两种主题下都不能出现白块

**POS**

收银右侧预览显示**首图**（`PosItemPreview`），数据需 `PosCartTable.selectPart` 与 `usePosCart.addToCart` 同时透传 `image_url`；只改一处会导致"字段在某层被丢掉"，预览永远是占位图标。

**验收（每次动图片都要做全）**

1. 新建带 2 张图 → 列表缩略图 + `+1` 角标正确
2. 编辑再加 1 张 → 变 3 张（旧图不丢，这是最容易回归的一条）
3. 编辑删 1 张 → 剩 2 张
4. 全删 → 列表无图、详情回落占位图标
5. 传第 6 张 → 被拦下并提示上限
6. POS 搜该商品加购并选中 → 右侧显示首图 + `Stock: N`

---

## 12. 商品建档字段口径（2026-11-18）

建档表单回答的是"这是什么"，不是"现在有多少"。两者混在一起会让库存绕过流水，账面无法追溯。

**库存**

- 新建商品 `stock` 恒为 **0**，表单只读显示，不提供输入框
- 补货通过「Inventario → Movimiento（IN）」或移动端扫码入库，二者都会写 `InventoryTransaction`
- 编辑商品时同样只读；后端 `PartUpdate` 仍要求 `stock` 字段，前端回传现值（delta=0），不得在此修改数量
- 结果：库存数量只有一个入口，审计日志 + 库存流水口径一致

**条码（`barcode`）**

- **已从建档/编辑表单移除**：多数商品来源没有条码，输入框只会制造空字段
- 字段、唯一索引与打印逻辑保留，历史商品的条码仍可查询与打印
- 新增商品 `barcode` 为 `null`；如需条码请走专门的标签/条码流程，不要在表单里恢复

**交叉参考（`cross_references`，界面名 `Referencias cruzadas`）**

- 通用命名，**不绑定具体行业**：可存替代编码、供应商编码、旧系统编码、客户习惯叫法
- 存储为逗号分隔字符串；`/api/parts/search` 已覆盖该字段，按其中任一编码都能搜到商品
- 桌面端用 chips 输入（Enter / 逗号提交，✕ 删除），移动端为逗号分隔文本框
- 读图页（`PartReadView`）已展示该字段

---

## 13. 通用行业口径与交互红线（2026-11-18）

**价格档位命名**

- 统一为三档：`Regular` / `Mayorista` / `Especial`。**禁止在任何界面出现 “Taller” 等限定某行业的字眼**
- 数据库列 `taller_price` 保留（历史字段），界面文案一律写 `Precio Especial ($)`，客户类型写 `Especial`
- `utils/pricing.js` 的 `pickPrice` 对历史值 `"Taller"` 保留兼容映射，新数据只写 `Especial`

**单位与包装**

- `base_unit` = **Unidad de venta**：销售的最小单位（Unidad / Litro / Metro…）
- `packaging_unit` = **Empaque**（可选）：整箱单位（Caja / Paquete…）
- `packaging_qty` = **Unidades por empaque**：一个包装里含多少个销售单位，必须 > 1 才有意义
- `packaging_qty <= 1` 时界面显示「Sin empaque configurado: se vende solo por {base}」，不显示 `1 Caja = 1 Unidad` 这种无意义换算

**破坏性操作**

- 删除/清空/覆盖类确认**必须**用应用内 `ConfirmDialog`（`components/ConfirmDialog.vue`），**禁止**原生 `window.confirm()` / `alert()`
- 文案结构：标题动词短语 + 一句对象说明 + `Esta acción no se puede deshacer.`
- 深色/浅色都要正常；`is-danger` 默认 true

**容器内嵌输入框（避免双层边框）**

- 全局 `@layer base` 给所有 `input` 设了 `border / min-height / background / :focus box-shadow`，自定义容器里再放 `input` 时会出现「外框 + 内框」双层
- 修法：内层 input 用内联 `style="border:0;background:transparent;box-shadow:none;min-height:0;padding:0"`，只靠容器呈现边框与 focus 状态（`focus-within:border-accent`）

---

## 14. 建档表单口径 v2（2026-11-18）

**毛利率只读**

- `Margen` 不再可输入，由 `(Precio − Costo) / Precio` 实时算出（1 位小数），成本或售价为 0 时显示 `—`
- 售价才是输入项；价格档位 `Precio Mayorista` / `Precio Especial` 并列一行
- 报表里的利润率来自销售流水（`reports.py`），与表单这个展示值无关

**初始库存**

- 新建商品可填 `Stock`（默认 0）；> 0 时后端在同一个事务里写入 `IN / Carga inicial` 流水（`batch_no = INIT-{id}`）
- 编辑商品时 `Stock` 仍只读，数量调整只能走库存流水
- 结论：数量和 kardex 永远同源，不存在“有数无流水”

**包装（对话式，不用术语）**

- UI 先问一个问题：`¿Cómo vendes este producto?`
  - `Solo por unidad de venta` → 只显示 `Unidad de venta`
  - `También por empaque` → 再显示 `Empaque` + `Unidades por empaque`
- 底层仍是 `base_unit / packaging_unit / packaging_qty`，POS 的双单位售卖逻辑不变
- `packaging_qty <= 1` 时红字提示“Debe ser 2 o más”，禁止无意义换算

**三语（es / zh / en）**

- 任何新增界面文案必须同时进 `locales/phrasebook.js`，否则 zh/en 会回退成西语
- `ConfirmDialog` 的 `title / message / cancelText / confirmText` 必须走 `$tv()` 或 `localize()`，禁止写死西语
- 默认 `message` 已改为 `¿Está seguro?`（不再是 `Are you sure?`）

**图片大图键盘操作**

- `ImageGalleryModal`：`←` / `→` 切换，`Esc` 关闭，`+` / `-` 缩放，`0` 复位

---

## 15. 导出与导入规则

**导出格式按用途分层**

- `XLSX`：给人看、财务核对、发给客户 / 老板；带表头样式、冻结首行、自动筛选、汇总 sheet。
- `CSV`：给程序导入 / 系统交换；UTF-8 BOM，Excel 打开不乱码。
- `PDF`：报价单、对账单等对外单据（已有独立接口，不在通用导出里）。

**导出语言**

- 每次导出弹 `ExportDialog`，可选 `Español / 中文 / English`，默认跟随当前界面语言。
- 文件名统一 `TOS_{Entity}_{YYYY-MM-DD}_{ES|ZH|EN}.{xlsx|csv}`，方便归档与区分。
- 表头、枚举值（流水类型、客户类型、启用状态）随导出语言翻译；OEM（商品参考编号，历史字段名 `oem`）、条码、电话、RIF 不翻译。

**字段与数据安全**

- 商品导出为 19 列全量字段（含三档价、税率、单位 / 包装、条码、补货线、启停）。
- `OEM`（商品参考编号，字段 `oem`）、条码、电话、RIF 在 XLSX 中强制文本格式（`@`），避免前导零丢失。
- CSV 对以 `= + - @` 开头的单元格加 `'` 前缀，防公式注入。
- 空数据也返回只带表头的文件，不报 400。
- 每次导出写审计日志 `EXPORT_*`。

**导入库存保护（重要）**

- 默认 `update_stock=false`：只更新主数据，**忽略文件里的 Stock 列**，绝不静默覆盖库存。
- 可选 `update_stock=true`：按 `目标库存 − 当前库存` 的差额写 `IN / OUT` 流水，原因 `Ajuste por importación`。
- 新建商品允许带初始库存，写 `IN / Carga inicial (importación)`。
- 文件里留空的单元格不覆盖原值（避免“导入即清空”）。
- 导入前先 `dry_run=true` 预览：新增 / 更新 / 跳过 / 库存调整数量，确认后再正式导入。

---

## 16. 备份与恢复规则

**备份内容**

- 每次备份生成 `backup_YYYYMMDD_HHMMSS.zip.enc`（AES-256-GCM）：
  - `database.sql`：PostgreSQL 全库 dump；
  - `uploads/`：商品图片、报价单 PDF 等上传文件。
- 备份成功后文件权限设为 `600`，同机其他用户不可读。
- 解密密钥为项目根目录 `.backup_key`（32 字节、600、已 gitignore），**不进入备份包**；丢失后加密备份不可恢复。
- 旧版 `.dump` / `.db` 启动时自动移入 `backups/_legacy/`，不删除。
- `BACKUP_CREATE` / `BACKUP_RESTORE` / `BACKUP_RESTORE_UPLOAD` 写入审计日志。
- 自动备份：应用启动 10 秒后执行一次，之后每 24 小时一次；`/api/backup/status` 返回上次/下次时间与结果。
- 保留策略：最近 30 个 `backup_*`，另外保留最近 10 个 `pre_restore_*` 快照。

**恢复流程**

- 支持 `.zip` / `.zip.enc`（数据库 + 图片）和 `.sql`（仅数据库）；不再接受 `.dump`。
- 恢复顺序：生成前置快照 → 恢复数据库 → 成功后替换 `uploads` → `engine.dispose()` 释放连接池。
- 导入失败自动用前置快照回滚数据库；`uploads` 只在数据库成功后才替换，失败时保持原样。
- 恢复期间维护中间件对所有 `/api/*` 返回 `503 RESTORE_IN_PROGRESS`，只放行
  `/api/backup/status` 与 `/api/backup/restore-status`。
- 前端必须轮询 `restore-status`，确认 `running=false` 后再刷新页面，并明确提示成功或“已回滚”。


## 17. 日期筛选规范（2026-11-18）

**唯一入口**：`components/ui/BaseDateRange.vue`，页面不得再自绘日历。

- `mode="range"`：流水、销售、支出、库存、审计、报价、采购、客户消费区间。
- `mode="single"`：截止日期 / 单个业务日期，如收银日结、账龄 as-of。
- `show-presets`：默认开启；预设为 Hoy、Ayer、Últimos 7 días、Este mes、Mes anterior、Todo。
- `size="sm"`（36px）用于工具栏；`size="md"`（40px）用于表单；`fluid` 用于移动端整行。
- 日期显示随语言：es `dd/mm/aaaa`、zh `yyyy/mm/dd`、en `mm/dd/yyyy`；传给后端始终 `YYYY-MM-DD`。
- 区间结束日包含当天；开始晚于结束时自动交换；清空后筛选为空。
- 弹层桌面双月、移动端单月底部弹层；禁止裸露原生 `type="date"`。
- 流水/账龄口径：账龄用 `single` 的 as-of，不得用区间代替。
