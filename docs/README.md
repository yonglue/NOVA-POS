# 文档中心

最后核对：2026-11-21（逐条对照 `app/`、`frontend/src/`、`alembic/versions/`、`scripts/` 与当前 git 分支）

## 阅读顺序

| 你是谁 | 先读 |
|---|---|
| 新接手开发 | `../README.md` → `HANDBOOK.md` → `ARCHITECTURE.md` → `FRONTEND_GUIDELINES.md` |
| 改业务逻辑 / 数据 | `HANDBOOK.md` → `ARCHITECTURE.md` → `LOG.md` |
| 改界面 | `FRONTEND_GUIDELINES.md` → `USER_GUIDE.md` |
| 交付 / 装机 / 运维 | `OPERATIONS.md` → `deploy-guide.md` |
| 业务用户 / 培训 | `USER_GUIDE.md` |
| 清库 / 注入数据 | `DATA_TOOLS.md` |
| 新开对话继续开发 | `NEW_CHAT_PROMPT.md` → `../README.md` |

## 文档索引

| 文件 | 回答 |
|---|---|
| `../README.md` | 技术栈、环境依赖、本地启动、常用命令 |
| `HANDBOOK.md` | 改代码不搞坏的红线、当前踩坑、迁移原则 |
| `ARCHITECTURE.md` | 分层、数据模型、时区、迁移、授权、打印、POS/赊账/搜索口径 |
| `FRONTEND_GUIDELINES.md` | Token、组件、金额、日期、国际化、金额/日期筛选与弹层交互 |
| `USER_GUIDE.md` | 开单、库存、采购、客户、交班、报表、移动端操作 |
| `DATA_TOOLS.md` | `status`、`clear`、`seed` 的命令、规模与安全边界 |
| `OPERATIONS.md` | 打包、装机、License、备份、服务运维 |
| `deploy-guide.md` | Windows 构建、Inno 安装器、试用 License、验收 |
| `LOG.md` | 版本与变更流水（只追加） |
| `PROJECT_HANDOFF_2026-11-20.md` | 2026-11-20 Windows 交付/License 专项交接（历史快照） |
| `NEW_CHAT_PROMPT.md` | 新对话启动提示词 |
| `API.md` | 接口分组、鉴权与 OpenAPI 入口 |

## 单一事实源

- 技术栈 / 启动命令 → `../README.md`
- 测试结果 → CI（`.github/workflows/ci.yml`），文档不写死通过数量
- 数据一致性 / 踩坑 → `HANDBOOK.md`
- 架构决策 → `ARCHITECTURE.md`
- 交付 / 运维 → `OPERATIONS.md` + `deploy-guide.md`
- 业务操作 → `USER_GUIDE.md`
- 数据清空 / 注入 → `DATA_TOOLS.md`
- 版本 / 变更 → `LOG.md`
- 接口 → 运行后的 `/docs`、`/openapi.json`；分组说明见 `API.md`
- 定价规则实现 → `frontend/src/utils/pricing.js`，口径说明见 `ARCHITECTURE.md`

## 当前 UI 命名约定（重要）

- 侧边栏 / 首页入口：`Facturación`
- 进入 POS 后的页面标题：`Detal`
- POS 顶部批发入口按钮：`Mayor`
- 客户类型内部值仍是 `Regular / Mayorista / Especial`；`Mayorista` 是数据和定价依赖的合法值，不要改成 `Mayor`
- 退出文案：`Salir de Detal`；批发退出：`¿Salir de Mayor?`

## 维护约定

- 改代码动到迁移 head、时区口径、授权、插件注册、路由、数据脚本参数、UI 命名或弹层交互 → 同一次提交里更新对应文档。
- 文档只写“当前结论 + 核对日期”；推导过程留在 commit message。
- 历史文档（`LOG.md`、`PROJECT_HANDOFF_2026-11-20.md`）不重写事实，只追加说明或在顶部标注“历史快照”。
