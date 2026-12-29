# BACKLOG — Windows 交付后待办

最后更新：2026-12-29

代码当前为 `4.12.9`（Alembic 119 / `e9a4b2d6f3c5`）；最新草稿构建 `v4.12.9-build.48`（目标 `ea5fef6f`），待真机验收与正式发布；最新正式 Release 仍为 4.12.8（`v4.12.8-build.32` / `b5949c5f`）。本文件保留为 2026-11-24 Windows 验收与后续待办基线；历史版本号/哈希不追改。

本清单来自 2026-11-24 在 Windows 11（UTM / ARM64 guest + x64 模拟）上的真实构建、安装、License 激活与局域网访问验收。源码基线 `main @ dcd074b`，当时安装包 `TOSERP_Setup_4.11.1.exe`（SHA256 `91EAA92B6467A5EDE83029D86CAC8745FA9BB1BC7018EC03E1EE732040A5ABD1`）。

> 命名说明（2026-12-13）：文中 `TOS-ERP` / `TOSERP.exe` / `TOS-ERP-Backend` / `TOSERP.iss` 是当时的目录、程序、服务与安装器名；现分别为 `C:\NovaPOS` / `NovaPOS.exe` / `NovaPOS-Backend` / `deploy\NovaPOS.iss`。历史验收记录保留原名，不再逐条改写。

优先级：**P0** 影响交付/POS 核心可用；**P1** 高概率返工或现场卡住；**P2** 体验与运维；**P3** 可选优化。

## 当前待办（2026-12-28）

- **4.12.9 正式发布前验收**：真机交互式全新安装、真实热敏出纸、正式 Release 后的应用内自动更新链路（见 `RELEASE_NOTES_4.12.9.md`、`WINDOWS_INSTALL_ACCEPTANCE.md`）。虚拟机已完成静默升级与 host/client 打印角色保留（build.46）。
- **CI/E2E**（`fe81f758`）：全绿（Backend：docs_lint、alembic check、SQLite 冒烟 2019 passed、PostgreSQL 全量 2029 passed、SQLite FK；Frontend：typecheck、lint、ui:check、unit 96 文件 / 415 用例、build、i18n、bundle 1135.0 / 1150 KB；Playwright E2E）。
- **发版前优化与拍板三项（2026-12-29，本地 2 个提交未推送）**：
  - 发版前优化：客户页三页签布局打磨、应收工具条窄屏换行（1024 宽不再横向溢出）、`FinancialView` / `TrendChart` 去掉未使用 `TitleComponent`、`npm audit --omit=dev`（官方 registry）0 漏洞。
  - 拍板三项：已关班次改方案 B 签字冻结（`d8f3a1c5e2b4`）、后端金额文案按委内瑞拉格式 `1.234,56`（`format_money_ve`，导出/PDF/打印不改）、审计详情结构化多语言（`e9a4b2d6f3c5`，开发阶段不兼容旧数据）。
  - 校验：后端 SQLite 全量 2024 passed / 12 skipped、PostgreSQL 专项 51 passed、`alembic check` 无 drift；前端 lint / typecheck / ui:check / i18n / unit 97 文件 419 用例 / build / bundle 1134.9 KB / docs_lint 全过。待 push 触发 CI/E2E 后按最新 main 重打 4.12.9 Draft 包。
- **未推送提交**：2 个本地提交（发版前优化 + 拍板三项），待推送。

## 待办（2026-12-03）

- **打印角色安装器未实机验收（P1，2026-12-07 追加）**：4.12.2 的 `configure-role.ps1`、`setup-network-printer.ps1`、`doctor.ps1` 只在 macOS 做静态审查，未在 Windows PowerShell 5.1 跑过。新机安装后必须核对主机 `8899`+`9100` 监听、客户端 `POS-80` 端口 `NOVA_RELAY_9100`、`instance\print_diag.json` 的 `doctor.passed=true`。
  - 2026-12-28 更新：build.46 虚拟机已通过 `/ROLE=host|client` 静默安装、二次升级保留配置与 doctor 自检（测试队列，未产生纸质小票）；真实热敏出纸仍待真机，见 `WINDOWS_INSTALL_ACCEPTANCE.md`。

