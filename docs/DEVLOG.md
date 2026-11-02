- - # 📋 TOSTIYK ERP 核心维护交接文档
  
    > **更新周期**：2026-10-22 至 2026-10-26
    > **文档目的**：记录系统核心底层重构、移动端 PWA 落地、商业级 Docker 交付流水线、安全审计修复以及自动化测试体系，避免回退或误改。
  
    ---
  
    ## 一、项目技术栈与架构
  
    | 维度         | 技术方案                                                     |
    | :----------- | :----------------------------------------------------------- |
    | **业务定位** | 面向委内瑞拉市场的汽配 ERP + POS 系统（支持双币种、BCV 汇率） |
    | **后端**     | FastAPI + SQLModel + SQLite + Alembic + Pytest               |
    | **前端**     | Vue 3 + Vite + Tailwind CSS + Playwright (E2E) + Vant + Lucide (Mobile) |
    | **扫码引擎** | `jsQR` (纯前端解析) + 原生 `getUserMedia` (脱离第三方库的 iOS 兼容限制) |
    | **部署交付** | Docker + Docker Compose + Nginx 反向代理                     |
    | **端适配**   | **双壳架构**：`App.vue` 根据屏幕宽度自动分流 PC 端与移动端（PWA） |
    
    ---
    
    ## 二、核心重构与业务闭环纪实
    
    ### 1. 后端与数据安全 (2026-10-22)
    - **迁移链修复**：修复了空的/`pass` 的历史迁移，改为幂等版。
    - **金额精度**：收货累加 `debt_usd` 改为 `Decimal` 计算，并在数据库端 `func.round(..., 2)`。快照型金额保持 `float`。
    
    ### 2. 前端深度重构与 UI 升级 (2026-10-23 至 24)
    - **App.vue 史诗级瘦身**：抽离了所有 CRUD 业务动作，封装为 composables。
    - **深色模式 (Dark Mode)**：实现了极简的单点循环切换按钮，全局 CSS 补丁彻底消灭了“白块”问题。
    - **流水分页重构**：`TransactionsView` 改为服务端分页，过滤逻辑上移至后端。
    - **性能极限优化**：重构 Vite 拆包策略，将 Echarts 剥离至 `vendor` 包，`FinancialView` 首屏 JS 体积从 **606KB 骤降至 23KB**。
    
    ### 3. 移动端 (Mobile) 与 PWA 架构落地 (2026-10-24)
    - **双壳并存渲染**：手机端渲染 `MobileLayout.vue`，完全独立于 PC 端。
    - **原生级交互体验**：
      - 极简底部导航栏（首页、产品、流水、客户、我的）。
      - 自研 `useSwipeBack.js` 手势组件，实现类似于 iOS 的边缘跟手滑动返回动画。
      - 骨架屏（Skeleton Loading）、页面级淡入淡出过渡动画、iOS 安全区（Safe Area）完美适配。
    - **核心数据面板**：老板驾驶舱（总资产、预估利润、应收欠款、库存预警、最近动态）、极速收款（底部抽屉式数字键盘）。
    - **沉浸式极光扫码**：采用 `jsQR` 重构，支持扫码震动与音效反馈，并在本地内存中做多路模糊匹配（OEM、名称、交叉码）。
    - **PWA 独立安装**：手写 `manifest.json` 与 `sw.js`，无需插件即可将网页一键添加到手机主屏幕。
    
    ### 4. 商业化交付与 Docker 容器化 (2026-10-25)
    - **首次启动初始化向导**：废弃了代码中写死默认管理员的做法，新增 `/api/auth/setup-status` 和 `/api/auth/setup` 接口。客户首次打开网页时，将自动进入“🚀 欢迎使用，请设置超级管理员账号”界面，实现真正的 0 数据开箱即用。
    - **黑盒镜像交付流水线**：编写 `scripts/build_delivery.sh`，一键自动构建前后端镜像，导出为 `.tar` 离线文件，并生成纯客户视角的 `docker-compose.yml` 与 `README.md`。
    - **Nginx 反向代理**：前端容器内置 Nginx，完美解决跨域问题，彻底分离前后端容器。
    
    ### 5. 深度业务闭环与体验飞跃 (2026-10-25)
    - **移动端连续扫码入库（方向 B）**：重构 `MobileScannerModal`，支持 `mode="continuous"` 不关摄像头连续扫码。集成 `jsQR` 相册识别防反光，支持手电筒开关，使用原生 DOM 实现 60fps 跟手返回动画。
    - **极速入库接口**：新增 `POST /api/inventory/stock-in`，采用原子更新防止并发超卖，极速加库存并写入流水（支持移动加权平均成本）。
    - **对账单 PDF 生成（方向 D-1/D-2）**：基于 `ReportLab` 深度定制，支持中/英/西三语切换。完美复刻公司抬头与明细表，支撑“应收（客户）”与“应付（供应商）”的财务对账闭环。
    - **移动端看板 UI 重构（方向 A）**：引入原生 CSS `scroll-snap`，将“总资产卡片”与“7 天趋势图”封装为 **全屏吸附滑动组件（尺寸强制锁定 170px）**，既节省空间又保证视觉统一。
    - **客户详情操作舱重构**：客户页底部采用 Grid 等宽布局，彻底解决按钮挤压变形问题，实现 1:1 视觉平衡。
    
    ---
    
    ## 三、本地开发与安全证书防坑指南（必读）
    
    ### ⚠️ 关于 iOS 摄像头与 HTTPS 的终极雷区
    iOS 系统（Safari 浏览器及 PWA）有极其严苛的安全沙盒策略：
    1. **在 HTTP 局域网环境下（如 `http://192.168.x.x`），iOS 会从底层物理销毁 `navigator.mediaDevices` 对象**。此时无论换什么扫码库，都绝对无法调起摄像头。
    2. **PWA 独立模式限制**：即使通过 `https` 访问，如果不是**真实受信任的域名及证书**，iOS 仍可能在“添加到主屏幕”的独立 App 模式下屏蔽摄像头。
    
    ### 💥 Playwright 测试探活死锁（HTTPS 冲突）
    若你的 `vite.config.js` 无条件开启了 HTTPS（mkcert 自签证书），Playwright 在探活 `webServer.url` 时会因证书不受信任而直接死锁卡 60 秒。
    - **解法**：我们在 `vite.config.js` 中加入了 `process.env.PW_HTTP === '1'` 的条件判断。并在 `playwright.config.js` 的 `webServer.command` 前加上 `PW_HTTP=1`。
    - 这样**本地手机开发继续走 HTTPS（扫码可用），E2E 测试自动走 HTTP（秒通）**，彻底实现双轨并行。
    
    ### 🛠️ 开发期局域网 HTTPS 调试方案
    为了在真机上测试摄像头扫码，我们在本地开发时采用了 `mkcert` 方案：
    1. 终端执行 `mkcert -install` 和生成证书命令（包含电脑局域网 IP）。
    2. 将 `key.pem` 和 `cert.pem` 放在 `frontend/` 目录下，并在 `vite.config.js` 中配置 `https` 读取它们。
    3. **手机端必须安装并信任 CA 证书**（设置 -> 通用 -> 关于本机 -> 证书信任设置）。
    4. 生产环境（SaaS 或真实域名）下，该问题将自动消失，无需额外配置。
    
    ---
    
    ## 四、自动化测试防弹衣体系
    
    ### 1. 前端 Playwright (15 个用例，约 22 秒，探活机制已修复)
    测试前通过 `global-setup.js` 自动重置测试数据（采用 **upsert 机制**，库存置 999、客户欠款清零，**完美支持无限次重跑**）。
    - **PC 端测试 (13个)**：登录、主题切换、POS 收银与挂账、报价单生成、采购收货、库存盘点、财务核销、流水分页。
    - **移动端测试 (2个)**：iPhone 14 Pro 视口下的 5 Tab 切换断言、深色模式验证。
    - **多语言正则兼容**：断言均使用正则（如 `/产品|Productos|Products/`），完美兼容中西英三语。
    
    ### 2. 后端 Pytest (9 个用例，< 1 秒)
    采用内存 SQLite (`:memory:`) 与 `dependency_overrides` 绕过鉴权，0 污染极速跑。
    - 覆盖：移动加权平均成本计算、超卖拦截、信用额度超限拦截、超额还款防御、报价单生成。
    
    ---
    
    ## 五、核心运维与常见问题排查
    
    1. **Docker 镜像缓存**：如果修改了后端代码但测试时没生效，请使用 `docker rmi tostiyk-erp-backend:v1.0 -f` 强删旧镜像，再执行 `./scripts/build_delivery.sh`。
    2. **iOS 首次加载慢/报错**：PWA 的 `sw.js` 缓存极强，若更新前端后手机端白屏，请清除 Safari 网站数据或卸载桌面 PWA 图标后重装。
    3. **`config.py` 依赖地雷**：`app/main.py` 与 `app/routers/auth.py` 依赖了 `config.py` 中的大量环境变量常量（如 `MASTER_SECURITY_PIN`、`ADMIN_PASSWORD_IS_EXPLICIT`）。切勿随意精简该文件，否则会导致 `ImportError` 容器无限重启。
    4. **容器启动顺序**：必须确保后端（FastAPI + Alembic）启动完毕后，Nginx 才能反向代理成功。
    
    ---
    
    ## 六、2026-10-26 全链路安全审计与基建加固纪实
    
    本轮修复主要针对被暴露的 API 越权、E2E 测试假绿以及前后端字段错位等问题。
    
    ### 1. 阻断 P0 级越权访问（API 加固）
    - **整库拖库阻断**：为 `backup.py`、`exports.py` 中的下载数据库、导出客户/交易/商品等 8 个核心端点，统一挂载了 `Depends(get_current_actor)` 或 `Depends(require_admin)` 鉴权依赖。
    - **打印机防护**：为 `printer.py` 的三个端点加上登录拦截，并**彻底删除了会泄露客户小票信息（姓名、金额）的 DEBUG 日志**。
    - **前端配套改造**：为了避免鉴权后前端导出按钮 401，废弃了原来裸开新窗口的 `window.open(apiUrl)`，新增 `src/utils/download.js`，全面改用带 Token 的 `apiDownload` 逻辑（支持解析 Content-Disposition 文件名）。
    
    ### 2. 拯救 E2E 测试（P0-2 修复）
    - **拔出静默吞错的毒瘤**：`global-setup.js` 中的 `try/catch` 不再静默忽略失败，改为直接 `throw` 让测试提前中断。
    - **修复不可重入的脏数据**：将 global-setup 的初始化注入逻辑改为 **幂等 Upsert**（通过 `/api/import/parts` 覆盖库存，检查客户是否存在），从此测试可以 100% 无限次重跑，不再受唯一索引报错影响。
    - **清理测试遮罩**：去掉了 `inventory-audit.spec.js` 中危险且无效的删 DOM 节点行为，改为精准的 `tr:has-text('TK-12345')` 定位，并移除了暴力的 `click({ force: true })`。
    - **独立运行环境**：`playwright.config.js` 将端口改为 `5175`，并将 `reuseExistingServer` 设为 `false`，确保测试环境的绝对纯净。
    
    ### 3. 数据库并发与配置安全
    - **并发锁缓解**：在 `app/database.py` 的 SQLite 连接回调中，追加了 `PRAGMA busy_timeout=5000`，大幅降低了报表与收银并发操作时出现 `database is locked` 的概率。
    - **生产默认值保护**：将 `app/config.py` 中的 `AUTO_CREATE_TABLES` 默认值从 `"1"` 改为 `"0"`。
    - **Git 密钥防泄漏**：执行 `git rm --cached .env`，并完善了 `.gitignore`，阻止核心密钥（JWT、PIN）继续进入版本库。
    
    ### 4. 修复 Desk (PC) 端数据看板归零 Bug
    - **根因**：前端 `useInventory.js` 绑定的字段是蛇形命名（`total_inventory_usd`），而后端 `reports.py` 返回的是驼峰命名（`totalAssetUSD`），导致数据无法渲染。
    - **解法**：在不破坏移动端现有逻辑的前提下，让后端 `reports.py` 的 Dashboard 接口**同时返回驼峰与蛇形两套字段**，实现桌面端与移动端全兼容。
    
    ---
    
    ## 七、遗留技术债与隐患清单（⚠️ 极其重要）
    
    ### 🔴 P0：必须优先解决（安全隐患）
    1. **弱口令与密钥泄露历史**：
       - 目前系统管理员密码仍为 `x`（演示环境遗留）。
       - 曾配置过的 `TK_MASTER_PIN`（超级密码）和 `TK_JWT_SECRET` 已泄露在 Git 历史记录中。
       - **处理建议**：需在交付前使用强密码覆盖现有密码，并清理 Git 历史中的 `.env` 文件记录（如使用 `git filter-repo` 或 BFG）。
    2. **PWA 缓存策略**：当前 `sw.js` 采用网络优先，若以后前端发版，已安装的 App 可能会短暂看到旧代码，需引入带版本号的 Cache（如 `tostiyk-erp-v2`）并做主动更新提示。
    3. **生产环境代理**：目前 PWA 跑在 `4173` 端口，依赖 Vite 的 `preview.proxy` 转发 API。生产环境（Nginx）需配置 `/api` 的反向代理指向后端 `8000` 端口，或使用 `.env` 设定真实的 `VITE_API_BASE`。
    
    ### 🟡 P1：需要补齐的坑
    4. **硬编码的 `test.skip`**：E2E 测试中存在 5 处硬编码的 `test.skip`（如 `app-smoke`、`pos-quote`），属于历史遗留，需排查是暂时挂起还是永久废弃。
    5. **E2E 环境变量静默失败**：除了 `app-smoke`，其他 spec 缺少 `PW_ADMIN_PASS` 时会把 `undefined` 填进表单。需统一增加 `throw` 校验。
    6. **备份与上传目录无生命周期**：`backups/` 和 `uploads/` 无限增长，需编写 `housekeeping.py` 定期清理（此任务之前已完成，需再次核查定时任务）。
    7. **移动端无图表**：目前手机端看板是纯数据卡片。如老板有强需求，后续可引入轻量级 SVG 图表（如 Chart.js）。
    
    ### 🟢 P2：长期架构优化
    8. **WAL 模式未启用**：出于对备份文件（`.db-wal`/`.db-shm`）一致性的谨慎考虑，目前仅启用了 `busy_timeout`，未启用 `journal_mode=WAL`。若未来单机并发极高，可评估切换。
    9. **CI/CD 部署**：目前已编写了 `.github/workflows/ci.yml`，只需将代码推送到 GitHub 并配置 `PW_ADMIN_PASS` Secret，即可实现自动化测试与构建。
    
    ---
    
    ## 八、给下一个维护者的 10 条忠告
    
    1. **永远用 `alembic revision --autogenerate` + 人工 review 生成新迁移**。生产环境的 `TK_AUTO_CREATE_TABLES` 必须是 `0`。
    2. **改金额累加代码时，必须有边界**。`round(..., 2)` 是最低要求，`Decimal` 是更好选择。快照型金额（只写一次）可用 `float`，累加型必须严谨。
    3. **前端跨端改动需谨慎**：`App.vue` 是双端的大脑。任何新的全局组件，先确认它在 MobileLayout 和 PC 端是否需要分别挂载。
    4. **移动端返回手势有防误触机制**：`useSwipeBack` 仅在边缘 50px 内触发，且 `dx > dy` 才生效。不要随意改动核心参数。
    5. **不要覆盖全局 E2E 测试的断言语言**：Playwright 断言必须兼容多语言（用正则），因为系统语言会随 localStorage 改变。
    6. **生产环境始终开启 `TK_STRICT_SECURITY=1`**。
    7. **不要尝试在普通 HTTP 局域网下调起手机摄像头**，这是物理限制，直接引导用户使用 PC 端扫码枪或手动输入。
    8. **每次修改核心业务，请务必运行一遍前后端自动化测试**。
    9. **扫描枪与相册识别是两套逻辑**：连续扫码模式下做了 900ms 防抖，若未来接入硬件物理扫码枪，请调整防抖时间或增加外部输入监听。
    10. **不要尝试将长列表放入毛玻璃容器**：移动端大量使用 `backdrop-blur` 会导致中低端安卓机严重掉帧，UI 优化时应保持长列表为不透明背景。
    11. **PDF 字体依赖**：对账单与报价单共用 `quotation_pdf.py` 中的 `FONT_PATH` 注册机制，若迁移环境报错，请确保系统字符集或字体文件路径可用，切勿随意使用 `<b>` 加粗（部分中文字体不支持加粗映射，会导致 ReportLab 崩溃）。
    
  - ### 5. 全站多语言深度重构与商业级风控落地 (2026-10-26 下半场)
    - **全站三语国际化 (i18n)**：
      - 彻底清洗了前端 30+ 个文件中的 1000 多处硬编码中文，实现了中文、英语、西班牙语的无缝切换。
      - 补全了动态表达式（如 `{{ isSubmitting ? '保存中...' : '保存' }}`）的多语言处理，并为登录页新增了语言切换下拉框。
      - 修复了因批量替换引发的变量未定义（`isZh`/`isEs`）、重复导入及游离代码问题，实现了浏览器控制台 0 报错、0 警告（包括解决了 Chrome 密码框 `autocomplete` 的安全警告）。
    - **店长信用风控闭环（防坏账）**：
      - **后端**：收银与报价挂账接口增加信用额度拦截。支持接收 `force_override_pin` 参数，若验证为超级 PIN，则记录审计日志（`FORCE_CREDIT_LIMIT`）并放行。
      - **前端 UI**：客户新增/编辑表单中补齐了“信用额度 (Credit Limit)”字段并实现前后端数据实时互通；在收银台/报价单触发超额时，弹出高质感的黑底玻璃拟态“店长授权 PIN”弹窗。
    - **体验与性能修复**：
      - **深色模式动画回归**：重写了 `ThemeSwitcher.vue`，接回了丝滑的 `startViewTransition` 全屏圆形扩散/收缩动画。
      - **E2E 测试满血复活**：去除了移动端和 PC 端所有的硬编码 `test.skip`，更新了多语言正则断言（如 `Total por cobrar`），使 Playwright 测试真正做到了 15 项用例无限次重跑 100% 全绿。

