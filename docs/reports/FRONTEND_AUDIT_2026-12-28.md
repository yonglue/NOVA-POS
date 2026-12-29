# 前端专项审计记录（2026-12-28）

范围：`frontend/src` 全量 Vue/JS（约 7.4 万行 Vue），重点检查拆分回归、模板契约、运行时正确性、认证/离线队列、安全与工程基线。

## 一、自动化检查结果

| 检查项 | 结果 |
| --- | --- |
| `npm run lint`（含 `vue/no-undef-properties: error`） | 通过，0 error |
| `npm run typecheck` | 通过 |
| `npm run ui:check` | 通过 |
| `npm run i18n:check` | 通过（4 个页面未发现硬编码 label） |
| `npm run build` | 通过 |
| `npm run test:unit -- --run` | 89 文件 / 385 用例通过 |
| TDZ 静态扫描（顶层 eager 引用） | 无问题 |
| immediate watch/watchEffect 初始化顺序扫描 | 无问题 |
| 模板未定义变量扫描（`vue/no-undef-properties` 全量） | 0 处 |
| `npm audit --omit=dev` | 2026-12-29 用官方 registry 补跑：`npm audit --omit=dev --registry=https://registry.npmjs.org` → `found 0 vulnerabilities` |

## 二、已修复问题

### P0/P1（已修）

1. **模板拆分回归（`da4702b5`）**
   - 设置页 7 个子面板残留 `activeTab` / 父级事件名 / `logoInput` / `isLoadingRateHistory` 等引用，导致设置页空白、按钮无响应。
   - 采购 4 个弹窗残留父级 `isOrderModalVisible` 等变量，导致弹窗打不开。
   - 修复并新增 `vue/no-undef-properties` error 规则防回归。
2. **离线结账状态未清理（本次提交）**
   - `usePosCheckoutConfirm` 的 202 离线入队分支成功后未关闭支付面板、未重置 `paymentSplit`，且把客户名清成空字符串；下一单会带上一单的分摊金额且面板停留在打开状态。
   - 已补齐：关闭支付面板、重置分摊为全 0、客户名恢复 `Cliente general`。

## 三、复核完成项（第二轮）

### P1（已完成）
- **打印/标签转义复核**：`utils/print/pdfPreview.js`、`utils/print/receipt.js`、`mobile/labelPrint.js` 的文本/字段输出均经过 `esc`/`escapeHtml`，颜色走 `safeColor` 白名单，自定义元素文本转义，二维码属性转义；未发现直接 `v-html` 或未转义业务字段注入点；`statement.js` 为隐藏 DOM 模板克隆，`BarcodeSvg` 先清空容器再插入生成 SVG，安全。
- **离线结账回归单测**：新增 `composables/usePosCheckoutConfirm.test.js`，覆盖 202 离线入队后关闭支付面板、重置分摊/客户/请求号/成功提示与离线小票打印。

### P2（已完成）
- 已修复 `utils/api.js` 的 `apiFetch` 原地修改 `options` 问题（改为解构 `silent/offline/requestId`，不再传给底层 fetch），并新增 `utils/api.test.js` 回归测试。
- 已移除 `BaseInput.vue` 的 `new Function`，替换为 `utils/safeCalc.js` 的递归下降四则运算解析器（支持括号、正负号、百分比写法），新增 `safeCalc.test.js`；ESLint 开启 `no-new-func: error` 防回归。

## 四、待跟进（按优先级）

### P2（剩余，低优先）
- `composables/useAuth.js` 的 focus/online/visibilitychange 监听与 60 秒轮询、`useTheme`/`useCapabilities` 的模块级监听无清理函数（单页生命周期可接受，HMR/测试场景会累积）。
- 93 处 `console.error`，生产环境可考虑接入日志开关或上报。

