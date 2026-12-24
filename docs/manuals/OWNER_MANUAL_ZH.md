# NOVA POS — 自用交付与运维手册

> **版本 4.12.8 · 更新日期 2026-12-23**
>
> **内部资料，仅供负责人 / 交付与维护人员使用，不随客户交付。**
>
> 用途：开发环境、打包构建、Windows 安装与升级、License 签发、备份恢复、故障排查与数据重置。日常门店操作见《用户使用手册》。

## 1. 当前基线与环境

### 1.1 项目基本信息

| 项目 | 说明 |
|---|---|
| 项目目录（Mac 开发机） | `~/NOVA-POS` |
| 远端仓库 | `git@github.com:yonglue/NOVA-POS.git`（`main`） |
| 当前源码版本 | `4.12.8`（`app/__init__.py`、`frontend/package.json`、`deploy/NovaPOS.iss` 三处需一致） |
| 已发布正式版基线 | GitHub Release `v4.12.8-build.32`（Windows 实机安装、激活和基本使用已验收） |
| 正式安装包 | `NovaPOS_Setup_4.12.8.exe`（约 410 MB；发布页附 `SHA256SUMS.txt`） |
| 技术栈 | FastAPI + PostgreSQL 16（后端） / Vue 3 + Vite（前端） / PyInstaller onedir + Inno Setup（Windows 安装包） |
| 默认服务端口 | `8000`（API + 前端静态文件同源） |

> **注意：** 本地 `main` 在 `v4.12.8-build.32` 之后可能还有未推送的小优化提交；在再次打包或发布前，先确认版本号、测试和 CI/E2E，再重新构建安装包。不要把“最新源码”默认当成“已发布安装包”。

### 1.2 本地开发环境速查

```bash
cd ~/NOVA-POS
source .venv/bin/activate                 # 后端虚拟环境
uvicorn app.main:app --port 8000           # 本地后端
cd frontend && npm run dev -- --port 5173  # 前端开发服务器
```

常用检查：

```bash
# 前端
cd frontend
npm run test:unit        # Vitest
npm run build            # 生产构建，生成 frontend/dist
npm run i18n:check       # 检测硬编码文案
npm run ui:check         # UI 规范检查（可能有既有的非阻塞提示）
python3 scripts/check_bundle_size.py  # 视仓库脚本位置执行

# 后端
cd ~/NOVA-POS
.venv/bin/python -m pytest -q
```

- 后端开发服务需要重启才会加载新代码（未带 `--reload` 时）；修改公共配置或中间件后务必重启。
- 前端打包后，后端 `StaticFiles` 会直接读取 `frontend/dist`；本地测试 gzip/静态资源时优先用真实后端托管，而不是只看 Vite 开发服务器。
- 本地测试数据与客户数据不要混用；E2E 配置若带 `globalSetup`，可能向当前库写入测试商品、客户、班次和设备绑定，跑之前先确认目标数据库。

---

## 2. 打包与发版

### 2.1 打包前检查清单

- [ ] `app/__init__.py`、`frontend/package.json`、`deploy/NovaPOS.iss` 版本号一致；
- [ ] `keys/license_public.pem` 存在（`NovaPOS.spec` 的 `datas` 引用它；缺失会导致安装包启动报 `LicenseError`）；
- [ ] `assets/fonts/NotoSans-Regular.ttf`、`NotoSans-Bold.ttf` 存在；
- [ ] `alembic.ini` 为纯 ASCII：`LC_ALL=C grep -n '[^ -~]' alembic.ini` 无输出；
- [ ] `scripts/get_machine_id.ps1` 会进交付包（否则客户无法取机器码）；
- [ ] 前端 `frontend/dist` 为最新构建，且已包含最新后端/前端改动；
- [ ] 本地单元测试和生产构建通过；
- [ ] 数据库迁移已演练，旧库升级可正常完成；
- [ ] 若使用 GitHub Actions：提交已推送，CI/E2E 均通过后再打正式 tag。

### 2.2 Windows 构建步骤

在 Windows 构建机（或使用已配置好的构建环境）：

```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements-prod.txt pyinstaller

cd frontend
npm ci
npm run build
cd ..

.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean NovaPOS.spec
```

然后生成安装器：

```powershell
deploy\build_setup.bat
```

也可使用 `scripts\build_windows.ps1` 串联流程。顺序不能反：**先 PyInstaller，再 Inno Setup**；只跑 Inno 不会更新后端程序。

主要产物：

- `dist\NovaPOS\NovaPOS.exe`（onedir 运行目录）
- `deploy\build_setup\NovaPOS_Setup_<版本>.exe`
- 同批构建的 `SHA256SUMS.txt`