---

## 三、2026-10-29 至 10-30：财务账龄分析（AR/AP）与跨组件业务闭环大重构

### 1. 财务账期与账龄分析闭环
- **数据库重构**：为 `Supplier` 和 `Client` 增加 `payment_terms`（账期天数，默认 30 天）。
- **单据到期日**：采购单（PO）与销售单（Order）在收货/挂账时，自动计算 `due_date` 与 `payment_status`。
- **FIFO 精准核销**：客户还款与供应商付款时，系统自动按时间顺序（先进先出）核销对应的未结清单据，并在明细里写入 `paid_amount_usd` 与 `PARTIAL/PAID` 状态。
- **账龄报表导出**：新增 `/api/clients/aging-report` 与 `/api/suppliers/aging-report` 接口，前端支持一键导出带“未逾期 / 逾期 1-30 天 / 逾期 30 天以上”分桶的 CSV 报表。

### 2. 菜单与工作流大洗牌
- **库存与采购分离**：将“智能补货”从采购页面移动到“库存管理”页面；在库存页勾选补货商品后，一键生成采购单（跨组件自动跳转并填单）。
- **合并库存盘点**：从左侧菜单移除独立的“库存盘点”，将其整合进“库存管理”的顶部按钮，通过父组件全局状态切换视图，优化左侧导航层级。

