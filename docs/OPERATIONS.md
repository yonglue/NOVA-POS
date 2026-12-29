# OPERATIONS — 交付、装机、运维

最后核对：2026-12-28（当前版本 4.12.9；云端只读镜像上线见 `CLOUD_DEPLOY_CHECKLIST.md`；最新正式版为 4.12.8 `v4.12.8-build.32`，4.12.9 最新草稿 `v4.12.9-build.48` 待真机验收与正式发布）

## 打包前检查

- `keys/license_public.pem` 存在；`NovaPOS.spec` 的 `datas` 会引用，缺了安装包启动会 LicenseError
- `alembic.ini` 纯 ASCII：`LC_ALL=C grep -n '[^ -~]' alembic.ini` 应无输出
- `app/main.py` 的 `GET /api/health` 可用
- `assets/fonts/NotoSans-Regular.ttf` 与 `NotoSans-Bold.ttf` 存在；`FONT_PATH` / `FONT_PATH_BOLD` 指向它们
- `NovaPOS.spec` 含 `frontend/dist`、`alembic`、`alembic.ini`、`keys/license_public.pem`；入口 `launcher.py`，`hiddenimports=['app.main']`
- `assets/` 不重复进 PyInstaller，由安装器复制到 `{app}\assets`；`FONT_PATH` / `FONT_PATH_BOLD` 指向它
- `scripts/get_machine_id.ps1` 必须进交付包，否则客户取不到机器码
- `frontend/dist` 是最新构建，不是旧产物

## Windows 构建

```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements-prod.txt pyinstaller

cd frontend
npm run build
cd ..

.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean NovaPOS.spec
```

顺序不能反：先 PyInstaller，再 `deploy\build_setup.bat` 打 Inno。只跑 Inno 不会更新后端 exe。

输出（示例为 4.12.4 包）：

```text
dist\NovaPOS\NovaPOS.exe        # onedir
deploy\build_setup\NovaPOS_Setup_4.12.4.exe
```

也可以用 `scripts/build_windows.ps1` 串起来。4.12.2 由 GitHub Actions `windows-build.yml` 在 tag `v4.12.2` / `5cc1091` 构建，run `47904956089` 成功；CI `47905084198`、E2E `47905084190` 均成功。4.12.8 正式版 `v4.12.8-build.32` 由 `windows-build.yml` run `51216363961` 构建（目标 `b5949c5f`），资产 `NovaPOS_Setup_4.12.8.exe` 已随 GitHub Release 发布并在 Windows 虚拟机实测通过（哈希与验收见 `RELEASE_NOTES_4.12.6-4.12.8.md`）。

## 安装后验收

- `NovaPOS-Backend` Running
- `postgresql-x64-16` Running
- `C:\NovaPOS\.env` 存在
- `GET http://127.0.0.1:8000/api/license/status`：
  - 无 License：`edition=trial`、`days_left=30`、`read_only=false`
  - 有正式 License：`edition=full`、`valid=true`
- 浏览器打开 `http://127.0.0.1:8000`：全新安装进入首次 Setup；已有管理员账号的升级可直接登录并完成一次开单

没有 `license.json` 不再阻止启动；会进入 30 天试用。只有试用被篡改/过期才转只读。

## 交付包

`dist/NovaPOS/` + `deploy/`（含 `nssm.exe`）+ `docs/deploy-guide.md` + `scripts/get_machine_id.ps1` + `assets/fonts/NotoSans-*.ttf`。

4.12.2 客户交付至少带：`NovaPOS_Setup_4.12.2.exe`（SHA256 `64E57DF8BA90EF58CC980C40AF6F414E34559299BE60580A02D086EE29E41AA2`）、`SHA256SUMS.txt`；便携版 `NovaPOS_4.12.2_portable_x64.zip`（SHA256 `8B343A1BD0EF694219C1EE4CD63489568D064036F31D565ACEA09C35AA8246DC`）只在测试/排障/应急时给，不作为正式部署。4.12.1 的 `NovaPOS_Setup_4.12.1.exe`（SHA256 `98634AE3D71D7EDC575FD9D8D3C5EE4A060B6C0A93C485F5F387EC39EDA17D0E`）保留为历史包，不含打印角色安装器。

