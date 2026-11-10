# TOS ERP 交付前 Checklist

> 版本 v2.0 · 2026-11-09 · 每个 [ ] 都要实际跑过再打勾

## 供应商准备（交付前 1 周）

### 打包（Win11 干净环境，30 分钟）

**🚨 打包前必须跑的 6 项验证**（防止 5 小时白干）：
- [ ] `keys/license_public.pem` 存在（否则 License 客户端验证失败）
- [ ] `alembic.ini` 是纯 ASCII（`python -c "print(all(ord(c)<128 for c in open('alembic.ini',encoding='utf-8').read()))"` 输出 True）
- [ ] `app/main.py` 的根路由是 `@app.get("/api/health")` 不是 `@app.get("/")`
- [ ] `app/config.py` 的 `FONT_PATH` 用 `TK_RESOURCE_DIR` 不是 `BASE_DIR`
- [ ] `TOSERP.spec` 有 `copy_metadata` 且**没有** `collect_submodules('app')`（app 必须走磁盘加载）
- [ ] `scripts/get_machine_id.ps1` 存在（install_all.bat 依赖它，若不存在先 `git checkout c9c9eaf -- scripts/` 恢复）

### 打包步骤

- [ ] 虚拟环境里装 PyInstaller：`.venv\Scripts\pip.exe install pyinstaller`
- [ ] **必须用虚拟环境的 PyInstaller**（用全局会漏包）：
      `.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean TOSERP.spec`
- [ ] 打包日志前 30 行必须显示 `Python environment: C:\tos-erp\.venv`（不是全局路径）
- [ ] 打包日志末尾出现 `Build complete!`
- [ ] `dist/TOSERP/TOSERP.exe` 大小约 24-26MB

### 打包后启动验证（3 分钟）

- [ ] 复制 `.env` 到 `dist/TOSERP/`
- [ ] **无 license.json 时启动 exe → 必须报 `LicenseError` 拒绝启动**（防盗版生效）
- [ ] 放上正式 License → 启动 → 看到 `License 校验通过` + `Uvicorn running on http://0.0.0.0:8000`
- [ ] 浏览器访问 `http://localhost:8000` → 完整 SPA 界面（不是 JSON）

### 其他准备

- [x] 下载 NSSM 2.24，取 `win64/nssm.exe` 放到 `deploy/`，SHA256 已记录于 `deploy/nssm.exe.sha256`
- [ ] 下载 PostgreSQL 16 Windows 安装包
- [ ] 私钥双备份就位（iCloud + 第二介质），FileVault 已开
- [ ] `issue_license.py` 能在本机跑通签发

## 交付包组装

- [ ] `dist/TOSERP/`（24-26MB）
- [ ] `deploy/` 5 个文件 + `nssm.exe`（**缺 nssm.exe 客户装不了服务**）
- [ ] `docs/deploy-guide.md`、`docs/delivery-checklist.md`
- [ ] `scripts/get_machine_id.ps1`（客户取机器码用）
- [ ] 交付包拷到 U 盘，插上客户机试读一次

## 客户机装机（你在现场或远程）

- [ ] PG 16 已安装（superuser 密码客户记住）
- [ ] 交付包已复制到 `C:\TOS-ERP-交付包\`
- [ ] 管理员身份运行 `install_all.bat` 成功（无报错，脚本提示"INSTALLATION COMPLETE"）
- [ ] 服务 `TOS-ERP-Backend` 已注册（`services.msc` 可见，状态 RUNNING）
- [ ] 计划任务 `TOS-ERP-Backup` 已注册（`taskschd.msc` 可见）
- [ ] 防火墙规则 `TOS-ERP-8000` 已加（`netsh advfirewall firewall show rule name="TOS-ERP-8000"`）

## License 激活

- [ ] 客户机跑 `.venv\Scripts\python.exe -c "from app.license.fingerprint import compute_machine_id; mid, srcs = compute_machine_id(); print(f'机器码: {mid}'); print(f'有效源: {srcs}')"` 拿到 **机器码 + 实际有效源**
- [ ] **🚨 签发时 `--sources` 必须和客户实际采集到的源 100% 一致**（比如客户只采到 `machine_guid,cpu` 就写 `--sources "machine_guid,cpu"`，不能写 3 个源，否则客户激活会报 `FingerprintError`）
- [ ] 你签发 `license.json` 并发给客户
- [ ] 客户放到 `C:\TOS-ERP\license.json`（**不是 `dist\TOSERP\` 里**，生产部署在 `C:\TOS-ERP\`）
- [ ] 客户 `net start TOS-ERP-Backend` 成功
- [ ] 客户浏览器 `http://localhost:8000` 能打开完整界面

## 客户端连接（4 台）

- [ ] 主机 `ipconfig` 拿到局域网 IP
- [ ] 每台客户端浏览器访问 `http://主机IP:8000` 成功
- [ ] 客户端用管理员账号登录成功
- [ ] 客户端 POS 收银能开单

## 交付验收

- [ ] 客户看到机器码对应本机（License 生效）
- [ ] 客户成功开第一张 POS 单
- [ ] 客户看到备份文件生成（`C:\TOS-ERP\backups\` 目录有 `.zip`）
- [ ] 客户知道 3 件事：怎么重启服务、日志在哪、忘记密码找谁
- [ ] 联系方式留给客户
