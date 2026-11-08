# 更新日志 (Changelog)

本项目的所有重要更改都会记录在此文件中。
格式基于 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.0.0/)，
并且本项目遵循 [语义化版本](https://semver.org/lang/zh-CN/)。

## [Unreleased] - 2026-11-07 (后期): 时区链修复、日结口径、SQLite FK、bundle 优化

### 🐛 修复 (Fixed)
- **前端所有「今天」的计算改用 `America/Caracas`**：`PosHistoryModal` / `PosView` / `GastosView` / `FinancialView` / `CashRegisterView` 共 5 处裸 `toISOString().split` 或 `toLocaleDateString`。修复当地 20:00 后「刚下的单查不到 / 报表漏算开支」。
- **`ExpenseCreatePayload.expense_date` 改用 VE 时区**：payload 的 `default_factory` 会覆盖实体模型，之前只改模型无效。
- **`daily-close` 按数据源时区分离查询范围**：`Order.created_at`（VE）用 `start_ve/end_ve`；`ClientPaymentRecord.timestamp` / `Expense.created_at`（UTC）用 `start_utc/end_utc`。之前错 4 小时。
- **审计时间戳统一 VE**：`StaffUser.created_at` / `AuditLog.created_at`。
- **单号日期统一 VE**：`make_po_no` / `make_quotation_no` / `make_transaction_no`。
- **报表「今天」按 VE 计算**：`reports.py` 两处 `datetime.now().replace(hour=0)`。
- **`Order.due_date` / 逾期天数计算**：改 VE naive，与 `created_at` 同源。
- **测试 `test_reports_financials` 改用 VE 造数据**：原测试用 UTC 与生产不符。

### 💅 优化 (Changed)
- **首屏 bundle 拆分**：`MobileLayout` 改 `defineAsyncComponent`；`manualChunks` 不强制把 `@zxing` / `html-to-image` 塞进 vendor。
  - 首屏 `vendor` 681KB → 203KB（gzip 193KB → 60KB）
  - 首屏预加载总量降约 45%
  - 桌面用户不再下载扫码库（打包后 478KB）
- **`_VENEZUELA_TZ` 收敛到 `app/utils/timezone.py`**：消除 `models.py` 与 `numbering.py` 的重复定义。
- **`deploy/docker-compose.yml` 显式声明 `TK_AUTO_CREATE_TABLES=0` / `TK_STRICT_MIGRATION=1`**：不依赖后端默认值。

### 🧪 测试 (Tests)
- 新增 `test_fx_rates.py`（12 条）：汇率三层降级 / 缓存 / 兜底（`fx.py` 100% 覆盖）。
- 新增 `test_pos_financials_extra.py`（6 条）：挂账结账 / 挂账退款 / 供应商付款 / 超付拒绝 / OEM 歧义。
- 新增 `test_daily_close_financials.py`（3 条）：日结正向 / 退款 / 开支，**用 TZ 环境变量模拟三个时区验证稳定**。
- 新增 `test_sqlite_fk.py`（2 条）：外键强制行为。
- `test_clients_logic.py` 补定向核销测试。
- CI 加 `TK_SQLITE_FK=1` job。
- **全量回归：151 passed / E2E 36 passed**。

### 🗑️ 清理 (Removed)
- 删除 `pos.py` 40 行重构残留死代码（`_is_debt_payment` / `_resolve_part` / `_resolve_base_qty`）。
- 删除 7 个本地 `.bak` 文件 + 3 个 `deploy/` 下的 `.bak`。

详见 [docs/architecture/timezone-policy.md](../architecture/timezone-policy.md)。

---

## [Unreleased] - 2026-11-07 错误处理、迁移链、E2E 与契约收敛

### 🐛 修复 (Fixed)
- **422 错误不可读**：新增 `formatApiError` / `readApiError`，全仓 47 处 `err.detail` 拼接统一替换；`[object Object]` 不再出现，改为 `field: msg`。
- **资金路径丢 traceback**：7 处 `print(f"err: {e}")` 改为 `logger.exception(...)`。
- **`PosView` 结账崩溃**：422 时 `errMsg` 为数组，`errMsg.toLowerCase()` 抛异常——已修。
- **迁移链 SQLite 跑不起来**：4 个迁移改为"先探针、再变更"，SQLite/PG 双通；补齐被误删的 5 个索引；历史库自动 stamp 到 baseline。
- **E2E 长期红**：vite proxy 硬编码 8000，而 E2E 后端起在 8001，所有用例 `ECONNREFUSED`。改为 `PW_API_BASE` 可覆盖，本地默认仍是 8000。
- **`update_part` 覆盖 `cost_price`**：不传该字段时被重置为 `"0.00"`，修正为"不传 = 保持原值"。
- **102 处断裂 Tailwind 类名**：`bg-surface-raised /50` 的空格导致 `/50` 被丢弃，分 3 批修复。

### 💅 优化 (Changed)
- **`POST /api/parts` 契约收敛**：`PartCreate` / `PartUpdate` 两个模型取代 26 个散落的 `Form(...)`；新增 JSON 端点 + 图片端点；旧 multipart 端点移除。
- **`PartsView` 拆分**：1581 → 1059 行，抽出 `RestockSuggestions` / `PartLabelModal` / `PartReadView` / `PartEditForm` 四个组件。
- **旧迁移链清理**：删除 `alembic/versions.bak/`，stub 坑归档到 README。

### 🧪 测试 (Tests)
- 新增 `test_parts_json_contract.py`（JSON 端点契约）、`test_migrations.py`（迁移链回归）。
- 新增 `parts-edit.spec.js`（配件编辑：利润率联动售价 + 保存链路）。
- E2E 结束后加 `alembic check`，校验 schema 无漂移。
- **全量回归：pytest 129 passed / E2E 绿**。

详见 [docs/history/error-handling-migration-e2e-refactor-2026-11-07.md](error-handling-migration-e2e-refactor-2026-11-07.md)。

---

## [Unreleased] - 2026-11-05 移动端业务闭环与商业级维护中心

### 🚀 新增功能 (Added)
- **商业级维护中心**：PC 端新增 `Seguridad`(改密)、`Hardware`(打印机诊断)、`Sistema`(版本检测) 模块。
- **数据恢复 (Restore)**：维护中心支持一键恢复历史备份，带高危二次确认。
- **移动端真实盘点/补货**：从假动作升级为真实入库/生成 PO，支持行内保存与边界校验。
- **修改密码全端打通**：PC 端与移动端均可自助修改密码。
- **列表到底提示**：新增 `<ListEndHint>` 组件，移动端 6 处列表接入。
- **全局高级 Toast**：新增 `<GlobalToast>`，统一全站成功/失败轻提示，修复 PC 端历史遗留的提示瘫痪 Bug。

### 💅 优化 (Changed)
- **移动端 5 页统一样式**：Dashboard/Products/OrderHistory/Clients/Settings 全面对齐 Design Token。
- **深色模式加固**：清理大量 `dark:` 前缀冗余与 Emoji，修复多处白块残留。
- **软键盘适配**：移动端盘点页改用“行内保存”，彻底解决键盘遮挡底部按钮的痛点。

### 🐛 修复 (Fixed)
- **auth.py 500 报错**：修复修改密码接口缺失与 `log_action` 参数漏传。
- **E2E 离线测试**：修复极端断网刷新时，Playwright 键盘事件失效导致的 `pos-offline-search` 挂起。
- **移动端客户搜索**：修复“搜索受 tab 过滤”的 UX 缺陷，现在搜索会全局跨 tab 匹配。

### 🧪 测试 (Tests)
- 新增 `list-end-hint.spec.js` 与 `mobile-dark-mode.spec.js`。
- **全量回归：35 passed / 0 failed**。

---

## [Unreleased] - 2026-11-05 移动端业务闭环与商业级维护中心

### 🚀 新增功能 (Added)
- **商业级维护中心**：PC 端新增 `Seguridad`(改密)、`Hardware`(打印机诊断)、`Sistema`(版本检测) 模块。
- **数据恢复 (Restore)**：维护中心支持一键恢复历史备份，带高危二次确认。
- **移动端真实盘点/补货**：从假动作升级为真实入库/生成 PO，支持行内保存与边界校验。
- **修改密码全端打通**：PC 端与移动端均可自助修改密码。
- **列表到底提示**：新增 `<ListEndHint>` 组件，移动端 6 处列表接入。
- **全局高级 Toast**：新增 `<GlobalToast>`，统一全站成功/失败轻提示，修复 PC 端历史遗留的提示瘫痪 Bug。

### 💅 优化 (Changed)
- **移动端 5 页统一样式**：Dashboard/Products/OrderHistory/Clients/Settings 全面对齐 Design Token。
- **深色模式加固**：清理大量 `dark:` 前缀冗余与 Emoji，修复多处白块残留。
- **软键盘适配**：移动端盘点页改用“行内保存”，彻底解决键盘遮挡底部按钮的痛点。

### 🐛 修复 (Fixed)
- **auth.py 500 报错**：修复修改密码接口缺失与 `log_action` 参数漏传。
- **E2E 离线测试**：修复极端断网刷新时，Playwright 键盘事件失效导致的 `pos-offline-search` 挂起。
- **移动端客户搜索**：修复“搜索受 tab 过滤”的 UX 缺陷，现在搜索会全局跨 tab 匹配。

### 🧪 测试 (Tests)
- 新增 `list-end-hint.spec.js` 与 `mobile-dark-mode.spec.js`。
- **全量回归：35 passed / 0 failed**。

---

## [Unreleased] - 2026-11-05 移动端列表页"到底/空态"提示

### 🚀 新增功能 (Added)
- **统一列表到底提示**：新增 `<ListEndHint>` 组件，移动端所有列表滑到底部时淡入 `No hay más :(`。
- **空列表专属文案**：无数据时显示 `Aquí no hay nada :(`，与"没有更多"区分。
- **内容不满一屏不显示**：2~3 条数据时不出现提示，避免视觉突兀。
- **覆盖范围**：Dashboard / Products（商品+盘点）/ OrderHistory / Clients（列表+还款记录弹窗），共 6 处挂载点。

### 🧪 测试 (Tests)
- 新增 `e2e/list-end-hint.spec.js`：验证 empty + end + 深色三种状态。
- **全量回归：35 passed / 0 failed**（基线从 34 更新为 35）。

### 📝 说明 (Notes)
- 补货 Tab 不接入（"库存健康"是正面提示）。
- Settings 页不接入（无列表）。

---

## [Unreleased] - 2026-11-05 移动端统一样式与深色模式加固

### 🎨 样式 (Style)
- **移动端 5 页统一样式**：Dashboard / Products / OrderHistory / Clients / Settings 全面对齐 PC 端 Design Token（`bg-surface` / `text-primary` / `bg-accent` / `text-danger` / `text-success` / `text-warning` / `text-info`）。
- **深色模式零白块**：删除全站 `dark:` 前缀冗余，语义 Token 自动接管；`style.css` 的 `.dark` 补 `--color-surface-raised` 显式覆盖。
- **安全区适配**：移动端所有固定底部元素（操作栏 / FAB / 收款按钮）改用 `pb-[calc(env(safe-area-inset-bottom)+Npx)]`，修复 iPhone 底部横条遮挡。
- **图标去 emoji**：`⚠️` / `✅` / `❌` 等状态 emoji 全部替换为 lucide 矢量图标，跨 OS 显示一致。

### 🐛 修复 (Fixed)
- **MobileScannerModal**：`lastScannedCode` 缺 `.value` 导致 Vite 8 build 阻塞。
- **MobileOrderHistoryView**：模板结构破碎（header 中间被插入 `</template>`），导致"下载收据"按钮和详情下半部分不渲染。
- **MobileClientsView**：搜索受 tab 过滤，默认"Con Deuda" tab 下搜不到无欠款客户；改为"有搜索词时跨 tab 全库搜索"。
- **MobileSettingsView**：版本号在根 `<div>` 外，形成多根节点导致布局抖动。
- **MobileLayout**：底部 5 Tab 文案永远西语（`const lang = "es"` 写死），改为跟随用户当前语言。
- **MobileDashboardView**：利润卡空图标盒补 `TrendingUp` 图标；"查看全部"改用 `CustomEvent` 替换 `$parent` 反模式。

### 🧪 测试 (Tests)
- 新增 `mobile-dark-mode.spec.js`：深色模式下扫描 5 个 Tab，检测面积 ≥100×100 且背景 RGB 均 >240 的可见元素，全部通过。
- 修复 `mobile-clients.spec.js` 超时：根因是默认 tab 过滤，页面侧修复后测试加"先点 Todos"作为防御性冗余。
- **全量回归：34 passed / 0 failed**（前文档记录 29/34/35 存在混乱，本次统一以 34 为基线）。

### 📝 说明 (Notes)
- 收据预览区（`bg-white text-black`）**保留**：`toPng` 导出需要真实白底黑字，不接 Token。
- 主视觉卡固有色渐变（Products emerald、OrderHistory blue-indigo、Clients rose）**保留**：属"卡片固有色"，与主题色解耦。

---

## [Unreleased] - 2026-11-04 移动端全模块重构与全局体验升级

### 🚀 新增功能 (Added)
- **移动端客户 CRM**：新增客户 CRUD、账龄看板、历史订单明细、一键收款、WhatsApp 唤起、图片分享、GPS 导航、复制电话/RIF。
- **移动端商品管理**：新增商品 CRUD、手机拍照上传、扫码查货、多级价格展示、库存快捷加减、低库存过滤及智能补货。
- **移动端交易历史**：新增交易流水卡片展示、按类型筛选（全部/出库/入库）、全屏详情查看。
- **移动端 UI 规范**：全局彻底移除“抽屉+遮罩”模式，改为原生全屏推入，并全局接入“左侧右滑返回”手势。
- **PC 端催款单**：PDF 格式全面重构（横版多页、动态配置读取），并支持一键生成高清 PNG 图片发送给客户。

### 🐛 修复 (Fixed)
- **移动端穿透与手势**：修复移动端详情页背景透明穿透、底层页面滑动冲突，修复下拉关闭手势失效与卡顿问题。
- **图标与生命周期**：修复移动端 `CheckCircle2` 等图标未引入报错、`onUnmounted` 生命周期缺失导致的崩溃。
- **表单校验**：修复 RIF 正则校验，完美兼容 `J-12345678-9` 格式；修复单条客户查询接口返回值残缺的问题。
- **PWA 缓存**：修复 Service Worker 导致 API 数据不刷新、页面长等不出来的问题。
- **全局样式**：清理 `style.css` 中导致暗黑模式半透明的强制 `!important` 覆盖。

### 💅 修改 (Changed)
- 将全局系统的硬编码颜色统一替换为语义化 Token（`bg-surface` 等）。
- 统一各页面表格行悬浮样式，移除导致掉帧的复杂渐变。
- 移动端所有表单和详情页彻底移除 90vh 限制与圆角，实现百分百沉浸式全屏。

# 更新日志 (Changelog)

## [Unreleased] - 客户账龄与财务管理升级

### 🚀 新增功能 (Added)
- **客户编号管理**：客户模型新增 `client_code` 字段，支持手动输入公司编号（如 TK0000），并同步至前端表单。
- **信用额度与账期录入**：前端客户表单新增“信用额度”和“账期”输入，业务员可灵活配置客户资质。
- **客户账龄报表 (AR Aging)**：新增后端接口 `/api/clients/{id}/aging` 及前端侧边栏四宫格看板，直观展示“未到期 / 1-30天 / 31-60天 / 60天以上”的欠款分布。

### 🐛 修复与优化 (Fixed & Optimization)
- **打通财务核销链路**：重写 POS 挂账逻辑，自动计算并写入 `due_date` 及 `payment_status`。
- **FIFO 自动还款核销**：重写 `repay` 接口，客户还款时系统自动按“到期日由老到新”的顺序抵扣具体订单，并更新单据状态。
- **修复前端组件崩溃**：解决了 `ClientsView.vue` 中 `watch` 监听在变量初始化前执行导致的白屏问题。
- **Alembic 迁移兼容**：修复自动生成脚本中的 `sqlmodel.sql.sqltypes.AutoString` 报错。

---
## [Unreleased] - 前端优化与修复

### 🚀 优化 (Optimization)
- **全面清理硬编码颜色**：批量将前端 87 个文件中的 `bg-white` / `text-slate-*` 等旧类名替换为语义化 Design Token (`bg-surface` / `text-primary` / `border-line`)，彻底解决深色模式适配残留。
- **引入 EAN-13 扫码支持**：移动端扫码组件从 `jsQR` 升级为 `@zxing/browser`，在保留原二维码扫码能力的基础上，新增了对商品一维条形码（EAN-13）的极速识别支持。

### 🐛 修复 (Fixed)
- **修复供应商搜索失效**：解决了 `ProcurementCenterView` 和 `SuppliersView` 之间的搜索词状态未透传的问题，现在顶部搜索框可以精准过滤供应商列表。
- **修复组件崩溃**：补全了 `SuppliersView.vue` 中缺失的 `onUnmounted` 生命周期钩子，修复了切换到供应商 Tab 时组件静默崩溃导致白屏的问题。
- **修复 E2E 测试**：为采购中心的 Tab 添加了 `data-testid`，移除了测试中的 `await await` 语法错误，并修复了测试残留数据污染问题。

---
本项目的所有重要更改都会记录在此文件中。
格式基于 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.0.0/)，
并且本项目遵循 [语义化版本](https://semver.org/lang/zh-CN/)。

## [Unreleased] - 待发布
*(开发中的新功能)*

## [4.5.0] - 2026-11-03

### 🚀 重大更新 (BREAKING CHANGES)
- **品牌全面升级**：系统名称由 `Tostiyk ERP` 正式更名为 `TOS ERP`。
- **数据库重命名**：底层数据库文件由 `tostiyk_erp.db` 更改为 `tos_erp.db`。
- **前端缓存刷新**：PWA Service Worker 缓存名修改为 `tos-erp-*`，旧版客户端需刷新一次以清理缓存。

### 修复 (Fixed)
- 修复了历史遗留的 UI 拼写错误（`TOSTIKYK` -> `TOS`），涉及侧边栏、主看板标题、客户对账单及小票打印。

### 保留 (Preserved)
- 为保持向后兼容，以下硬编码标识保持不变：
  - 桌面端加密盐 `Tostiyk_ERP_Secret_2026` 及数据目录 `TostiykERP_Data`（保证旧版用户激活与数据正常）。
  - 打印代理程序 `TostiykPrintAgent.exe`（已交付客户，不改名）。
  - 前端 localStorage 登录 Token 及 IndexedDB 名称（避免用户强制掉线与离线订单丢失）。
  - 实体公司名称及邮箱（如 `AUTOPARTES VENEZUELA`，用于抬头和小票）。

### 新增 (Added)
- **财务账龄分析 (AR/AP)**：新增客户应收与供应商应付的账龄报表接口，支持导出带“未逾期 / 逾期 1-30 天 / 逾期 30 天以上”分桶的 CSV 文件。
- **账期管理**：客户与供应商模型新增 `payment_terms` 字段，销售挂账与采购收货时系统自动计算到期日。
- **智能补货闭环**：库存管理页新增智能补货功能，勾选商品后可一键生成采购单，跨组件自动跳转并填单。
- **分页跳转**：库存、采购、客户列表新增“精准跳页 (Go to)”输入框与双日期范围过滤。

### 修改 (Changed)
- **菜单结构优化**：移除左侧独立的“库存盘点”菜单，将其整合至“库存管理”的顶部按钮，页面切换更紧凑。
- **UI 规范统一**：全面清理硬编码 Emoji，统一使用 Lucide 矢量图标（Package / ShoppingCart）；统一下拉菜单、按钮样式及页面标题字号。
- **分页策略**：三大核心模块统一切换为每页显示 20 条记录。

### 修复 (Fixed)
- **报价转收银 Bug**：修复报价单携带客户 ID 转入收银台时丢失客户信息的链路错误。
- **白屏崩溃**：修复因缺失 `defineEmits` 声明导致报价历史转收银时的 Vue 白屏问题。
- **ESC 快捷键冲突**：修复弹窗打开时按 ESC 键误触退出页面的冒泡 Bug。
- **E2E 测试数据**：修复 `global-setup.js` 中商品初始化被注释的问题，保证离线结账等测试正常运行。

### 测试 (Tests)
- 更新了 `inventory-audit.spec.js` 的导航路径以适配新的盘点入口。
- 完成全量回归测试：后端 55 个 Pytest 测试、前端 29 个 Playwright E2E 测试全部通过（0 Failed）。

## [4.4.0] - 2026-10-26
*(历史版本，详见 TOSTIYK ERP 维护存档.md)*

---

## [2026-11-03] - 系统 UI 规范重构与性能优化

### 🐛 Bug 修复 (Bug Fixes)
- **采购模块**：删除了冗余的 `POST /api/purchase-orders/create` 接口，统一保留 RESTful 风格的 `POST /api/purchase-orders`。
- **打印模块**：恢复了 `main.py` 中 `printer` 路由的注册，修复了打印代理无法使用的问题。
- **认证模块**：新增了 `PUT /api/auth/password` 接口及前端修改密码弹窗，支持员工/管理员自助修改密码。

### 💅 UI 规范与适配 (UI/UX)
- **色彩 Token 统一**：全面清理了前端 1200 多处硬编码的 `bg-white` / `text-slate-xxx`，统一替换为语义化 Token（`bg-surface` / `text-primary` 等）。
- **暗黑模式重构**：删除了数百处多余的 `dark:xxx` 前缀及 `style.css` 中的历史 `!important` 补丁，实现全站深色模式由底层 CSS 变量自动接管。
- **视觉一致性**：统一了全站的圆角规范（`rounded-xl`），移除了过大的非标圆角。

### 🚀 性能优化 (Performance)
- **路由懒加载**：重构了 `App.vue`，将数十个业务视图改为 `defineAsyncComponent` 异步加载，显著加快首屏渲染速度。
- **Echarts 瘦身**：将 `TrendChart.vue` 中的 Echarts 全量引入改为按需引入，图表库体积从 1.1MB 大幅缩减至 618KB。

### 🧹 项目瘦身与架构 (Chore)
- 清理了 `backups/` 中的测试期数据库备份文件、`uploads/` 中的测试 PDF 报价单。
- 移除了废弃的 `PinOverrideModal.vue` 组件及大量 Playwright 测试残留。
- 新增了 `docs/FRONTEND_GUIDELINES.md` 前端开发规范文档。
- 优化了主目录结构，将 Docker 及 Nginx 配置统一收纳至 `deploy/` 目录。
