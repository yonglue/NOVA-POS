# TOS ERP — Windows 打包与装机指南

最后更新：2026-11-23

## 0. 先明确
- **Windows 安装包必须在 Windows 机器上构建**。PyInstaller 不支持从 macOS 交叉编译 Windows exe。
- 本交付包是“Windows 构建包”，不是已经编译好的 exe；在 Win11 上按本文执行即可生成 `dist\TOSERP\` 和 `TOSERP_Setup.exe`。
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
C:\TOS-ERP-Build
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
4. 执行 `pyinstaller --noconfirm --clean TOSERP.spec`
5. 输出 `dist\TOSERP\TOSERP.exe`

成功标志：

```text
dist\TOSERP\TOSERP.exe
dist\TOSERP\_internal\...
```

> `TOSERP.spec` 使用 `launcher.py` 作为入口，输出 **onedir**，不是单文件 exe。
> 安装器、NSSM 服务和 `--init-db` 都依赖这个目录结构。

## 3. 生成安装器（可选）
安装 Inno Setup 后，在 `deploy\` 目录运行：

```bat
build_setup.bat
```

输出：

```text
build_setup\TOSERP_Setup_4.11.1.exe
```

安装器会：
- 检测 PostgreSQL；没有则静默安装 PostgreSQL 16（安装包需放在 `deploy\redist\postgresql-16.x-windows-x64.exe`）
- 已有 PostgreSQL 则直接复用，不重复安装
- 生成随机数据库密码 / JWT / MASTER PIN
- 写入 `C:\TOS-ERP\.env`
- 创建数据库和 `tos_erp` 用户
- 注册 `TOS-ERP-Backend` 服务
- 注册每日 03:00 备份任务
- 开放防火墙 8000

## 4. 手工装机流程
1. 安装 PostgreSQL 16，记住 `postgres` 超级用户密码。
2. 复制 `dist\TOSERP\*` 到 `C:\TOS-ERP\`。
3. 以管理员身份运行 `deploy\install_all.bat`。
4. 输入管理员密码和 PostgreSQL 超级用户密码。
5. 看到 `TOS ERP INSTALLATION COMPLETE`。
6. 首次没有 `license.json` 时自动进入 30 天试用，服务会正常启动；试用到期后自动转只读。想直接给正式 License，再按第 5 节操作。

## 5. License 流程

客户可以先使用 30 天试用，不需要先发机器码。需要正式授权或试用到期后，再按下面流程：

客户机器上运行：

```powershell
powershell -ExecutionPolicy Bypass -File C:\TOS-ERP\scripts\get_machine_id.ps1
```

客户把 `Machine ID` 和 `Sources` 两行发给供应商。供应商在**自己保留私钥的签发环境**执行。

日常签发推荐直接运行交互向导，不需要背参数：

```bash
.venv/bin/python scripts/make_license.py
```

按提示输入机器码、Sources、客户名，选择 30 天试用 / 365 天正式 / 自定义天数即可。

批量/脚本方式：

```powershell
python scripts\make_license.py `
  --key C:\secure\license_private.pem `
  --machine-id <客户机器码> `
  --sources "<客户 Sources>" `
  --customer "<客户名称>" `
  --trial `
  --out license.json
```

- `--trial`：30 天试用，`edition=trial`
- 正式授权：去掉 `--trial`，用 `--days` 指定天数
- `--sources` 必须与客户脚本输出的 `Sources` 完全一致

客户把 `license.json` 放到：

```text
C:\TOS-ERP\license.json
```

然后：

```bat
net stop TOS-ERP-Backend
net start TOS-ERP-Backend
```

## 6. 验收清单
- [ ] `http://localhost:8000/api/health` 返回 200
- [ ] 浏览器打开 `http://localhost:8000` 能登录
- [ ] 桌面 exe 能打开独立窗口
- [ ] `/api/license/status` 显示 `valid`
- [ ] 试用到期后写操作返回 423，前端弹“只读模式”
- [ ] `C:\TOS-ERP\backups\` 有备份
- [ ] 局域网另一台电脑能访问 `http://主机IP:8000`
- [ ] `C:\TOS-ERP\logs\backend.log` 无启动错误

## 7. 常见问题
### 服务启动失败
查看：
```text
C:\TOS-ERP\logs\service-stderr.log
C:\TOS-ERP\logs\backend.log
```

### License 报机器码不匹配
确认签发时 `--sources` 和客户脚本输出的 `Sources` 一致；不要手动拼机器码。

### 客户忘记管理员密码
在供应商侧用受控流程重置；不要直接改数据库。

### 端口 8000 被占用
```bat
netstat -ano | findstr :8000
```
释放端口或修改 `.env` / 服务启动参数后再启动。

### 备份任务没跑
任务计划程序里手动运行 `TOS-ERP-Backup`，查看 `C:\TOS-ERP\logs\backup.log`。
