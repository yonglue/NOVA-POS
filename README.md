# TOS ERP

面向委内瑞拉市场的**行业通用**零售与批发管理系统（不绑定具体行业，一套系统适配不同品类）。Windows 单机部署（服务端 + PostgreSQL），局域网多客户端走浏览器访问。

## 技术栈
- 前端：Vue 3 + Vite + Tailwind（只允许用 Token 变量，禁止 bg-white / dark:*）
- 后端：FastAPI + SQLModel + Pydantic，版本 `4.5.0`（`app/__init__.py`）
- 数据库：PostgreSQL 16（开发可用 SQLite，SQL 必须跨方言）
- 迁移：Alembic，单链 25 个，BASE `8d4738dec4d2`，HEAD `8f2c4a6d9b1e`
- 打包：PyInstaller（`TOSERP.spec`）+ NSSM 注册服务 `TOS-ERP-Backend`
- 授权：RSA-4096 PSS SHA-256 + 机器指纹（MachineGuid + 主板 + CPU）

## 本地启动（开发）

一键启动前后端并打印手机/局域网访问地址：

```bash
./scripts/start-dev.sh
./scripts/start-dev.sh --stop   # 停止
```

手动分别启动：

```bash
# 后端
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000

# 前端
cd frontend && npm install && npm run dev
```

## Windows 构建 / 装机
见 `docs/deploy-guide.md`。Windows 上执行：

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\build_windows.ps1
```

输出 `dist\TOSERP\TOSERP.exe`（onedir）。安装器：`deploy\build_setup.bat`。

## 目录
- `app/` 后端：`routers/` 接口、`services/` 业务、`plugins/` 行业插件、`models.py` 数据模型
- `frontend/` 前端：`src/plugins/registry.js` 插件清单、`src/utils/pricing.js` 定价
- `alembic/versions/` 迁移；`deploy/` 装机脚本；`docs/` 文档
- `tests/` 与 E2E；`assets/fonts/` 打包字体

## 文档
`docs/` 是唯一事实源，先看 `docs/README.md`。**改代码前必读 `docs/HANDBOOK.md`**（数据一致性红线 + 22 条踩坑）。
