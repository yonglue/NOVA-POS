# NOVA POS — Windows 安装 / 打印 / 升级 / 回滚 验收清单

> 用途：每次发版或第一次给新客户装机时，在真实 Windows 电脑上照此逐项打勾。
> 目前仓库里的安装脚本、打印自启脚本还没有完整的真机验收记录，**交付客户前必须先跑完这份清单**。

## 0. 构建前（在 GitHub 或构建机）

- [ ] `app/__init__.py` 的 `__version__` 与 `frontend/package.json`、`package-lock.json`、`sw.js` 缓存版本、`manifest.json` 图标版本一致（CI 的 Resolve version 步骤会强制校验）
- [ ] `keys/license_public.pem` 存在
- [ ] （可选）仓库 Secrets 配好 `WIN_CERT_PFX_BASE64`（pfx 的 base64）和 `WIN_CERT_PASSWORD`；CI 会自动签 `NovaPOS.exe` 与 `NovaPOS_Setup_<版本>.exe`
- [ ] CI 日志里 Resolve version、Download WebView2 Evergreen Bootstrapper、Compile installer 步骤成功
- [ ] GitHub Release draft 里有 `NovaPOS_Setup_<版本>.exe` 与 `SHA256SUMS.txt`
- [ ] 记录安装包 SHA256（客户下载后核对）

## 1. 全新安装（干净的 Windows 10/11 x64，建议虚拟机 + 一台真实收银机）

- [ ] 双击 `NovaPOS_Setup_<版本>.exe`；未签名时 SmartScreen 提示「Windows 已保护你的电脑」→ 点「更多信息 → 仍要运行」
- [ ] 安装向导弹出数据库超级用户密码页、打印角色页（本机有 USB 热敏机 → 勾「这台电脑有热敏打印机」；否则填主机 IP）
- [ ] 安装过程中 PostgreSQL 16 静默安装成功；`C:\NovaPOS\logs\post_install.log` 无 `[ERROR]`
- [ ] 服务 `NovaPOS-Backend` 已安装并运行（`services.msc` 或 `nssm status NovaPOS-Backend`）
- [ ] `C:\NovaPOS\.env`、`license.json` 已生成；`C:\NovaPOS\logs\superadmin.txt` 里有救援账号
- [ ] 防火墙规则 `NovaPOS-8000` 存在
- [ ] 计划任务 `NovaPOS-Backup` 存在（每天 03:00）
- [ ] 桌面/开始菜单有 NOVA POS 图标

- [ ] （无人值守，见 `docs/UNATTENDED_INSTALL.md`）静默主机安装：`NovaPOS_Setup_<版本>.exe /VERYSILENT /SUPPRESSMSGBOXES /NORESTART /PGPASSWORD=<postgres密码> /ROLE=host`，无向导弹出，退出码 0，`post_install.log` 以 `post_install done` 结尾
- [ ] （无人值守）静默分机安装 `/ROLE=client /PRINTHOST=<主机IP>`：打印代理配置为 client 且 `logs/print-role.log` 无 ERROR
- [ ] （无人值守）`/ROLE=none` 不安装 `print-agent` 目录；缺 `/PRINTHOST=` 或 `/PGPASSWORD=` 时安装前失败并给出明确提示

## 2. 首次启动与桌面客户端

- [ ] 双击桌面图标：先出现启动页（右下角版本号 = 本次版本），再进登录窗（520×760 无边框）
- [ ] 登录后窗口铺满工作区（**保留任务栏**），不能拖动缩放
- [ ] `Ctrl + +/-/0`、触控板双指缩放均无效；右键菜单/翻译弹窗被拦截
- [ ] 关闭窗口后重新打开能正常进入（后端服务未中断或能自动接管）
- [ ] 若 WebView2 Runtime 被卸载：安装包目录 `deploy\redist\MicrosoftEdgeWebview2Setup.exe` 存在；启动时自动静默安装成功，或弹窗给出下载地址

## 3. 打印（主机）

