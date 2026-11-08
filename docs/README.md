# TOS ERP 文档中心

欢迎来到 TOS ERP 的开发文档。为了保持清晰，文档已按模块分类：

## 🏗️ 架构与设计 (architecture/)
- [系统架构设计](architecture/architecture.md) - 整体技术栈、模块划分、数据流。
- [深度架构分析](architecture/architecture-analysis.md) - 核心业务逻辑与技术选型细节。
- [时区策略 (TIMEZONE)](architecture/timezone-policy.md) - 日期/时间字段的时区口径与避坑指南（**改日期相关代码前必读**）。

## 🚀 开发与部署指南 (guides/)
- [新手入门指南 (ONBOARDING)](guides/ONBOARDING.md) - 环境配置、依赖安装、快速启动。
- [打印代理交付说明](guides/print-agent-delivery.md) - 打印服务与桌面端交互逻辑。
- [提交工作流 (COMMIT)](guides/commit-workflow.md) - 改完代码怎么提交、什么时候必须等 CI（**日常开发必读**）。

## 📝 历史记录与日志 (history/)
- [开发日志 (DEVLOG)](history/DEVLOG.md) - 每一天的开发进度与踩坑记录（**最新记录请写在最上方**）。
- [版本更新说明 (CHANGELOG)](history/CHANGELOG.md) - 发布版本的变更历史。
- [数据库迁移历史](history/migration-history.md) - Alembic 迁移与数据结构演变。

## 📋 开发计划与测试 (plans/)
- [国际化改造计划 (i18n)](plans/i18n-overhaul-plan.md) - 多语言支持方案。
- [端到端测试基线 (E2E)](plans/e2e-baseline.md) - 测试覆盖范围与基准用例。

## 📋 商业化与架构规划
- [商业化交付与架构规划](./plans/business-and-architecture-plan.md)
