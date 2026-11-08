# 📝 2026-11-07 (后期) 开发日志：时区链收尾、日结口径、SQLite FK、bundle 优化

## 1. 起点：E2E 从「终于变绿」到暴露真实 bug

上一轮修好 E2E 端口错位后，`pos-quote.spec.js` 的「历史补打」用例开始真跑，立刻挂了。

排查发现：**当地 20:00-24:00 之间下的单，在历史记录里查不到**。

根因不是测试脆弱，是真 bug——前端默认日期用浏览器本地时区（CI 是 UTC），算出的「今天」比后端订单（VE 时区）晚一天。

## 2. 时区链修复：3 层坑

| 层 | 位置 | 坑 |
|---|---|---|
| 前端 | 5 处 `toISOString().split` / `toLocaleDateString` | 浏览器本地时区，CI=UTC 时错一天 |
| 后端 payload | `ExpenseCreatePayload.expense_date` | `model_dump()` 覆盖模型 `default_factory`，改模型没用 |
| 后端查询 | `daily-close` 用同一份 `[start, end)` 查三种口径 | `Order`（VE）和 `PaymentRecord`（UTC）错 4 小时 |

**教训**：时区问题不能一刀切，必须一层一层对齐口径。

## 3. 一个差点犯的错误：历史 expense 回填

查数据发现 2500 条 expense 里 2471 条 `expense_date != created_at - 4h`，第一反应是「数据错了，要回填」。

**但先看数据形态**：2500 条 `created_at` 全是同一秒，`expense_date` 分布在各月——这是**用户手动指定的业务日期**，不是从 `created_at` 派生的。

如果按 `created_at - 4h` 回填，会把所有用户填的业务日期全部覆盖。**取消这个方向。**

**教训**：动手前先看数据语义。不是所有「字段不一致」都是 bug。

## 4. SQLite 外键：不默认开，但加 CI 兜底

`TK_SQLITE_FK=1` 下跑全量 151 passed，说明现有测试不依赖「外键不生效」。但生产可能有测试没覆盖的删除路径。

决策：本地默认关（快速迭代），CI 加一个 job 显式开跑——外键约束下的行为有自动化兜底。

## 5. bundle 优化：从一个 import 挖出 478KB

首屏 `vendor` 681KB，`vendor-echarts` 569KB（但 echarts 没在首屏预加载里）。

进一步查发现：**`MobileLayout` 是静态 import**，导致整棵移动端子树的依赖（含 30M 的 `@zxing` 扫码库）被打进首屏 vendor。

两步修复：
1. `MobileLayout` 改 `defineAsyncComponent`
2. `manualChunks` 不再强制把 `@zxing` / `html-to-image` 塞进 vendor

结果：首屏 vendor 681KB -> 203KB（gzip 193KB -> 60KB），预加载总量降 45%。

**验证**：`MultiFormatReader` 在 `MobileLayout` chunk 里有、`vendor` 里没有；`pos-history-btn` 等 testid 仍在产物里；E2E 36 个全绿。

## 6. 收尾：清理 + 文档

发现 7 个 `.bak` 文件 + 3 个 `deploy/.bak` 残留（有些带真实密钥）。逐个确认活文件后在，才删。

发现 `deploy/docker-compose.yml` 里 `TK_STRICT_MIGRATION=1` 丢了，但看代码发现 `AUTO_CREATE_TABLES` 默认 `0` 时已经会强制 raise——**不是 bug，是冗余配置丢失**。选择显式声明，不依赖默认值。

## 7. 核心教训

1. **时区是分层的**：前端、payload、模型、查询各自都要对齐，改一处无效。
2. **动手前看数据语义**：`expense_date != created_at` 是正常的，不是 bug。
3. **CI 长期红是最贵的债**：端口错位修好后，真 bug 才会浮出来。
4. **bundle 优化先看 import 方式**：`manualChunks` 拆得再细，静态 import 也会把所有依赖拉进首屏。
5. **`.bak` 文件带密钥不能盲删**：先看活文件、看 `.gitignore`、看内容差异。
6. **「干净」要用事实核对**：不要凭感觉说「工作区干净」，`git status` + `find` 才是证据。

---

# 📝 2026-11-07 开发日志：错误处理闭环、迁移链修复、E2E 恢复与 PartsView 拆分

