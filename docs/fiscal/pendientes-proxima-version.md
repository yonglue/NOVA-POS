# TOS ERP — 客户现场遗留问题（下一安装包统一解决）

记录时间：2026-12-02 现场装机验收期间
环境：客户机 Windows x64 / 单 C 盘 / 用户 `USUARIO`
设备：热敏 XPrinter（队列 `PrinterPOS-80`，USB001）+ ACLAS PP9 Plus 税控机（USB CDC → COM3，9600 8N1）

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

### 4. 软件内「Emitir Z」（P0）
- **现场约束**：PP9 Plus 面板只有 **1 个按钮（Feed）+ 2 个 LED**，无屏幕无菜单，**机器侧无法出 Z**；目前只能靠串口命令手工发。
- **做法**：
  - 新增 `POST /api/fiscal/terminals/{id}/report-z`
  - 服务端强制 `allow_z`（终端配置项，默认 `false`）+ 权限 `fiscal:manage`
  - 前端按钮：二次确认弹窗 + 管理员密码；文案明确「Z 会锁死当日、不可逆」
  - 打印成功后在 FiscalDocument / 审计日志留痕（Z 计数、时间、操作人）
- **涉及**：`app/routers/fiscal.py`、`app/fiscal/drivers/pp9.py`（`report_z` 已有）、`frontend/src/components/BackupView.vue`（Terminal Fiscal 页）
- **验证**：先 X 后 Z；Z 后 Z 计数 +1，当日不可再开票。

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

## 三、现场配置类（非代码）

### 8. 税控机未注册
- PP9 的 RIF 与注册号都是 `?`，属出厂未初始化；驱动（`Pp9Identity.registered`）明确把含 `?` 判为未注册。
- **动作**：Aclas 技师写入 RIF / 公司名 / 地址 / 电话并完成 SENIAT 登记，再切 `fiscal` 模式。
- 之前所有票据均为 TRAINING（纸面 `PRUEBA`），不构成合法凭证。

### 9. print-agent 自启范围
- 快捷方式在 `%APPDATA%\...\Startup`（仅 `USUARIO` 账号）。
- **动作**：若客户会切换 Windows 账号，改到「所有用户」启动项或做成服务。

### 10. license
- 正式 `license.json` 尚未签发，当前为 30 天试用。
- **动作**：`C:\TOS-ERP\scripts\get_machine_id.ps1` 取机器码 → `scripts/make_license.py` 签发。

---

## 四、现场已确认的结论（避免下次重复排查）

- 打印链路：前端 `ws://127.0.0.1:8899` → `print-agent` → `winspool` RAW 直通 → `PrinterPOS-80`（`Generic / Text Only` 驱动即可）。
- 代理没起时前端会降级到浏览器 `window.print()`，弹系统打印框并提示「impresora local falló」。看到这句先查 8899 是否在监听。
- PP9 绝对不能装成 Windows 打印机，只走串口 COM3。
- 税控模式下 POS 开内部单需要权限 `fiscal:internal_sale`（Sistema → Usuarios → Fiscal 组），与 `pos:checkout` 是两项。