### 3. UI 与交互规范全面统一
- **三大模块分页统一**：库存、采购、客户页面全量统一为每页 20 条，并加入“精准跳页（Go to）”功能及双日期范围过滤。
- **图标与标题标准化**：全面清除代码中硬编码的 Emoji 图标，替换为全局一致的 Lucide 矢量图标（如 Package, ShoppingCart），统一主副标题样式。
- **防呆与快捷键修复**：重构全局 `handleGlobalKeydown`，完美拦截 ESC 键冒泡。确保在报价/收银页开启弹窗时按 ESC 优先关闭弹窗，而非误触退出。修正各原生弹窗的事件注册。

### 4. 质量与测试保障
- 修复了 `global-setup.js` 的商品初始化注释，解决离线结账等 E2E 测试依赖缺失导致的报错。
- 修复了报价历史转收银时 `client_id` 丢失、`defineEmits` 未声明导致的白屏崩溃 Bug。
- 更新 E2E 测试导航路径适配新的盘点入口，最终达成 **后端 55 个 Pytest、前端 29 个 Playwright E2E 测试全量绿灯通关**。


---

## 三、2026-10-30：全站 i18n 深度改造（9 批次 + 15 个 bug 修复）

### 改造成果

| 指标 | 数值 |
|---|---|
| 批次 | 9（批 1~6.2） |
| commit | ~22 个 |
| 处理文件 | 31 |
| 处理处数 | ~167 |
| 新增 i18n key | 约 150（含 common / pos / scanner / tExt） |
| 修复 bug | **15 个（含 3 个 P0）** |
| 绝对保护点 | 6 处（4 处后端约定 + 2 处 UX 惯例） |

### 修复的 3 个 P0（原本会导致运行时错误）

1. **`pos.processingBtn` 缺失**：PosPaymentPanel 用 `t.pos.processingBtn || '...'` 兜底，缺 key
2. **`MobileScannerModal.isZh` 未定义**：提交按钮永远显示中文/西语（英语用户看不懂）
3. **`InventoryAuditView.t` 未定义**：L381 用了 `t.value.common.error` 但从未解构 `t`，catch 块抛 TypeError

### 修复的 8 个"两语缺 en"bug（英语用户看到西语）

- `SuppliersView` L416 exportSuccess、L529 statementFailed
- `InventoryAuditView` L70 提交按钮
- `QuotationView` L794 PDF 成功、L796 PDF 失败、L1025 打印离线
- `ClientsView` L529/L739/L759/L859（4 处）

### 修复的 3 个运算符优先级 bug（显示错乱）

`a || b ? x : y` 被解析为 `(a || b) ? x : y`，导致：
- `client.store_name || ...` 有店铺名时错显"未设置"×2
- `selectedPart.category || ...` 有分类时错显"未分类"

### 修复的 1 个嵌套三元式 bug

`PartsView.tExt.uncategorized: isZh ? isZh ? ... : ... : ...` 内层 isZh 恒等

### 已知技术债（不影响功能）

1. **vite 冷启动 flaky**：4 个 spec 存在测试顺序污染 flaky（procurement-receive / mobile-app / pos-offline / pos-quote），已全部单跑验证通过。记录于 `docs/e2e-baseline.md`，长期方案为 playwright project 拆分。
2. **三元式 `isZh ? '中' : isEs ? '西' : '英'`**：20+ 组件遗留，功能已三语，留 Phase 3 统一。
3. **后端 `detail` 提示词**：~38 处中文，前端加 `Accept-Language` 后做三语化（Phase 2）。

### 关键教训（写入铁律）

1. **批量插入脚本必须补末尾逗号 + `node --check` 单文件验证**
2. **锚点必须唯一**（避免 `date:` 这类通用词）
3. **`v-if/v-else` 必须成对替换**
4. **6 个绝对保护点**：DB 过滤词、文件名、后端错误匹配、类别枚举、action 映射、语言选项

---

## 四、2026-10-31：i18n + 多行业中立化 全站改造收工（21 commit · ~340 处）

### 总成果
- **21 个 commit**，跨 4 个 Phase
- **~340 处**硬编码/行业词改造
- **15 个真 bug 修复**（3 P0）
- **6 处绝对保护点**（DB 过滤词 / 枚举 / UX 惯例）

### 分层成就
| 层 | 改造量 | 关键产出 |
|---|---|---|
| 前端 i18n | ~167 处 | useI18n.js + 19 个组件 tExt 全三语 |
| 后端 i18n | 119 处 + 106 key | app/i18n.py + ContextVar 中间件 + Accept-Language |
| 日期 locale | 20 处 | utils/date.js + `<input :lang>` |
| 行业中立化 | 36 处 | 配件→商品 / 适配→兼容（品牌/OEM/库存保留） |

### 用户目标达成
1. ✅ 多行业文本显示（配件→商品）**100%**
2. ✅ 全局语言切换（前端 + 后端 + 日期）**100%**

### E2E 最终验证
- **29 条测试全通过**（25 桌面 + 4 mobile/offline）
- 零功能回归
- 完整链路验证：Accept-Language → ContextVar → 三层 t() → 前端显示

### 关键教训（写入维护手册）
1. **批量插入脚本必须补末尾逗号 + `node --check` 单文件验证**（批 6.1 踩过）
2. **`from __future__` 必须是最早的非 docstring 语句**（Phase 2.4 踩过）
3. **锚点必须唯一**（批 1 用 `date:` 触发 zh 块重复）
4. **6 个绝对保护点**：DB 过滤词、文件名、后端错误匹配、类别枚举、action 映射、语言选项

### 后续可选方向（按 ROI 排序）
| 优先级 | 方向 | 工程量 | 用户价值 |
|---|---|---|---|
| 🟢 高 | 浏览器实测三语抽查 | 30 分钟 | 高 |
| 🟡 中 | Phase 3（三元式统一） | 2-3 小时 | 低（纯代码质量） |
| 🟡 中 | 新增第 4 门语言（如葡语） | 1-2 天 | 取决于市场 |
| 🔴 低 | 插件化术语包 | 3-5 天 | 未来需求 |

---

## 五、2026-10-31：PageHeader 组件化与全站标题图标统一

### 背景
各业务页面标题风格不统一：部分页有图标（`PartsView` 标准）、部分页残留 `<span></span>` 空占位（清 emoji 时留下）、部分页仍有 `🗄️ / 📄` 等硬编码 emoji、字号也分 `text-xl font-bold` / `text-lg font-black` / `text-2xl font-black` 三种。**本次统一为组件化 + 语义 token 着色。**

