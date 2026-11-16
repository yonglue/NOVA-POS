# LOG — 版本、日志、flaky

## 版本
### v4.5.0 — 2026-11-03
BREAKING：Tostiyk ERP → TOS ERP；DB 改名；SW 缓存 tos-erp-*
保留兼容：加密盐、数据目录、PrintAgent.exe、localStorage/IndexedDB
新增：AR/AP 账龄、payment_terms、智能补货、分页跳页
修复：报价转收银 client_id 丢失、defineEmits 白屏、ESC 冒泡、E2E 商品初始化

### v3.1 — 2026-11-11
表格操作列图标 + Tooltip；审计西语；es-VE：Vuelto/Cerrar Sesión/Nro. Referencia/Punto de Venta
修复：还款提示变红、Gastos 崩溃、vendor chunk 612KB→19KB

### 2026-11-07（后期）
时区链修复（前端 5 处 America/Caracas）；bundle 681KB→203KB；新增 4 组测试；删 10 个 .bak

### 2026-11-07
422 可读化 47 处；迁移链先探针；E2E 端口错位修复；parts 契约收敛；PartsView 1581→1059

### 2026-11-06
三大巨无霸抽 Service；X-Request-Id 幂等；InventoryTransaction 加 part_id+balance_after（回填 20230 条）；移动端扫码改后端搜索

### 2026-11-05
移动端 5 页 Token 统一；ListEndHint；GlobalToast；数据恢复；改密；维护中心；8 个移动端 bug

### 2026-11-04
移动端全屏化；右滑返回；客户 CRM / 商品 CRUD / 交易历史

### 2026-10-31
PageHeader；emoji 清理 233 处；应付账单 + FIFO 反馈；PWA 版本感知；三档定价；条码 EAN-13；placeholder 语法盲区

### 2026-10-30
i18n 9 批次 ~167 处，修 15 bug（3 P0）；后端 i18n ContextVar

### 2026-10-29-30
AR/AP 账龄、FIFO、payment_terms、due_date；菜单洗牌

### 2026-10-26
安全审计 8 端点鉴权；E2E 幂等 upsert；busy_timeout；AUTO_CREATE_TABLES=0；.env 出库；Dashboard 双字段

### 更早
见 .archive/docs-YYYYMMDD/

## Flaky
| Spec | 日期 | 状态 |
|---|---|---|
| procurement-receive | 2026-10-27 | retries:1 |
| mobile-app | 2026-10-30 | 已记录 |
| pos-offline | 2026-10-30 | 已记录 |
| pos-quote | 2026-10-30 | 已记录 |

根因：vite 冷编译落在 beforeEach 超时
方向：拆 projects / 用 preview / networkidle

## 文档迁移记录
26 旧文档 → 5 新文件，归档 .archive/docs-YYYYMMDD/

### 2026-11-12 系统维护与核心资损排查
- **文档瘦身**：26 个混乱文档收拢为 5 个单一事实源文件（HANDBOOK / ARCHITECTURE / OPERATIONS / LOG / README）。
- **字体替换**：移除存有版权风险的 STHeiti，全面替换为 Noto Sans SC（SIL OFL 1.1 免费商用），完美支持中、英、西三语。
- **安全加固**：补充 License 授权防退化测试（开发环境跳过 / 打包环境强校验）。
- **跨方言 SQL**：移除 `func.max` / `func.greatest`，统一改为 `CASE WHEN`，兼容 PG 与 SQLite。
- **金额精度**：修复客户还款、供应商应付累加因 Float 导致的 `1.0000000000000007` 精度丢失，全站核心欠款 SQL 加 `ROUND(..., 2)`。
- **POS 连环雷修复**：修复 F4-F7 焦点崩溃、前端浮点尾巴过长导致的 422 拦截、以及最严重的“挂账串客户名”UI状态覆盖 Bug。

### 2026-11-13 收银台史诗级重构与 UI 全面统一
- **POS 重构**：废弃旧版，实现 Excel 极速录入（OEM回车跳行、重复商品拦截）、右侧大图总账、悬浮支付面板（无遮罩、全键盘流、空格自动补齐）。
- **Sidebar 修复**：修复折叠按钮只读报错，改为双箭头样式，折叠时图标完美居中。
- **Gastos 模块**：增加分页器；重写详情抽屉（无遮罩、ESC/点击空白关闭）；新增弹窗对齐 PartsView 尺寸。
- **清理与优化**：移除全局 Toast 颜色误判；清理死代码、Debug 日志与残留原生 alert；修复 Dashboard 横幅冗余。

### 2026-11-13 全站 i18n 补全与汽配通用化
- **三语补全**：彻底扫描全站，修复 `localizeTemplate` / `$tv` 未导入报错（Dashboard、PriceAdjust、Inventory 等）；补齐 `phrasebook.js` 缺失的百余条词条（涵盖 POS、库存、客户、交班、报价单等）；动态拼接字符串（如分页 `Mostrando...`、确认按钮 `Confirmar...`）全面接入 `localizeTemplate`。
- **汽配通用化**：客户类型移除 `Taller` 选项（三档变两档，老数据兼容保留），显示文案改为 `Servicio`（服务业/Service）；产品示例数据替换为 `ABC-12345`、`Empresa Ejemplo C.A.` 等通用文案，去除行业局限。
- **修复遗漏**：Dashboard 日期基于 `currentLang` 本地化；`pageTitles` 引入 `localize()`，修复报价单页面顶部标题缺失；原生硬编码 `confirm()` 替换为 `localizeTemplate`。

### 2026-11-14 史诗级 UI 重构、废弃模块下线与 E2E 全量修复
- **采购模块重构**：修复补货算法（引入 \`min_stock\`，修复天量 9997 补货 Bug）；修复前端“一键生成采购单”将售价当进价的致命 Bug；清理采购页废弃的详情抽屉及死代码；隐藏供应商/补货 Tab 下重复的全局过滤栏；移除冗余的大标题。
- **库存模块优化**：统一“商品与库存”下属所有二级 Tab 的样式（统一为独立圆角边框）；移除“部门”、“单位”、“流水”等子组件中重复的冗余大标题；修复部门/单位添加数据时后端报 \`Field required\` 的接口契约 Bug（后端改用 Pydantic 模型接收 JSON）。
- **废弃功能下线**：完全移除 FMCG 钱包（Monedero）模块。前端清理菜单、路由及组件渲染，后端注释插件路由注册，数据库表及历史数据原封不动封存保留。
- **E2E 扫雷与修复**：修复了 18 个因 UI 重构导致的 E2E 测试失败。涉及：补充全站缺失的 \`data-testid\` 属性；修复按钮样式类名变更导致的定位失败；修正状态断言大小写匹配（\`received\` vs \`RECEIVED\`）；修正进销存流水表格列索引错位及国际化文案匹配（\`SALIDA\` vs \`Descargar de inventario\`）；补回 \`transactions\` 流水的真实 UI 入口。
