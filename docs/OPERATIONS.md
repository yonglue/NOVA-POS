# OPERATIONS — 交付、装机、运维

最后核对：2026-11-23（对照 `NovaPOS.spec`、`deploy/`、`app/config.py`、`docs/deploy-guide.md`）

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

输出（示例为当前已发布的 4.11.1 包；代码已在 4.11.2，重打时文件名随 `NovaPOS.iss` 版本变化）：

```text
dist\NovaPOS\NovaPOS.exe        # onedir
deploy\build_setup\NovaPOS_Setup_4.11.1.exe
```

也可以用 `scripts/build_windows.ps1` 串起来。

## 安装后验收

- `NovaPOS-Backend` Running
- `postgresql-x64-16` Running
- `C:\NovaPOS\.env` 存在
- `GET http://127.0.0.1:8000/api/license/status`：
  - 无 License：`edition=trial`、`days_left=30`、`read_only=false`
  - 有正式 License：`edition=full`、`valid=true`
- 浏览器打开 `http://127.0.0.1:8000`，能登录并完成一次开单

没有 `license.json` 不再阻止启动；会进入 30 天试用。只有试用被篡改/过期才转只读。

## 交付包

`dist/NovaPOS/` + `deploy/`（含 `nssm.exe`）+ `docs/deploy-guide.md` + `scripts/get_machine_id.ps1` + `assets/fonts/NotoSans-*.ttf`。

`license.json` 按客户机器码单独签发，不放进通用包。

## 装机

1. 管理员权限运行 `NovaPOS_Setup_4.11.1.exe`
2. 安装器检测不到 PostgreSQL 16 时静默安装；已有则复用
3. 自动生成随机数据库密码、JWT、MASTER PIN，写 `C:\NovaPOS\.env`
4. 自动建库 / 建角色 / 跑 Alembic
5. 注册 `NovaPOS-Backend` 服务、开放 8000 端口、注册每日 03:00 备份任务
6. 安装完成直接进入 30 天试用

安装失败先看安装日志和 `C:\NovaPOS\logs\init_db.log`。

安装完成后安装器会弹窗显示本机内网地址（如 `http://192.168.1.50:8000`）和固定 IP 提醒，地址同时写进 `C:\NovaPOS\instance\lan_info.txt`。

**救场账号 `superadmin` 只能在服务器本机登录**（4.12.0 起）。密码在 `C:\NovaPOS\superadmin.txt`。所以在客户店里要重置密码或接管系统，必须走到主机那台电脑上操作；局域网其他电脑登录会被拒，返回“只能从服务器电脑进入”。客户自己的管理员账号不受这个限制。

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
- 备份文件 `backup_*.zip.enc`（数据库 + uploads，AES-256-GCM）
- 加密密钥 `C:\NovaPOS\.backup_key`（32 字节，权限 600），**不在备份包里**；丢失则 `.zip.enc` 无法恢复
- 旧版 `.dump` / `.db` 启动时自动移到 `backups/_legacy\`，不删除
- 备份/恢复审计：`BACKUP_CREATE` / `BACKUP_RESTORE` / `BACKUP_RESTORE_UPLOAD`
- 日志：`logs/backend.log`、`logs/service-stdout.log`、`logs/service-stderr.log`、`logs/init_db.log`

## 常见问题

- **License 无效**：重签；检查 `sources` 顺序和机器指纹是否变化。
- **客户端打不开**：查防火墙 `NovaPOS-8000`、服务器 IP、服务是否 Running。
- **忘管理员密码**：生产包没有重置入口；用 `scripts/set_admin_password.py` 在受控环境连库处理。
- **superadmin 在别的电脑登不上**：4.12.0 起救场账号只允许服务器本机登录，属预期行为；到主机上登录。
- **备份没跑**：任务计划里手动运行，先看 `logs`。
- **登录 429**：连续失败触发限流，重启后端可清内存锁；多 worker 用 Redis 限流。

## 打印

打印代理已启用（源码在 `print-agent/`）。80mm 小票优先由收银机本地代理（`ws://127.0.0.1:8899`）静默打印，代理未启动或失败时降级浏览器 `window.print()`；A4 由后端 `doc_pdf.py` 生成 PDF。Windows 安装器构建流程会生成并打包代理 payload，安装器提供可选安装任务；若未选择该任务，可按 `deploy-guide.md` 手动部署。详见 `ARCHITECTURE.md`。

## 字体

交付包必须含 `assets/fonts/NotoSans-*.ttf`（含 `OFL.txt`）；不得再分发 STHeiti。

## 卸载

- 保留数据：`uninstall_service.bat` + 删计划任务
- 完全卸载：先备份，再删 `C:\NovaPOS`、卸 PostgreSQL、删防火墙规则
