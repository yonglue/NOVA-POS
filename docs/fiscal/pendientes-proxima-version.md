# NOVA POS — 客户现场遗留问题（历史记录；4.12.0 已发布）

> 2026-12-07 状态：4.12.0 安装包已构建并交付；本文保留为 2026-12-02 现场问题原始记录，文中“下一个包/4.11.1”均指当时语境。逐条关闭状态以 `docs/LOG.md`、代码和现场验收为准。

记录时间：2026-12-02 现场装机验收期间
环境：客户机 Windows x64 / 单 C 盘 / 用户 `USUARIO`
设备：热敏 XPrinter（队列 `PrinterPOS-80`，USB001）+ ACLAS PP9 Plus 税控机（USB CDC → COM3，9600 8N1）

---

## 〇、施工进度（2026-12-02 晚，main 分支）

| 条目 | 状态 | 提交 |
| --- | --- | --- |
| 8. 清理 Facturación 技术字样 | 已完成 | `b00aa6e` |
| 10. 金额默认 Bs | 已完成 | `b00aa6e` |
| 4. X/Z 中心（Cierre 页签 + 授权 + 流水） | 已完成 | `a6b0d8f` |
| 9. Cierre de Caja 税控流水区 | 已完成 | `35918c0` |
| 7. 内部单票面免责标识 | 已完成 | `15f9cb5` |
| 6. PDF 预览空白 | 已完成（桌面壳内改为下载/外部打开） | `15f9cb5` |
| 5. 发票尾部走纸 | **做不了**：协议无走纸命令，硬件为手动切刀；已改为界面提示按 FEED | `15f9cb5` |
| 1/2/3（旧产物、缓存、探测 500） | 源码已修，待随新包发布 | `e8dde5d` |

第 4 条没有新增数据库表：X/Z 打印流水复用现有 `fiscal_event`（`event_type` = `FISCAL_REPORT_X_PRINTED` / `FISCAL_REPORT_Z_PRINTED`），所以下一个包 **不需要新的 Alembic 迁移**。

---

## 一、必须进下一个包（源码已修，但客户机上的 4.11.1 安装包内是旧产物）

### 1. 税控开单同时打两张票
- **现象**：Facturación 开税控单时，PP9 出票后热敏机又打一张。
- **根因**：当时包里前端是 `if (!fiscalIssueFailed)` 就打印；正确逻辑应为「税控票开出后不再打热敏」。
- **现状**：源码已修为 `if (!fiscalIssueFailed && !fiscalDoc)`，客户机已用 734KB 前端补丁包临时替换 `_internal\frontend\dist`。
- **要求**：下一个完整包必须包含此修复，装完不再需要补丁。
- **涉及**：`frontend/src/components/PosView.vue`（结账尾部）
- **验证**：Facturación 开一单 → 只有 PP9 出票，热敏机静默。

### 2. index.html 缓存
- 已加 `Cache-Control: no-store, must-revalidate`，确认进包。
- **涉及**：`app/main.py::serve_spa`

### 3. PP9 探测 500
- `probe_fiscal_port` 曾引用不存在的 `last_z_no`，已改 `z_count`。
- **涉及**：`app/routers/fiscal.py`

---

## 二、下一个包要新增/修改的功能

### 4. 软件内「Emitir Z」+ X/Z 中心（P0）
- **现场约束**：PP9 Plus 面板只有 **1 个按钮（Feed）+ 2 个 LED**，无屏幕无菜单，**机器侧无法出 Z**；目前只能靠串口命令手工发。
- **入口位置**：`Facturación` 开票弹窗内新增 **Cierre 页签**（与 Pendientes / Facturas emitidas 并列）。
- **该页签内容**：
  - 终端状态（就绪 / 模式）
  - **Reporte X**：点按钮 → 弹管理员密码 → 出 X 票。X 只读，不锁日
  - **Cierre Z**：点按钮 → 二次确认（文案写明「Z 会锁死当日、不可逆、消耗 SENIAT 日结」）→ 弹管理员密码 → 出 Z 票
  - 下方列出最近 X 打印记录与 Z 流水（时间、操作人、授权人、Z 编号）