- [ ] Windows「打印机和扫描仪」里有 `POS-80` 队列（或对应型号队列）
- [ ] `C:\NovaPOS\logs\print-agent-install.log` 显示自启安装成功；当前用户 `启动` 文件夹有打印代理快捷方式
- [ ] `C:\NovaPOS\logs\print-agent-doctor.log` 全部通过（端口、队列、端口指向、防火墙）
- [ ] 端口 8899 在监听；9100 中继已放行
- [ ] POS 开一单 → 出 80mm 小票：中西文重音正常（无乱码符号）、折扣行显示、无「RECIBO INTERNO」/「NO VÁLIDO COMO FACTURA」
- [ ] 标签打印正常（条码/二维码清晰、无乱码）
- [ ] 拔掉/关掉打印机再打印：界面有明确失败提示，不卡死

## 4. 打印（客户端分机）

- [ ] 安装时填写主机 IP（如 `192.168.1.50`），`configure-role.ps1 -Role client` 成功建出 TCP/IP 端口与队列
- [ ] 分机 POS 开单 → 主机打印机出纸
- [ ] 断网/主机关机时分机有失败提示，不静默丢单

## 5. 系统功能回归（重点）

- [ ] Detal 收款设置折扣后：订单历史卡片、每日流水明细、80mm 小票都显示折扣
- [ ] Detal 发票历史：无「查看 A4 / 打印 A4」；「重打小票」按钮正常
- [ ] 侧边栏收起时左下角时间显示为 `HH:MM`，不换行不被裁切
- [ ] 设置 → Sistema：「Buscar Actualizaciones」能返回「已是最新版本 / 发现新版本 + 前往下载 / 无法检查更新」
- [ ] 设置 → Sistema →「Descargar paquete de diagnóstico」：下载 zip，解压后 `.env` 内容已打码、包含 `logs/` 与 `manifest.json`
- [ ] 操作日志：登录有 LOGIN_SUCCESS；点退出登录有 LOGOUT；直接关窗退出也有 LOGOUT
- [ ] 账实核对、备份触发、BCV 汇率、许可证状态正常

## 6. 备份与恢复

- [ ] `C:\NovaPOS\backups` 生成 `backup_*.zip(.enc)`；列表能看到
- [ ] 手动触发备份成功；按文档完成一次恢复演练

## 7. 升级（在旧版本机器上覆盖安装新版本）

- [ ] 升级前记录：版本号、订单数、最后一张小票
- [ ] 运行新版 `NovaPOS_Setup_<版本>.exe` 覆盖安装（不卸载旧版）
- [ ] `C:\NovaPOS\backups\pre-upgrade-*` 已生成升级前快照
- [ ] `.env`、`license.json`、`.backup_key`、`logs`、`backups`、`uploads`、救援密码保持原样
- [ ] 升级后版本号为新版；历史数据完整；`verify_upgrade.ps1` 通过
- [ ] 打印设置、打印模板保留
- [ ] 若有已保存热敏模板显式关闭了「显示折扣」，升级后需在「打印格式模板」里重新打开

## 8. 回滚（升级失败时）