### 1. 新建 `frontend/src/components/ui/PageHeader.vue`
- **props**：`icon`（lucide 组件对象）、`title`、`subtitle?`、`variant`（`page` | `card` | `hero` | `mobile`）
- **4 个变体**：
  | variant | 字号 | 典型场景 |
  |---|---|---|
  | `page` | `text-xl font-bold` | 裸页面标题（PartsView / ClientsView…） |
  | `card` | `text-lg font-bold` | 卡片内标题（CashRegister / StaffManagement…） |
  | `hero` | `text-2xl font-black` + `text-sm` 副标题 | 品牌感强的报价单页 |
  | `mobile` | `text-lg font-bold` + `size=18` | 移动端 sticky 顶栏 |
- **图标着色**：统一 `text-accent`（走 `--color-brand` 语义 token），**不硬编码 indigo/blue**，自动兼容深色模式
- **插槽**：`#actions` 供右侧按钮组注入
- **图标来源**：与 `plugins/registry.js` 的 `iconName` 及 `Sidebar.vue` 的 `ICON_MAP` 同源

### 2. 改造清单（12 PC + 4 Mobile = 16 个文件）

**PC 端（11 个改造 + 1 个新增组件）**
| 文件 | 图标 | variant | 原状态 |
|---|---|---|---|
| BackupView | `Database` | page | `🗄️` emoji |
| FinancialView | `TrendingUp` | page | 空 span |
| FmcgWalletView | `Wallet` | page | 空 span |
| GastosView | `TrendingDown` | page | 空 span |
| TransactionsView | `History` | page | 空 span |
| InventoryAuditView | `ClipboardCheck` | page | 空 span |
| ClientsView | `Users` | page | 空 span |
| AuditLogsView | `ShieldAlert` | card | `🛡️` emoji |
| CashRegisterView | `FileText` | card | 空 span |
| StaffManagementView | `ShieldCheck` | card | 空 span |
| QuotationListView | `FileText` | hero | `📄` emoji |

**Mobile 端（3 个图标 + 1 个污染修复）**
| 文件 | 图标 | 特殊处理 |
|---|---|---|
| MobileTransactionsView | `ArrowRightLeft` | sticky 顶栏 h1 |
| MobileProductsView | `Package` | sticky 顶栏 h1 |
| MobileSettingsView | `Settings` | header h1 |
| MobileDashboardView | — | 修复首行 `cat > ... << 'EOF'` 污染 |

### 3. 本次边界（严格收窄，避免范围失控）
- ✅ **只补页面标题图标**（本次目标）
- ❌ 不动：按钮 / 筛选 / 抽屉 / Toast / 代码注释里的 emoji（i18n 技术债，另立工程）
- ❌ 不动：`SuppliersView`（无独立标题块，属设计缺失）、`DashboardView`（蓝紫渐变品牌横幅，加图标破坏视觉）、`LoginView` / `PosView` / `QuotationView`（全屏无标题）

### 4. 验证
- `npm run build`：✓ built in 408ms（无 warning / error）
- **E2E：29 passed (1.3m)** —— 25 桌面 + 4 mobile/offline，零回归
- 回归防护：所有标题文本未变，只有左侧加图标，selector 零漂移

### 5. 关键教训（写入维护手册）
1. **标题一律用 `<PageHeader>`**，新页面不得再手写 `<h2>` 块——防止风格再次漂移
2. **图标必须走 `text-accent`**，禁止硬编码 `text-indigo-600` / `text-blue-600`，否则深色模式失效
3. **图标来源必须与 `registry.js` 的 `iconName` 同源**，避免 Sidebar 与页面两套图标
4. **`<span></span>` 空标签**是清 emoji 后的技术债残留，本次统一清掉（标题区块内），但**其他区域的空 span（按钮/抽屉）不在本次范围**
5. **heredoc 批量写文件后必须 `head -3` 检查**：`MobileDashboardView.vue` 首行 `cat > ... << 'EOF'` 污染是历史 heredoc 操作遗留，Vue 编译器容忍但脏

### 6. 遗留事项（本次未处理，记录待办）
- **`FinancialView` 结构冗余**：外层 `flex justify-between` 内的 `PageHeader` 自身也是 `flex justify-between`，嵌套了一层（视觉无影响，可后续简化为直接用 PageHeader 的 `#actions` 插槽）
- **`PW_ADMIN_PASS` 环境变量**：本地跑 E2E 需手动注入（`PW_ADMIN_PASS=admin123 npx playwright test`），**禁止写进 `package.json`**，CI 必须走 GitHub Secrets
- **全站 emoji 技术债**：按钮 / 筛选 / Toast / 注释中仍有大量 emoji（探测出 ~120 处），属 i18n 工程范畴，**建议另立 Phase 4**
- **`MobileScannerModal.vue.bak`**：垃圾文件（21KB，无引用），可 `git rm` 清理

---

## 六、2026-10-31：Phase A - Toast/Console 提示 emoji 前缀清理

### 背景
全站扫描发现 **248 处 emoji**，分 6 类。按"用户感知"重排优先级：
| 类别 | 数量 | 处置 |
|---|---|---|
| UI_SYMBOL（✕ / ❮❯ / ➖） | 26 | ❌ 禁止动（关闭按钮/导航） |
| TOAST 前缀 | 28 | ✅ 本次清理（20 处，8 处刻意保留） |
| ICON_PROP（`<SideDrawer :icon="👤">`） | 10 | ⏸ 待定（需改组件） |
| ACTION_MAP | 2 | ⏸ 待定（需同步 E2E） |
| OTHER（按钮/表头/文本前缀） | 67 | ⏸ Phase B |
| COMMENT（代码注释） | 115 | ⏸ Phase D（无运行时影响） |

### 本次清理范围（TOAST 类，20 处）
- `showSuccessModal('❌ ' + ...)` → `showSuccessModal(...)`
- `showToast('📌 ' + ...)` → `showToast(...)`
- `console.error("❌ ...")` → `console.error("...")`
- `QuotationView` 三语字典 `printerOfflineAlert` / `historyParseFail` 剥离 `⚠️/❌`
- 涉及文件（7 个）：GastosView / ClientsView / PartsView / StaffManagementView / SuppliersView / QuotationView / PosView

### 刻意保留（不清理）
- **`BackupView.vue` 7 处 `showToast(msg, '🎉')`**：这是 **toast UI 的 icon 参数**，不是字符串前缀；删了丢失设计感，改组件签名风险收益不划算
- **`GlobalNoticeModal.vue:11`**：代码注释，归 Phase D

### 验证
- `npm run build` ✓（405ms）
- **E2E：29 passed**，零回归

### 关键教训
1. **`grep --include=*.vue` 在 zsh 需加引号**：`--include='*.vue'`，否则 zsh glob 展开报 `no matches found`
2. **多语言字典行的英文原文不可猜测**：`QuotationView.printerOfflineAlert` 第一次猜测的英文文本不匹配，需先探测原文再精确替换
3. **批量替换必须 `count(old) == 1` 校验**：本次脚本对每项做了唯一性检查，避免一行匹配多处误替换
4. **Toast 的 `icon` 参数 ≠ 字符串前缀 emoji**：分类时易混淆，需看调用处第二个参数还是字符串开头

---

## 七、2026-10-31：Phase B - 表格/标签/按钮字符串 emoji 前缀清理

### 范围（40 处，4 类）
| 类 | 数量 | 典型例子 |
|---|---|---|
| A. 行内前缀（表格/列表） | 18 | `<span>👤 {{ c.name }}` → `<span>{{ c.name }}` |
| B. `:label` / `:title` / i18n 字典 | 8 | `:label="'🔍 ' + tExt.filterUser"` → `:label="tExt.filterUser"` |
| C. `<span>emoji</span>` 空壳 | 3 | `<span>🛡️</span> {{ title }}` → `{{ title }}` |
| D. 按钮纯文本前缀 | 11 | `📋 {{ 库存盘点 }}` → `{{ 库存盘点 }}` |

### 涉及文件（12 个）
ClientsView / QuotationView / QuotationListView / PosView / PosHistoryModal / PartsView / AuditLogsView / StaffManagementView / InventoryAuditView / BackupView / ProcurementCenterView / CashRegisterView

### 刻意不动
- **E2E 33 处 emoji**：只 1 处是真断言（`supplier-payment.spec.js:59` 的 `/🔄 刷新/`），其余 32 处是 `console.log`/注释，归 Phase D
- **`SideDrawer :icon="👤"`** 10 处：需先改 SideDrawer 组件支持 Lucide 对象，归 Phase E
- **`AuditLogsView` ACTION_MAP** 2 处：影响审计日志显示，归 Phase E
- **`BackupView` toast icon 参数** 7 处：toast UI 设计的一部分，保留

