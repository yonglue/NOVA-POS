# NOVA POS 交付手册（给自己用）

适用于 4.12.2 起的交付流程；安装包具体版本以本次构建为准（当前源码为 `4.12.4`）。只记必须做的事，细节查 `docs/deploy-guide.md`。

## 1. 打包前（Windows 构建机）

1. 拉最新 `main`，确认 `app/__init__.py`、`frontend/package.json` 和 `deploy/NovaPOS.iss` 三处版本号**彼此一致**（当前为 `4.12.4`）；不要照抄下文的 4.12.2。
2. 先构建前端和 `dist\NovaPOS`，再跑 `deploy\build_setup.bat` 出安装器；只跑 Inno 不会更新后端 exe。
3. 构建产物保留安装器和 `SHA256SUMS.txt`；新构建不再生成便携版；打包后**不要**手动改安装目录里的任何文件。

上次实机验证的 4.12.2 参考产物（tag `v4.12.2` / `5cc1091`，build run `47904956089`；4.12.4 产物待构建后替换本节）：

- `NovaPOS_Setup_4.12.2.exe`：正式安装包，注册 `NovaPOS-Backend` 服务；新增打印主机/客户端角色选择与安装后自检。SHA256 `64E57DF8BA90EF58CC980C40AF6F414E34559299BE60580A02D086EE29E41AA2`。
- `NovaPOS_4.12.2_portable_x64.zip`：PyInstaller onedir 便携版，免安装、不注册服务；仍需 PostgreSQL、`.env` 和 License，只用于测试、排障、应急，不作为客户正式部署。SHA256 `8B343A1BD0EF694219C1EE4CD63489568D064036F31D565ACEA09C35AA8246DC`。

## 2. 全新装机

1. 右键“以管理员身份运行”本次构建出的 `NovaPOS_Setup_<版本>.exe`（4.12.2 基线为 `NovaPOS_Setup_4.12.2.exe`）。
2. 只输入现有 PostgreSQL 的 `postgres` 超级用户密码；没有 PostgreSQL 时安装器会先静默安装 PostgreSQL 16。
3. 打印角色（4.12.2 新增）：
   - 这台机器插着 USB 热敏机：保留 `Impresión de tickets`，再勾 `Esta PC tiene la impresora térmica USB (servidor de impresión)`。安装器写 `relayEnabled=true`、探测 `PrinterPOS-80`、放行 TCP 9100。
   - 这台机器通过另一台电脑打印：保留 `Impresión de tickets`，**不要**勾上面那项；向导会强制要求填主机 IPv4，例如 `192.168.0.8`。安装器建 `POS-80` 队列并指到 `NOVA_RELAY_9100`。
   - 不装打印代理：取消 `Impresión de tickets`。
4. 等待安装完成，确认 `NovaPOS-Backend` 和 `postgresql-x64-16` 都是 `Running`。
5. 装完目录里应该有两个东西：
   - `instance\setup_required` —— 强制客户首次打开进 Setup。
   - `superadmin.txt` —— 救场账号 `superadmin` + 本次随机密码。
6. 浏览器打开 `http://localhost:8000`，客户在 Setup 页自己填用户名和密码（≥8 位）。
7. 提醒客户：`superadmin.txt` 要收好，删了找不回；日常不要用 `superadmin`，只在救场时用。

## 3. 覆盖升级（旧版本 → 当前版本）

**可以覆盖安装，但必须双击运行安装器完成替换；只把 `NovaPOS.exe` 或安装包文件复制到客户目录不算升级。**

安装器会：

- 先停止 `NovaPOS-Backend`、结束 `NovaPOS.exe` 和旧打印代理，再替换程序文件。
- 保留业务数据库、`license.json`、`.backup_key`、`logs`、`backups`、`uploads`；管理员账号和密码保留。
- **重写 `.env`，并轮换 `tos_erp` 数据库密码、JWT、`TK_MASTER_PIN`；同时生成新的 `superadmin` 随机密码写入 `.env`/`superadmin.txt`，但不会覆盖库中已存在 `superadmin` 的密码。**
- 把旧 `.env`、`license.json`、`.backup_key` 备份到 `C:\NovaPOS\backups\pre-upgrade-YYYYMMDD-HHMMSS\`。
- 库里已有管理员账号时删除 `instance\setup_required`，升级后走正常登录，不再进 Setup；空库才进 Setup。
- 升级后旧登录 token 全部失效，客户端需要重新登录。
- 必须输入现有 PostgreSQL 的 `postgres` 密码；密码错会停在向导，不复制文件。
- **4.12.2 打印升级保护**：`agent.config.json` 升级前备份、装完还原；主机已有的 `relayEnabled=true`、`relayPrinter` 不会被安装任务冲掉。主机队列暂时离线时优先复用旧 `relayPrinter`；客户端必须重填主机 IP，避免旧 IP 残留。

升级后建议跑一次：

```powershell
cd C:\NovaPOS
powershell -ExecutionPolicy Bypass -File .\deploy\verify_upgrade.ps1 -Phase After -AdminPassword "当前管理员密码"
```

**已知边界**：升级会重写 `superadmin.txt`，但后端只在 `superadmin` 账号缺失时创建，不会覆盖已存在账号的密码。升级后如果旧 `superadmin` 还在，`superadmin.txt` 里的新密码可能对不上；以升级前保存的旧密码为准，必要时用 `POST /api/auth/reset-admin` + 新 `.env` 的 `TK_MASTER_PIN` 重置。

**终端号（4.12.1 起）**：升级后把每台收银机的快捷方式固定成 `http://<服务器IP>:8000/?t=caja1`（caja2、caja3…），一台机器只用一个号。若旧 OPEN 抽屉还挂在旧终端，收银员到 `Cierre de Caja` 点 **«Reclamar esta caja para este terminal»**；不要重复开班。认领只允许同一操作员，门店必须一收银员一账号。