新构建不再默认生成便携版；便携版只用于测试、排障或应急，不作为客户正式部署。打包后不要手工修改安装目录内的程序文件。

### 2.3 GitHub 发布

1. 推送目标提交并确认 CI、E2E 通过；
2. 通过 `windows-build.yml` 构建（通常由 tag 触发），等待工作流完成；
3. 校验安装包大小和哈希，下载到本地留档；
4. 在 GitHub Releases 发布正式版，附上西语 Release Notes 和 `SHA256SUMS.txt`，将目标 Release 设为 Latest；
5. 确认没有遗留的临时构建或多余 tag 触发的构建任务。

---

## 3. 全新安装

1. 右键以管理员身份运行 `NovaPOS_Setup_<版本>.exe`。
2. 安装器检测不到 PostgreSQL 16 时会静默安装；已有则复用。按提示输入现有 `postgres` 超级用户密码——密码错误会停在向导，不会复制文件。
3. **打印角色**：
   - 本机通过 USB 连接热敏打印机：勾选 `Esta PC tiene la impresora térmica USB (servidor de impresión)`；安装器写 `relayEnabled=true`、探测 `PrinterPOS-80`、放行 TCP 9100。
   - 本机通过其他电脑打印：不要勾选上一项，向导会要求填写打印主机 IPv4（例如 `192.168.0.8`）；安装器创建 `POS-80` 队列并指向 `NOVA_RELAY_9100`。
   - 不需要打印代理：取消打印代理安装。
4. 等待安装完成，确认服务运行：
   - `NovaPOS-Backend`：Running
   - `postgresql-x64-16`：Running
5. 安装后检查：
   - `C:\NovaPOS\.env` 已生成；
   - `instance\setup_required` 存在（全新安装会进入首次 Setup）；
   - `superadmin.txt` 存在（救场账号和随机密码）；
   - `http://127.0.0.1:8000/api/health` 可访问；
   - 安装器弹窗或 `C:\NovaPOS\instance\lan_info.txt` 中有本机内网地址。
6. 浏览器打开 `http://localhost:8000`，由客户在 Setup 页面自行创建管理员账号（密码至少 8 位）。
7. 提醒客户：`superadmin.txt` 单独交给负责人保管，不要用于日常登录。**`superadmin` 账号只能从服务器本机登录**（4.12.0 起）。

### 3.1 安装后验收

- [ ] 两个服务均为 Running；
- [ ] `GET /api/health` 返回正常，版本号正确；
- [ ] 无 License 时进入 30 天试用，`/api/license/status` 显示 `edition=trial`；
- [ ] 有正式 License 时显示 `edition=full`、`valid=true`；
- [ ] 管理员可登录，完成一次测试开单；
- [ ] 80 mm 小票或 A4 打印正常（打印代理自检通过，`doctor.passed=true`）；
- [ ] 备份任务 `NovaPOS-Backup` 已注册；
- [ ] 局域网其他电脑/手机可打开 `http://<服务器IP>:8000`。

---

## 4. License 与机器码

### 4.1 试用与只读规则

- 全新安装默认 30 天试用，不强制先交付 `license.json`；
- 没有 `license.json` 不会阻止启动，而是进入试用；
- 只有试用被篡改或过期且没有有效正式授权时，系统才转为只读；
- 正式授权文件为 `C:\NovaPOS\license.json`，也可在客户端的激活弹窗中粘贴内容。

### 4.2 客户取机器码

方式 A：客户用管理员登录，在“许可证 / Licencia”页面查看 `Machine ID` 和 `Sources`。

方式 B（推荐留档）：在客户机执行：

```powershell
powershell -ExecutionPolicy Bypass -File "C:\NovaPOS\scripts\get_machine_id.ps1"
```

脚本会输出并保存：

- `C:\NovaPOS\scripts\machine_id.txt`
- `C:\NovaPOS\scripts\machine_id.json`（包含 `machine_id` 和 `sources`）

让客户把 `machine_id.json` 整个文件发回，或完整发送 `Machine ID` 和 `Sources` 两行。`Sources` 的顺序和内容必须原样使用，常见形式：

- `machine_guid,cpu`
- `machine_guid,baseboard,cpu`
- `machine_guid`

### 4.3 在签发机签发

私钥 `keys/license_private.pem` 只保存在你自己的签发设备，**绝不放进安装包、Git、聊天记录或发给客户**。

交互向导（推荐日常使用）：

```bash
cd ~/NOVA-POS
.venv/bin/python scripts/make_license.py
```

