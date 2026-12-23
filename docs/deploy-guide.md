# NOVA POS — Windows 打包与装机指南

最后更新：2026-12-13

## 0. 先明确
- **Windows 安装包必须在 Windows 机器上构建**。PyInstaller 不支持从 macOS 交叉编译 Windows exe。
- 本交付包是“Windows 构建包”，不是已经编译好的 exe；在 Win11 上按本文执行即可生成 `dist\NovaPOS\` 和 `NovaPOS_Setup.exe`。
- 交付包里不含 `.env`、`license.json`、私钥、数据库、测试数据和客户备份。

## 1. Windows 构建环境
需要：
- Windows 10/11 x64
- Python 3.12+
- Node.js 20+ / npm
- Inno Setup 6 或 7（可选，只有生成安装器时需要）
- PostgreSQL 16+（只有装机测试时需要）

把交付包解压到**不含中文、不含空格的路径**，例如：

```text
C:\NovaPOS-Build
```

## 2. 一键构建
在项目根目录打开 PowerShell：

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\build_windows.ps1
```

脚本会依次：
1. 创建 `.venv`
2. 安装 `requirements-prod.txt` + PyInstaller
3. 构建前端 `frontend/dist`
4. 执行 `pyinstaller --noconfirm --clean NovaPOS.spec`
5. 输出 `dist\NovaPOS\NovaPOS.exe`

成功标志：

```text
dist\NovaPOS\NovaPOS.exe
dist\NovaPOS\_internal\...
```

> `NovaPOS.spec` 使用 `launcher.py` 作为入口，输出 **onedir**，不是单文件 exe。
> 安装器、NSSM 服务和 `--init-db` 都依赖这个目录结构。

## 3. 生成安装器（可选）
安装 Inno Setup 后，在 `deploy\` 目录运行：

```bat
build_setup.bat
```

输出：

```text
build_setup\NovaPOS_Setup_4.12.4.exe
```

GitHub Actions `windows-build.yml` 只发布正式安装包和 `SHA256SUMS.txt`，不再生成便携版 zip。4.12.2 历史产物由该工作流在 tag `v4.12.2` / `5cc1091` 构建，run `47904956089` 成功；当前版本产物以最新 Draft Release 为准。

安装器会：
- 检测 PostgreSQL；没有则静默安装 PostgreSQL 16（安装包需放在 `deploy\redist\postgresql-16.x-windows-x64.exe`）
- 已有 PostgreSQL 则先验证 `postgres` 密码，密码错立即停在向导，不复制文件
- 生成随机数据库密码 / JWT / MASTER PIN
- 写入 `C:\NovaPOS\.env`；覆盖升级会重写 `.env`，写前先备份旧 `.env`、`license.json`、`.backup_key`，以及用旧库生成的 `database.sql` + `uploads/` 快照
- 创建数据库和 `tos_erp` 用户
- 注册 `NovaPOS-Backend` 服务
- 注册每日 03:00 备份任务
- 开放防火墙 8000
- 可选安装 `print-agent` 到 `C:\NovaPOS\print-agent`（自带 Node，客户机不需要装 Node）

### 3.1 print-agent（80mm 静默打印）

安装器任务页默认勾选“Instalar agente de impresión silenciosa (POS-80)”。安装后：

- 代理目录：`C:\NovaPOS\print-agent`
- 配置：`agent.config.json`，默认 `lineWidth=42`、`encoding=CP850`、`printerName=""`（自动匹配 `POS-80`）
- 地址：`ws://127.0.0.1:8899`
- 自启动：安装器以“原用户”身份运行 `windows\install-autostart.ps1`，在**运行安装器的 Windows 账户**的 Startup 里创建快捷方式并立即启动
- 如果收银员使用另一个 Windows 账户，请在该账户下再运行一次 `C:\NovaPOS\print-agent\install-autostart.bat`

`print-agent` 不注册 Windows 服务：服务在 Session 0 里无法可靠访问登录用户的 USB 打印队列。代理退出或端口不可用时，前端按设计降级为浏览器打印，不会静默丢单。