- **服务端**：
  - `POST /api/fiscal/terminals/{id}/report-x`：已有，补 `admin_password` 校验 + 写流水
  - `POST /api/fiscal/terminals/{id}/report-z`：新增；强制 `allow_z`（终端配置，默认 `false`）+ 权限 `fiscal:manage` + 管理员密码
  - `GET /api/fiscal/report-events`：返回 X/Z 流水，可按类型、日期过滤
  - 新表 `fiscal_report_events`（kind X/Z、terminal_id、z_count、operator、authorized_by、created_at）
- **权限口径（已与用户确认）**：收银员**能看见**按钮，但必须**弹窗输入管理员密码**才能打印。不采用"按钮隐藏"方案。
- **涉及**：`app/models.py`、`app/routers/fiscal.py`、`app/fiscal/drivers/pp9.py`（`report_z` 已有）、新迁移、`frontend/src/components/FiscalInvoiceView.vue`
- **验证**：先 X 后 Z；Z 后 Z 计数 +1，当日不可再开票；X/Z 都写入流水；未输密码或密码错误时拒绝且不出票。

### 5. 发票尾部走纸 3~5 行（P1）
- **现场约束**：PP9 官方规格为 **手动切纸器**（"Cortador de papel manual"），无自动切刀，软件无法切纸。
- **做法**：发票/信用票指令序列结束后追加 3~5 行空行进纸，方便手撕，不扯正文。
- **涉及**：`app/fiscal/drivers/pp9.py::_build_invoice_commands`
- **验证**：出票后纸尾露出足够长度。

### 6. PDF 预览在桌面壳里空白（P1）
- **现象**：关账后自动弹 PDF 预览，弹窗出现但内容空白。
- **根因**：桌面壳为 pywebview + WebView2，`<iframe src="blob:...pdf">` 不渲染。
- **当前绕法**：点弹窗右上角 **Descargar** 保存后用系统阅读器打开。
- **做法（任选）**：
  - a) 后端把 PDF 首页渲染成 PNG，前端预览图片（需引入渲染依赖）
  - b) 桌面壳加 JS API，把文件落地后 `os.startfile` 用系统阅读器打开
  - c) 至少把「Imprimir」按钮隐藏，避免空白打印，并把「Descargar」做成主按钮
- **涉及**：`frontend/src/components/ui/PdfPreviewModal.vue`、`launcher.py`

### 7. 内部单小票缺免责标识（P1）
- **现象**：税控模式下开内部单（recibo interno），走 print-agent 打出的热敏票上没有「非发票」提示。
- **根因**：`print-agent/agent.js::renderReceipt` 只处理 `is_mock` / `is_test`，未处理 `non_fiscal`；浏览器版 `receipt.js` 已有该分支。
- **做法**：`non_fiscal` 时打印 `*** NO VALIDO COMO FACTURA ***`。
- **涉及**：`print-agent/agent.js`

---

## 三、Facturación 界面与显示口径（本轮新增需求）

### 8. 清理 Facturación 里的技术性/内部字样（P0）
- **问题**：开票台顶部显示 `FISCAL REAL · HKA80-01` 这类字样。机器是 ACLAS PP9 税控正单机，出现驱动型号、内部终端代码、以及 `FISCAL REAL` / `MOCK` 这种"真假对立"表述都不合适。
- **已定位的具体位置**：
  - `frontend/src/components/FiscalInvoiceView.vue:74` —— `{{ $tv("FISCAL REAL") }} · {{ defaultTerminal?.code }}`，直接拼出 `fiscal real hka80-01`
  - `frontend/src/components/BackupView.vue:1105-1106、1150-1151` —— 终端默认 `code: "HKA80-01"`、`name: "FISCAT HKA80"`（新建终端时就带进去，随后泄漏到开票台）
  - `frontend/src/components/BackupView.vue:342` —— 驱动下拉里的 `FISCAT HKA80`
  - `phrasebook.js` 中 `FISCAL REAL` / `MODO MOCK` / `factura fiscal real` 等条目
- **改写规则（已确认：一律不显示机器名称）**：
  - 开票台**不显示任何机器名称、型号、驱动名、终端代码**，`ACLAS`、`PP9`、`HKA80`、`FISCAT` 一律不出现
  - 只保留中性状态：`Listo` / `Sin terminal` / `Verificar`，不带任何标识符
  - 去掉 `REAL` / `MOCK` 这类对立词
  - 终端默认代码/名称仅作为后台内部字段存在，界面上不渲染