### 验证
- `npm run build` ✓（437ms）
- **E2E：29 passed (1.3m)**，零回归

---

## 八、2026-10-31：Phase C - 装饰性 emoji 替换为 Lucide 图标

### 范围（5 处）
| 文件 | 原 | 新 | 场景 |
|---|---|---|---|
| FmcgWalletView:38 | `👛` | `<Wallet :size="32" />` | 钱包卡顶部 |
| PartsView:154 | `📭` | `<PackageX :size="40" />` | 空状态 |
| pos/PosRecallModal:38 | `📭` | `<PackageX :size="40" />` | 空状态 |
| BackupView:92 | `🛡️` | `<ShieldCheck :size="20" />` | 图标卡 |
| BackupView:181 | `🧹` | `<Eraser :size="20" />` | 图标卡 |

### 踩坑
- **`PosRecallModal.vue` 无 lucide import**：纯展示 Modal 组件从未引入过图标，脚本第一版 `ensure_import` 崩溃。修复：若无 lucide import 行，自动插到 `<script setup>` 后第一行。

### 验证
- `npm run build` ✓（408ms）
- 残留检查：`👛📭🧹🛡` 全部清空
- **E2E：29 passed (1.3m)**，零回归

### 累计成果（Phase A+B+C）
| Phase | 清理数 | 用户可见 |
|---|---|---|
| A（Toast/console） | 20 | ✅ |
| B（表格/标签/按钮前缀） | 40 | ✅ |
| C（装饰 emoji → Lucide） | 5 | ✅ |
| **合计** | **65 处** | — |

### 剩余（Phase D/E + 禁动）
| Phase | 内容 | 数量 | 状态 |
|---|---|---|---|
| D | 注释 🌟 + E2E 日志 emoji | ~147 | ⏸ 待定（零风险） |
| E | `ICON_PROP` 10 + `ACTION_MAP` 2 + SuppliersView 🔄 + E2E 同步 | 13 + E2E | ⏸ 待定（风险高） |
| ❌ | `UI_SYMBOL`（✕ / ❮❯ / ➖） | 26 | 禁动 |
| 保留 | `BackupView` toast icon 参数 | 7 | 设计保留 |

---

## 九、2026-10-31：Phase D - 注释与 E2E 日志 emoji 清理

### 范围（145 处，33 个文件）
| 位置 | 数量 | 说明 |
|---|---|---|
| Vue 注释（`// 🌟` / `<!-- 🌟` / `/* 🌟 */`） | 115 | 无运行时影响 |
| E2E `console.log/warn/error` 前缀 emoji | 30 | 无断言影响 |

### 安全机制（脚本内置）
1. 只处理真注释行（`//` / `/*` / `<!--` / `*` 开头）
2. 只处理 E2E `console.*` / `throw new Error`，含 `hasText` / `toHaveText` / `expect(` 的行自动跳过
3. 跑完自动扫描所有 E2E 断言行，确认 `supplier-payment.spec.js:59` 的 `/🔄 刷新/` 未被误改

### 刻意不动
- **`supplier-payment.spec.js:59` 的 `/🔄 刷新|🔄 Actualizar|🔄 Refresh/i`**：E2E 真实断言，需与 `SuppliersView` 刷新按钮同步改造（归 Phase E）

### 验证
- `npm run build` ✓（394ms）
- **E2E：29 passed**，零回归
- COMMENT 类 emoji 归零

### 累计清理进度
| 阶段 | 清理 | 用户可见 |
|---|---|---|
| A | 20 | ✅ |
| B | 40 | ✅ |
| C | 5 | ✅ |
| D | 145 | ❌ 代码专业度 |
| **合计** | **210 处** | — |

---

## 九、2026-10-31：Phase D + D.5 - 注释与 E2E 日志 emoji 清理

### 范围（165 处，33+ 个文件）

**Phase D（145 处）**：
| 位置 | 数量 |
|---|---|
| Vue 注释（`// 🌟` / `<!-- 🌟` / `/* 🌟 */`） | 115 |
| E2E `console.log/warn/error` 前缀 emoji | 30 |

**Phase D.5（20 处补漏）**：
| 类型 | 数量 | 例子 |
|---|---|---|
| 行尾注释漏网 | 12 | `ref(false) // 🌟 新增` / `<!-- 👈 修复点 -->` |
| UI 前缀（Phase B 未涵盖） | 8 | `🔗 label` / `📄 btnDownload` / `🔴🟢 余额找零` / `📊 title` |

### 安全机制
1. **只处理真注释行**，含 `hasText` / `toHaveText` / `expect(` 的行自动跳过
2. **`count(old) == expected` 校验**：每项必须匹配预期次数，防止误替换
3. **跑完自动扫 E2E 断言行**，确认 `supplier-payment.spec.js:59` 的 `/🔄 刷新/` 未被误改

### 刻意不动（归 Phase E / 永久保留）
- **`supplier-payment.spec.js:59` 的 `/🔄 刷新/`**：E2E 真实断言，需与 `SuppliersView` 按钮同步改（Phase E）
- **`<SideDrawer :icon="👤">`** 10 处：需改组件签名（Phase E）
- **`ACTION_MAP`** 2 处：审计日志显示，需同步 E2E（Phase E）
- **`UI_SYMBOL`**（✕ / ❮❯ / ➖）：功能字符，永久禁动
- **`BackupView` toast `icon` 参数**：UI 设计保留

### 验证
- `npm run build` ✓（399ms）
- **E2E：29 passed**，零回归
- COMMENT 类 emoji 归零

### 累计进度
| 阶段 | 清理 | 累计 |
|---|---|---|
| A（Toast/console） | 20 | 20 |
| B（表格/标签/按钮） | 40 | 60 |
| C（装饰 emoji → Lucide） | 5 | 65 |
| D + D.5（注释 + 漏网前缀） | 165 | **230** |


### Phase D.6 补漏（3 处，2026-10-31 收官）
| 文件 | 原 | 新 |
|---|---|---|
| PartsView:140 | `📍 {{ bin_location }}` | `{{ bin_location }}` |
| SuppliersView:110 | `'📄 对账单' : '📄 Estado...' : '📄 Statement'` | 三语去 `📄 ` 前缀 |
| ClientsView:152 | 纯图标按钮 `📄` | `<FileText :size="14" />` |

### 最终累计（Phase A+B+C+D+D.5+D.6）
| 阶段 | 清理 |
|---|---|
| A | 20 |
| B | 40 |
| C | 5 |
| D | 145 |
| D.5 | 20 |
| D.6 | 3 |
| **合计** | **233 处（94%）** |


### Phase D.6.1 补充（2026-10-31）
- ClientsView 下载对账单纯图标按钮 `📄` → `<FileText :size="14" />`（原 D.6 脚本 MISS，单独补）
- E2E 29 passed


---

## 十、2026-10-31：供应商应付账单进阶 — 未付单据明细 + Dashboard 应付概览

### 背景
应付模块已具备账龄 API 和 FIFO 核销，但用户可见的洞察缺失：无法在页面内查看"哪几张 PO 欠款 / 何时到期 / 逾期几天"，老板看板也无"本周应付"概览。

### 新增功能

**1. 供应商未付单据明细 Modal（独立组件）**
- 文件：`frontend/src/components/SupplierUnpaidDocsModal.vue`（新增 148 行）
- 触发：供应商列表操作列新增"📋 单据"按钮（仅在 `debt_usd > 0` 时显示）
- 内容：
  - 三色账龄块（未逾期 emerald / 1-30 天 amber / 30+ 天 rose）
  - 明细表（PO号 / 到期日 / 逾期天数 / 总额 / 已付 / 未付）
  - 逾期天数 > 30 红色，1-30 黄色，未逾期绿色
- 数据源：复用 `GET /api/suppliers/aging-report`，前端按 `supplier_id` 过滤

**2. Dashboard 应付账款概览横幅**
- 文件：`frontend/src/components/DashboardView.vue`
- 位置：核心指标卡（4 张）下方、销售趋势图上方
- 内容：总应付 / 未逾期 / 已逾期 / 供应商数
- 数据源：`onMounted` 时拉 `aging-report` 汇总
- 点击"查看详情 →"跳转采购管理

### 架构决策（重要）