构建安装器时，`build_setup.bat` 会自动调用 `packaging\build-print-agent.ps1`，下载并内置 `node.exe`，再执行 `npm ci`。构建机需要 Node/npm；客户机不需要。

## 4. 手工装机流程
1. 安装 PostgreSQL 16，记住 `postgres` 超级用户密码。
2. 复制 `dist\NovaPOS\*` 到 `C:\NovaPOS\`。
3. 以管理员身份运行 `deploy\install_all.bat`。
4. 只输入 PostgreSQL 超级用户密码（4.11.4 起不再询问管理员密码）。
5. 看到 `NOVA POS INSTALLATION COMPLETE`。
6. 全新安装首次打开进入 Setup，由客户自己建管理员；已有管理员账号的覆盖升级直接正常登录。首次没有 `license.json` 时自动进入 30 天试用，服务会正常启动；试用到期后自动转只读。想直接给正式 License，再按第 5 节操作。

### 4.1 首装后由客户自己设账号（4.11.4 起）

安装器不再预设管理员密码，改为两件事同时做：

1. 写 `instance\setup_required` 标记 → 客户第一次打开网页一定进入 Setup 页，自己填用户名和密码（≥8 位）。设置成功后标记自动删除。
2. 随机生成一个**救场账号 `superadmin`**，密码写进安装目录 `superadmin.txt`（同时进 `.env` 的 `TK_SUPERADMIN_PASSWORD`）。它不进打包物，每台机器都不一样。

现场注意：

- `superadmin.txt` 必须交给客户妥善保存，删了无法找回（只能重装或走 `reset-admin` + `TK_MASTER_PIN`）。
- 客户建完自己的账号后，日常就用那个号；`superadmin` 只在你上门救场、客户忘记密码时用。
- 后端重启时只在 `superadmin` 缺失时创建，不会覆盖你在界面里改过的密码。
- 手工装机（`deploy\install_all.bat`）走同一套逻辑：不输管理员密码，装完直接开浏览器进 Setup。

## 5. License 流程（取码 → 签发 → 激活 → 验证）

客户可以先免费用 30 天，不必先发机器码。需要正式授权、或试用到期后系统转只读时，再走下面的完整流程。

> 私钥只保存在你自己的 Mac/签发机上：`keys/license_private.pem`。绝不放进安装包、Git、聊天记录或发给客户。

### 5.1 客户机取机器码

两种方式，任选一种。

**方式 A：界面查看**

客户用 `admin` 登录，打开“许可证 / Licencia”页面，页面上会显示 `Machine ID` 和 `Sources`。

**方式 B：运行安装包自带脚本（推荐，结果可直接留档）**

```powershell
powershell -ExecutionPolicy Bypass -File "C:\NovaPOS\scripts\get_machine_id.ps1"
```

输出示例：

```text
==================================================
 NOVA POS - 客户机器码
==================================================

Machine ID : A981BF80FC4C0AAA
Sources    : machine_guid,cpu