- **注意**：这是法律凭证相关界面，改文案**不动任何票据字段、不动号段逻辑**；只改屏幕显示。
- **验收**：Facturación 页面全文检索，`hka80`、`HKA80`、`FISCAT`、`ACLAS`、`PP9`、`FISCAL REAL`、`MOCK` 全部为零命中。

### 9. Cierre de Caja 增加税控流水区（P1）
- **位置**：现有 **Cierre de Caja** 页面（用户在主页/关账处查看），不是开票弹窗。
- **内容**：X 打印记录 + **全部 Z 流水**（时间、操作人、授权人、Z 编号、终端）
- **用途**：这条流水就是「什么时候打过 X、历史上出过哪些 Z」的台账，按时间倒序，可筛选日期。
- **与第 4 条关系**：第 4 条在开票弹窗里给的是「打印入口 + 最近记录」，这里是完整台账。
- **涉及**：`frontend/src/components/CashRegisterView.vue`、`GET /api/fiscal/report-events`

### 10. 金额默认显示 Bs（P1）
- **范围（已确认）**：**仅 Facturación 与税控相关界面/单据**，其余模块（库存、采购、工资、报表中心）保持现状。
- **做法**：开票台、Cierre 页签、税控相关确认弹窗里，金额主显示 `Bs`，美元作为次要小字；合计、找零、IGTF 同样以 Bs 为主。
- **验收**：Facturación 全流程看不到"美元优先"的金额展示。

---

## 四、现场配置类（非代码）

### 11. 税控机未注册
- PP9 的 RIF 与注册号都是 `?`，属出厂未初始化；驱动（`Pp9Identity.registered`）明确把含 `?` 判为未注册。
- **动作**：Aclas 技师写入 RIF / 公司名 / 地址 / 电话并完成 SENIAT 登记，再切 `fiscal` 模式。
- 之前所有票据均为 TRAINING（纸面 `PRUEBA`），不构成合法凭证。

### 12. print-agent 自启范围
- 快捷方式在 `%APPDATA%\...\Startup`（仅 `USUARIO` 账号）。
- **动作**：若客户会切换 Windows 账号，改到「所有用户」启动项或做成服务。

### 13. license
- 正式 `license.json` 尚未签发，当前为 30 天试用。
- **动作**：`C:\NovaPOS\scripts\get_machine_id.ps1` 取机器码 → `scripts/make_license.py` 签发。

---

## 五、现场已确认的结论（避免下次重复排查）

- 打印链路：前端 `ws://127.0.0.1:8899` → `print-agent` → `winspool` RAW 直通 → `PrinterPOS-80`（`Generic / Text Only` 驱动即可）。
- 代理没起时前端会降级到浏览器 `window.print()`，弹系统打印框并提示「impresora local falló」。看到这句先查 8899 是否在监听。
- PP9 绝对不能装成 Windows 打印机，只走串口 COM3。
- 税控模式下 POS 开内部单需要权限 `fiscal:internal_sale`（Sistema → Usuarios → Fiscal 组），与 `pos:checkout` 是两项。

---

## 六、2026-12-02 深夜追加：现场六项反馈 + 收款界面收敛（已推送 `main`）

以下全部只改仓库源码，客户机未动；**仍待重新出安装包**才会到现场。

| # | 条目 | 提交 |
| --- | --- | --- |
| A | 全部收款界面默认 `Bs`（美元改辅助小字） | `1b179a9` → `527b82f` |
| B | 弹窗打开时其余全局快捷键/扫码失效 | `1b179a9` |
| C | 新建 Cajero 默认勾选内部单权限 + 密码提示/回车 | `1b179a9` |
| D | Historial de facturas 删除顶部汇总卡片 | `1b179a9` |
| E | Cierre de caja / Historial 只显示 Facturación 流水 | `1b179a9` |
| F | 其它账号登录时的打印机状态 | `1b179a9` |
| G | 收款底栏：按钮收窄，腾出位置放金额详情 | `6596223` → `c85879b` |