- [ ] 停止服务：`nssm stop NovaPOS-Backend`
- [ ] 用 `C:\NovaPOS\backups\pre-upgrade-<时间>\` 的数据库快照恢复数据库（按 `deploy/backup_pre_upgrade.ps1` 同目录的说明或备份恢复流程）
- [ ] 运行上一版 `NovaPOS_Setup_<旧版本>.exe` 覆盖安装（Release 里保留历史安装包）
- [ ] 启动后确认版本回退、数据为升级前状态、打印正常

## 9. 卸载

- [ ] 控制面板卸载：服务 `NovaPOS-Backend` 被移除；打印代理自启被移除；计划任务 `NovaPOS-Backup` 被删除；防火墙规则被删除
- [ ] 卸载后 `C:\NovaPOS` 的业务数据（`.env`、`backups`、`uploads`、`license.json`）**仍保留**
- [ ] 如需彻底清除，使用 `deploy\purge_novapos.ps1`（会删除全部数据，事先确认备份）

## 10. 多语言与外观

- [ ] 西语（默认）、中文、英文切换后，上述新增文案（更新检查、诊断包、自动更新）均正确显示
- [ ] 界面/打印样张/演示数据中无汽车配件行业词

## 11. 应用内自动更新（4.12.9+，详见 `docs/IN_APP_UPDATE.md`）

- [ ] 旧版 4.12.8 手动升级到 4.12.9 后：`C:\NovaPOS\instance\pg_super.txt` 存在，`icacls` 显示仅 `Administrators` + `SYSTEM`
- [ ] 发布一个正式 Release（含 `NovaPOS_Setup_<版本>.exe` + `SHA256SUMS.txt`）后，设置 → Sistema → Buscar Actualizaciones
      显示新版本，并出现「Descargar actualización」按钮
- [ ] 点击下载：进度条从 0% 到 100%，显示「Verificando archivo...」，随后出现「Instalar actualización」（正常无需输入密码）
- [ ] 删除 `instance\pg_super.txt` 后再下载：出现 PostgreSQL 密码输入框，输入正确密码前安装按钮不可用
- [ ] 点击安装 → 确认框 → 全屏遮罩；安装器停服务、生成 `backups\pre-upgrade-*` 快照、升级完成、服务自动恢复，
      `/api/health` 版本号为新版
- [ ] 升级后：历史数据完整、打印（热敏/标签/A4）正常、`pg_super.txt` 仍在、计划任务 `NovaPOS-Update` 已被删除
- [ ] 故意改坏 `updates\` 安装包字节再点安装：返回 `installer_missing`，不会启动安装器
- [ ] 主机（host）和分机（client，带 `/PRINTHOST=`）分别验证升级后打印角色保留
- [ ] 非 Windows 安装版（开发机/浏览器直连）只显示「前往下载」外链，不出现下载/安装按钮

---

### 相关环境变量（后端）

| 变量 | 作用 |
|---|---|
| `TK_UPDATE_CHECK_DISABLED=1` | 关闭更新检查（设置页返回「更新检查已关闭」） |
| `TK_UPDATE_CHECK_URL` | 自定义更新源 JSON 地址（默认查询 GitHub Releases `yonglue/NOVA-POS`） |
| `TK_UPDATE_CHECK_TOKEN` | 查询 GitHub 私有仓库 Release 的只读令牌（访问 GitHub 时需要） |

### 相关 CI Secrets（可选）

| Secret | 作用 |
|---|---|
| `WIN_CERT_PFX_BASE64` | 代码签名证书 pfx 的 base64；配置后自动签 `NovaPOS.exe` 与安装包 |
| `WIN_CERT_PASSWORD` | pfx 密码 |
## 2026-12-27 · 4.12.9 虚拟机升级验收记录（部分）

环境：UTM Windows 虚拟机（Windows 10/11 界面语言西语），已安装 `4.12.8`，存在历史账号 2 个与 License 文件，无真实业务数据。

- 安装包：`v4.12.9-build.41` Draft / `NovaPOS_Setup_4.12.9.exe` / 431,819,246 bytes / SHA256 `24d6619a98078bb78a7049fd88a47b048e104d15177a51329e09b8dcf5a7531f`。
- 静默覆盖升级（`/VERYSILENT /PGPASSWORD=... /ROLE=none`）：退出码 `0`；服务 `NovaPOS-Backend`、`postgresql-x64-16` 运行中；`/api/health` 返回 `4.12.9`。
- 数据保留：`post_install.log` 记录 `upgrade: custom .env settings preserved`、`upgrade detected accounts=2 - normal login, no Setup`；`license.json` 存在；生成 `backups\pre-upgrade-<时间>\` 备份目录。
- 自动更新凭据：`instance\pg_super.txt` 生成；`superadmin.txt`、`.env`、`pg_super.txt` 经 `icacls` 核对仅保留 `SYSTEM` 与 `Administradores`（无 Users / Authenticated Users）。
- 桌面端：从桌面快捷方式启动成功，显示登录页且页脚为 `v4.12.9`。
- 登录：本机 `superadmin` + `superadmin.txt` 口令登录 API 成功（测试前该账号口令与 `.env` 不一致，按 `docs/OPERATIONS.md` 用 `reset-admin` + `TK_MASTER_PIN` 重置后通过）。
- 本轮发现并修复：WebView2 注册表 GUID 写错导致桌面端误判未安装；本地化 Windows 下 `icacls` 使用英文组名导致 ACL 未收紧。
- 未完成：交互式全新安装、打印主机/分机实际出纸、正式 Release 后的应用内自动更新链路、分机角色升级。


## 2026-12-28 · 4.12.9 虚拟机打印角色验收记录（build.46）

环境：同一台 UTM Windows 虚拟机（西语界面），打印机队列 `POS-80`（测试驱动 `Microsoft Print to PDF`，宿主机 9100 端口用测试监听器模拟打印主机）。

- 安装包：`v4.12.9-build.46` Draft / `NovaPOS_Setup_4.12.9.exe` / 431,836,887 bytes / SHA256 `4cb0bde7d9243fca1209e7ec9248bc5d0f6eaba3fe7df1ff69ea097674afccbb`（未签名）。历史 Draft `build.40`、`build.41`、`build.42`、`build.44`、`build.45` 已废弃，不要用于验收。
- 静默 host 安装/升级（`/ROLE=host`）：退出码 `0`；`agent.config.json` 升级前后保留 `relayEnabled=true`、`relayPort=9100`、`printerName/relayPrinter=POS-80`、`encoding=CP850`；日志记录 `agent.config.json restaurado tras la actualización`；`print-role.log` 仅本轮成功记录；`print-agent-doctor.log` 最新自检 8 项通过（1 项提醒：虚拟机未配置 A4 队列）；`/api/health` 返回 `4.12.9`。
- 静默 client 安装/升级（`/ROLE=client /PRINTHOST=192.168.64.1`）：退出码 `0`；`agent.config.json` 保留 `relayEnabled=false`、`printerName=POS-80`；`instance/print_diag.json` 为 `role=client`、`hostAddress=192.168.64.1`；TCP 端口 `NOVA_RELAY_9100 -> 192.168.64.1:9100`；`print-agent-doctor.log` 最新自检 7 项通过（`host 192.168.64.1:9100 可达`，1 项提醒同上）；8899 仅监听本地，9100 中继未在分机启动。
- 二次升级保留验证：host 与 client 各自再次运行同参数安装器均退出码 `0`，配置值与角色/主机地址保持不变，doctor 摘要均无 ERROR。
- 本轮发现并修复（均已进入 build.46）：
  1. `deploy/NovaPOS.iss` 仍使用错误的 WebView2 GUID，导致每次安装重复拉起 WebView2 引导程序并阻塞 `Start-Process -Wait`；已与 `launcher.py` 统一为真实 GUID，并补安装器 GUID 一致性测试。
  2. `/PRINTHOST=` 前缀长度写成 10（实际 11），导致 `/ROLE=client` 始终报缺少主机 IP；已修正并补测试。
  3. `setup-network-printer.ps1` 等打印代理 PowerShell 脚本缺少 UTF-8 BOM，西语 Windows PowerShell 5.1 下含中文注释直接语法报错；已统一加 BOM 并补测试。
  4. 分机缺少 `Generic / Text Only` 驱动时会删掉旧队列后建不回来；已改为先复用本机同名队列已有驱动。
  5. 打印代理刚启动端口尚未监听时安装器立即自检会误报；已让 `install-autostart.ps1 -StartNow` 等待 8899/中继端口就绪（最多 15 秒）再返回。
  6. 安装日志会混入历史 `print-role.log` 的旧 ERROR；已让每轮安装通过 `-FreshLog` 重置角色日志与自检日志。
- 仍未完成：交互式全新安装、真实热敏打印机实际出纸（虚拟机仅验证了测试队列接受自检任务，未产生纸质小票）、正式 Release 后的应用内自动更新链路（需先把 Draft 转正式 Release）、代码签名证书配置。