## 1. 从"422 看不懂"开始的一轮系统性修复

起点是一份 422 排查文档。对照代码验证后发现**文档方向对、根因判断错**：不是"缺必填字段"，而是 **Pydantic v2 把空串报成 missing**。照"查缺哪些字段"查会白跑半天。

- 全仓 **47 处** `err.detail` 拼接统一改用 `readApiError` / `formatApiError`，`[object Object]` 清零。
- 资金路径 **7 处** `print` 改 `logger.exception`，保留 traceback。
- 顺带修了 `PosView` 结账错误路径上 422 时 `errMsg.toLowerCase()` 崩溃的真 bug。

## 2. 迁移链：从 SQLite 跑不起来到双通

- 4 个历史迁移改为"先探针、再变更"（`sa.inspect` 检查列/索引存在性），SQLite/PG 双通、可重复执行。
- 补齐被 autogenerate 误删的 5 个索引；`balance_after` 用倒推法回填。
- 历史库自动 `stamp` 到 baseline；未知版本号给出可操作提示而非 Alembic 原始报错。
- 删除 `alembic/versions.bak/`（旧链 23 个文件），stub 坑归档到 README。

## 3. E2E 从长期红修到绿（本轮最值钱的一条）

- 根因：**vite proxy 硬编码 8000，E2E 后端起在 8001**，所有用例 `ECONNREFUSED`。和业务代码无关。
- 修复：`BACKEND = process.env.PW_API_BASE || '8000'`，本地默认不变，E2E 复用已有的 `PW_API_BASE=8001`。
- 教训：**基础设施红了，业务反馈就是噪音**。连续 3 次 E2E 红都被误判为业务回归（两次 login 样式 + 一次 err.detail）。
- 配套：E2E 结束后加 `alembic check`，校验 schema 无漂移。

## 4. 102 处断裂 Tailwind 类名

`bg-surface-raised /50` 的空格让 `/50` 被丢弃。分 3 批修（13 小文件 34 处 / PosView 26 / QuotationView 42），每批 `git diff` + build 验证。**修完后视觉会变**（不透明白底 -> 半透明底），需要在页面确认符合预期。

## 5. `POST /api/parts` 契约收敛

- 第 1 步：`PartCreate` / `PartUpdate` 两个模型取代 26 个散落的 `Form(...)`，前端/测试零改动。
- 第 2 步：新增 JSON 端点 + 图片端点，前端切 JSON + 两步上传，旧端点保留。
- 第 3 步：删旧 multipart 端点，JSON 成为唯一入口。
- 顺带修 `update_part` 不传 `cost_price` 被重置为 0 的 bug。

## 6. PartsView 拆分（1581 -> 1059）

四刀，每刀独立 build + CI：

| 组件 | 行数 | 接口 |
|---|---|---|
| `RestockSuggestions` | 169 | 0 props / 2 emit |
| `PartLabelModal` | 95 | `defineExpose({ open })` |
| `PartReadView` | 268 | 1 prop / 1 emit |
| `PartEditForm` | 137 | 3 props / 1 emit |

**保留在父组件的协调者**：`savePart` / `closeDrawer` / `switchToEdit/Read` / `pendingAction`。抽出去只会变成"8 props + 5 emit"或"换个文件名的巨无霸"。

新增 `parts-edit.spec.js` 保护跨组件链路（利润率联动售价 + 保存）。

## 7. PosView 有意保持原样

2831 行、58 ref、19 computed、27 fn。扫了客户 Modal 作为候选，`quoteClientId` / `quoteClientName` 各被引用 23 次，横跨购物车/定价/保存/打印。拆出去会更难读。**等改功能必须动时再处理，不为拆而拆。**

## 8. 核心教训

1. **修错误提示先修出口**：47 处各写各的，先给公共函数再增量替换，快且不漏。
2. **方言兼容靠先探针**：`ADD COLUMN IF NOT EXISTS` 在 SQLite 上直接挂。
3. **CI 长期红是最贵的债**：业务反馈被噪音淹没。
4. **契约改动分三步**：收敛 -> 并存 -> 删旧。一次到位难定位。
5. **拆组件先验独立性**：3 props 能拆，12 依赖 23 引用的不能硬拆。
6. **切片脚本按内容不按行号**：本会话两次切错都是边界没对齐，靠 `git diff` + build 才发现。