**为何用独立 Modal 而非嵌入 SideDrawer？**
- 首版方案是嵌入 `SideDrawer`（read 模式），但 Drawer 内部已有 `v-if/v-else-if` 三态切换（read/edit/pay），插入第四态导致组件渲染失败（E2E 超时，页面白屏）
- 改为独立 Modal 后：
  1. 主页面结构零改动（表格/搜索/分页/Drawer 全保持）
  2. 视觉与 `ClientsView` 历史对账单弹窗 1:1 同构
  3. E2E 风险降到最低（仅加一个按钮）
  4. 未来扩展（批量付款、PDF 打印）更容易

### 视觉严格对齐
| 元素 | 类名 | 参照 |
|---|---|---|
| Modal 容器 | `bg-white dark:bg-slate-800 rounded-3xl shadow-2xl` | ClientsView 对账单弹窗 |
| 三色账龄块 | `bg-*-50 dark:bg-*-900/20 border-*-200/60` | Dashboard 核心卡 4（警示红） |
| 明细表 | `divide-y divide-slate-100 dark:divide-slate-700` + hover | SuppliersView 主表 |
| 按钮 | `bg-slate-100 dark:bg-slate-700 rounded-xl text-xs font-bold` | SuppliersView Drawer footer |

### 验证
- `npm run build` ✓（399ms）
- **E2E：29 passed**（零回归）
- i18n 全部三语（中/英/西）

### 关键教训
1. **行号定位 > 字符串匹配**：`</div>` 嵌套深度、缩进空格数（20 vs 22）差异导致的 MISS 是高频坑。改用 `for i, ln in enumerate(lines): if '特征' in ln: lines.insert(i, ...)` 更稳
2. **Drawer 内嵌多态内容易碎**：`v-if/v-else-if/v-else` 三层以上嵌套，加新内容前必须用 Vue Devtools 或 trace 验证渲染树
3. **`raise SystemExit` 在 `p.write_text` 之前退出 = 原子性丢失**：所有 `s.replace` 修改不落盘。要么先全改再写，要么每步都落盘
4. **财务模块测试优先看 trace 截图**：`test-results/*/error-context.md` 的 Page snapshot 能直接看出"页面空白 vs 元素缺失 vs 断言失败"，30 秒定位根因


---

## 十一、2026-10-31：付款后 FIFO 核销结果详细反馈

### 背景
付款后端已有 FIFO 逻辑，但只返回"付款成功"4 字。财务对账时老板会问"这 5000 冲了哪几张 PO"，答不上来。

### 后端改动（app/routers/purchase_orders.py）
- 循环内记录每张 PO 的分配：`before_paid` diff 计算 `allocated_this_po`
- 新增 `allocations` 数组：`{po_no, amount, status, unpaid_remaining}`
- 返回新增 `remaining_debt`（顺手修隐 bug：旧代码前端 `data.remaining_debt` 是 undefined）

### 前端改动
- **新增** `PaymentSuccessModal.vue`（133 行）：头部"付款成功" + 本次付款 + 核销明细表 + 剩余未付
- **改** `SuppliersView.submitPay`：用 `PaymentSuccessModal` 取代 `showSuccessModal` 短提示
- 表格行状态徽章：全额付清（绿） / 部分付款（黄）+ 剩余金额

### 架构决策
- **取代而非并存**：详细 Modal 信息量远胜"付款成功"4 字，2 秒自动关闭的短提示反而不如详细 Modal
- **手动关闭**：财务数据需要仔细看，不自动消失
- **顺手修 `remaining_debt` 隐 bug**：前后端契约一致（旧代码前端永远拿 undefined，靠 `fetchSuppliers()` 掩盖）

### 视觉严格对齐
| 元素 | 类名 | 参照 |
|---|---|---|
| Modal 容器 | `bg-white dark:bg-slate-800 rounded-3xl shadow-2xl` | ClientsView 对账单弹窗 |
| 头部 | `bg-emerald-50/60 dark:bg-emerald-900/20` | 成功绿，与核心卡红对比 |
| 金额大字 | `font-mono font-black text-emerald-600 text-2xl` | Dashboard 核心卡 |
| 表格 | `divide-y divide-slate-100 dark:divide-slate-700` + hover | SuppliersView 主表 |
| 底部按钮 | `bg-accent hover:bg-accent-hover rounded-xl text-xs font-bold` | SuppliersView Drawer footer |

### 验证
- 后端 pytest ✓（55 passed）
- `npm run build` ✓
- **E2E：29 passed**（零回归）
- **手动验证**：三语 + 深色模式 + 核销明细显示正确
- i18n 三语齐全

### 关键教训
1. **隐 bug 靠"顺手修"暴露**：`data.remaining_debt` 是 undefined 但有 `|| 0` 兜底，一直没暴露。做新功能时顺手把契约补齐，是最经济的修法
2. **取代短提示 vs 并存**：财务模块，用户需要仔细核对 → Modal 正确；非财务模块（如普通保存成功）→ 短提示 2 秒消失正确
3. **`before_paid` diff 技巧**：在不重写循环逻辑的前提下记录"本次分配多少"，比拆分 if/else 更小侵入
4. **Python 脚本原子性**：如果 `raise SystemExit` 在 `p.write_text` 之前，所有 `s.replace` 不落盘。要么先全改再写，要么每步都落盘
5. **`func_end` 判定陷阱**：下一个函数前有装饰器（`@router.post`）时，不能用"`def` 且以 `:` 结尾"判定，要用"下一个非缩进的 `@` 或 `def`"
6. **E2E 绿 ≠ 新功能验证**：E2E 只保证旧行为没被破坏，财务新功能必须手动看一遍

---

## 十二、2026-10-31：P0 弱口令状态澄清 + .gitignore 加固

### 澄清：DEVLOG 中 P0 弱口令已修复（记录过时）
探测 app/config.py L91 发现：DEFAULT_ADMIN_PASSWORD 已改为 os.getenv 随机生成，不再是硬编码 x。
app/routers/auth.py 已有 /api/auth/setup-status 和 /api/auth/setup 两个端点，
app/main.py L106 明确注释：首次使用时不再自动创建 admin，交由 setup 接口处理。

结论：P0 第一条（弱口令 x）在之前重构中已修复，DEVLOG §7 记录已过期。
仍未处理的 P0：Git 历史泄露的 .env / JWT / PIN 清理（需 git filter-repo，需协作者协调）。

### 本次修复（2 项）
1. .gitignore 加固：新增 *.bak / *~ / test-results/ / playwright-report/
2. 移出误跟踪文件：git rm --cached test-results/.last-run.json

### 验证
- git status 干净
- 无危险文件被跟踪


---

## 十三、2026-10-31：PWA 版本感知 + 主动更新提示

### 背景
局域网多机部署场景：客户 PWA 装到主屏幕后，服务器更新时用户不知情。需客户端打开时主动感知并提示。

### 新增

**后端**
- `app/routers/system.py`（新建）：`GET /api/system/version` 返回 `{version, build_date}`
- `app/main.py`：注册 system router

**前端**
- `frontend/src/composables/useAppVersion.js`（新建，72 行）：
  - onMounted 请求版本 → 对比 localStorage `tostiyk_last_version`
  - 首次安装静默记录（不弹提示）
  - 版本变化 → 设 `updateAvailable = true`
  - `visibilitychange` 时二次检查（PWA 切回前台）
  - `dismiss()` 记录当前版本，`reload()` 刷新页面
- `frontend/src/components/UpdateBanner.vue`（新建，64 行）：顶部黄条通知条
- `frontend/src/App.vue`：挂载 `<UpdateBanner :visible="isLoggedIn" />`
- `frontend/src/mobile/MobileSettingsView.vue`：底部显示 `TOSTIYK ERP · v{version}`

### 设计决策
- **不动 sw.js**：现有 network-first + CACHE_VERSION 已是正确策略，多此一举
- **首次安装不提示**：避免新客户第一次打开就看到"更新了"
- **顶部黄条 + "稍后"按钮**：不强制刷新，尊重用户当前操作
- **只登录后展示**：登录页无意义（登录后即拿新代码）

### 发版流程（写入 checklist）
1. 改 `app/__init__.py:14` 的 `__version__`（如 4.4.0 → 4.5.0）
2. 改 `app/routers/system.py:9` 的 `BUILD_DATE`
3. 改 `frontend/public/sw.js` 的 `CACHE_VERSION`
4. `./scripts/build_delivery.sh` 构建交付

### 验证
- 后端 openapi: `/api/system/version` 已注册
- HTTP 200 `{version: "4.4.0", build_date: "2026-10-31"}`
- Build ✓ 402ms
- E2E 29 passed
- 手动：改 4.5.0 → 刷新 → 黄条出现 → 点稍后/刷新 → 状态同步


---

## 十四、2026-10-31 凌晨大收官：12 个 commit 的全面进化

今晚完成了 12 个 commit 的迭代，前后端自动化测试全程保持 29 passed 零回归。