- **共用收银账号可互相改绑钱箱（P1 运维约束，2026-12-07 追加）**：`POST /api/pos/shifts/current/reclaim` 只要求 `pos:checkout`，认领范围限同一 operator，没有店长二次授权。门店必须一收银员一账号；若共用账号，同账号的人可把 OPEN 抽屉改绑到自己的终端。


## 已确认的产品/交付口径（2026-11-24）

- **共用终端会话**：采用“关窗即退”，不做 Kiosk 默认。令牌改存 `sessionStorage`，关闭浏览器/应用窗口后必须重新登录；页面刷新仍保持登录。
- **局域网客户端形态**：不安装 `TOSERP.exe`。客户端只用 Edge/Chrome 的 `--app` 应用窗口访问 `http://服务器IP:8000`；窗口保留标题栏关闭按钮，便于正常关闭。
- **全屏与关闭的取舍**：需要“一屏铺满但能点 X 关闭”时，用 `--start-maximized`；不要用 `--kiosk` / `--start-fullscreen` 作为日常收银入口，否则只能 `Esc` 或 `Alt+F4`。
- **安装包体积**：保持当前完整离线包（内含 PostgreSQL 16），不拆无 PG 精简包。
- **Inventarios 一级 tab**：统一到 `AppSegmented` 填充式分段控件，与 Compras / Movimientos 对齐；需要处理 7 个 tab 的换行或横向滚动。

## 已完成（本轮已修/已验证，勿重复开单）

- **已关班次口径（方案 B：签字冻结，2026-12-29）**：关班时冻结 `close_snapshot_json`（summary / scope_summary / receivable / difference），已关班次详情、日结、打印回读快照不随关班后补单漂移，审计页保留“签账 vs 重算 vs 实盘”三栏；迁移 `d8f3a1c5e2b4`。
- **审计详情结构化多语言（2026-12-29）**：按“目前是开发阶段”口径不兼容旧数据；`AuditLog.detail_template` / `detail_params_json` 存西语源模板 + 参数，前端 `utils/auditDetails.js` 按当前语言渲染（`_i18n` 参数值先本地化），`phrasebook.js` 新增 173 条词条；旧行无模板回退 `details`；迁移 `e9a4b2d6f3c5`。
- **后端金额文案委内瑞拉格式（2026-12-29）**：`app/utils/formatting.py::format_money_ve`（`1.234,56`）用于 HTTP `detail` 与审计详情；CSV/XLSX 导出、PDF/税控、报表中心、日志与打印模板保持原格式。
- **客户页布局打磨**（2026-12-29）：`Cobros` 页签与内嵌 `ReceivablesView` 工具条间距统一为 20px（`pb-2` 仅在有操作按钮的 `Clientes`/`Saldos` 保留）；`Saldos` 账龄卡片 `min-w-0` + 金额/标签 `truncate` 加 `title`，金额 `text-lg 2xl:text-xl tabular-nums`，1280 宽 5 张卡单行不被大金额撑破；`ReceivablesView` 工具条改 `flex-wrap` + 响应式宽度（1280 单行、1024 两行右对齐导出，无整页横向溢出）。见 `docs/LOG.md` 2026-12-29 条目。
- **正式发版前安全扫描**（2026-12-29）：`npm audit --omit=dev --registry=https://registry.npmjs.org` → `found 0 vulnerabilities`；`echarts` 去掉未使用的 `TitleComponent`（`FinancialView.vue`、`TrendChart.vue`），bundle All JS 1134.4 / 1150 KB。
- **Inventarios 一级 tab 复核**（2026-12-29）：`ProductInventoryView.vue` 已统一 `AppSegmented`（7 tab + 横向滚动），与 Compras / Movimientos 一致，无需改代码。
- **POS 开班弹窗认领入口**：2026-12-27，`PosShiftModal.vue` 在 `other_terminal` 时显示跨终端横幅与「Reclamar esta caja para este terminal」按钮，认领后刷新当前班次；顺带隐藏未开班时误显示的打印/关班底栏按钮。见提交「feat(pos): POS 开班弹窗支持直接认领钱箱」。
- **升级保留救场账号密码**：2026-12-27，`post_install.bat` 已从旧 `.env` 读取并沿用 `TK_SUPERADMIN_PASSWORD`；`install_all.bat` 同步补上相同保留逻辑，升级重写 `superadmin.txt` 不再与已有账号密码不一致。见 `tests/test_unattended_install.py`。