### A. 金额默认 Bs（本轮扩大范围）
- 用户后续明确：**不只开票台，收银主界面也要默认 Bs**，美元只作复制/辅助小字。
- 已改：POS 结账面板（默认 `BS`，光标落「现金 Bs」）、主界面底部合计条（Base / IVA / DTO / Total 均为 Bs 大字 + `$` 小字）、购物车行金额、搜索下拉单价、选中商品单价、Mayor「Cobro del pedido」、客户欠款收款抽屉。
- 未改：支出类（Gastos、薪酬/预支）属付款不是收款；行内单价输入框仍按 USD 录入（内部计价口径是 USD，只改显示层）。
- **涉及**：`PosPaymentPanel.vue`、`PosView.vue`、`PosGridFooter.vue`、`PosCartTable.vue`、`WholesaleOrderView.vue`、`ClientsView.vue`、`utils/money.js`（`formatBs`）

### B. 弹窗内快捷键隔离
- 原拦截只认 `.erp-modal-content`，收款面板与自建遮罩（Mayor 收款、成功/退出层）不带该类名，后台 F2/F3/F9 与扫码缓冲仍会触发。
- 改为认 `.erp-modal-content, .erp-modal-overlay, [data-erp-overlay='1']`，并纳入 `hasBlockingPosModal()`；弹窗内只保留弹窗自身按键与 ESC。
- **涉及**：`PosView.vue`（`anyOverlayOpen()`）、`WholesaleOrderView.vue`

### C. 新建 usuario（Cajero）
- `utils/staffPermissions.js` 的 `cashier` 模板加入 `fiscal:internal_sale`，选 Cajero 即自动勾选「Emitir recibos internos en modo fiscal」，右侧权限矩阵同步显示。
- 密码框与「Confirmar contraseña」都补 hint（最少 8 位、需一致），两框 `@keydown.enter.prevent` 不再误提交。
- **待确认**：用户提到的「回车换行」若指别的输入框，需现场指明。

### D/E. Facturación 口径
- `PosHistoryModal.vue`：删除 `pos-history-summary` 四张卡片（Ventas netas / Ticket promedio / Devuelto / Facturación）及 `orderSummary`；税控模式下只列税控正单。
- `app/services/shifts.py::build_scope_summary`：`fiscal` 增加 `Order.document_kind == "FISCAL_INVOICE"`，税控收银台开出的内部单不再计入 Facturación。
- `CashRegisterView.vue`：税控模式下只显示「Facturación / Total」两格，隐藏 Detal/Mayor 与日汇总里的零售/批发拆分。
- **测试**：新增 `tests/test_sales_channel.py::test_cierre_fiscal_scope_skips_internal_receipts`；全量 **678 passed, 4 skipped**。

### F. 打印机状态（结论）
- 打印代理与 ERP 账号无关，任何账号共用 `ws://127.0.0.1:8899`；真正问题是自启写在 `{userstartup}`（安装时的那个 Windows 用户），**换 Windows 账号代理不启动**。
- 前端已补：进 POS 即探测一次，之后每 30 s 重探（页面隐藏跳过），登录/换账号后状态灯反映真实连接。
- 彻底解决仍需把自启改到 `{commonstartup}` 或任务计划——**随安装包处理**，见第四节第 12 条。

### G. 收款底栏收敛
- 底栏大按钮（Detal `Facturar`、Mayor `Seleccione cliente` / `Facturar`、Facturación 复用同组件）从撑满高度收成 220–240 px 的 LG 按钮；左侧放金额详情：`Total` + Bs 大字 + `$` 小字。
- `PosGridFooter.vue` 底栏高度 144 px → 104 px；F9 / Ctrl+Enter 角标仍在按钮内。
- 三处收款弹窗底部同步改为「左侧金额详情 + 右侧收窄按钮」：POS 面板 220 px、Mayor 150 px、客户欠款 170 px。

### 状态
- 前端 `npm run build` 每次通过；代码已推送 `origin/main`（最新 `c85879b`）。
- **安装包未重打**（用户此前明确「暂时不重新打」）；本文件六个条目需随下一次 `NovaPOS_Setup` 出包。

---

## 七、2026-12-02 收款功能专项体检（已推送 `main`）

体检范围：POS 收款（Detal/Mayor/税控 Facturación）、客户欠款还款、退款、日结现金口径。基线 678 passed / 4 skipped、build 通过；体检后用 4 个新测试锁住修复项，现 **682 passed, 4 skipped**。

### 已在本轮修复（A–E）

