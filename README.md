# TOS ERP

> 活文档 | 独占事实：项目门面、快速启动、技术栈
> 测试数字以 CI 为准（gh run list -R yonglue/TOS-ERP --limit 1），本文不维护数字。

委内瑞拉多行业进销存 / 报价 / POS 系统：库存、客户挂账、采购收货、报价单 PDF、POS 收银、BCV 汇率、审计日志。

## 技术栈
| 层 | 技术 |
|---|---|
| 后端 | FastAPI + SQLModel + PostgreSQL |
| 前端 | Vue 3 + Vite + Tailwind + lucide-vue-next（无 Element Plus） |
| PDF | ReportLab + Noto Sans SC（SIL OFL 1.1，免费商用） |

## 快速启动
首次启动不会自动建 admin。用 /api/auth/setup 或 scripts/set_admin_password.py。

    python3 -m venv .venv
    .venv/bin/pip install -r requirements.txt
    cp .env.example .env          # 必填 TK_DATABASE_URL
    alembic upgrade head
    .venv/bin/uvicorn app.main:app --reload --port 8000
    cd frontend && npm install && npm run dev

## 文档
| 问题 | 打开 |
|---|---|
| 怎么改代码不搞坏 | docs/HANDBOOK.md |
| 为什么这么设计 | docs/ARCHITECTURE.md |
| 怎么交付/运维 | docs/OPERATIONS.md |
| 发生过什么 | docs/LOG.md |
| 文档地图 | docs/README.md |

## 数据一致性
库存/欠款/状态流转必须原子条件 UPDATE；多步写只能一次 commit；log_action() 内部 commit，禁止放多步中间。详见 docs/HANDBOOK.md。