- **关账并发临界区**：已改为两阶段关账（`CLOSING` 占坑 + 失败退回 + 卡死回收 + 结账复检），2026-12-04，见 `docs/LOG.md` 同日条目。
- **班次审计视图**：`GET /api/pos/shifts/{id}/audit` + `Caja → Historial` 盾牌按钮，签账/重算/实盘三方对照与归属异常清单，只读，2026-12-04，见 `docs/LOG.md` 同日条目。


- **D-01 字体资源路径不一致**：frozen 模式原先只认 `_MEIPASS/assets`，安装器却把 assets 放在 `{app}\assets`，导致 `quotation_pdf.register_fonts()` 在 import 阶段抛 `FileNotFoundError`，服务进程活着但 8000 不监听。已在 `dcd074b` 改为“优先 exe 同级 assets，缺失回退 `_MEIPASS`”；干净安装验证 `APP_FONT=True`、`INTERNAL_ASSETS=False`、`/api/health` 返回 4.11.1。
- **D-02 License 签发/激活文档**：`docs/deploy-guide.md` §5 已扩成 5.1–5.7，覆盖取码、Sources 三种形态、交互向导、批量参数、两种激活方式、状态验证、失败排查、运维注意。提交 `7b2a56e`。
- **D-03 安装包全链路**：PostgreSQL 16 静默安装、建库/建角色、Alembic 48 个迁移（2026-11-24 验收时点数；2026-12-07 核对 95 个，HEAD `ab12cd34ef56`；2026-12-10 时为 106 个，HEAD `f9e8d7c6b5a4`；2026-12-13 为 107 个，HEAD `e1d2c3b4a596`）、NSSM 服务、防火墙 8000、每日备份任务均已在干净机验证；30 天试用与 365 天正式 License 均激活成功。
- **D-04 机器码取码**：`scripts/get_machine_id.ps1` 与后端指纹算法一致；实测输出 `A981BF80FC4C0AAA` / `machine_guid,cpu`，并落盘 `machine_id.txt`。

## P0

### P0-01 Windows 版 print-agent 安装包集成（已完成）

- 原问题：安装包不含 `print-agent`，客户机也没有 Node。80mm 小票只能走浏览器打印对话框；代理未启动时前端按设计降级浏览器打印。
- 当时影响：收银台无法静默出票，POS-80 体验不完整。
- 原建议：把 Node 运行时 + `print-agent` 打成免安装目录（或单 exe），安装器可选安装到 `C:\TOS-ERP\print-agent`，为当前用户写 Startup 快捷方式；`agent.config.json` 预置 `printerName`/`lineWidth=42`/`encoding=CP850`。
- **2026-11-29 已实现**：新增 `packaging/build-print-agent.ps1`，把 `node.exe + ws + iconv-lite + agent.js` 打成 `dist\win\tos-print-agent-win64`；`build_setup.bat` 自动构建；`TOSERP.iss` 新增默认勾选的 `printagent` 任务、安装到 `{app}\print-agent`、用原用户身份写 Startup 并 `-StartNow`；`agent.config.json` 仍是 `lineWidth=42` / `CP850` / 自动匹配 `POS-80`。
- **2026-11-29 Windows 实测**：安装后 `node` 进程路径为 `C:\TOS-ERP\print-agent\node\node.exe`，客户机不需要系统 Node；`ws://127.0.0.1:8899` 可连，Startup 生成 `TOS Print Agent.lnk`，`agent.log` 识别 `POS-80`。
- 验收结果：全新客户机不装 Node，`ws://127.0.0.1:8899` 可连；POS 小票静默出纸；代理关闭后能降级浏览器打印且不静默失败。

### P0-02 安装器没有预检现有 PostgreSQL 密码