| # | 问题 | 修复 |
|---|------|------|
| A | 客户「收款」抽屉默认币种 Bs，但预填金额是 USD 欠款数字（欠 $100 → 显示 100 Bs，直接确认只还 $2.74） | `ClientsView.vue::switchToRepay` 按当前 rate 换算成 Bs；rate 不可用时回落 USD 币种与 USD 金额 |
| B | 还款币种切换只改标签、不换算金额（USD 100 切 Bs 就变 100 Bs） | 新增 `setRepayCurrency()`：切换时按 rate 双向换算，并同步 Cash_USD/Cash_BS 方式 |
| C | 客户还款不校验汇率：rate=0 时 Bs 还款除零 500；stale（>72h）按过期汇率入账 | `app/routers/clients.py` 与 POS 同口径：`rate<=0 || stale` → 400 `FX_RATE_UNAVAILABLE`；`amount_usd_eq<=0` → 400 |
| D | 还款用 `client_name` 匹配，同名客户会核销到第一条 | `submitRepayment` 传 `client_id`（后端 `resolve_client` 本就优先 ID）；新增同名双客户测试 |
| E | 还款混合支付逐笔四舍五入，和 POS「整单只舍一次」口径不同，差 1 分留尾差 | `client_repayment.calculate_amount_usd_eq` 改为精确累加后整单 `quantize`；新增 `1.00 Bs + 1.00 Bs @ rate 3 = 0.67` 测试 |

### 顺带收紧（F–G）

- **F. 汇率不再长期用旧值**：`App.vue` 登录后每 10 分钟（页面可见时）拉一次 `/api/settings/bcv-rate`；`PosView.openCheckoutPanel` 打开收款前强制刷新一次。避免收银机整天不重开、BCV 调价后仍按昨天汇率算 Bs 应收。
- **G. Mayor 收款汇率门禁**：`WholesaleOrderView.payRate` 由 `|| 1` 改为 `|| 0`（原写法会把 Bs 按 1:1 折美元），Bs 渠道在 rate=0 时视为 0，`confirmPayment` 直接拦「tasa BCV no disponible」。

### 已记录、未在本轮改（需业务决策或随包处理）

1. **~~找零固定先扣 USD 现金~~（已在第八节第 2 条改为先扣 Bs）**：`pos_checkout._normalize_splits_after_change` 先 `cashUsd` 后 `cashBs`。实际店里常用 Bs 给美元单找零 → 日结 USD/Bs 分渠道出现互补偏差（合计金额正确）。需决定"按实际找零币种扣"还是保留现口径。
2. **~~还款不绑班次~~（已在第八节第 1 条修复：绑定班次 + operator 兜底）**：未开班时 `shift_id=NULL`，日结按时间窗兜底（`shift_summary` 的 `or_(shift_id==..., is_(None))`），两个收银员同时开班会重复计入。
3. **~~部分收款的挂账单开不了税控正单~~（已定口径，按设计保留）**：业务决定为 **A 口径——税控模式下不许赊销开税控正单，必须全额收清才可开票**。挂账单只出内部单、进待开票队列；客户还清后 `paid_amount_usd` 被核销更新，再从 Facturación 补开正单。因此 `_payment_entries` 的差额拦截属于正确行为，**不补 crédito 付款分录**（补了等于票一开就由店里垫 IVA）。本轮已把这条口径落到代码：
   - `fiscal/service.py::_assert_fully_paid`：真实驱动与 Mock 两条开票路径都先校验 `paid_amount_usd + 0.01 >= total_usd`，否则 409 `FISCAL_CREDIT_NOT_ALLOWED`（带西语欠款金额提示）。
   - `routers/pos.py::create_pos_order`：税控模式 + `FISCAL_INVOICE` + 未付余额 > 0.009 → 400 `FISCAL_CREDIT_NOT_ALLOWED`，提示改用内部单收款。避免"下单成功、开票才失败"留下 PENDING 单。
   - 待开票列表新增 `paid_amount_usd` / `balance_usd`，`FiscalInvoiceView` 加「Saldo」列（欠款红字），未收清时 `Facturar` 按钮禁用并给提示。
   - 测试：`test_fiscal_semantics.py::test_credit_sale_cannot_be_invoiced`（挂账 409 → 还清后补开成功）。
   - **部分退款后的开票口径（同轮修）**：部分退款不改 `order.total_usd` / `paid_amount_usd`，若直接拿原额做门禁与发票金额，会出现两个错：①挂账单退过货后再收齐，`paid(8) < total(10)` 永远开不出票；②已收清的单退过货后开票，发票按原额多开、多计 IVA。现在 `_fiscal/service.py` 统一按「扣除 `OrderRefundRecord` 累计退款后的净应收 / 净实收」比较与出票：`_refund_totals`、`_assert_fully_paid`、`_order_invoice_lines`（按行剩余数量比例折 base/tax，整行退完不出发票行）、`build_hka_invoice_payload`、`issue_mock_invoice` 五处同口径，IGTF 也按净额占比缩。
   - 测试：`test_partial_refund_shrinks_invoice_totals`（挂账 2×$5 收 $4 → 退 1 件冲欠款 → 还 $1 → 开票总额 $5 折 Bs 而非 $10）。
   - **残留风险（业务已知）**：A 口径下赊销单只能事后补开，SENIAT 要求交易时开票，被查时需能解释"内部收据 + 收清后补开"的流程。