按提示输入私钥路径（直接回车用默认）、粘贴客户 `machine_id.json` / 多行 JSON / 文件路径 / 两行文本 / 16 位机器码，然后填写客户名称、`Sources`（若 JSON 已带则自动读取）和有效天数。脚本会生成 `license_*.json` 并用公钥自动验签。

批量签发可使用 `--json` 模式；缺少 `--sources` 会直接报错。正式授权不要加 `--trial`。签发后检查到期时间，交付前在客户机验证激活结果。

### 4.4 激活与排查

- 把 `license.json` 放到 `C:\NovaPOS\license.json`，或在系统授权弹窗中粘贴；
- 检查 `GET /api/license/status`：正式版 `edition=full`、`valid=true`；
- 机器码不匹配：确认 `Sources` 与原文件完全一致，硬件/虚拟机配置是否变化；
- License 无效：重新按当前机器码签发；正式环境不要用测试 License 代替。

---

## 5. 覆盖升级

可以覆盖安装，但**必须运行安装器完成替换**；只把 `NovaPOS.exe` 或安装包文件复制到客户目录不算升级。

### 5.1 安装器会做什么

- 停止 `NovaPOS-Backend`，结束 `NovaPOS.exe` 和旧打印代理，再替换程序文件；
- 保留：业务数据库、`license.json`、`.backup_key`、`logs`、`backups`、`uploads`，以及管理员账号和密码；
- 轮换：重写 `.env`，轮换 `tos_erp` 数据库密码、JWT、`TK_MASTER_PIN`；同时生成新的 `superadmin` 随机密码写入 `.env` 和 `superadmin.txt`，但不会覆盖库中已存在的 `superadmin` 密码；
- 升级前自动把旧 `.env`、`license.json`、`.backup_key` 以及 `pg_dump` 的 `database.sql`、`uploads/` 放入 `C:\NovaPOS\backups\pre-upgrade-YYYYMMDD-HHMMSS\`；
- 如果数据库备份失败，安装器停止，不执行 Alembic 迁移；
- 已有管理员账号时删除 `instance\setup_required`，升级后直接登录；空库才进入首次 Setup；
- 升级后旧登录 token 全部失效，客户端需要重新登录；
- 打印保护：`agent.config.json` 升级前备份、装完还原；主机已有的 `relayEnabled=true`、`relayPrinter` 保留；客户端必须重填主机 IP，避免旧 `NOVA_RELAY_9100` 残留。

### 5.2 升级后验证

```powershell
cd C:\NovaPOS
powershell -ExecutionPolicy Bypass -File .\deploy\verify_upgrade.ps1 -Phase After -AdminPassword "当前管理员密码"
```

核对核心业务表行数、管理员登录、License、`.backup_key`、`uploads` 文件数，以及 pre-upgrade 目录里的 `database.sql` 是否存在且非空。

### 5.3 升级注意事项

- **`superadmin.txt` 边界**：升级会重写文件，但后端只在 `superadmin` 账号缺失时创建，不会覆盖已存在账号的密码。升级后若旧 `superadmin` 仍在，以升级前保存的旧密码为准；必要时用 `POST /api/auth/reset-admin` + 新 `.env` 的 `TK_MASTER_PIN` 重置。
- **终端号**：每台收银机快捷方式固定为 `http://<服务器IP>:8000/?t=caja1`、`caja2`、`caja3`…，一台机器只用一个终端号。若旧 OPEN 抽屉挂在旧终端，收银员到 `Cierre de caja` 点 **«Reclamar esta caja para este terminal»**；认领只允许同一操作员，不要重复开班。门店必须坚持一收银员一账号。
- 升级前先确认当前版本的备份已完成，并记录版本号；不要跨多个大版本跳升而不做升级演练。

---

## 6. 局域网与多收银台

- 只在一台服务器主机安装 NOVA POS；其他收银台只开浏览器，不安装客户端程序。一个服务器授权下，局域网客户端数量不限。
- 主机装完后安装器会给出本机内网地址（如 `http://192.168.1.50:8000`），同时写入 `C:\NovaPOS\instance\lan_info.txt`。
- 在客户路由器中为服务器绑定固定 IP（按 MAC 保留）。不做这一步，路由重启或租约变化后其他收银台会失联。
- 其他电脑打开 `http://<主机IP>:8000`，在 `Sistema → Versión` 点 **«Descargar icono NOVA POS»** 下载 `.bat`，双击生成无地址栏的 Edge 应用快捷方式。
- 无网络共享时，用 U 盘把 `C:\NovaPOS\client-setup\crear-acceso-novapos.bat` 拷到客户端，运行后输入主机 IP 即可。
- 不做共享文件夹分发，也不做自动发现主机；所有终端共用服务器上的一个数据库。
- 救场账号 `superadmin` 只允许服务器本机登录；局域网其他电脑登录会被拒绝，这是预期行为。