- 现状：升级/复装时向导让用户输入现有 `postgres` 密码；密码错时仍继续复制文件，15 秒后才由 `post_install.bat` 失败，界面只显示“La configuración del sistema falló”。
- 影响：现场无法判断是密码错、服务错还是代码错；已出现一次误填 `admin123` 导致整次安装失败。
- 建议：`PrepareToInstall` 检测到已有 PG 时，先用输入的密码执行 `psql -U postgres -c "SELECT 1"` 验证；失败立即弹明确错误并停在向导，不进入文件复制/建库。或在向导页加“测试连接”按钮。
- **2026-11-29 已实现**：`TOSERP.iss` 在 `NextButtonClick(PgPasswordPage)` 对已有 PostgreSQL 调 `TestPostgresPassword()`；用临时 `.pgpass` + `psql -w` 实测，失败弹西语错误并阻断下一页，临时文件清理。
- **2026-11-29 Windows 实测**：正确密码 `psql exit 0` 正常继续；错误密码 `psql exit 2` 停在密码页并弹“La contraseña de postgres no es válida...”，安装日志没有进入文件复制。实测发现父进程遗留 `PGPASSWORD` 会绕过 `.pgpass`，已在 `63449d7` 于测试批处理内清空 `PGPASSWORD` 并记录退出码。
- 验收：密码错时 3 秒内提示“postgres 密码错误”，不产生半装状态；密码对时正常继续。

## P1

### P1-01 `post_install.bat` 的 `pause` 会卡死隐藏安装进程

- 现状：`post_install.bat` 在 `tos_erp` 连接校验失败时执行 `pause`，而安装器用 `SW_HIDE` 调用它；一旦走到该分支，安装器会无限等待。
- 影响：安装看似“卡在最后一步”，只能杀进程。
- 建议：删除 `pause`，改为写日志后 `exit /b 1`；需要停留时用 `timeout /t 5 /nobreak`。同时把 `init_db.log` 的关键错误回传到安装器日志。
- **2026-11-29 已实现**：`deploy\post_install.bat` 两处 `pause` 已删除；DB 初始化或 `tos_erp` 连接失败时写 `logs\post_install.log`，并把 `init_db.log` 尾部追加进去，然后 `exit /b 1`。
- **2026-11-29 Windows 实测**：错误密码那次 `post_install.bat` 在 18 秒内 `exit code=1`，安装器直接弹错误框并显示日志尾部，没有卡死；全新安装与覆盖升级 `post_install` 均正常 `done`。
- 验收：人为制造 DB 校验失败，`post_install.bat` 在 10 秒内退出，安装器显示具体错误。

### P1-02 缺少单实例/迁移互斥，首次启动可能双进程抢 Alembic

- 现状：安装完成瞬间若用户又双击桌面 `TOSERP.exe`，服务进程与桌面进程可能都在端口绑定前跑 `bootstrap()`/Alembic，互相锁表，表现为两个进程都活着但 8000 不监听。
- 影响：首次装机“假死”，现场容易误判为安装失败。
- 建议：在 `bootstrap()` 外加命名互斥量/锁文件；桌面模式启动前先探测服务是否已注册并运行；安装器 `post_install` 前确保旧服务已停止；第二个实例等待或明确退出。
- 验收：服务启动中同时打开桌面端，只有一个实例执行迁移，另一个等待后复用；不会出现双进程长期无监听。

### P1-03 令牌持久化策略需要明确（共用收银机）— ✅ 代码已完成，4.12.0 已重打包

- **已定策略：关窗即退。** 令牌改存 `sessionStorage`，关闭窗口即清会话；页面刷新仍保持登录。
- 现状：JWT 存 `localStorage`，默认 12 小时（`TK_TOKEN_TTL_MINUTES=720`）；关闭浏览器再打开，12 小时内直接进入，不需要重新登录。
- 影响：多人轮班共用一台收银机时，上一班未退出会让下一班直接操作，审计归因错误。
- 实现要点：
  - `frontend/src/utils/api.js` 与 `frontend/src/composables/useAuth.js` 中 token、当前用户、登录标记统一改 `sessionStorage`；语言/主题偏好仍留 `localStorage`。
  - 客户端快捷方式用 `--app` 普通窗口，不用 Kiosk；窗口关闭按钮即可退出，不需要 `Ctrl+F4` / `Alt+F4`。
  - 需要全屏观感时用 `--start-maximized`，不要 `--start-fullscreen`，否则标题栏关闭按钮消失。
  - 验收：关闭窗口后重开必须登录；刷新页面不掉线；换班不会继承上一班会话。