### 战果清单
1. `feat(ui)`：PageHeader 组件化，统一全站标题。
2. `chore(ui)`：Emoji 清理战役（Phase A/B/C/D），共清理 233 处。
3. `feat(payables)`：应付账单进阶，未付单据 Modal + Dashboard 概览。
4. `feat(payables)`：付款 FIFO 核销详细反馈 Modal。
5. `chore`：.gitignore 加固，排除 .bak 和 test-results。
6. `feat(pwa)`：PWA 版本感知 + 主动更新提示。

### 收获的实战教训
- **行号定位 > 字符串匹配**：处理 Vue 模板嵌套 `</div>` 时，字符串极易因缩进偏差导致 MISS。
- **原子化修改**：Python 批量修改文件时，必须在所有 replace 成功后再执行 write_text。
- **E2E 绿不等于新功能正常**：财务逻辑的弹窗展示，必须手动肉眼确认。
- **局域网 PWA 更新**：network-first 能保证代码最新，但用户无感知；版本号对比 + 顶部黄条才是最优解。





---

## 十、2026-10-31 晚：Phase 1d-e-fix4 - 纯硬编码中文与 Vue 语法盲区排查及教训总结

在 Phase 4 后端单语化收官、清空数据库并重建后，我们在浏览器真实跑起 **“首次启动 Setup 界面”** 时，发现了极为致命的漏网 Bug：
1. **暴露源码**：输入框 Placeholder 直接显示了 `{{ 'Ingrese contraseña fuerte' }}`。
2. **中文残留**：核心按钮显示 `完成设置并进入系统`（客户第一眼看到的就是中文）。

### 1. 排查与修复
- **Vue 语法盲区（4处）**：原代码存在 `placeholder="{{ '...' }}"`。Vue 不解析 HTML 属性内的双大括号插值，导致源码直接作为字面量渲染。已全部改为 `:placeholder="'...'"`。
- **纯硬编码中文（6处）**：LoginView 的 Setup 按钮、App.vue 的新建客户 placeholder、ClientsView 的对账单抬头、采购打印状态（待收货/已入库）、移动端看板“折合 Bs.”、盘点 CSV 文件名（盘点差异_）。已全部替换为对应西语。
- **逻辑隐患（2处）**：`PosView` 中判断信用额度超限的逻辑使用了 `errMsg.includes('信用额度')`。由于后端已全量输出西语，该判断已失效。已改为匹配西语 `límite de crédito`。

### 2. 深度教训（必须写入维护手册）

1. **E2E 全绿 + Build 通过 ≠ 界面无瑕疵**：
   - `build` 只能验证编译是否通过，查不出渲染层的硬编码中文和 Vue 语法错误。
   - E2E 测试中，`global-setup.js` 会自动注入管理员账号，这导致测试**完全绕过了 Setup 初始化界面**。而这是客户第一次打开系统看到的第一屏！
2. **多语言清理不能只搜状态变量**：
   - 之前 Phase 1c/1d 使用 `grep isZh/isEs` 的策略是有效的，但它是**不够**的。
   - 必须使用 Python 正则 `[\u4e00-\u9fa5]` 对 `.vue` 和 `.js` 进行**全量兜底扫描**，并人工过滤掉 `console.log` / CSS 注释 / `zh` 备用字典。
3. **Vue 模板语法严查**：
   - 任何属性绑定的动态变量，必须走 `:attr="var"` 或 `:attr="'string'"`。
   - 禁止出现 `<input placeholder="{{ xxx }}">` 这种低级错误，否则用户会直接看到代码。
4. **交付前必点清单**：
   - 任何大规模重构后，不仅依赖自动化测试，**必须**手动打开浏览器，清空缓存，走一遍：`首次 Setup 首屏` -> `登录首屏` -> `POS 开单` -> `PDF 导出` -> `移动端底部 5 Tab`，逐一肉眼确认。

---

## 十、2026-10-31 晚：Phase 1d-e-fix4 - 纯硬编码中文与 Vue 语法盲区排查及教训总结

在 Phase 4 后端单语化收官、清空数据库并重建后，我们在浏览器真实跑起 **“首次启动 Setup 界面”** 时，发现了极为致命的漏网 Bug：
1. **暴露源码**：输入框 Placeholder 直接显示了 `{{ 'Ingrese contraseña fuerte' }}`。
2. **中文残留**：核心按钮显示 `完成设置并进入系统`（客户第一眼看到的就是中文）。

### 1. 排查与修复
- **Vue 语法盲区（4处）**：原代码存在 `placeholder="{{ '...' }}"`。Vue 不解析 HTML 属性内的双大括号插值，导致源码直接作为字面量渲染。已全部改为 `:placeholder="'...'"`。
- **纯硬编码中文（6处）**：LoginView 的 Setup 按钮、App.vue 的新建客户 placeholder、ClientsView 的对账单抬头、采购打印状态（待收货/已入库）、移动端看板“折合 Bs.”、盘点 CSV 文件名（盘点差异_）。已全部替换为对应西语。
- **逻辑隐患（2处）**：`PosView` 中判断信用额度超限的逻辑使用了 `errMsg.includes('信用额度')`。由于后端已全量输出西语，该判断已失效。已改为匹配西语 `límite de crédito`。

### 2. 深度教训（必须写入维护手册）

1. **E2E 全绿 + Build 通过 ≠ 界面无瑕疵**：
   - `build` 只能验证编译是否通过，查不出渲染层的硬编码中文和 Vue 语法错误。
   - E2E 测试中，`global-setup.js` 会自动注入管理员账号，这导致测试**完全绕过了 Setup 初始化界面**。而这是客户第一次打开系统看到的第一屏！
2. **多语言清理不能只搜状态变量**：
   - 之前 Phase 1c/1d 使用 `grep isZh/isEs` 的策略是有效的，但它是**不够**的。
   - 必须使用 Python 正则 `[\u4e00-\u9fa5]` 对 `.vue` 和 `.js` 进行**全量兜底扫描**，并人工过滤掉 `console.log` / CSS 注释 / `zh` 备用字典。
3. **Vue 模板语法严查**：
   - 任何属性绑定的动态变量，必须走 `:attr="var"` 或 `:attr="'string'"`。
   - 禁止出现 `<input placeholder="{{ xxx }}">` 这种低级错误，否则用户会直接看到代码。
4. **交付前必点清单**：
   - 任何大规模重构后，不仅依赖自动化测试，**必须**手动打开浏览器，清空缓存，走一遍：`首次 Setup 首屏` -> `登录首屏` -> `POS 开单` -> `PDF 导出` -> `移动端底部 5 Tab`，逐一肉眼确认。


---

## 十五、2026-10-31：A1-A4 三档定价闭环（Taller / Mayorista）

### 背景
`AutoPart` 模型预留 `wholesale_price / vip2_price / vip3_price` 三个字段，但前端 0 处引用；客户类型是 3 档（Regular / Taller / Mayorista），字段名与客户语义错位。本次统一为 3 档，完成「数据层 → PartsView 编辑 → POS/报价单取价 → E2E 验证」全链路闭环。

### A1（commit 0ac1686 + d7b2e40）
- 字段改名：`wholesale_price→mayorista_price`，`vip2_price→taller_price`，**删 `vip3_price`**
- DB migration：先备份 → `ALTER TABLE autopart RENAME COLUMN × 2 + DROP COLUMN vip3_price`
- **事故教训**：pytest 挂时用 `;` 串联导致带病 commit。此后所有 commit 一律 `&&` 串联

### A2（commit 38eeb48）
- `PartsView.vue`：编辑态补 `taller_price / mayorista_price` 两个 `BaseInput`；只读态 grid 追加 2 块价格展示；`openDetailDrawer / switchToRead / saveEditedPart` 全透传

### A3（commit 0f7b45f）
- 新建 `frontend/src/utils/pricing.js`：`pickPrice(part, clientType)` — 按客户类型取价，**分级价 ≤ 0 时回退零售价**（防 0 元售出事故）
- `PosView.vue:1246` + `QuotationView.vue:993` 两处 `cartItems.push` 接入
- **已知限制**：已加购商品**不随客户切换重算**（匹配 `PosCartTable.vue` 的手动改价保护，避免覆盖人工折让）

### A4（本 commit）
- `PosView.vue` 加 3 个 testid：`pos-client-btn`（两状态共用）+ `pos-client-item-{id}`
- 新建 `frontend/e2e/pos-tiered-pricing.spec.js`：独立 spec，`request` 造数据，不改 global-setup
- 断言：Mayorista 客户加购 `TK-MAYOR-E2E` 子总额 = `$60.00`（mayorista_price），负断言 `not $100.00`（防零售价漏入）