4.12.4 构建完成后，至少交付 `NovaPOS_Setup_4.12.4.exe`、`SHA256SUMS.txt` 和 4.12.4 Release Notes；安装包和便携版哈希必须来自同一次构建，不能复用 4.12.3 的文件名或哈希。构建前先跑旧库升级演练和 Windows 实机验收。

`license.json` 按客户机器码单独签发，不放进通用包。

## 装机

1. 管理员权限运行 `NovaPOS_Setup_4.12.4.exe`
2. 安装器检测不到 PostgreSQL 16 时静默安装；已有则复用
3. 输入现有 `postgres` 超级用户密码；密码错会停在向导，不复制文件
4. 打印角色（4.12.2 起）：插 USB 热敏机的主机勾 `Esta PC tiene la impresora térmica USB`；客户端不勾，向导强制填主机 IPv4。安装器随后跑 `configure-role → install-autostart → doctor`
5. 自动生成随机数据库密码、JWT、MASTER PIN，写 `C:\NovaPOS\.env`
6. 自动建库 / 建角色 / 跑 Alembic
7. 注册 `NovaPOS-Backend` 服务、开放 8000 端口、注册每日 03:00 备份任务
8. 全新安装写 `instance\setup_required`，客户首次打开进入 Setup；已有管理员账号的覆盖升级不进 Setup
9. 没有 `license.json` 时进入 30 天试用

安装失败先看安装日志和 `C:\NovaPOS\logs\init_db.log`。

安装完成后安装器会弹窗显示本机内网地址（如 `http://192.168.1.50:8000`）和固定 IP 提醒，地址同时写进 `C:\NovaPOS\instance\lan_info.txt`。

**救场账号 `superadmin` 只能在服务器本机登录**（4.12.0 起）。密码在 `C:\NovaPOS\superadmin.txt`。所以在客户店里要重置密码或接管系统，必须走到主机那台电脑上操作；局域网其他电脑登录会被拒，返回“只能从服务器电脑进入”。客户自己的管理员账号不受这个限制。

## 覆盖升级（旧版本 → 4.12.4）

可以覆盖安装，但必须双击运行安装器完成替换；只把 `NovaPOS.exe` 或安装包文件复制到客户目录不算升级。安装器会先停 `NovaPOS-Backend`、结束 `NovaPOS.exe` 和旧打印代理，再替换文件。

升级保留与轮换：

- 保留：业务数据库、`license.json`、`.backup_key`、`logs`、`backups`、`uploads`、管理员账号及密码。
- 轮换：`.env`、`tos_erp` 数据库密码、JWT、`TK_MASTER_PIN`；同时生成新的 `superadmin` 随机密码写入 `.env`/`superadmin.txt`，但不会覆盖库中已存在 `superadmin` 的密码。
- 备份：旧 `.env`、`license.json`、`.backup_key`，以及升级前 `pg_dump` 的 `database.sql` 和 `uploads/`，自动放到 `C:\NovaPOS\backups\pre-upgrade-YYYYMMDD-HHMMSS\`。数据库备份失败时安装器停止，不执行 Alembic 迁移。
- 登录：JWT 轮换后旧 token 失效，客户端需重新登录；已有管理员账号时跳过 Setup。
- 入口：升级必须输入现有 `postgres` 超级用户密码；密码错会停在向导，不产生半装状态。
- 边界：`superadmin.txt` 会重写，但后端不覆盖已存在 `superadmin` 的密码；升级后以旧密码为准，必要时用 `reset-admin` + 新 `.env` 的 `TK_MASTER_PIN` 重置。
- 打印配置：4.12.2 升级前备份、装完还原 `agent.config.json`；主机 `relayEnabled=true`/`relayPrinter` 保留。客户端升级必须重填主机 IP，避免旧 `NOVA_RELAY_9100` 继续指旧主机。

升级后跑一次 `deploy\verify_upgrade.ps1 -Phase After -AdminPassword "当前管理员密码"`，核对核心业务表行数、管理员登录、License、`.backup_key`、`uploads` 文件数，以及 pre-upgrade 目录里的 `database.sql` 是否存在且非空。

4.12.1 起还要处理终端号：

- 每台收银机的快捷方式固定为 `http://<服务器IP>:8000/?t=caja1`、`caja2`、`caja3`…；一台机器只用一个终端号。
- 若升级前已有 OPEN 抽屉漂在旧终端，收银员到 `Cierre de Caja` 点 **«Reclamar esta caja para este terminal»**；不要重复开班。
- 认领只允许同一操作员；门店必须坚持一收银员一账号，共用账号会带来互相改绑风险。

