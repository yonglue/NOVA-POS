# 文档中心

最后核对：2026-12-07（4.12.2 打印角色安装器；当前基线 `5cc1091`）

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
| 用 Copilot 做全量审计 | `COPILOT_FULL_AUDIT.md` |

## 文档索引

| 文件 | 回答 |
|---|---|
| `../README.md` | 技术栈、环境依赖、本地启动、常用命令 |
| `HANDBOOK.md` | 改代码不搞坏的红线、当前踩坑、迁移原则 |
| `ARCHITECTURE.md` | 分层、数据模型、时区、迁移、授权、打印、POS/赊账/搜索口径 |
| `CLOUD_MIRROR.md` | 本地唯一写入 + 云端只读镜像：服务器、同步、只读隔离、认证审计与实施顺序 |
| `FISCAL_CONTRACT.md` | 税控机接入契约：终端、税控单据、状态机、幂等、驱动接口与分期；附录 A 为双打印机（热敏 + 税控）并存契约 |
| `FISCAL_PROTOCOLS.md` | HKA80 协议基线、帧/状态解析、多品牌手册矩阵与真机验收顺序 |
| `FISCAL_PNP_PROTOCOL.md` | PNP V5.4 官方协议基座（帧、状态位、错误码、9 个命令），RIGAZSA 的参考标准 |
| `FISCAL_CUSTOMER_INTAKE.md` | 税控接入前必填的客户与机器信息表（新机/旧机判定、号段、测试授权、红线） |
| `FISCAL_RIGAZSA.md` | RIGAZSA FD-TA55A DLL 骨架、探测脚本、税码参考与真机上线顺序；§10 为 DLL 静态确认的串口参数、BCC 与命令表 |
| `FISCAL_UNDERSTANDING.md` | 税控机版本判定（三种 HKA80）、三层模型、HKA 与 RIGAZSA 串口差异、四条开发约束 |
| `fiscal/LEGAL_COMPLIANCE_VE.md` | 委内瑞拉税务/票据法规对照底稿（参考，不代表已全部实现） |
| `FRONTEND_GUIDELINES.md` | Token、组件、金额、日期、国际化、金额/日期筛选与弹层交互 |
| `USER_GUIDE.md` | 开单、库存、采购、客户、交班、报表、移动端操作 |
| `DATA_TOOLS.md` | `scripts/dev` 统一入口、GUI、`clear/seed/fresh`、Profile 规模与安全边界 |
| `OPERATIONS.md` | 打包、装机、License、备份、服务运维 |
| `deploy-guide.md` | Windows 构建、Inno 安装器、试用 License、验收 |
| `MANUAL_INSTALADOR.md` | 给自己：打包、全新装机、覆盖升级、便携版、救场、客户机重置（一页） |
| `MANUAL_CLIENTE.md` | 给客户（西语为主，附中文对照）：日常开单、收款、库存、交班、税控、备份、故障；同目录 PDF 为生成件 |
| `LOG.md` | 版本与变更流水（只追加） |
| `AUDIT_2026-12-05_FINDINGS.md` | 2026-12-05 六批审计 39 项修复清单、未验证项、上线前动作（含 4.12 税率规则更新注记） |
| `FRONTEND_SMOKE_2026-12-06.md` | 装机当天 5 分钟前端冒烟清单（W1/W2/W3/W5，含不过怎么办） |
| `BACKLOG.md` | Windows 交付后待办、优先级与验收口径（代码/安装包 4.12.2） |
| `ui-audit-2026-11-30.md` | 2026-11-30 前端 UI 审计：768–1023 桌面壳、标题折行、Tab 溢出、移动端滚动/日期/键盘 |
| `ui-audit-2026-11-24.md` | 报表重复性、全站日期选择、Cotizaciones/Nóminas 布局核查结论 |
| `PROJECT_HANDOFF_2026-11-20.md` | 2026-11-20 Windows 交付/License 专项交接（历史快照） |
| `NEW_CHAT_PROMPT.md` | 新对话启动提示词 |
| `API.md` | 接口分组、鉴权与 OpenAPI 入口 |
| `TECH_BRIEF_FOR_GEMINI.md` | 给外部 AI 的短版技术架构、业务规则与改代码约束 |
| `COPILOT_FULL_AUDIT.md` | 给 VS Code Copilot 的全量审计手册、主提示词、模块提示词与验收清单 |
| `samples/iva-2026-10-11/` | 独立验收库的 IVA/台账演示导出；不写入正式账套 |

## 单一事实源

- 技术栈 / 启动命令 → `../README.md`
- 测试结果 → CI（`.github/workflows/ci.yml`），文档不写死通过数量
- 数据一致性 / 踩坑 → `HANDBOOK.md`
- 架构决策 → `ARCHITECTURE.md`
- 交付 / 运维 → `OPERATIONS.md` + `deploy-guide.md`
- 业务操作 → `USER_GUIDE.md`
- 数据清空 / 注入 → `DATA_TOOLS.md`
- 版本 / 变更 → `LOG.md`
- 接口 → 启用 API 文档后的 `/docs`、`/openapi.json`（严格安全模式默认关闭）；分组说明见 `API.md`
- 税控机协议口径 → `FISCAL_RIGAZSA.md` §9/§10、`FISCAL_PROTOCOLS.md`；跨品牌判断标准 → `FISCAL_UNDERSTANDING.md`
- 定价规则实现 → `frontend/src/utils/pricing.js`，口径说明见 `ARCHITECTURE.md`

## 当前 UI 命名约定（重要）

- 侧边栏 / 首页入口：`Facturación`
- 进入 POS 后的页面标题：`Detal`
- POS 顶部批发入口按钮：`Mayor`
- 客户类型可见值：`Normal`（内部 `Regular`）/ `Mayorista`；`Especial/Taller` 仅历史后端兼容，新建/编辑 UI 不再出现；`Mayorista` 是数据和定价依赖的合法值，不要改成 `Mayor`
- 退出文案：`Salir de Detal`；批发退出：`¿Salir de Mayor?`
- 侧边栏系统入口：`Sistema`（原 `Respaldos`）。页签：`Empresa` / `Tasas BCV` / `Usuarios` / `Respaldos` / `Exportación` / `Hardware` / `Seguridad` / `Versión`（页签按权限过滤）。
- 用户账号管理是 `Sistema → Usuarios` 页签（原 `Personal`）。内部 key 仍是 `staff`、权限码仍是 `users:manage`、接口仍是 `/api/staff`，只改可见文案与页面结构。
- POS 小票默认走本地 `print-agent`（`print-agent/`，127.0.0.1:8899）；代理不可用时前端降级浏览器打印。
- `Nómina` 是独立侧边栏菜单（`payroll:view` / `payroll:manage`），只做工资台账与 A4 工资单，不写 `Expense`、不进关账；员工档案字段与工资彻底分开。

## 维护约定

- 改代码动到迁移 head、时区口径、授权、插件注册、路由、数据脚本参数、UI 命名或弹层交互 → 同一次提交里更新对应文档。
- 文档只写“当前结论 + 核对日期”；推导过程留在 commit message。
- 历史文档（`LOG.md`、`PROJECT_HANDOFF_2026-11-20.md`、`reports/` 下报告）不重写事实，只追加说明或在顶部标注“历史快照”；其中的版本号/迁移数按当时记录保留，不代表当前状态。