## 4. 交付给客户

1. 让他浏览器打开 `http://localhost:8000`（局域网其他电脑用安装器弹窗/`instance\lan_info.txt` 里的主机 IP）。
2. 首次打开由客户自己建管理员账号；不要把 `superadmin` 当日常账号。
3. 把 `superadmin.txt` 单独交给负责人，不要放在共享目录。
4. 没有 `license.json` 会进入 30 天试用；正式 License 按机器码单独签发。

## 5. 救场

客户忘了自己的密码：

1. 到**服务器本机**用 `superadmin.txt` 里的账号密码登录；4.12.0 起 `superadmin` 只允许服务器本机登录，局域网其他电脑会被拒。
2. 进用户管理，给他改密码。

连 `superadmin` 也进不去：`POST /api/auth/reset-admin`，用 `.env` 里的 `TK_MASTER_PIN` + 新密码。旧 `.env` 在 `backups\pre-upgrade-*\` 里有备份。

## 6. 客户机重置数据（只在没有真实业务数据时）

前提：客户确认没有真实销售、库存、税控发票；**有真实税控发票时禁止删库**，只能走备份恢复或保留数据升级。

1. 先备份数据库、`.env`、`license.json`：

```powershell
$env:PGPASSWORD="<postgres密码>"; & "C:\Program Files\PostgreSQL\16\bin\pg_dump.exe" -U postgres -h 127.0.0.1 -Fc -f "C:\NovaPOS\backups\pre-reset.dump" tos_erp
Copy-Item "C:\NovaPOS\.env" "C:\NovaPOS\backups\pre-reset.env" -Force
Copy-Item "C:\NovaPOS\license.json" "C:\NovaPOS\backups\pre-reset-license.json" -Force
```

2. 停 NovaPOS 服务，确认 `postgresql-x64-16` 仍在运行：

```powershell
Get-Service *Nova* | Stop-Service -Force
Get-Service postgresql-x64-16
```

3. 删除业务库：

```powershell
$env:PGPASSWORD="<postgres密码>"; & "C:\Program Files\PostgreSQL\16\bin\psql.exe" -U postgres -h 127.0.0.1 -c "DROP DATABASE tos_erp WITH (FORCE);"
```

看到 `DROP DATABASE` 才算成功。然后重新运行本次构建的 `NovaPOS_Setup_<版本>.exe`，安装器会重建库；装完进首次 Setup。

4. 验证空库：

```powershell
$env:PGPASSWORD="<postgres密码>"; & "C:\Program Files\PostgreSQL\16\bin\psql.exe" -U postgres -h 127.0.0.1 -d tos_erp -tAc "select count(*) from orders;"
```

应返回 `0`。`license.json` 保留的，装完仍有效；`.env` 和数据库密码会重新生成。

## 7. 出事看哪里

- 服务起不来：`C:\NovaPOS\logs\service-stderr.log`、`backend.log`
- 安装器报错：`C:\NovaPOS\logs\post_install.log`、`init_db.log`
- 打印角色/队列：`C:\NovaPOS\logs\print-role.log`、`print-agent-doctor.log`、`print-agent-install.log`；自检汇总在 `C:\NovaPOS\instance\print_diag.json`
- 备份没跑：`backups\` 目录和计划任务 `NovaPOS-Backup`
- 安装器报 `password authentication failed for user "postgres"`：这是 PostgreSQL 超级用户密码不对，不是安装包损坏。先用 `psql -U postgres -h 127.0.0.1 -c "SELECT 1"` 验证；忘记密码时由管理员临时把 `pg_hba.conf` 的 `127.0.0.1/32`、`::1/128` 改成 `trust`，重启服务后 `ALTER USER postgres WITH PASSWORD '...'`，再恢复 `scram-sha-256` 并重启。一次只执行一条命令，避免 PowerShell 多行粘贴倒序。

## 8. 只在开发/演示机用的清库

```bash
.venv/bin/python scripts/factory_reset.py --hard
```

会清掉全部 54 张表（含税控）和上传/备份文件，然后回到“客户首装”状态。客户机永远不要跑这个；客户机清库按第 6 节，并先确认没有真实税控数据。