## 便携版

`NovaPOS_4.12.2_portable_x64.zip` 是 PyInstaller onedir 产物，解压后直接运行 `NovaPOS.exe`，不注册 Windows 服务、不改注册表。它仍需 PostgreSQL 16、`.env` 和 License，只用于测试、排障、应急，不是客户正式部署；4.12.4 正式交付用 `NovaPOS_Setup_4.12.4.exe`，4.12.4 便携版构建后再补文件名和哈希。

## 客户机重置数据（只在没有真实业务数据时）

前提：客户确认没有真实销售、库存、税控发票。**有真实税控发票时禁止删库**，只能走备份恢复或保留数据升级。

1. 备份数据库、`.env`、`license.json`：

```powershell
$env:PGPASSWORD="<postgres密码>"; & "C:\Program Files\PostgreSQL\16\bin\pg_dump.exe" -U postgres -h 127.0.0.1 -Fc -f "C:\NovaPOS\backups\pre-reset.dump" tos_erp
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
$env:PGPASSWORD="<postgres密码>"; & "C:\Program Files\PostgreSQL\16\bin\psql.exe" -U postgres -h 127.0.0.1 -c "DROP DATABASE tos_erp WITH (FORCE);"
```

看到 `DROP DATABASE` 才算成功。然后重新运行 `NovaPOS_Setup_4.12.4.exe`，安装器会重建库；装完进入首次 Setup。

4. 验证空库：

```powershell
$env:PGPASSWORD="<postgres密码>"; & "C:\Program Files\PostgreSQL\16\bin\psql.exe" -U postgres -h 127.0.0.1 -d tos_erp -tAc "select count(*) from orders;"
```

应返回 `0`。`license.json` 保留，装完仍有效；`.env`、数据库密码、JWT 会重新生成。

## License

客户取机器码：

```text
scripts/get_machine_id.ps1
```

供应商签发：

```bash
.venv/bin/python scripts/make_license.py \
  --key keys/license_private.pem \
  --machine-id <客户机器码> \
  --sources "<客户 Sources>" \
  --customer "<客户名称>" \
  --days 365 \
  --out release/license_<客户>.json
```

- 正式授权不要加 `--trial`
- `--sources` 必须与客户 `Sources` 完全一致，顺序一致
- 客户把 `license.json` 放到 `C:\NovaPOS\license.json`，或在“激活许可证”弹窗粘贴
- 私钥只留在签发环境，绝不进安装包 / Git

## 局域网（多电脑 / 多收银台）

服务器是主机，其余电脑只开浏览器，不装客户端程序。一个服务器授权下局域网客户端数量不限。

1. 主机装完，安装器会弹出本机内网地址（形如 `http://192.168.1.50:8000`），安装日志里也有一份 `C:\NovaPOS\instance\lan_info.txt`。
2. 在客户路由器里给主机绑一次固定 IP（按 MAC 保留）。不做这一步，路由重启或租约到期后 IP 会变，其他收银台就连不上。
3. 其他电脑上开 `http://<主机IP>:8000`，进「系统设置 → 系统」，点「下载 NOVA POS 图标」，双击下载的 `.bat`，桌面会生成 Edge 应用模式快捷方式（无地址栏）。
4. 没有网络共享也能装：`C:\NovaPOS\client-setup\crear-acceso-novapos.bat` 可用 U 盘拷到各客户端，运行时输入主机 IP 即可。