### commit message 语言规范（新增）
从 A3 起 `type(scope): 中文描述`。历史 3 个英文 message 不追溯（改写历史风险高）。type/scope 保留英文以兼容 Conventional Commits 工具链。

### 未来扩展（不在本次范围）
- `/api/import/parts` 支持 `taller_price / mayorista_price` 列（当前仅 8 列固定格式）
- 切客户时"未手动改价的行自动重算"（需 `PosCartTable` 加 `_manuallyEdited` 标记）
- Mobile POS 若上线，同样接入 `pickPrice`

### 关键教训（本次意外收获）
- **UI 真 bug 可能长期潜伏在未被 E2E 覆盖的路径里**：`openClientSearchModal` 的"默认散客 `Cliente General` 预填"是显性用户 bug（打开客户弹窗看不到任何客户），但因 29 条老 E2E 里从没点过"客户选择"按钮，一直没被发现。新 E2E 用例的价值不只是防回归，还包括**探索未覆盖路径、暴露真 bug**。
- **异步打开弹窗的反模式**：`await fetch` 后再 `clientModalVisible = true`，一旦网络慢用户点了无反应。正确做法是"立即用 props 兜底打开 + 后台异步补数据"。


---

## 十六、2026-10-31：B1-B3 商品条码闭环（生成 / 校验 / 扫码加购）

### 背景
A1-A4 完成"客户等级 → 多级价"闭环后，POS 仍依赖手动输入 OEM 或搜索名称，**线下收银无法用扫码枪**。B1-B3 打通"条码字段 → EAN-13 生成/校验 → 条码渲染 → 扫码枪识别加购"全链路。

### B1（commit 25fd67c）
- `AutoPart` 新增 `barcode: Optional[str]` + `uq_autopart_barcode` unique index
- `parts.py`：新增 `_ensure_unique_barcode` 校验；create 支持 `barcode` 入参（空串→None）；update 采用 `None=不改 / 空串=清空 / 有值=校验后更新` 的三态语义（与 A2 多级价一致）
- `PartsView.vue`：编辑态补 barcode 输入框，只读态展示
- DB migration：先备份 → `ALTER TABLE autopart ADD COLUMN barcode VARCHAR` + `CREATE UNIQUE INDEX`

### B2（commit 1bc7ab6 + 804a0f7）
- 引入 `jsbarcode@3.12.3`（EAN-13 渲染）
- 新建 `utils/barcode.js`：`isValidEan13`（校验位算法）、`genChecksum`（12→13）、`autoGenerateBarcode`（FNV-1a hash + "200" 内部段前缀，同 seed 永远同值）
- 新建 `ui/BarcodeSvg.vue`：包装 jsbarcode 生成 SVG
- `PartsView.vue` 编辑态加 [Generar] 按钮 + 实时校验提示；只读态渲染条码图形
- **顺带修复历史 bug**：`PartsView.vue` 编辑态 `tExt.value.taxRateStd` 应为 `tExt.taxRateStd`（模板中 computed 已自动解包，写 `.value` 会读到 undefined）。**这是"点击 Editar 就白屏"级的用户 bug**，因 29 条老 E2E 从未点过商品编辑按钮，一直潜伏

### B3（commit a84f5d8）
- 4 处搜索接入 `barcode` 字段：
  - `PartsView.vue`（库存搜索）
  - `GlobalSearchModal.vue`（全局搜索）
  - `PosView.vue`（收银）
  - `QuotationView.vue`（报价单 — 原为硬编码 includes，兼容 barcode 时保留 OEM/name 双查）
- 新建 `e2e/pos-barcode-scan.spec.js`：输入 EAN-13 → 回车 → 断言商品自动进购物车
- **关键洞察**：硬件扫码枪本质是"键盘快速输入 + Enter"，POS 原有 `handleSearchKeydown` 已支持 Enter 加购，**只需在 `matchSmartSearch` 的 fields 中加 `barcode`**，扫码枪与手输完全兼容，零额外代码

### 关键教训
- **E2E 覆盖度 = 用户路径覆盖率**：`tExt.value.taxRateStd` 的 bug 又一次印证"未被 E2E 覆盖的 UI 路径可能长期潜伏真 bug"。B2 顺带修复的 `taxRateStd` 是"编辑商品就崩"的严重问题，但因 E2E 只测"新增/查看"未测"编辑"，老测试发现不了
- **三态语义统一**：B1 的 `barcode: Optional[str] = Form(default=None)` 与 A2 的 `taller_price/mayorista_price` 采用一致模式（None=不改 / 空串=清空 / 有值=更新），未来所有可选字段沿用此约定
- **EAN-13 内部段**：条码以 `200` 开头（国际条码组织留给内部使用的号段），不占用商家真实进货条码的号段，避免冲突

### 未来扩展（不在本次范围）
- **B4 标签打印**：需对接打印代理（ESC/POS 热敏 vs 图形打印），涉及硬件跨平台兼容，建议独立迭代
- 条码历史快照：若 barcode 变更，旧订单里的 OrderItem 需保留原条码用于退货匹配（当前未做）
- 移动端 `MobileScannerModal` 接入：当前 jsQR 只解 QR，接 EAN-13 需换 `html5-qrcode` 的 barcode 模式

---

## 十七、2026-10-31：全站 UI 骨架大统一、多级定价/条码闭环、智能搜索落地与 GitHub 交付

### 1. 史诗级全站 UI 骨架统一
- **PageHeader 组件化**：全站页面引入统一的页面大标题，去掉散落的 `<h2>`。
- **工具栏绝对对齐**：发明了高度统一为 `h-10` 的工具栏布局，搜索框、下拉框、日期框、右侧按钮强制水平对齐，拒绝换行和错位。
- **专业日期组件 `BaseDateRange`**：弃用丑陋的原生日期输入，封装出 `7 Días` / `30 Días` / `dd/mm/aaaa` 快捷组件，采用透明原生 input 覆盖法，完美解决跨浏览器（特别是 macOS）的“年月日”显示与高度错位问题。
- **去除无效宽度限制**：全站废弃无效的 `max-w-11xl`，统一改为 `w-full`，让宽屏表格充分撑开。

### 2. 多级定价闭环 (A1-A4)
- **后端重构**：数据库及 API 字段全面对齐客户等级，`wholesale_price` -> `mayorista_price`，`vip2_price` -> `taller_price`。
- **前端打通**：`PartsView` 支持多级价编辑；`PosView` 和 `QuotationView` 接入 `pricing.js` 的 `pickPrice`，根据客户类型（Taller/Mayorista）自动带出对应价格，且加购后允许手动改价不被覆盖。
- **E2E 保障**：新增 `pos-tiered-pricing.spec.js` 验证批发价逻辑。

### 3. 商品条码系统落地 (B1-B3)
- **后端字段**：新增 `barcode` 字段及唯一索引；`parts.py` 支持入参校验。
- **前端渲染**：引入 `jsbarcode`，实现 EAN-13 校验与 SVG 渲染，支持一键生成内部条码（"200" 前缀）。
- **扫码枪兼容**：智能搜索工具 `matchSmartSearch` 接入 `barcode`，硬件扫码枪输入条码（如 `200...`）回车即可直接加购，完美兼容手输 OEM。

### 4. 全站搜索与日期过滤 100% 闭环
- **流水页 (Transactions)**：后端实现了 SQL 级别的智能清洗搜索（忽略 `-` 等特殊符号），支持 `q` 和 `start_date`/`end_date` 过滤，并在前端翻页/Tab 切换时完美保留搜索状态。
- **客户、采购、开销、审计、报价、员工**：全面接通本地 `computed` 实时过滤，DateRange 组件彻底生效。

### 5. 修复的高危历史遗留 Bug
- **POS 客户选择弹窗全空 (P0)**：修复了默认散客预填导致 `Encontrados: 0` 的致命 Bug。
- **PartsView 编辑崩溃**：修复了 `tExt.value.taxRate` 导致点击 Editar 白屏的模板渲染错误。
- **GastosView 新增按钮失效**：补全了丢失的弹窗 HTML，并接通了真实的保存逻辑。
- **GastosView 搜索为空壳**：补齐了 `filteredExpenses` 的 `computed` 过滤逻辑。

### 6. 工程化规范与 GitHub 交付
- **大清洗**：删除了全站 50+ 个 `.bak` 备份文件、废弃的测试报告截图。
- **仓库瘦身**：剔除误追踪的 53MB 废弃中文字体及本地 `.db` 备份，使用孤儿分支重写历史，将体积从 44MB 暴降至 1MB。
- **私有库交付**：成功将纯净代码推送至 `github.com/yonglue/Tostiyk-ERP-ES.git`。
- **自动化测试**：全量通过 34 项 Playwright E2E 回归测试，零功能损坏。

---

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
