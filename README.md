# NOVA POS

面向委内瑞拉市场的**行业通用**零售与批发 ERP。桌面端、移动端 Web、POS 开单/收款、库存、采购、客户欠款、财务、报表、权限和 License 授权共用一套代码。

> 文档最后核对：2026-12-07
>
> 当前版本：`4.12.2`（`app/__init__.py`，也是 `/api/health` 返回值）
>
> 当前主分支：`main`，4.12.2 发布 tag `v4.12.2` → `5cc1091`（4.12.1 基线 `a95287e` + 打印角色安装器加固）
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
- 迁移：Alembic；当前 95 个版本，BASE `8d4738dec4d2`，HEAD `ab12cd34ef56`
- 桌面端：pywebview + PyInstaller（onedir）
- Windows 服务：NSSM 注册 `NovaPOS-Backend`
- 授权：RSA-4096 PSS SHA-256 + 机器指纹（MachineGuid + 主板 + CPU）

## 本地启动

推荐用一键脚本启动前后端，并打印手机/局域网访问地址：

```bash
cd /Users/elias/tos-erp
cp .env.example .env          # 首次使用，按实际数据库修改 TK_DATABASE_URL
./scripts/start-dev.sh
./scripts/start-dev.sh --stop # 停止
```

手动启动：

```bash
cd /Users/elias/tos-erp
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

```bash
cd /Users/elias/tos-erp/frontend
npm install
npm run dev
```

默认后端 `http://127.0.0.1:8000`，前端 `http://127.0.0.1:5173`。

## 常用命令

```bash
# 后端测试
cd /Users/elias/tos-erp
.venv/bin/python -m pytest

# 前端静态自查 + 构建（ui:check 当前有历史 toFixed 告警，非零不代表新问题）
cd /Users/elias/tos-erp/frontend
npm run ui:check
npm run build

# 数据库状态 / 注入演示数据
cd /Users/elias/tos-erp
.venv/bin/python -m scripts.db_data status
.venv/bin/python -m scripts.db_data seed --profile standard
.venv/bin/python -m scripts.db_data seed --profile standard --yes
```

`seed` 保留管理员、员工、基础配置、税控记录及其外键关联行；若存在税控关联业务行则拒绝生成，避免重复数据或破坏票据来源。清库范围见 `docs/DATA_TOOLS.md`。

## Windows 构建 / 装机

Windows 上执行：

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\build_windows.ps1
```

输出 `dist\NovaPOS\NovaPOS.exe`（onedir）。安装器见 `deploy\build_setup.bat`，完整流程见 `docs/deploy-guide.md`。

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
- `docs/USER_GUIDE.md`：业务用户操作
- `docs/DATA_TOOLS.md`：清库与注入数据
- `docs/OPERATIONS.md` / `docs/deploy-guide.md`：交付、装机、备份、License
- `docs/API.md`：接口分组与鉴权；启用 API 文档时，精确契约看运行后的 `/docs`

## 安全与交付红线

- 不要提交 `.env`、`.jwt_secret`、`.backup_key`、`license.json`、`release/`、`deploy/redist/*.exe`。
- `keys/license_private.pem` 只保存在签发环境，绝不进入安装包或 Git。
- 破坏性数据库操作先不带 `--yes` 预演；`clear --scope factory --purge-files` 不可逆。