不做共享文件夹分发，也不做自动扫描发现主机。

## 运维

```powershell
Get-Service NovaPOS-Backend, postgresql-x64-16
Restart-Service NovaPOS-Backend
```

- 备份目录 `C:\NovaPOS\backups\`，保留 30 天
- 每日 03:00 任务生成 `tos_erp_*.zip`（`database.sql` + `uploads/`，可直接在应用内恢复）；4.12.4 起不再生成 `.dump`
- 应用内手动备份 `backup_*.zip.enc`（数据库 + uploads，AES-256-GCM）
- 加密密钥 `C:\NovaPOS\.backup_key`（32 字节，权限 600），**不在备份包里**；丢失则 `.zip.enc` 无法恢复
- 旧版 `.dump` / `.db` 启动时自动移到 `backups/_legacy\`，不删除；旧 `.dump` zip 内没有 `database.sql`，应用内恢复不支持，需用 `pg_restore` 手工恢复
- 备份/恢复审计：`BACKUP_CREATE` / `BACKUP_RESTORE` / `BACKUP_RESTORE_UPLOAD`
- 日志：`logs/backend.log`、`logs/service-stdout.log`、`logs/service-stderr.log`、`logs/init_db.log`

## 常见问题

- **License 无效**：重签；检查 `sources` 顺序和机器指纹是否变化。
- **客户端打不开**：查防火墙 `NovaPOS-8000`、服务器 IP、服务是否 Running。
- **忘管理员密码**：到服务器本机用 `superadmin` 登录后在用户管理改；`superadmin` 也进不去时用 `POST /api/auth/reset-admin` + `.env` 的 `TK_MASTER_PIN`。生产包没有普通账号的公开重置入口。
- **superadmin 在别的电脑登不上**：4.12.0 起救场账号只允许服务器本机登录，属预期行为；到主机上登录。
- **安装器报 `password authentication failed for user "postgres"`**：PostgreSQL 超级用户密码不对，不是安装包损坏。先用 `psql -U postgres -h 127.0.0.1 -c "SELECT 1"` 验证；忘记密码时由管理员临时把 `pg_hba.conf` 的 `127.0.0.1/32`、`::1/128` 改成 `trust`，重启后 `ALTER USER postgres WITH PASSWORD '...'`，再恢复 `scram-sha-256` 并重启。一次只执行一条命令，避免 PowerShell 多行粘贴倒序。
- **升级后 `superadmin.txt` 密码不对**：升级会重写该文件，但后端不会覆盖已存在 `superadmin` 的密码；用升级前的旧密码，必要时走 `reset-admin` + 新 `.env` 的 `TK_MASTER_PIN`。
- **备份没跑**：任务计划里手动运行，先看 `logs`。
- **登录 429**：连续失败触发限流，重启后端可清内存锁；多 worker 用 Redis 限流。

## 打印

打印代理已启用（源码在 `print-agent/`）。80mm 小票优先由收银机本地代理（`ws://127.0.0.1:8899`）静默打印，代理未启动或失败时降级浏览器 `window.print()`；A4 由后端 `doc_pdf.py` 生成 PDF。Windows 安装器构建流程会生成并打包代理 payload，安装器提供可选安装任务；若未选择该任务，可按 `deploy-guide.md` 手动部署。详见 `ARCHITECTURE.md`。

## 字体

交付包必须含 `assets/fonts/NotoSans-*.ttf`（含 `OFL.txt`）；不得再分发 STHeiti。

## 卸载

- 保留数据：`uninstall_service.bat` + 删计划任务
- 完全卸载：先备份，再删 `C:\NovaPOS`、卸 PostgreSQL、删防火墙规则