4. **~~全额赊销单开票付款方式失真~~（已被第 3 条关掉）**：全额赊销现在开不出票（`_assert_fully_paid` 直接 409），不会再出现"发票记成移动支付"的失真。
5. **~~Mayor 单 `payment_method` 恒为 `Pago_Mixto`~~（已在第八节第 3 条用 `derive_payment_method` 修复）**：纯现金/纯 Bs/纯赊销都记 Mixto，按支付方式的统计失真（Cierre 用渠道拆分不受影响）。
6. **税控开票在收款之后**：PP9 超时/掉线时"钱已收、库存已扣、订单 PAID、无发票"，且 `/invoice` 请求无超时。需加超时与"已收款未开票"提示。
7. `PosMoneyInput` 对 `1,5` 这类逗号输入会变 NaN（前端输入层，未改）。

## 八、金额口径全面收口（2026-12-02）

第七节列的六条金额隐患一次改完，全部有测试覆盖。

| # | 问题 | 改法 | 落点 |
| --- | --- | --- | --- |
| 1 | 还款不绑班次，两人同时开班时同一笔重复计入 | 还款自动 `ensure_daily_shift`（跨日未结则 409），记录 `operator`；日结兜底由 `shift_id IS NULL` 改为「NULL 且 operator=本人」，operator 为空的老数据不再计入任何班次（宁可漏算不重复） | `routers/clients.py`、`services/client_repayment.py`、`services/shift_summary.py`、迁移 `c1a2b3d4e5f7` |
| 2 | 找零固定先扣美元现金，日结 USD/Bs 分渠道互补偏差 | 改为**先扣 Bs 再扣 USD**：店里用 Bs 给美元单找零是常态，美元现金要留住 | `services/pos_checkout.py::_normalize_splits_after_change` |
| 3 | 付款方式照抄客户端标签，Mayor 恒 `Pago_Mixto` | 新增 `derive_payment_method`，以净拆分为唯一真相：单渠道就是该渠道，多渠道才 Mixto，全 0 保留原值（Fiado） | `services/pos_checkout.py`、`routers/pos.py` 下单落库 |
| 4 | 欠款 USD 计价、还款按当日汇率折，汇率差只在 Cierre 露一行 | **订单只记美元，不固化任何汇率**；还款时在客户后台手输汇率，按该汇率把收到的 Bs 折成美元冲欠款，经手人与汇率值留痕。`fx_diff` 不再作为披露项（美元账天然平），Cierre 那一行撤掉。理由：按赊账日票面把 Bs 锁死，玻利瓦尔贬值时店里倒贴 | `routers/clients.py`、`services/client_repayment.py`、`ClientsView.vue`、`CashRegisterView.vue` |
| 5 | detal ≤0.009 残差留成 1 分挂账；还款可写 <1 分流水 | 下单把 ≤0.009 的残差并入最大现金渠道、欠款置 0；还款要求 ≥ $0.01 | `routers/pos.py`、`routers/clients.py` |
| 6 | 部分退款 IGTF 按税基占比分摊，多税率单偏差 | 改按「行商品金额（base+tax）」占比分摊 | `services/pos_checkout.py::process_refund_transactions` |

迁移 `c1a2b3d4e5f7_client_payment_operator_fx`：加 `operator` / `fx_diff_bs` 两列 + 索引，并回填历史无班次回款（时间点只有一个未关班次时绑定）。

