# OPERATIONS — 交付、装机、运维

最后核对：2026-11-17（对照 TOSERP.spec / app/config.py / 仓库文件）

## 打包前 6 项
- `keys/license_public.pem` 存在（TOSERP.spec 的 datas 引用它，缺了打包后启动直接 LicenseError）
- `alembic.ini` 纯 ASCII（自查：`LC_ALL=C grep -n '[^ -~]' alembic.ini` 无输出）
- 根路由 `/api/health` 可访问（`app/main.py`）
- `FONT_PATH` / `FONT_PATH_BOLD` 指向 `assets/fonts/NotoSans-Regular.ttf` 与 `-Bold.ttf`（`app/config.py`）
- `TOSERP.spec` 的 `datas` 含 `assets` / `frontend/dist` / `alembic` / `alembic.ini` / `keys/license_public.pem`；`hiddenimports=['app.main']`，入口为 `launcher.py`
- `scripts/get_machine_id.ps1` 已补齐；打包时必须进入交付包，否则客户取不到机器码

## 打包（Win11）
    python -m venv .venv
    .venv\Scripts\pip install -r requirements.txt pyinstaller
    cd frontend && npm run build && cd ..
    .venv\Scripts\python.exe -m PyInstaller --noconfirm --clean TOSERP.spec

验证：无 license → LicenseError；有 license → Uvicorn running；浏览器完整 SPA

> Windows 构建入口已改为 `launcher.py`，PyInstaller 输出 onedir：`dist\TOSERP\TOSERP.exe`。安装器依赖此目录结构。

## 交付包
`dist/TOSERP/` + `deploy/`(含 nssm.exe) + `docs/deploy-guide.md` + `scripts/get_machine_id.ps1`+ `assets/fonts/NotoSans-*.ttf`

`license.json` 按客户机器码单独签发，不放进通用交付包。

## 装机
1. PG16（UTF8，记 superuser 密码）
2. 复制到 `C:\TOS-ERP-交付包\`（路径无中文空格）
3. 管理员运行 `deploy\install_all.bat`
4. 看到 `INSTALLATION COMPLETE`
5. 首次缺 License 停下 = 正常

## License
客户：`get_machine_id.ps1` 得机器码 + 采集源
供应商：`python scripts/make_license.py --machine-id <ID> --sources "machine_guid,baseboard,cpu" ...`
`--sources` 必须与客户实际采集一致
客户放 `C:\TOS-ERP\license.json`，`net start TOS-ERP-Backend`

## 客户端
主机 `ipconfig` 取 IP；4 台访问 `http://<IP>:8000`

## 运维
服务 `net start/stop TOS-ERP-Backend`
备份 `C:\TOS-ERP\backups\` 保留 30 天；新备份为 `backup_*.zip.enc`（数据库 + uploads，AES-256-GCM）
加密密钥 `.backup_key`（32 字节，权限 600）在项目根目录，**不进入备份包**；丢失后 `.zip.enc` 无法恢复，必须单独保管
旧版 `.dump` / `.db` 启动时自动移入 `backups/_legacy\`，不删除
备份/恢复操作写入审计日志：`BACKUP_CREATE` / `BACKUP_RESTORE` / `BACKUP_RESTORE_UPLOAD`
日志 `logs/backend.log` 等

## 常见问题
License 不存在/签名无效 → 重签
客户端打不开 → 查防火墙 `TOS-ERP-8000`
忘密码 → 供应商重置需 license_id
备份没跑 → 任务计划手动运行

## 卸载
保留数据：`uninstall_service.bat` + 删计划任务
完全卸载：+ 备份 + 删 `C:\TOS-ERP` + 卸 PG + 删防火墙规则

## 打印代理：暂停
新交付包不含。客户坚持要小票需单独沟通恢复流程。详见 ARCHITECTURE.md

## 字体
交付包必须含 `assets/fonts/NotoSans-*.ttf`（含 OFL.txt）；不得再分发 STHeiti