### P3
- 已启动历史大文件拆分：`SuppliersView.vue` 的删除/未保存/作废付款弹窗迁至 `suppliers/SupplierConfirmDialogs.vue`，文案字典迁至 `suppliers/supplierTextExt.js`，未付单据逻辑迁至 `useSupplierUnpaidDocs.js`，表格列定义迁至 `supplierTableColumns.js`，付款/分配/凭证/作废付款逻辑迁至 `useSupplierPayments.js`（1526 → 1066 行）。
- `WholesaleOrderView.vue` 挂单/取单迁至 `useWholesaleHoldOrders.js`，当场收款面板状态与快捷键迁至 `useWholesalePayment.js`（1907 → 1649 行）。
- `ContabilidadView.vue` 表格列与标签格式化迁至 `accounting/contabilidadConfig.js`，IVA 代扣台账模板迁至 `accounting/AccountingWithholdingsPanel.vue`，代扣加载/登记/导入迁至 `useAccountingWithholdings.js`，税籍/锁账/重发/导出/Z 报表动作迁至 `useAccountingActions.js`（1764 → 1152 行）。
- `App.vue` 打印样式迁至 `styles/app-print.css`，布局检测/退出菜单/桌面窗口控制迁至 `useAppShell.js`，页面标题与页签权限迁至 `config/appTabs.js`，流水筛选迁至 `useTransactionFilters.js`（1567 → 1211 行）。
- `ReportsView.vue` 页签/报表清单、多语言文案字典、空数据模板迁至 `reports/reportsCatalog.js`（1436 → 1143 行）。
- `PosCartTable.vue` 购物车行模型（空行构造、单位换算、价格/库存计算）迁至 `pos/posCartRowHelpers.js`，行内商品搜索状态/下拉定位/过滤逻辑迁至 `usePosCartSearch.js`，单元格焦点与键盘导航迁至 `usePosCartNavigation.js`（1480 → 1064 行）。
- `WholesaleOrderView.vue` 客户选择/档位重算/历史回填/报价草稿/客户编辑迁至 `useWholesaleClient.js`，报价生成/PDF 打印/失败重打迁至 `useWholesaleQuotation.js`（1649 → 1337 行）。
- `PayrollView.vue` 工资表/期间表列定义、状态文案与样式、金额/成本/净额计算迁至 `payroll/payrollHelpers.js`，付款登记/历史/作废/工资条与导出逻辑迁至 `usePayrollPayments.js`（1434 → 1100 行）。
- `AuditLogsView.vue` 动作代码标签字典迁至 `auditLogActionLabels.js`（1186 → 598 行）；`UsersView.vue` 权限分组、资料字段标签、角色选项与角色样式迁至 `usersConfig.js`（1175 → 1046 行）。
- 历史超大文件仍存在：`WholesaleOrderView.vue` 1337、`PayrollView.vue` 1100、`App.vue` 1211、`ContabilidadView.vue` 1152、`PosCartTable.vue` 1064、`UsersView.vue` 1046 等，建议后续单独排期拆。
- 引入 `vue-tsc` 做模板类型检查，并统计单测覆盖率基线。
- 依赖漏洞审计改在可访问官方 npm advisory 的网络/CI 执行。

## 五、拆分验收与补单测（已完成）

### 新增单元测试
- `src/composables/usePosCartSearch.test.js`（6 用例）：商品搜索过滤、失焦防抖与焦点令牌、滚动同步/关闭下拉。
- `src/composables/useWholesaleQuotation.test.js`（6 用例）：无权限/空车拦截、报价成功清空状态、失败保留购物车、落库后打印失败与重打报价。
- `src/composables/useWholesaleClient.test.js`（7 用例）：客户列表来源、客户档位重算、手选档位保留、清空恢复、编辑档案拉取、历史订单回填、报价草稿载入。
- `src/composables/usePayrollPayments.test.js`（6 用例）：余额计算（普通/法定期）、支付方式归一化、付款弹窗初始化、金额校验、付款成功刷新、作废必填原因。

### E2E smoke 验收
- 修复夹具漂移：`e2e/reportes-global-setup.js` 商品导入 CSV 表头改为当前标准（`Código / Nombre / Marca / Categoría / Stock / Precio Venta (USD) / Costo (USD) / Ubicación / Referencia cruzada`）。
- 修复过时断言：`e2e/gastos-procurement-smoke.spec.js` 「Nuevo proveedor」存在两个入口改用首个匹配；移除已下线三格应付汇总断言，改为校验供应商列表「Deuda pendiente」表头与欠款筛选按钮。
- `npm run e2e:smoke`：18 用例全部通过。

### 全量校验
| 检查 | 结果 |
| --- | --- |
| `npm run lint -- --quiet` | 通过（0 error） |
| `npm run typecheck` | 通过 |
| `npm run ui:check` | 通过 |
| `npm run build` | 通过 |
| `npm run test:unit -- --run` | 96 文件 / 415 用例全部通过 |
