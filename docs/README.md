# 文档中心

最后核对：2026-11-21（逐条对照仓库代码、alembic 迁移目录与 git 状态）

| 文件 | 回答 |
|---|---|
| ../README.md | 技术栈、环境依赖、本地启动 |
| HANDBOOK.md | 怎么改代码不搞坏 |
| ARCHITECTURE.md | 为什么这么设计 |
| OPERATIONS.md | 怎么交付运维 |
| USER_GUIDE.md | 业务用户怎么开单、库存、采购、交班、报表 |
| DATA_TOOLS.md | 怎么清空数据库、注入标准/海量数据 |
| LOG.md | 发生过什么（只追加） |

## 单一事实源
- 技术栈 / 启动步骤 → 根 README.md
- 测试数字 → CI
- 数据一致性 / 踩坑 → HANDBOOK.md
- 架构决策（分层、时区、迁移、授权、字体、下线模块）→ ARCHITECTURE.md
- 交付清单 / 装机 / 运维 → OPERATIONS.md
- 业务用户操作 → USER_GUIDE.md
- 数据清空 / 注入 → DATA_TOOLS.md
- 版本 / 变更流水 → LOG.md
- 定价实现（代码层）→ frontend/src/utils/pricing.js（规则说明见 ARCHITECTURE.md）

## 旧文档
已归档到 ../.archive/docs-YYYYMMDD/

## 维护约定
- 改代码动到架构决策（迁移 head、时区口径、授权、插件注册方式）→ 同一次改动里更新 ARCHITECTURE.md
- 只写"结论 + 核对日期"，不写推导过程，推导留在 commit message