请把上面的 JSON 文件（machine_id.json）或这两行完整发给供应商，供应商会签发 license.json。
已保存：C:\NovaPOS\scripts\machine_id.txt
已保存：C:\NovaPOS\scripts\machine_id.json（可直接发给供应商）
```

客户把 **`machine_id.json` 整个文件发给你**最省事；也可以把 **Machine ID 和 Sources 两行完整发给你**，不能只发机器码。`machine_id.json` 格式：

```json
{
  "machine_id": "A981BF80FC4C0AAA",
  "sources": ["machine_guid", "cpu"]
}
```

`Sources` 是客户端实际参与哈希的硬件项，常见三种：

- `machine_guid,cpu`：多数虚拟机、部分品牌机
- `machine_guid,baseboard,cpu`：多数实体机
- `machine_guid`：CPU 信息取不到时的单源降级

顺序和内容都必须原样使用，不要自己补、删或调换。

### 5.2 在持有私钥的签发机上签发（当前为 Mac）

进入仓库根目录：

```bash
cd ~/NOVA-POS
```

**方式 A：交互向导（推荐日常使用）**

```bash
.venv/bin/python scripts/make_license.py
```

按提示依次输入：

1. `私钥路径`：直接回车，使用默认 `keys/license_private.pem`
2. `客户机器信息`：直接把客户的 `machine_id.json` 内容粘贴进来（或填文件路径 / 粘贴两行文本 / 直接填 16 位机器码）。
   JSON 里的 `sources` 会自动读取并跳过下一步；只给机器码时才会追问 Sources。
3. `客户 Sources`：仅上一步没带 Sources 时才询问；默认是 `machine_guid,cpu`，**客户给的不是这两项时，必须手动改成客户的原值**
4. `客户名称/备注`：例如 `IMPORTACION HIL 88 C.A`
5. `授权类型`：输入 `2` 表示正式授权 365 天（`1` 为 30 天试用，`3` 为自定义天数）
6. `输出文件`：直接回车，默认生成 `release/license_<客户>_<机器码>.json`
7. 确认签发：输入 `Y`

**方式 B：一次性命令**

```bash
.venv/bin/python scripts/make_license.py \
  --json release/machine_id.json \
  --customer "IMPORTACION HIL 88 C.A" \
  --days 365 \
  --out release/license_cliente.json
```

或显式传机器码 + Sources：

```bash
.venv/bin/python scripts/make_license.py \
  --machine-id A981BF80FC4C0AAA \
  --sources "machine_guid,cpu" \
  --customer "IMPORTACION HIL 88 C.A" \
  --days 365 \
  --out release/license_cliente.json
