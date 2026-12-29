# NOVA POS

面向委内瑞拉市场的**行业通用**零售与批发 ERP。桌面端、移动端 Web、POS 开单/收款、库存、采购、客户欠款、财务、报表、权限和 License 授权共用一套代码。

> 文档最后核对：2026-12-29
>
> 当前版本：`4.12.9`（`app/__init__.py`，也是 `/api/health` 返回值）
>
> 当前分支：`main`（与 `origin/main` 同步，最新功能提交 `f4a0264e`；本轮 5 个提交推送后 CI 运行中，上一基线 `fe81f758` CI 与 E2E 全绿；草稿构建目标 `ea5fef6f`，未含其后 5 个提交；4.12.8 发布提交 `b5949c5f`）
>
> 发布基线：`v4.12.8-build.32`（Latest 正式版）→ `b5949c5f`（2026-12-22 发布，4.12.8，Windows 虚拟机实测安装/使用/License 激活通过）；`4.12.9` 尚未正式发布，最新草稿 `v4.12.9-build.48`（2026-12-28，目标 `ea5fef6f`），待真机验收后推送 `v4.12.9` tag；4.12.5 已 Windows 10 实机验证；4.12.3 发布 `v4.12.3-build.23` → `d77309b`（2026-12-08）；4.12.2 tag `v4.12.2` → `5cc1091`
>
> 4.12.9 为当前云端只读镜像上线候选：部署前逐项核对 `docs/CLOUD_DEPLOY_CHECKLIST.md`。
>
> 4.12.0 发布 PR：[#18](https://github.com/yonglue/TOS-ERP/pull/18)，合并提交 `9973471`；后续审计修复 `e664abe`、`b4ce752`
>
> 4.12.1 修复 `00388dc`：终端号漂移导致「已开班却被要求开班」；新增钱箱认领和 `?t=caja1` 固定终端号。
>
> 4.12.2 发布 `5cc1091`：安装器新增打印主机/客户端角色选择与安装后自检；主机升级保留 `agent.config.json`，客户端必须重填主机 IP；修正 Inno 行首 `#13` 预处理冲突。

## 技术栈

- 前端：Vue 3 + Vite + Tailwind CSS v4 + reka-ui + ECharts + lucide-vue-next
- 后端：FastAPI + SQLModel + Pydantic
- 数据库：PostgreSQL 16（开发环境也支持 SQLite，SQL 必须跨方言）
- 迁移：Alembic；当前 117 个版本，BASE `8d4738dec4d2`，HEAD `c8e4f0a2d3b5`
- 桌面端：pywebview + PyInstaller（onedir）
- Windows 服务：NSSM 注册 `NovaPOS-Backend`
- 授权：RSA-4096 PSS SHA-256 + 机器指纹（MachineGuid + 主板 + CPU）

## 本地启动

推荐用统一入口启动前后端、打开图形控制台或重置 demo 数据：

```bash
cd /Users/elias/NOVA-POS
cp .env.example .env          # 首次使用，按实际数据库修改 TK_DATABASE_URL
./scripts/dev start           # API 8000 + Vite 5173
./scripts/dev status          # 端口 / health / PID
./scripts/dev gui             # 中文图形控制台 127.0.0.1:8765

# 清空业务 + 税控并注入完整 demo（4,500 销售 / 600 SKU / 工资 / Mock 税控）
./scripts/dev fresh demo

# 重置全部管理员/员工密码（默认 xxxxxxxx；不会删业务数据）
./scripts/dev accounts
```

也可以双击根目录的 `NOVA DEV.command` 直接打开 GUI。旧的 `scripts/start-dev.sh` 仍可用，但不再承载数据重置。

手动启动：

```bash
cd /Users/elias/NOVA-POS
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

```bash
cd /Users/elias/NOVA-POS/frontend
npm install
npm run dev
```

默认后端 `http://127.0.0.1:8000`，前端 `http://127.0.0.1:5173`。

## 常用命令

```bash
# 后端测试
cd /Users/elias/NOVA-POS
.venv/bin/python -m pytest

# 前端静态自查 + 构建（ui:check 当前有历史 toFixed 告警，非零不代表新问题）
cd /Users/elias/NOVA-POS/frontend
npm run ui:check
npm run build

# 数据库状态 / 重置 demo
cd /Users/elias/NOVA-POS
./scripts/dev status
.venv/bin/python scripts/dev_data.py status
./scripts/dev fresh demo

# 只清空业务 + 税控，保留 adminuser / staffuser / system_settings / categories / units
./scripts/dev reset
```

`dev` 清库是开发机专用：会删除税控 Mock 文档，但保留账号与基础配置。清库不会自动改密码；需要统一演示密码时执行 `./scripts/dev accounts`，或在 GUI 里点“重置账号密码”。完整规模、GUI 和底层脚本说明见 `docs/DATA_TOOLS.md`。

## Windows 构建 / 装机

Windows 上执行：

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\build_windows.ps1
```

输出 `dist\NovaPOS\NovaPOS.exe`（onedir）。安装器见 `deploy\build_setup.bat`，完整流程见 `docs/deploy-guide.md`。

4.12.5 已 Windows 10 实机验证（见 `docs/RELEASE_NOTES_4.12.5.md`）。4.12.8 正式版 **`v4.12.8-build.32`（Latest）** 已发布（2026-12-22，提交 `b5949c5f`；Windows 虚拟机实测安装、使用、License 激活通过；`NovaPOS_Setup_4.12.8.exe` 429,582,799 bytes，SHA256 `08096d7a…daeb4e2`）。`v4.12.8-build.27`–`build.31` 仅为历史 Draft 草稿包，不得作为交付物（明细见 `docs/RELEASE_NOTES_4.12.6-4.12.8.md`）。

4.12.9 尚未正式发布：最新草稿构建 **`v4.12.9-build.48`**（2026-12-28，目标提交 `ea5fef6f`；`NovaPOS_Setup_4.12.9.exe` 431,815,172 bytes，SHA256 `3AFE4E354D67DE47D0E1D4399496C1BBA7C3EBA73174D139FE2CB0F33813A500`；该包基于 `ea5fef6f`，之后主分支新增的提交尚未进包）。虚拟机静默升级与打印 host/client 角色保留已在 build.46 验收，交互式全新安装、真实热敏出纸与正式 Release 自动更新链路待真机（见 `docs/RELEASE_NOTES_4.12.9.md`、`docs/WINDOWS_INSTALL_ACCEPTANCE.md`）。

4.12.2 Windows 产物（`v4.12.2` / `5cc1091`，构建 run [47904956089](https://github.com/yonglue/TOS-ERP/actions/runs/47904956089)，CI `47905084198`、E2E `47905084190`）：

- `setup/NovaPOS_Setup_4.12.2.exe`（约 404 MB，正式安装包，注册 NSSM 服务；SHA256 `64E57DF8BA90EF58CC980C40AF6F414E34559299BE60580A02D086EE29E41AA2`）
- `NovaPOS_4.12.2_portable_x64.zip`（约 60 MB，PyInstaller onedir 便携版；免安装、不注册服务，仍需 PostgreSQL/.env/License，仅用于测试、排障和应急，不作为客户正式部署；SHA256 `8B343A1BD0EF694219C1EE4CD63489568D064036F31D565ACEA09C35AA8246DC`）
- 双语手册 24 页、纯西语手册 17 页、`BUILD_INFO.txt`、`SHA256SUMS.txt` 随包交付。

4.12.1 历史包（`v4.12.1` / `a95287e`，run [47888539587](https://github.com/yonglue/TOS-ERP/actions/runs/47888539587)）：`NovaPOS_Setup_4.12.1.exe` SHA256 `98634AE3D71D7EDC575FD9D8D3C5EE4A060B6C0A93C485F5F387EC39EDA17D0E`；不含打印角色安装器，不得复用。

## 目录

```text
app/                 FastAPI 应用：routers/、services/、plugins/、models.py
frontend/src/        Vue 应用：components/、mobile/、composables/、utils/、plugins/registry.js
alembic/versions/    Alembic 迁移
scripts/             开发、数据、License、Windows 构建脚本
deploy/              Windows 安装器与 NSSM/PG 脚本
tests/               pytest 后端测试
docs/                项目文档，入口是 docs/README.md
assets/fonts/        PDF 使用的 Noto Sans 字体
```

## 文档

`docs/README.md` 是文档索引。改代码前先读：

- `docs/HANDBOOK.md`：数据一致性红线、当前踩坑
- `docs/ARCHITECTURE.md`：分层、时区、迁移、授权、打印、POS 口径
- `docs/FRONTEND_GUIDELINES.md`：UI Token、组件、金额、日期、国际化
- `docs/manuals/`：用户手册与自用交付运维手册（中文、西班牙语，Markdown + PDF）
- `docs/DATA_TOOLS.md`：清库与注入数据
- `docs/OPERATIONS.md` / `docs/deploy-guide.md`：交付、装机、备份、License
- `docs/API.md`：接口分组与鉴权；启用 API 文档时，精确契约看运行后的 `/docs`

## 安全与交付红线

- 不要提交 `.env`、`.jwt_secret`、`.backup_key`、`license.json`、`release/`、`deploy/redist/*.exe`。
- `keys/license_private.pem` 只保存在签发环境，绝不进入安装包或 Git。
- 破坏性数据库操作先不带 `--yes` 预演；`clear --scope factory --purge-files` 不可逆。