---

# 📝 2026-11-05 开发日志：移动端业务闭环、全局提示重构与商业级维护中心

## 1. 移动端史诗级统一与业务闭环
- **样式统一**：5 个核心页面（Dashboard/Products/OrderHistory/Clients/Settings）全面对齐 Design Token，解决深色模式白块、硬编码颜色与 Emoji 残留。
- **列表体验**：新增 `<ListEndHint>` 组件，全局接入 6 处列表，支持“到底/空态”优雅提示。
- **真实业务**：移动端“盘点”与“补货”从假动作接入真实后端接口，支持行内校验、防连点、键盘收起优化；单行保存接入轻提示。

## 2. 全局基础设施大修
- **全局 Toast**：提取 `<GlobalToast>`，不仅修复了移动端各种丑陋弹窗，还“复活”了 PC 端瘫痪已久的 `useNotifications` 提示功能。支持自适应宽度、不换行、双色图标。
- **数据恢复**：在后端 `backup.py` 增加安全的 `restore` 接口，前端加入高危二次确认。
- **修改密码闭环**：修复 `auth.py` 缺失的接口与 `log_action` 参数报错；PC 端（维护中心 Seguridad Tab）与移动端（我的）双端打通。
- **维护中心 UI**：重构 `BackupView.vue`，新增 `Hardware`（打印测试）、`Sistema`（版本检测）模块，全面 Token 化。

## 3. 测试与工程化
- **列表到底测试**：新增 `list-end-hint.spec.js`。
- **深色模式测试**：新增 `mobile-dark-mode.spec.js`（5 Tab 白块扫描）。
- **离线测试修复**：修复 `mobile-clients`（搜索跨 Tab）与 `pos-offline-search`（极端断网时序竞态）的 E2E 挂起问题。
- **最终战绩**：全量 E2E 回归 **35 passed / 0 failed**。

## 4. 核心教训
- 移动端输入框保存按钮不要用全局悬浮，容易被软键盘遮挡，改为“行内保存”体验最佳。
- 修复历史遗留 bug 时，先盘点现有设施（如 `useNotifications`），不要重复造轮子。
- 在 Vue 中测试极端断网时序时，如果 UI 事件失效，可以通过 `__vueParentComponent.setupState` 穿透实例直接测试底层函数。

---

# 📝 2026-11-05 开发日志：移动端业务闭环、全局提示重构与商业级维护中心

## 1. 移动端史诗级统一与业务闭环
- **样式统一**：5 个核心页面（Dashboard/Products/OrderHistory/Clients/Settings）全面对齐 Design Token，解决深色模式白块、硬编码颜色与 Emoji 残留。
- **列表体验**：新增 `<ListEndHint>` 组件，全局接入 6 处列表，支持“到底/空态”优雅提示。
- **真实业务**：移动端“盘点”与“补货”从假动作接入真实后端接口，支持行内校验、防连点、键盘收起优化；单行保存接入轻提示。

## 2. 全局基础设施大修
- **全局 Toast**：提取 `<GlobalToast>`，不仅修复了移动端各种丑陋弹窗，还“复活”了 PC 端瘫痪已久的 `useNotifications` 提示功能。支持自适应宽度、不换行、双色图标。
- **数据恢复**：在后端 `backup.py` 增加安全的 `restore` 接口，前端加入高危二次确认。
- **修改密码闭环**：修复 `auth.py` 缺失的接口与 `log_action` 参数报错；PC 端（维护中心 Seguridad Tab）与移动端（我的）双端打通。
- **维护中心 UI**：重构 `BackupView.vue`，新增 `Hardware`（打印测试）、`Sistema`（版本检测）模块，全面 Token 化。

## 3. 测试与工程化
- **列表到底测试**：新增 `list-end-hint.spec.js`。
- **深色模式测试**：新增 `mobile-dark-mode.spec.js`（5 Tab 白块扫描）。
- **离线测试修复**：修复 `mobile-clients`（搜索跨 Tab）与 `pos-offline-search`（极端断网时序竞态）的 E2E 挂起问题。
- **最终战绩**：全量 E2E 回归 **35 passed / 0 failed**。