---

## 7. 备份、恢复与运维

### 7.1 备份机制

- 自动备份：Windows 计划任务 `NovaPOS-Backup` 每天 **03:00** 执行，输出 `C:\NovaPOS\backups\tos_erp_*.zip`（`database.sql` + `uploads/`，保留 30 天），可在应用内恢复；
- 应用内手动备份：生成加密文件 `backup_*.zip.enc`（AES-256-GCM，数据库 + uploads）；
- 加密密钥：`C:\NovaPOS\.backup_key`（32 字节，权限 600），**不在备份包里**；丢失后 `.zip.enc` 无法恢复；
- 旧版 `.dump` / `.db` 启动时会自动移到 `backups\_legacy\`，不会删除；旧 `.dump` zip 内没有 `database.sql`，应用内恢复不支持，只能用 `pg_restore` 手工恢复；
- 备份相关审计动作：`BACKUP_CREATE`、`BACKUP_RESTORE`、`BACKUP_RESTORE_UPLOAD`；
- 日志位置：`C:\NovaPOS\logs\backend.log`、`service-stdout.log`、`service-stderr.log`、`init_db.log`。

### 7.2 日常运维命令

```powershell
Get-Service NovaPOS-Backend, postgresql-x64-16
Restart-Service NovaPOS-Backend
```

- 修改 `.env`、证书或后端程序后重启 `NovaPOS-Backend`；
- 不要在服务运行中直接替换数据库文件；
- 客户要将备份下载到 U 盘或云盘；只留本机无法防止磁盘损坏。

### 7.3 恢复原则

- 恢复操作会覆盖数据库和上传图片，恢复前先做一次手动备份；
- 恢复失败时系统应回滚到恢复前状态，但操作前仍需留好备份；
- 不跨版本强行恢复旧备份到新结构；先确认迁移链和备份格式。

---

## 8. 故障排查与救场

### 8.1 服务与访问问题

- **服务起不来**：查看 `logs\service-stderr.log`、`logs\backend.log`；确认 PostgreSQL 服务仍在运行；检查端口 8000 是否被占用。
- **客户端打不开**：检查防火墙规则 `NovaPOS-8000`、服务器 IP 是否正确、`NovaPOS-Backend` 是否 Running。
- **登录 429**：连续失败触发限流，重启后端可清内存锁；多 worker 部署使用 Redis 限流。
- **打开 8000 端口只应限于门店局域网/可信网络**；不要把本地 8000 直接暴露到公网。

### 8.2 账号与密码救场

客户忘记自己的密码：

1. 到**服务器本机**用 `superadmin.txt` 里的账号密码登录（4.12.0 起只允许服务器本机登录）；
2. 进入用户管理，为客户账号重置密码。

连 `superadmin` 也无法登录：

```text
POST /api/auth/reset-admin
```

请求中携带 `.env` 的 `TK_MASTER_PIN` 和新密码。旧 `.env` 备份在 `backups\pre-upgrade-*\` 中。操作完成后及时更新并妥善保管新密码。

### 8.3 常见故障速查

| 现象 | 排查与处理 |
|---|---|
| 安装器报 `password authentication failed for user "postgres"` | 不是安装包损坏，是 PostgreSQL 超级用户密码不对。先用 `psql -U postgres -h 127.0.0.1 -c "SELECT 1"` 验证；忘记密码时临时把 `pg_hba.conf` 的 `127.0.0.1/32`、`::1/128` 改为 `trust`，重启后 `ALTER USER postgres WITH PASSWORD '...'`，再恢复 `scram-sha-256` 并重启。一次只执行一条命令。 |
| 升级后 `superadmin.txt` 密码对不上 | 升级不会覆盖库里已有 `superadmin` 的密码；使用升级前记录的旧密码，必要时走 `reset-admin` + 新 `.env` 的 `TK_MASTER_PIN`。 |
| License 无效 | 检查机器指纹和 `Sources` 顺序，按当前机器码重新签发；交付前核对到期时间。 |
| 备份没跑 | 在任务计划中手动运行 `NovaPOS-Backup`，查看 `backups\` 和日志。 |
| 打印代理异常 | 查看 `logs\print-role.log`、`print-agent-doctor.log`、`print-agent-install.log`、`instance\print_diag.json`；`doctor.passed=false` 时先修复再收款。 |
| 税控开票异常 | 不要删单、不要改库或手工补号；保留订单号、错误信息和屏幕提示，检查 `Sistema → Terminal Fiscal` 后再处理。 |
| 客户机安装中断/失败 | 查看 `C:\NovaPOS\logs\post_install.log`、`init_db.log` 和安装日志。 |

---

## 9. 客户机重置数据（仅限无真实业务数据时）

**前提：客户确认没有真实销售、库存和税控发票。有真实税控发票时禁止删库，只能走备份恢复或保留数据升级。**

1. 备份数据库、`.env`、`license.json`：

```powershell
$env:PGPASSWORD="<postgres密码>"
& "C:\Program Files\PostgreSQL\16\bin\pg_dump.exe" -U postgres -h 127.0.0.1 -Fc -f "C:\NovaPOS\backups\pre-reset.dump" tos_erp
Copy-Item "C:\NovaPOS\.env" "C:\NovaPOS\backups\pre-reset.env" -Force
Copy-Item "C:\NovaPOS\license.json" "C:\NovaPOS\backups\pre-reset-license.json" -Force
```

2. 停 NovaPOS 服务，确认 PostgreSQL 仍在运行：

```powershell
Get-Service *Nova* | Stop-Service -Force
Get-Service postgresql-x64-16
```

3. 删除业务库：

```powershell
$env:PGPASSWORD="<postgres密码>"
& "C:\Program Files\PostgreSQL\16\bin\psql.exe" -U postgres -h 127.0.0.1 -c "DROP DATABASE tos_erp WITH (FORCE);"
```

看到 `DROP DATABASE` 才算成功。然后重新运行 `NovaPOS_Setup_<版本>.exe`，安装器会重建数据库，装完进入首次 Setup。

4. 验证空库：

```powershell
$env:PGPASSWORD="<postgres密码>"
& "C:\Program Files\PostgreSQL\16\bin\psql.exe" -U postgres -h 127.0.0.1 -d tos_erp -tAc "select count(*) from orders;"
```

应返回 `0`。保留的 `license.json` 仍有效；`.env`、数据库密码、JWT 会重新生成。

### 9.1 开发/演示机专用清库（客户机禁用）

```bash
cd ~/NOVA-POS
.venv/bin/python scripts/factory_reset.py --hard
```

会清掉全部业务表（含税控表）和上传/备份文件并回到“客户首装”状态。**客户机永远不要运行此命令**；客户机只能按第 9 节流程操作，并确认没有真实税控数据。

---

## 10. 交付清单与安全

### 10.1 交付给客户

- [ ] 正式安装包 `NovaPOS_Setup_<版本>.exe` 和 `SHA256SUMS.txt`；
- [ ] 对应的客户 `license.json`（按客户机器码单独签发，不放进通用安装包）；
- [ ] `superadmin.txt` 单独密封交给负责人，不放在共享目录；
- [ ] 服务器局域网地址和固定 IP 设置说明；
- [ ] 《用户使用手册》PDF（中文或西语，按客户需要提供）；
- [ ] 管理员账号和日常账号已由客户设置并可正常登录；
- [ ] 测试小票/A4 打印、备份、局域网其他设备访问均验收通过；
- [ ] 如需税控开票：终端自检状态和 `Reporte Z` 操作说明已现场确认。

### 10.2 安全红线

- `keys/license_private.pem` 只留在签发设备，不进 Git、安装包、聊天记录或客户机器；
- `C:\NovaPOS\.env`、`TK_MASTER_PIN`、`.backup_key`、`superadmin.txt` 属于敏感信息，不随意发给无关人员；
- 不把本地后端 8000 端口直接暴露到公网；如需远程访问，按 `docs/CLOUD_DEPLOY_CHECKLIST.md` 的独立部署方案执行；
- 有真实税控发票的库禁止删库、禁止未备份升级、禁止直接改数据库；
- 交付前清除测试数据或确认测试数据没有混入客户正式库。

---

## 11. 相关文档

| 文档 | 内容 |
|---|---|
| `docs/OPERATIONS.md` | 交付、装机、运维细则与交付基线 |
| `docs/deploy-guide.md` | Windows 打包、手工装机、License 流程与验收细节 |
| `docs/RELEASE_NOTES_4.12.6-4.12.8.md` | 当前版本变更与发布说明 |
| `docs/BACKLOG.md` | 待办优先级与已关闭项 |
| `docs/ARCHITECTURE.md` | 系统架构与模块边界 |
| `docs/manuals/` | 本套四份用户/自用手册（中文、西语） |

---

*NOVA POS 4.12.8 · 自用交付与运维手册（中文） · 内部资料，请勿外传客户。*