- 备注：若后续增加“应用内关闭按钮”，可调用 `window.close()` 作为补充，但不作为唯一退出方式。

### P1-04 `make_license.py` 批量模式漏传 `--sources` 会签出坏 License — ✅ 已修复（2026-12-22）

- 修复：批量模式给 `--machine-id` 但缺 `--sources` 时直接报错退出，不再默认 `machine_guid`；新增 `--json`（文件路径或 JSON 字符串）；交互向导支持直接粘贴 JSON / 两行文本 / 文件路径 / 16 位机器码；机器码与 Sources 统一校验。
- 附加：签发后用 `keys/license_public.pem` 自动验签自检；修复自定义天数 `days = _ask(...)` 解包错误；签名规范化改为 `ensure_ascii=False`，与 `app/license/verifier.py` 的 `_canonical` 一致（非 ASCII 客户名不会签出无法激活的 License）。
- 配套：`scripts/get_machine_id.ps1` 同步生成 `machine_id.json`（可直接发给供应商）。
- 验收：单行/多行 JSON、文件路径、两行文本、纯机器码输入均可签发；非 ASCII 客户名经 `app.license.verifier._verify_signature` 通过；漏 `--sources` / 非法机器码 / 非法 Sources 均报错且不生成文件。

### P1-05 局域网客户端部署缺少成体系说明

- 现状：`deploy-guide` 只有“另一台电脑访问 `http://主机IP:8000`”一条验收项；没有服务器固定 IP、防火墙排查、Edge/Chrome 快捷方式、Kiosk、翻译提示关闭、会话策略的完整步骤。
- 影响：每个客户端都要现场解释一遍，易出错。
- 建议：新增“局域网客户端接入”小节，包含：
  - 服务器固定 IP / DHCP 保留；
  - `Test-NetConnection <IP> -Port 8000`；
  - Edge/Chrome `--app` 应用窗口（默认，保留关闭按钮）；
  - `--start-maximized` 的“全屏观感”用法；
  - Edge Kiosk 仅作为临时/展示用途，并注明退出是 `Alt+F4`；
  - 快捷方式图标替换；
  - 浏览器翻译策略；
  - 下班退出/换班规则（关窗即退）。
- 验收：非开发人员按文档 10 分钟内配好一台客户端。

## P2

### P2-01 `<html lang="en">` 与默认西语界面不一致

- 现状：`frontend/index.html` 写死 `lang="en"`；`useI18n` 启动后会改成当前语言（默认 `es`），但首屏仍可能被浏览器判定为英文页，反复提示翻译。
- 建议：静态改为 `lang="es"`，保留运行时同步；若要多语言 SEO/可访问性，按当前 locale 动态更新。
- 验收：西语界面 + 西语浏览器不再提示翻译；切到中文/英文时 `lang` 正确变化。

### P2-02 安装包与主 exe 未签名

- 现状：`NovaPOS_Setup_4.12.0.exe` 和 `NovaPOS.exe` 均无代码签名，Win11 SmartScreen 会拦截。
- 建议：购买 OV/EV 代码签名证书，签名顺序为 `TOSERP.exe` → 安装器；加时间戳；保留证书离线。
- 验收：全新 Win11 双击不出现“未知发布者”红色拦截。

### P2-03 安装包 427MB，PG 安装器占大头

- **已定：保持完整离线包，不拆精简包。** 现场优先保证“无网络也能装完”。
- 现状：PyInstaller 产物 115.5MB，PG 离线安装器 389.8MB，lzma2 后整包 427.2MB；U 盘/网盘分发偏大。
- 后续可做：仅优化压缩/分发方式，不改变“完整离线包”这一交付形态；不做无 PG 精简包。
- 验收：目标机器无网络也能一次装完并启动；体积优化不牺牲离线能力。