测试新增：`test_pos_money_rules.py`（找零先扣 Bs、付款方式推导）、`test_repayment_binds_shift_and_operator`（班次、经手人；rate 100 成交 / rate 120 收款，付 1,000 Bs 正好清 $10，不再记汇率差）。

**记账本位币口径（已定）**：账只以美元记，欠款就是「欠 $X」。客户还 Bs 时按**收款当时**的汇率折美元冲账，还多少 Bs 抵多少美元由那个汇率决定。不采用「按赊账日票面汇率锁死 Bs」——那样汇率一跌店里就贴钱。

**仍需业务确认**：A 口径下赊销只能事后补开；混合支付（USD + Bs）的冲账顺序；详见第九节。

### 状态
- 全量 **689 passed, 4 skipped**；`npm run build` 通过。
- **安装包未重打**；A–G、赊销口径（A）、第八节六项需随下一次出包才到客户机。

## 九、还款汇率口径（2026-12-02 讨论定稿）

起因：第八节第 4 条原先只把汇兑差记进 `fx_diff_bs` 在 Cierre 露一行，用户问「只让汇率差看得见，不能一次性修好吗」。

讨论后的结论，按优先顺序：

1. **账只认美元。** 订单、欠款、小票都以美元为唯一记账单位，Bs 只是付款手段。客户欠的是「$10」，不是「1,000 Bs」。
2. **还款按收款当时的汇率折美元。** 还 Bs 用当天 Bs 价，还人民币用当天人民币价，还美元 1:1。抵掉多少美元由这个汇率决定。
3. **不按赊账日汇率锁死 Bs。** 例：赊 $10 @100（等值 1,000 Bs），还款日 120。按票面收 1,000 Bs 只值 $8.33，店亏 $1.67；按当日收 1,200 Bs 才正好清 $10。
4. **订单不固化汇率。** 不下单时记「汇率类型 + 数值 + 折算 Bs」，避免改价回头污染历史单；订单统一显示美元。
5. **汇率在还款时手输。** 客户管理后台还款界面加汇率输入，收银员/管理员按这笔业务该用的价填。
6. **手输汇率必须留痕。** 记录经手人和汇率值。同一笔 1,000 Bs，输 100 抵 $10，输 120 只抵 $8.33，不留痕则对账与纠纷都无法复盘。
7. **BCV 与黑市双轨（待落地）。** 委内瑞拉同店可能两种价并存（部分商品/客户按 BCV，部分按黑市）。现状系统只有一套 BCV，做不到按单区分。折中方案是只给 Mayor 单加汇率类型，Detal 不动；若最终走手输路线，则此条降级为「还款时按单选择/输入」，不必在订单上打标。
8. **同一客户混价时的限制。** 若一个客户既有 BCV 价欠单又有黑市价欠单，一笔还款只能整笔用一个汇率，或还款时先选冲哪张单，否则无法逐单折算。
9. **纸面不出现汇率来源。** 小票与税控发票只印商品、数量、单价、Bs 金额，不出现 paralelo、黑市、汇率类型等字样；这些只在后台订单列表、详情、欠款明细、Cierre 可见。

**落地（2026-12-02）**：`eb058b8` 那套「票面汇率锁死 + fx_diff 哨兵」已回退；按第 4、5、6 条改完：

- `ClientPaymentPayload.bcv_rate` 新增，还款接口手输优先，未填才回落当日 BCV 并保留过期门禁。
- 还款面板加「Tasa aplicada (Bs / USD)」输入，默认带出今日 BCV，可改；改汇率后自动重算「还清全部欠款需付多少 Bs」；右側显示 `BCV hoy` 作参考。
- 还款流水落 `ClientPaymentRecord.bcv_rate` + `operator`，对账单「Historial de Pagos」新增 `Tasa` 列。
- Cierre 的「Diferencia de tasa (Bs)」行撤掉；`fx_diff_bs` 字段已于第十一节整列删除。
- 测试：`test_manual_rate_overrides_daily_rate_on_repayment`（今日 120、手输 100，收 1,000 Bs 正好清 $10）。

## 十、Clientes 页面重构（2026-12-02）

从「一个抽屉装四种模式」改为「一级页签 + 独立弹窗」，与 Reports / Inventarios 对齐。