```

参数说明：

- `--json`：客户机器信息 JSON（文件路径或 JSON 字符串），需含 `machine_id` 和 `sources`
- `--machine-id`：客户 16 位机器码；与 `--json` 二选一或同时传（必须一致）
- `--sources`：必须与客户 `Sources` 完全一致；用 `--machine-id` 时**必须显式传**，缺失会直接报错拒绝签发
- `--customer`：客户名称，会写进 license 并在界面显示
- `--days`：正式授权天数；不加 `--trial` 时 `edition=full`
- `--trial`：快捷签发 30 天 trial，`edition=trial`
- `--out`：输出路径，目录不存在会自动创建
- `--key`：私钥路径，默认 `keys/license_private.pem`

> 批量模式只给 `--machine-id`、不给 `--sources` 会直接报错退出（不会生成文件），避免签出 Sources 不匹配的坏 License。

签发成功会打印客户、机器码、指纹源、到期时间（UTC + 本地时间）和输出文件路径，并用 `keys/license_public.pem` 自动验签自检。

### 5.3 把 license 发给客户

只发签名生成的 `license_<客户>.json`。不要发私钥，也不要发 `release/` 整个目录。

### 5.4 客户机激活

两种方式任选。

**方式 A：界面激活（推荐）**

1. 客户用 `admin` 登录 NOVA POS
2. 打开“许可证 / Licencia”页面，点“激活许可证”
3. 把整个 JSON 文件内容原样粘贴进去
4. 点激活，看到授权成功、试用提示条消失

**方式 B：文件激活**

把 `license_cliente.json` 拷到客户机，然后：

```powershell
Copy-Item ".\license_cliente.json" "C:\NovaPOS\license.json" -Force
Restart-Service 'NovaPOS-Backend' -Force
```

如果文件在下载目录，用完整路径：

```powershell
Copy-Item "$env:USERPROFILE\Downloads\license_cliente.json" "C:\NovaPOS\license.json" -Force
Restart-Service 'NovaPOS-Backend' -Force
```

注意：直接复制供应商发来的文件，不要用记事本另存，避免编码/BOM 问题。

### 5.5 验证激活结果

等 10 秒后查询：

```powershell
Start-Sleep 10
(Invoke-RestMethod 'http://127.0.0.1:8000/api/license/status') | ConvertTo-Json
```

正式授权应看到：

```json
{
  "status": "valid",
  "valid": true,
  "read_only": false,
  "edition": "full",
  "customer": "IMPORTACION HIL 88 C.A",
  "days_left": 365
}
```

同时确认机器码一致：

```powershell
(Invoke-RestMethod 'http://127.0.0.1:8000/api/license/machine_id') | ConvertTo-Json
```

### 5.6 常见失败排查

**`机器指纹不匹配`**

签发时的 `Sources` 与客户机当前 `Sources` 不一致，或机器码抄错。重新运行 `get_machine_id.ps1`，按输出的两行原样重签。

**`签名无效` / `License 校验失败`**

私钥用错、JSON 被改动过、或复制时截断。用同一把私钥重新签发，并直接发送原始文件。

**激活后仍是试用**

`license.json` 没放到 `C:\NovaPOS\license.json`，或服务没重启。确认文件存在后执行：

```powershell
Restart-Service 'NovaPOS-Backend' -Force
```

**写入返回 423 / 界面提示只读**

试用已到期，或试用状态被判定为篡改。属于正常只读保护，激活正式 license 即可恢复。

**服务起不来**

按顺序查看：

```text
C:\NovaPOS\logs\service-stderr.log
C:\NovaPOS\logs\backend.log
C:\NovaPOS\logs\init_db.log
```

### 5.7 运维注意

- 升级或重装前先备份 `C:\NovaPOS\license.json`。
- 换主板、换 CPU、重装系统导致 MachineGuid 变化后，原 license 失效，需要重新取码签发。
- 正式 license 激活后试用即作废；删掉 `license.json` 不会退回试用。
- 一个服务器 license 覆盖该服务器上的局域网客户端，不按连接数收费。
- license 过期不会停服务，而是进入只读，仍可登录并重新激活。

## 6. 覆盖升级 / 复装

### 6.1 密码与数据行为

- 升级/复装**一定会再次询问**现有 `postgres` 超级用户密码；不会静默复用旧密码。
- 在密码向导点“下一步”时，安装器用 `psql -w -U postgres -d postgres -c "SELECT 1"` 实测。密码错或 PostgreSQL 没运行，会在 3 秒内弹错并停在向导，不进入文件复制、不建库、不产生半装状态。测试批处理会先清空 `PGPASSWORD`，避免父进程环境变量绕过 `.pgpass`。
- 进入安装阶段后，安装器会先停止 `NovaPOS-Backend` 服务、结束 `NovaPOS.exe`，并调用 `print-agent\windows\stop-agent.ps1` 停止旧代理，再替换文件；不需要客户手工停服务。
- 勾选打印代理时按角色配置：主机勾 `Esta PC tiene la impresora térmica USB`，客户端必须填主机 IPv4，安装结束前自动执行 `configure-role → install-autostart → doctor`，日志在 `C:\NovaPOS\logs\print-*.log`。
- `post_install.bat` 会重新生成 `.env` 和 `tos_erp` 数据库密码，并执行 `--init-db` 的 `ALTER USER` 轮换。业务数据保留。
- 写新 `.env` 之前，自动备份到：
  `C:\NovaPOS\backups\pre-upgrade-YYYYMMDD-HHMMSS\`
  包含旧 `.env`、`license.json`、`.backup_key`、`database.sql` 和 `uploads/`，目录权限收紧到 Administrators/SYSTEM。数据库快照失败会中止安装，不执行迁移。
- `license.json` 和 `.backup_key` 不会被覆盖。管理员密码取安装向导里输入的值：输入原密码即保留，输入新密码即修改。

### 6.2 覆盖升级验收

在旧版本上先跑一次快照，再运行升级安装器，最后跑验收：

```powershell
cd C:\NovaPOS
powershell -ExecutionPolicy Bypass -File .\deploy\verify_upgrade.ps1 `
  -Phase Before -AdminPassword "当前管理员密码"

# 运行 NovaPOS_Setup_4.12.4.exe 覆盖安装

powershell -ExecutionPolicy Bypass -File .\deploy\verify_upgrade.ps1 `
  -Phase After -AdminPassword "当前管理员密码"
