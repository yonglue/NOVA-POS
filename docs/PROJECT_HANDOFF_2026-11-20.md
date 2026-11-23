# TOS ERP 项目交接总结

> 日期：2026-11-20（历史快照，不随当前版本更新；当前状态以 `README.md` / `docs/LOG.md` 为准）
>
> 本地源码：`/Users/elias/tos-erp`
>
> 当时分支：`feat/refactor-procurement-ui-main`
>
> 当时 PR：[#1](https://github.com/yonglue/TOS-ERP/pull/1)，base `main`，OPEN / MERGEABLE
>
> 最新提交：以 `git log -1` 为准
>
> 当时版本：`4.5.0`
>
> 当前文档入口：`docs/README.md`；本文只保留 2026-11-20 Windows 交付/License 专项交接事实。

---

## 1. 项目概览

TOS ERP 是面向委内瑞拉市场的**行业通用**零售批发 ERP（不绑定具体行业），包含桌面端、移动端 Web、POS、库存、采购、财务、报表、权限与 License 授权。

技术栈：

- 前端：Vue 3 + Vite + Tailwind
- 后端：FastAPI + SQLModel + PostgreSQL 16
- Windows 交付：PyInstaller（onedir）+ NSSM + Inno Setup
- 桌面窗口：pywebview
- License：RSA PSS + SHA-256，机器指纹绑定

Windows 安装目录：

```text
C:\TOS-ERP
```

后端服务：

```text
TOS-ERP-Backend
```

PostgreSQL 服务：

```text
postgresql-x64-16
```

---

## 2. 本阶段完成的事情

### 2.1 Windows 离线一键安装

目标：客户不需要预装 PostgreSQL、不需要联网、复制一个 exe 就能装。

已完成：

- `TOSERP.iss` 内置 PostgreSQL 16 离线安装器
- 检测不到 PostgreSQL 时自动静默安装
- 已安装 PostgreSQL 时复用，不重复安装
- 自动生成随机数据库密码、JWT、MASTER PIN
- 自动写 `C:\TOS-ERP\.env`
- 自动创建数据库和 `tos_erp` 用户
- 自动注册 `TOS-ERP-Backend` 服务
- 自动注册每日 03:00 备份任务
- 自动开放 Windows 防火墙 8000 端口
- `build_setup.bat` 编译前检查 PostgreSQL 安装包是否存在

安装包输出：

```text
C:\Users\elias\Desktop\TOS-ERP\TOS-ERP-Windows-Build-20261119-1132\build_setup\TOSERP_Setup_4.5.0.exe
```

### 2.2 30 天离线试用

目标：客户装完直接能用 30 天，不需要先发机器码。

已完成：

- 没有 `license.json` 时自动进入 30 天试用
- 试用状态绑定本机指纹
- 试用状态同时写入三处：
  - `C:\TOS-ERP\.license_trial`
  - `C:\ProgramData\TOS-ERP\trial_state.json`
  - `HKLM\SOFTWARE\TOS ERP\License`
- 删除其中一处，会从其它副本恢复
- 修改签名 / 到期时间：判定试用失效，进入只读
- 复制到另一台机器：机器指纹不匹配，无效
- 系统时间回拨超过 24 小时：判定异常，进入只读
- 正式 License 激活后试用作废，删除 `license.json` 不会退回试用

试用状态接口：

```text
GET /api/license/status
```

正常返回：

```json
{
  "status": "valid",
  "valid": true,
  "read_only": false,
  "edition": "trial",
  "days_left": 30,
  "trial": true,
  "tampered": false
}
```

### 2.3 正式 License 签发

签发脚本：

```text
scripts/make_license.py
```

私钥：

```text
keys/license_private.pem
```

私钥绝不能进安装包或客户机器。客户机器只带公钥：

```text
keys/license_public.pem
```

正式授权命令：

```bash
.venv/bin/python scripts/make_license.py \
  --key keys/license_private.pem \
  --machine-id <客户机器码> \
  --sources "<客户 Sources>" \
  --customer "<客户名称>" \
  --days 365 \
  --out release/license_<客户>.json
```

注意：

- 正式授权不要加 `--trial`
- `--sources` 必须与客户机器输出的 `Sources` 完全一致，顺序也要一致
- 生成的 `license.json` 放到客户机器 `C:\TOS-ERP\license.json`
- 也可以在软件里的“激活许可证”弹窗直接粘贴 JSON

### 2.4 修复过的关键坑

1. **PowerShell 不执行当前目录命令**
   - 必须 `.\build_setup.bat` 或 `cmd /c build_setup.bat`

2. **`build_setup.bat` 的 `echo (...)` 在 if 块里导致 CMD 报错**
   - 已改成无括号文本

3. **Inno 里 `ExtractTemporaryFile` 的路径**
   - `[Files]` 用 `dontcopy noencryption`
   - `ExtractTemporaryFile('{#PgInstallerName}')` 用文件名，不带 `redist\` 前缀

4. **PostgreSQL 服务名被重复拼接**
   - 现象：`postgresql-x64-postgresql-x64-16`
   - 修复：如果注册表子键本身以 `postgresql-` 开头，直接使用；否则才补 `postgresql-x64-`

5. **`post_install.bat` 是 LF 换行 + 中文注释**
   - Windows `cmd.exe` 解析会拆碎命令，导致 `.env` 没写出来
   - 修复：所有 deploy `.bat` 改为 CRLF + ASCII 注释

6. **`--init-db` 里 `ALTER USER ... PASSWORD %s` 报 `$1` 语法错误**
   - PostgreSQL 不接受这个参数占位写法
   - 修复：改用 `psycopg.sql` 的 `Identifier` / `Literal`

7. **`post_install.bat` 必须先写 `.env` 再执行 `--init-db`**
   - 否则 `app.config` 读不到 `TK_DATABASE_URL`

8. **`postgres` 超级用户密码不知道**
   - 临时改 `pg_hba.conf` 为 trust
   - `pg_ctl reload`
   - `ALTER USER postgres WITH PASSWORD '...'`
   - 恢复 `pg_hba.conf` 后再次 reload

9. **登录 429**
   - 连续失败触发限流
   - 重启 `TOS-ERP-Backend` 可清内存锁

10. **无 License 时旧逻辑服务起不来**
    - 新逻辑：无 License 自动试用；试用到期只读，不阻止服务启动

---

## 3. 当前验证结果

已在干净 Windows 11 虚拟机完成：

- 删除 `C:\TOS-ERP`
- 删除 `C:\ProgramData\TOS-ERP`
- 删除 `HKLM\SOFTWARE\TOS ERP`
- 卸载 PostgreSQL 16
- 重新运行 `TOSERP_Setup_4.5.0.exe`
- 不手动改数据库

结果：

```text
TOS-ERP-Backend      Running
postgresql-x64-16    Running
C:\TOS-ERP\.env      True
edition              trial
days_left            30
tampered             false
```

安装日志里的服务名已经正确为：

```text
postgresql-x64-16
```

说明安装包已经可以做到“复制给客户，客户直接安装，自动 PostgreSQL，30 天试用”。

---

## 4. 关键文件

### 安装 / 构建

```text
deploy/TOSERP.iss
deploy/build_setup.bat
deploy/post_install.bat
deploy/backup_daily.bat
deploy/install_service.bat
deploy/uninstall_service.bat
deploy/nssm.exe
deploy/redist/README.md
TOSERP.spec
scripts/build_windows.ps1
scripts/get_machine_id.ps1
```

### License

```text
app/license/verifier.py
app/license/trial.py
app/license/fingerprint.py
app/license/heartbeat.py
app/services/license_state.py
app/routers/license.py
scripts/make_license.py
keys/license_public.pem
keys/license_private.pem   # 只在本机，绝不提交
```

### 前端

```text
frontend/src/composables/useLicense.js
frontend/src/components/LicenseStatusBar.vue
frontend/src/components/LicenseActivationModal.vue
```

### 文档

```text
docs/deploy-guide.md
docs/OPERATIONS.md
README.md
```

---

## 5. Windows 构建流程

在 Windows 构建目录执行：

```powershell
cd C:\Users\elias\Desktop\TOS-ERP\TOS-ERP-Windows-Build-20261119-1132
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean TOSERP.spec

cd deploy
.\build_setup.bat
```

顺序不能反：

1. 先 PyInstaller，更新 `dist\TOSERP`
2. 再 Inno，生成 `build_setup\TOSERP_Setup_4.5.0.exe`

只跑 `build_setup.bat` 不会更新后端 exe。

---

## 6. 客户交付流程

1. 复制 `TOSERP_Setup_4.5.0.exe` 给客户
2. 客户管理员权限安装
3. 安装器自动装 PostgreSQL、建库、注册服务
4. 客户直接进入 30 天试用
5. 客户要购买时：
   - 客户提供 `Machine ID` + `Sources`
   - 供应商签正式 License（不要加 `--trial`）
   - 客户在软件“激活许可证”里粘贴，或放到 `C:\TOS-ERP\license.json`
6. 正式 License 激活后，顶部试用条消失，`edition=full`

局域网访问：

```text
http://服务器局域网IP:8000
```

客户端不需要安装软件或 PostgreSQL，只要浏览器。一个服务器授权下，局域网客户端数量不限。

---

## 7. 已知限制 / 风险

1. **离线试用不是强授权**
   - 客户把 `C:\TOS-ERP\.license_trial`、`C:\ProgramData\TOS-ERP`、注册表三处全部清掉，仍可重新开始试用。
   - 要彻底防住只能上在线授权服务器。

2. **License 绑定机器**
   - 换电脑、换主板、机器指纹变化后需要重新签发。

3. **没有用户数 / 并发限制**
   - 当前代码没有 `max_users` / `max_concurrent`。
   - 一个服务器下局域网客户端不限。
   - 如果要按用户数卖，需要新增 License 字段和后端限制。

4. **没有真正的功能版本锁**
   - 现在 `edition` 只有 `trial` / `full`，没有功能开关。
   - 不要对外承诺“基础版没有多仓库 / 专业版才有高级报表”，代码还没做。

5. **重装 / 覆盖安装风险**
   - 覆盖安装前先备份 `C:\TOS-ERP`、数据库和 `license.json`。
   - 旧版 `post_install` 可能造成 `.env` 与数据库角色密码不一致。

6. **生产包没有管理员密码重置入口**
   - 只能在受控构建环境用项目 venv 和 `scripts/set_admin_password.py` 连库处理。

7. **WebView2**
   - Windows 10/11 通常自带；老 LTSC / Server 环境可能缺，需要补装。

8. **端口冲突**
   - 安装器默认 5432 和 8000；如果客户已有 PostgreSQL 或其他服务占用，需要先处理。

---

## 8. 建议的下一步

1. 把 `license.json` 从 Git 跟踪中移除，并加入 `.gitignore`
2. 把 `release/`、`deploy/redist/*.exe` 加入 `.gitignore`，避免把客户 License / 大安装包推到 GitHub
3. 如果按用户数收费，增加 `max_users` / `max_concurrent` 并做后端限制
4. 如果要分版本，增加 License `features` 字段并在前后端做功能开关
5. 给安装器结束页增加“机器码 + 一键复制”，减少客户发码成本
6. 正式交付前再在另一台干净 Windows 上复验一次

---

## 9. Git / GitHub 快照（2026-11-21 核对，历史）

- 远程：`https://github.com/yonglue/TOS-ERP.git`
- 远程默认分支：`main`
- 当时分支：`feat/refactor-procurement-ui-main`
- 当时 PR：[#1](https://github.com/yonglue/TOS-ERP/pull/1)，base `main`，OPEN / MERGEABLE
- 远程 `main`：`60b12fd`（`60b12fdc3f4b2864970ae4d6202d29a0efba9dbe`）
- 本地分支相对 `main`：以 `git rev-list --count main..HEAD` / `git rev-list --count HEAD..main` 为准
- 共同祖先：`60b12fd`（即当前 `main` tip）
- 本地 HEAD：`git log -1` 为准；2026-11-21 文档更新前的代码 HEAD 是 `41e093a`

含义：

- 该阶段走 PR #1 合并，不要 `git push --force origin main`
- 2026-11-20 的“本地 HEAD 与远程 main 没有共同祖先”是旧快照，已不再成立
- 覆盖 `main` 仍可能把旧历史里的测试 License 带上去；继续用 PR / 单提交干净覆盖，不要强推

### 绝不能提交

```text
license.json
release/license_*.json
keys/license_private.pem
.env
C:\TOS-ERP\.env
C:\TOS-ERP\deploy\db_credentials.bat
PostgreSQL 安装包（约 350MB）
TOSERP_Setup_*.exe
```

### 敏感文件历史

`license.json` 曾经在本地历史提交 `1529e74` 中存在，当前提交 `41a4533` 已把它从 Git 跟踪中删除，但旧提交历史里仍然有它。

因此，覆盖 `main` 时不要直接把当前 50+ 个提交强推上去；否则旧历史里的测试 License 仍会被带到 GitHub。建议用“单提交干净覆盖”或先重写历史移除该文件。

---

## 10. 快速健康检查

```powershell
Get-Service TOS-ERP-Backend, postgresql-x64-16
Invoke-RestMethod http://127.0.0.1:8000/api/license/status | ConvertTo-Json -Depth 5
Test-Path C:\TOS-ERP\.env
```

日志：

```text
C:\TOS-ERP\logs\backend.log
C:\TOS-ERP\logs\init_db.log
C:\TOS-ERP\logs\service-stdout.log
C:\TOS-ERP\logs\service-stderr.log
```

安装日志：

```text
C:\TOS-ERP-clean-install-2.log
```