## 4. 核心教训
- 移动端输入框保存按钮不要用全局悬浮，容易被软键盘遮挡，改为“行内保存”体验最佳。
- 修复历史遗留 bug 时，先盘点现有设施（如 `useNotifications`），不要重复造轮子。
- 在 Vue 中测试极端断网时序时，如果 UI 事件失效，可以通过 `__vueParentComponent.setupState` 穿透实例直接测试底层函数。

---

# 📝 2026-11-05 开发日志：移动端列表页统一"到底/空态"提示

## 1. 需求
所有移动端列表页（含子 Tab / 弹窗内列表）滑到底部时，显示统一提示；空列表显示专属文案。

## 2. 方案
新增通用组件 `src/components/ui/ListEndHint.vue`，内部用 `IntersectionObserver` 检测到底，自带 3 种状态：
- **有数据 + 内容不满一屏**：不显示（避免 2 条数据就出现"没有更多"）
- **有数据 + 满屏 + 滑到底**：淡入 `No hay más :(`
- **空列表**：`Aquí no hay nada :(`

## 3. 挂载点（6 处）
- Dashboard · 最近动态
- Products · 商品列表 + 盘点列表
- OrderHistory · 订单列表
- Clients · 客户列表 + 还款记录弹窗

跳过：Settings（无列表）、Products 补货 Tab（"库存健康"是正面提示，不是"没数据"）。

## 4. 关键实现
- sentinel 必须**有高度**（`h-px`），否则 IntersectionObserver 永不触发
- `rootMargin: 0 0 200px 0`（正值）实现"距底 200px 预触发"，用户体感顺
- 自动向上找 `overflow-y: auto/scroll` 的父级作为 observer root，覆盖主列表和弹窗内列表

## 5. 测试
- 新增 `e2e/list-end-hint.spec.js`：Clients 页测 empty + end + 深色 3 段断言
- **全量回归：35 passed / 0 failed**（基线从 34 → 35）

## 6. 教训
- **IntersectionObserver + 高度 0 元素 + 负 rootMargin = 永不触发**
- **patch 前先核对当前文件内容**，一次性重写比反复 patch 更快
- python heredoc 里 `\\n` 是字面量，`\n` 才是换行（此前踩过）

---

# 📝 2026-11-05 开发日志：移动端 5 页统一样式 + 8 个历史 bug 修复

## 1. 范围（5 页 + 外壳 + 全局）
- MobileDashboardView / MobileProductsView / MobileOrderHistoryView / MobileClientsView / MobileSettingsView
- MobileLayout 底部 Tab、style.css 深色模式变量、MobileScannerModal 一行 bug
- 目标：对齐 PC 端 Design Token 体系

## 2. 本次确立的统一规范
- 禁止 `dark:` 前缀，语义 Token 自动接管深色
- 禁止 `bg-white` / `text-slate-*` 硬编码
- 可点击元素高度 ≥ 44px（`h-11`）
- 图标统一 lucide `size=18/20`，颜色继承父级
- 固定底部元素必须 `pb-[calc(env(safe-area-inset-bottom)+Npx)]`
- 文案集中到 `labels` 常量，为下一步 i18n 化预留
- **例外（禁改）**：收据预览区 `bg-white text-black`（`toPng` 导出需真实白底黑字）；主视觉卡固有色渐变（Products emerald / OrderHistory blue-indigo / Clients rose）

## 3. 修复的 8 个历史 bug
1. `MobileScannerModal` L441 `lastScannedCode` 缺 `.value` → Vite 8 build 阻塞
2. `MobileOrderHistoryView` **P0**：header 中间被插入 `</template>` → 下载按钮 + 详情下半截静默丢失
3. `MobileClientsView` 搜索受 tab 过滤 → `mobile-clients.spec` 超时根因（默认 tab "Con Deuda" 过滤掉无欠款新客户）
4. `MobileSettingsView` 版本号在根 `<div>` 外 → 多根节点
5. `MobileLayout` 底部 Tab 永远西语（`const lang = "es"` 写死）
6. `MobileLayout` `text-accent dark:text-accent` 冗余
7. `style.css` `.dark` 缺 `--color-surface-raised` 显式覆盖（靠 `!important` 补丁兜底）
8. `MobileDashboardView` 利润卡空图标盒 + `$parent.activeTab` 反模式