```

脚本会检查：

- `client` / `orders` / `order_items` / `products` / `inventorytransaction` / `fiscal_document` / `adminuser` 行数没有减少
- 管理员登录仍成功
- `license.json` 的哈希和 License 状态没有变化
- `.backup_key` 哈希没有变化
- `uploads` 文件数没有减少
- 最新 `pre-upgrade-*` 目录里的 `.env` 与升级前 `.env` 哈希一致
- 最新 `pre-upgrade-*` 目录里的 `database.sql` 存在且非空，`uploads/` 存在

全部通过时输出 `OK: upgrade conserva datos...`；否则列出具体失败项。

4.12.2 起的覆盖升级额外注意：

- 4.12.4 会执行迁移 `e1d2c3b4a596`（`products.oem` → `code`，索引改名）。升级后先抽查商品编码、条码搜索、价签打印和挂单取回，再开始收款。

- 安装器会重写 `.env`，并轮换 `tos_erp` 数据库密码、JWT、`TK_MASTER_PIN`；同时生成新的 `superadmin` 随机密码写入 `.env`/`superadmin.txt`，但不会覆盖库中已存在 `superadmin` 的密码。旧登录 token 失效，客户端需要重新登录。
- 业务数据库、`license.json`、`.backup_key`、`logs`、`backups`、`uploads` 和管理员账号保留；旧 `.env`/License/`.backup_key` 备份到 `pre-upgrade-*`。
- `superadmin.txt` 会重写，但后端不覆盖已存在 `superadmin` 的密码；升级后以旧密码为准，必要时用 `reset-admin` + 新 `.env` 的 `TK_MASTER_PIN` 重置。
- 终端号：每台收银机快捷方式固定 `?t=caja1`（caja2、caja3…）；旧 OPEN 抽屉漂走时，在 `Cierre de Caja` 点 **«Reclamar esta caja para este terminal»**，不要重复开班。认领只允许同一操作员，门店必须一收银员一账号。
- 打印配置：升级前备份、装完还原 `agent.config.json`；主机保留 `relayEnabled=true`/`relayPrinter`。客户端必须重填主机 IP，避免旧端口继续指旧主机。

### 6.3 从 4.5.0 升级到 4.12.4

4.11.1 起的安装器会在复制文件前删除旧 `_internal`、`assets`、`scripts`、`deploy`、`print-agent` 和 `NovaPOS.exe`，保留 `.env`、`license.json`、`.backup_key`、`logs`、`backups`、`uploads`。这是为了避免 4.5.0 的旧 numpy 等残留导致启动报 `module 'numpy' has no attribute 'short'`。4.12.x 沿用同一机制。

升级前建议：

```powershell
# 停服务并备份数据库
Stop-Service NovaPOS-Backend
$env:PGPASSWORD="<postgres 密码>"
& "C:\Program Files\PostgreSQL\16\bin\pg_dump.exe" -U postgres -Fc `
  -f C:\NovaPOS\backups\before-upgrade.dump tos_erp
Remove-Item Env:PGPASSWORD
```

然后运行 `NovaPOS_Setup_4.12.4.exe` 覆盖安装。安装器会在轮换 `.env` 前自动生成 `database.sql` + `uploads/` 快照；如果快照失败，安装器停止，不会执行迁移。安装完成后核对：

```powershell
Get-Service NovaPOS-Backend | Select-Object Status
Get-NetTCPConnection -LocalPort 8000 -State Listen
Invoke-RestMethod http://127.0.0.1:8000/api/license/status | ConvertTo-Json
Invoke-RestMethod http://127.0.0.1:8000/api/system/version | ConvertTo-Json
```

如果 4.5.0 用的是旧公钥签发的 License，4.11.1 起会回退到 `keys/license_public_legacy.pem` 验签；当前公钥签发的 License 仍然优先生效。4.12.x 同样支持。

### 6.4 卸载（保留数据）