### P2-04 升级/复装的保留策略未形成验收用例

- 现状：复装会重写 `.env`（新随机 DB 密码），`--init-db` 会 `ALTER USER` 轮换数据库密码；数据保留，但 License、管理员密码、`.backup_key` 的保留行为没有单独验收。
- 建议：增加“覆盖升级”用例：保留数据库、`license.json`、`.backup_key`、管理员账号；明确是否询问 PG 密码；升级前自动备份 `.env`/license。
- **2026-11-29 已实现**：`post_install.bat` 在覆盖旧 `.env` 前备份到 `backups\pre-upgrade-YYYYMMDD-HHMMSS\`，含 `.env` / `license.json` / `.backup_key`，并收紧 ACL；新增 `deploy\verify_upgrade.ps1` 的 Before/After 快照验收（行数、admin 登录、License、`.backup_key`、备份 `.env` 哈希）；安装器始终询问 PG 密码，管理员密码按向导输入决定保留或修改。
- **2026-11-29 Windows 实测**：覆盖升级前 `client=1 orders=0 adminuser=1`、License trial 有效；升级后 `verify_upgrade.ps1 -Phase After` 返回 OK，业务数据、License、`.backup_key`、admin 登录全部保留，备份目录 `pre-upgrade-20261129-034824` 生成。升级前文件锁问题已在 `b866a32` 修复：`PrepareToInstall` 先 `sc stop TOS-ERP-Backend`、`taskkill /F /IM TOSERP.exe`、执行 `print-agent\windows\stop-agent.ps1`，再复制文件。
- **2026-11-29 真实 4.5.0 升级**：`dc7b6fe` 增加 `[InstallDelete]` 清理旧 `_internal`/程序目录，解决 4.5.0 的 numpy 残留导致 4.11.1 报 `module 'numpy' has no attribute 'short'`；同时接受 legacy License 公钥。最终包覆盖升级后服务、8000、数据（客户 2 / 商品库存 8 / 订单 2）、正式 License 全部正常。
- 验收：旧库升级后数据完整、License 仍 `full`、备份可解密。

### P2-05 客户端误运行 `TOSERP.exe` 的提示不友好

- 现状：把 `TOSERP.exe` 拷到客户端运行，会尝试在本机起后端/连本地 DB，失败后只弹通用错误。
- 建议：frozen 桌面模式启动时若本机无 `.env`/无 PG，直接提示“这是服务器端程序，请用浏览器访问 http://服务器IP:8000”，不要继续初始化。
- 验收：客户端双击 exe 看到明确指引，不产生半初始化数据库。

### P2-06 Inventarios 一级 tab 与其他页面视觉不一致 — ✅ 已完成

- 现状：`ProductInventoryView.vue` 的一级 tab 是自绘 `<button>`，样式为 `border rounded-lg px-4 py-2 text-sm font-bold`，选中态是描边 + 淡底；`ProcurementCenterView.vue`、`TransactionsView.vue` 等页面用 `AppSegmented`，选中态是 `bg-accent text-white` 实心块。两套视觉并存。
- 附带缺陷：`ProductInventoryView.vue` 的 `<nav>` 写成 `aria-:label="..."`，是非法属性，应为 `aria-label`。
- 影响：同一套系统里一级导航样式不统一，切换页面时观感跳变；屏幕阅读器拿不到导航标签。
- 建议：把 Inventarios 一级 tab 改为 `AppSegmented`（`size="md"`），与 Compras / Movimientos 对齐；7 个 tab 在窄屏需要横向滚动或允许换行，不能挤爆。
- 2026-11-24 补充：`ReportsView.vue` 的描边 tab 和 `CashRegisterView.vue` 的下划线 tab 也已切到 `AppSegmented`（`size="md"`）。
- 验收：Inventarios / Compras / Reportes / Cierre de Caja 一级 tab 尺寸一致（容器 34px、按钮 28px、字号 12px）；窄屏可横向滚动且不遮挡；`aria-label` 正确。

### P2-07 全站日期入口清理 — ✅ 已完成

- 详见 `docs/archive/ui-audit-2026-11-24.md` 第 3 节。
- 应删除：`PartsView` 商品列表日期（`Product` 无 `timestamp`，选日期会把列表清空）、`ClientsView` 主工具条日期。
- 应隐藏/禁用：Reportes > Cartera（客户/供应商快照）、ReportExportCenter 快照类报表。
- 应移位/改标签：Proveedores 账龄 as-of、FmcgWallet 流水期间、Cotizaciones 仅历史 tab 显示日期。
- 验收：日期控件只在会改变数据口径的页面出现；不会出现“选了日期但数据没变”或“选日期后列表为空”。

### P2-08 Cotizaciones 工具条对齐 — ✅ 已完成

- 现状：搜索左、日期右，`justify-between`；顶部是手写下划线 tab。
- 建议：搜索 + 日期放同一左侧筛选组；日期仅 `Historial` tab 显示；tab 改 `AppSegmented`。
- 验收：与 Compras / Movimientos 工具条结构一致；窄屏不溢出。

### P2-09 Nóminas 页面布局对齐 — ✅ 已完成

- 现状：独有“图标 + 标题 + 副标题”卡片、手写四 tab、`pb-12`、主按钮在标题卡。
- 建议：删除标题卡；`AppSegmented` 四 tab 靠左、`Nuevo período` 靠右；容器统一 `pb-24`；提示改为 tab 下方小字。
- 验收：与 Compras / Gastos 同级页面骨架一致，业务卡片不动。

### P2-10 侧边栏收起后各页面宽度/留白不一致 — ✅ 已完成

- 现状：12 处页面根容器用 `max-w-[96rem] mx-auto`，收起侧边栏后主区多出 156px，但内容仍 1536px 居中；另有页面用 `w-full` 撑满，`pb-12` / `pb-24` / 无 `pb` 混用。
- 附带错位：Header `px-6` 与 `main` 的 `md:p-8` 左边缘差 8px；`ProductInventoryView` 的 tab 撑满，子页 `PartsView` 等又限宽居中，tab 与内容不同边。
- 建议：App.vue 加唯一页面外壳（全宽 + 统一 `p-4 md:p-6 xl:p-8 pb-24`）；一级页面根容器统一 `w-full min-w-0 space-y-6`，删除各页 `max-w/mx-auto/pb`；Header 内边距与外壳一致；Inventarios 子页去限宽。
- 验收：1920px 下展开/收起侧边栏，内容左边缘不跳、右边缘用满；Header 与首张卡片左对齐；无页面级居中空白。

### P2-11 Inventarios 导出入口合并 — ✅ 已完成

- `PartsView` 的“Lista de bajo stock”和“Exportar”合并为一个“Exportar”按钮。
- `ExportDialog` 增加可选“范围”字段：全部商品 / 仅低库存；其他调用方不传 `showScope`，行为不变。
- 验收：一个入口导出两种范围；低库存仍调用 `/api/export/low-stock`，全量仍调用 `/api/export/parts`。

### P2-12 全站二级 tab 尺寸不一致 — ✅ 已完成

- 现状：`ReportsView` 子报表、`InventoryStockLedger` 出入库、`PriceAdjustView` 两种调价方式是手写按钮；`ProcurementCenterView` 和 `TransactionsView` 外面又套了一层 `bg-surface-muted p-1`，同一层级出现 30 / 38 / 40px 多种高度。
- 处理：`AppSegmented` 增加可选 `icon`（sm 12 / md 14 / lg 16）；二级 tab 统一 `size="sm"`，涉及 Reportes 子报表与模式、Existencias、Ajustes de Precios、Compras 订单子 tab、Movimientos；System 设置一级 tab 也切到 `AppSegmented size="md"`。
- 验收：二级 tab 统一为 tablist 30px / 按钮 24px / 字号 11px；一级 tab 保持 34px / 28px / 12px；子报表 testid 与业务切换逻辑保留。

### P2-13 License 公钥轮换兼容

- 现状：4.5.0 内置公钥与当前签发公钥不同，旧客户直接用新 License 会报“签名无效”。
- **已实现**：`app/license/verifier.py` 依次尝试 `license_public.pem` 和 `license_public_legacy.pem`，`TOSERP.spec` 同时打包两把公钥；当前 License 路径已在 4.11.1 实机验证。
- 待补：仓库没有旧私钥，无法生成旧签名样本；旧签名分支尚未做真实旧 License 运行验证。若旧客户实际升级失败，需换发当前公钥签发的 License。

## P3

### P3-01 `--app` 快捷方式显示浏览器图标

- 现状：手工 `--app` 快捷方式在 Windows 上使用 Edge/Chrome 默认图标；HTTP 局域网下 PWA 安装通常不可用，无法自动取站点图标。
- 建议：交付 `TOSERP.ico` 到客户端，文档写明“属性 → 更改图标”；或在 HTTPS 后启用 PWA 安装。
- 验收：客户端桌面图标为 TOS ERP logo。

### P3-02 试用状态跨卸载保留

- 现状：试用状态写在 `ProgramData\TOS-ERP\trial_state.json`，同一台机器卸载重装不会重新给 30 天（验收机显示剩余 26 天）。
- 建议：确认这是防重置的有意设计；文档说明。不要提供无条件重置入口。
- 验收：文档口径与实现一致；客户换新机才是新 30 天。

### P3-03 卸载与数据保留边界未写明

- 现状：卸载器停止/删除服务、防火墙规则、计划任务；不删 PostgreSQL、数据库、`backups`、`.backup_key`。
- **2026-11-29 已实测**：在 `C:\TOS-ERP-UninstallTest` 卸载后服务、`TOSERP.exe`、print-agent、Startup 快捷方式、`TOS-ERP-Backup` 计划任务、防火墙 `TOS-ERP-8000` 全部消失，8000 关闭；PostgreSQL 服务仍 Running，`client=1`、`orders=0`、`admin=1` 保留。目录仅剩 `.env`、`.backup_key`、`.license_trial`、`backups`、`logs`、`deploy\db_credentials.bat`、`print-agent\agent.log`。
- 建议：文档区分“保留数据卸载 / 完全移除”，并强调先备份、`.backup_key` 丢失则备份不可恢复。
- 验收：运维按文档操作不会误删客户数据。

### P3-04 logo 未显示（桌面快捷方式图标或页面 logo）

- 现状：客户反馈 logo 未显示，尚未确认是桌面快捷方式图标，还是页面 logo（登录页 `/brand/nova-logo-light.svg`、侧栏 `/brand/nova-app-icon.svg`，品牌资源在 `frontend/public/brand/`；根目录旧 `logo.svg` 已在 `335bbb9a` 删除）。
- 建议：按两种情况分别复现：快捷方式图标 → 换 `.ico`；页面 → 查 `_internal/frontend/dist/brand/nova-logo-light.svg`、`/brand/nova-app-icon.svg` 的打包与响应，以及 `/favicon.ico` / `/favicon.svg` 与 PWA 图标 `/pwa-192x192.png`、`/pwa-512x512.png`。
- 验收：明确根因并关闭；若是打包缺资源，补 E2E/构建断言。

### P3-05 打印代理自启动文档路径（已核对）

- `print-agent/README.md` 的 Windows 说明统一使用 `install-autostart.bat` / `uninstall-autostart.bat`；包装脚本再调用 `windows/` 下的 PowerShell 实现。安装器也会在选中 print-agent 任务时调用 PowerShell 脚本。
- 安装器集成已在 P0-01 记录；此项不是待修复问题。
- 结论：README 中的批处理入口与安装器调用的 PowerShell 实现分工明确，无路径冲突。

## 交付操作提醒（非代码，但每次装机都要遵守）

- 安装时设置的 `postgres` 超级用户密码必须记录；升级/复装安装器会再次询问，填错会导致 `post_install` 失败。
- 安装完成后不要立刻双击桌面 `TOSERP.exe`；先等服务起来、`/api/health` 返回 200。
- License 签发必须使用客户脚本输出的 **Machine ID + Sources 两行**；`--sources` 顺序和内容不能改。
- 私钥 `keys/license_private.pem` 只留在签发机，不进安装包、不进 Git、不发客户。
- 局域网客户端只用浏览器访问服务器 `http://<服务器IP>:8000`；不要把 `TOSERP.exe` 拷到客户端。