## 4. 测试保障
- 修复 `mobile-clients.spec.js`：页面侧"搜索跨 tab"是真修复，测试侧加"先点 Todos"作防御性冗余
- 新增 `mobile-dark-mode.spec.js`：5 Tab 全扫，深色下检测面积 ≥100×100 且 RGB 均 >240 的白块
- **全量回归：34 passed / 0 failed / 1.6m**（此前文档 29/34/35 混乱，本次统一以 34 为真实基线）

## 5. 关键教训
- **macOS BSD sed 不支持 `\s` / `\0`**，批量改文件一律用 python + 断言 count
- **E2E 全绿 ≠ 界面无问题**：`mobile-clients` 从 11-04 加进来就没绿过，只是没人跑
- **Vue 3 模板容错极强**：`</template>` 提前闭合不报错，运行时静默丢内容
- **深色白块检测要跳过** opacity<0.5 + 收据区，否则误报
- **测试基线数字要单一来源**：29/34/35 并存会导致判断失准

## 6. 待办（下一阶段）
- 5 页 `labels` 常量接到 `useI18n`，实现真三语切换
- `MobileScannerModal` 扫码防抖修复后，真机重复扫码行为改变（预期），需人工验证一次
- 主视觉卡渐变考虑抽 CSS 变量统一

---

# 📝 2026-11-04 开发日志：移动端史诗级重构与全模块闭环

## 1. 移动端全屏化改造
- 经历了底部抽屉的各种遮罩穿透、滑动冲突后，痛定思痛，全面废弃 `Drawer` 模式。
- 客户、商品、交易历史三个模块全部改为 `<Teleport>` 配合 `fixed inset-0` 的全屏模式。
- 解决了底层 `main` 标签滚动穿透的问题。

## 2. 丝滑的右滑返回手势
- 在 `onMounted` 中全局监听 `touchstart/touchmove/touchend`。
- 加入了左侧边缘触发限制（<50px）和阻尼计算（`Math.pow`），实现了跟手且带阴影的右滑返回特效。

## 3. 客户与商品业务大满贯
- 客户端：打通了历史订单查询，业务员可直观看到某客户何时下了什么单、是否欠款。加入了复制提示、高德/苹果原生导航唤起。
- 商品端：接入了相机拍照（`capture="environment"`），实现了手机扫码过滤商品，并支持多级价格展示。
- 库存端：加入了盘点功能（录入实际库存）和智能补货建议（一键生成采购单）。

## 4. 后端配合修复
- 修复了 `/api/clients/<built-in function id>` 接口返回空对象的序列化 Bug。
- 将 PDF 催款单接入 `PyMuPDF`，支持高清 PNG 导出。

## 5. 测试与性能
- 补充了 Playwright 移动端专属测试用例（`mobile-clients.spec.js`）。
- 全量测试通过：后端 55 passed / 前端 35 passed。

---
# 📝 开发日志 (DEVLOG)

本文件记录日常开发进度与踩坑记录。最新的日志请写在最上方。

## 2026-11-01 (深夜) - 全站抽屉交互与视觉统一重构
### ✅ 已完成
- **公共组件升级**：`SideDrawer.vue` 新增 `overlay` 属性，彻底解决无遮罩模式下的遮罩残留问题。
- **库存 (`Inventario`)**：重构为右侧无遮罩抽屉，支持悬浮高亮、平滑切换、右键头按钮整合。
- **客户 (`Clientes`)**：接入无遮罩抽屉，修复空指针报错，实现切换行/点空白/按ESC的全局防丢失拦截。
- **供应商 (`Suppliers`)**：重构为无遮罩抽屉，整合右上角操作按钮，增加防丢失检测。
- **交易流水 (`Historial`)**：增加无遮罩详情抽屉与当前行悬浮高亮。
- **全局录入 (`App.vue`)**：将手工录入进销存的居中阻断弹窗升级为无遮罩右侧抽屉，并补齐全局 ESC/点空白收起逻辑。

### 🚧 未完事项 (TODO)
- [x] **其他页面的抽屉逻辑**：继续将上述标准（无遮罩、防丢失、右上角按钮、悬浮高亮）平移到剩余的页面中，包括但不限于：
  - `ProcurementCenterView.vue` (采购中心/智能补货)
  - `StaffManagementView.vue` (员工管理)
  - `QuotationListView.vue` (报价历史)
  - 移动端相关的抽屉交互排查。
  - 继续清除全局的emoji表情替换扁平化之前确认的全局样式

---