运行 `{app}\unins000.exe`。卸载会停止并删除 `NovaPOS-Backend` 服务、结束 `NovaPOS.exe` 和 print-agent、删除 Startup 快捷方式、`NovaPOS-Backup` 计划任务、防火墙规则 `NovaPOS-8000`，关闭 8000 端口。

不会删除：

- PostgreSQL 服务和 `tos_erp` 数据库
- `.env`
- `license.json`
- `.backup_key`
- `backups`
- `logs`
- `uploads`
- `print-agent\agent.log`

卸载后目录可能仍保留 `.env`、`.backup_key`、`.license_trial`、`backups`、`logs`、`deploy\db_credentials.bat`、`print-agent\agent.log`。重装前先确认这些数据已备份；`.backup_key` 丢失会导致已有加密备份无法恢复。

## 7. 验收清单
- [ ] `http://localhost:8000/api/health` 返回 200
- [ ] 浏览器首次打开进 Setup，客户能自己建账号
- [ ] 安装目录有 `superadmin.txt`，用其中的 `superadmin` 能登录
- [ ] 浏览器打开 `http://localhost:8000` 能登录
- [ ] 桌面 exe 能打开独立窗口
- [ ] `/api/license/status` 显示 `valid`
- [ ] 试用到期后写操作返回 423，前端弹“只读模式”
- [ ] `C:\NovaPOS\backups\` 有备份
- [ ] 局域网另一台电脑能访问 `http://主机IP:8000`
- [ ] `C:\NovaPOS\logs\backend.log` 无启动错误
- [ ] `print-agent` 端口 `8899` 正在监听：`Get-NetTCPConnection -LocalPort 8899 -State Listen`
- [ ] POS 测试小票能从 POS-80 静默出纸；关闭代理后前端明确降级为浏览器打印
- [ ] 覆盖升级后 `verify_upgrade.ps1 -Phase After` 全部通过
- [ ] 从 4.5.0 覆盖升级后服务 Running、8000 监听、旧数据与 License 保留
- [ ] 卸载后服务/进程/Startup/计划任务/防火墙清除，PostgreSQL 与 `tos_erp` 数据保留

## 8. 常见问题
### 服务启动失败
查看：
```text
C:\NovaPOS\logs\service-stderr.log
C:\NovaPOS\logs\backend.log
```

### License 报机器码不匹配
见 §5.6：核对签发时的 `--sources` 与客户 `Sources` 是否完全一致，并确认机器码没有抄错。

### 客户忘记管理员密码
在供应商侧用受控流程重置；不要直接改数据库。

### 端口 8000 被占用
```bat
netstat -ano | findstr :8000
```
释放端口或修改 `.env` / 服务启动参数后再启动。

### 备份任务没跑
任务计划程序里手动运行 `NovaPOS-Backup`，查看 `C:\NovaPOS\logs\backup.log`。

## 9. 多电脑接入（同店多收银台）

主机是唯一装 NOVA POS 的机器，其他电脑只用浏览器。

- 主机地址：装完安装器弹窗给出 `http://<IP>:8000`；也写在 `C:\NovaPOS\instance\lan_info.txt`，界面「系统设置 → 系统」里同屏显示。
- 固定 IP：在路由器里按 MAC 给主机做地址保留（一次性）。跳过后 IP 变化会让客户端全部失联。
- 客户端图标：其他电脑开 `http://<IP>:8000` → 系统设置 → 系统 → 「下载 NOVA POS 图标」→ 双击 `.bat`。脚本用 Edge 的 `--app` 模式建快捷方式，图标取服务器上的 `brand/windows/nova-desktop.ico`。
- U 盘方案：`C:\NovaPOS\client-setup\crear-acceso-novapos.bat`，拷到客户端双击，按提示输入主机 IP。
- 防火墙：安装器已加 `NovaPOS-8000` 入站规则；若客户另有第三方防火墙，需放行 TCP 8000。
- 不做共享文件夹分发、不做自动扫描主机发现。