- 页签：`Clientes`（档案）、`Cobros`（只显示欠款客户，按欠款倒序）。原先独立的 `Cartera` 页签与客户列表重复，已合并——账龄做成列表上方的五张横排卡片（总额/未到期/1-30/31-60/60+，按风险着色，数值 text-xl），截止日期移到页签行右侧；逾期客户直接看 `Cobros`。
- 客户详情已并入 `ClientWorkspace`；新建/编辑使用 `ClientFormModal`，收款使用 `ClientRepayModal`（含手输汇率）。
- 详情里不再切编辑/收款模式：关掉详情再开对应弹窗，避免状态耦合。
- 收款弹窗 `size="xl"`（896×518），三段式压到一屏：① 欠款卡（text-4xl 红色 + 折合 Bs，右侧折合美元）；② 金额+币种 / 手输汇率两列，各自用 `BaseInput` 的 `hint` 显示「≈ 美元」「BCV hoy」；③ Método / Referencia / Notas 三列；底部整行「Saldo después del cobro」。1200 / 1600 视口及深色主题下均无滚动条。
- 手输汇率的「BCV hoy」按原始精度显示（934.2954），不四舍五入成 934.30，避免经手人误判汇率已变。
- 搜索框回到工具条左上角（与 Inventario / Reportes 一致），类型筛选紧随其后。
- `ClientsView.vue` 1723 → 786 行（拆出三个弹窗共 546 行）；对外 props/emits 不变，App.vue 无需改动。
- 未保存确认改为表单弹窗上报 dirty，父层弹 ConfirmDialog。

## 十一、paralelo 手填、按单收款与混合支付（2026-12-02）

第九节留下的两个边角（同一客户混价、混合支付顺序）在这里收口。

**口径（已定）**

1. paralelo（黑市价）不接外部报价，**由人每天填一次**：一天一条，含数值、日期与填写人。
2. 权限：管理员/店长可填，收银员只读。收款面板只认当天价，不是当天就置灰标 `Sin tasa`，不拿旧价收今天的钱。
3. 同一客户既有 BCV 单又有黑市单：**拆成两笔收**。一笔收款只有一个成交价，按单定向核销；不做「一笔多汇率」引擎。
4. 混合支付（一部分 USD、一部分 Bs）：沿用 POS 收款行的心智，收款面板可加多行，每行「方法 + 金额」，币种由方法决定；提交走 `splits`，整单只舍入一次。

**后端**

- 新表 `daily_exchange_rate`：`rate_date` + `kind` 唯一（一天一条），字段 `rate`、`operator`、`created_at`、`updated_at`；迁移 `b9c8d7e6f5a4`。
- `GET /api/settings/paralelo-rate` 返回今日值与 `is_today`（今天没填时回退最近一条并标 false）；`POST` 同日 upsert，需 `settings:rate_manage`，写审计 `UPDATE_PARALELO`。
- `GET /api/clients/{id}/open-orders`：未付单据清单（单号、开票日、到期日、未付额、开票汇率），按到期日排序，与 FIFO 核销同口径。
- `PaymentSplitItem` 增加 `currency`：Bs 行传 `BS`、美元行传 `USD`，不再靠方法名猜币种；日结渠道分摊同步按 `currency` 判断（`CARD_POS` 这类方法名不再被误判成美元）。
- `fx_diff_bs` 整列删除：字段、核销时的计算、班次汇总、POS 日结返回、测试一并移除。它把 USD 现金部分也按汇率差算了一遍，是只写不读的虚数。

**前端**

- 收款弹窗三档快捷值并排：`Tasa de la venta`（从某张未付单发起时出现并默认选中）、`BCV hoy`、`Paralelo hoy`；点一下即写入本轮汇率，仍可手改。
- 客户详情新增「Facturas pendientes」：每张未付单显示单号、开票日期、开票价、未付额与「Cobrar」；从这里收款默认金额带该单未付额，并带 `target_order_id` 定向核销。
- 「Pago mixto」切换：多行「方法 + 金额」，折合美元实时显示在行尾，合计进「Equivalente USD」与「Saldo después del cobro」。
- 设置页「Tasas」新增 paralelo 卡片：显示今日值、填写人、是否当天；有权限才可改。
- 打开收款面板时主动刷新 BCV 与 paralelo，页面挂着不动也能拿到当天最新价。

**测试**：`test_paralelo_and_mixed.py`（同日只一条、隔日标非今日、非法值拒绝、未付单据带开票价、混合支付按币种折算）；全量 **694 passed / 4 skipped**。

