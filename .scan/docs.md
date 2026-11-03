docs/plans/business-and-architecture-plan.md:1:# Tostiyk ERP 商业化交付与架构规划
docs/plans/business-and-architecture-plan.md:3:## 一、 软件授权与防破解（防白嫖）
docs/plans/business-and-architecture-plan.md:8:## 二、 跨平台打包与环境兼容（防报错）
docs/plans/business-and-architecture-plan.md:13:## 三、 局域网多终端架构（卖门店）
docs/plans/business-and-architecture-plan.md:19:## 四、 数据备份与增值服务（持续收钱）
docs/plans/business-and-architecture-plan.md:24:## 五、 软件更新与迭代（保命策略）
docs/plans/i18n-overhaul-plan.md:4:## 八、执行日志（2026-10-30 完成）
docs/plans/i18n-overhaul-plan.md:60:## 九、Phase 2-5 执行日志补录（2026-10-30 至 2026-10-31）
docs/plans/e2e-baseline.md:1:# E2E Baseline Failures（大段 1 结束时记录）
docs/plans/e2e-baseline.md:7:## 失败清单（前端 selector 漂移，非逻辑 bug）
docs/plans/e2e-baseline.md:25:## 不在本次修复的原因
docs/plans/e2e-baseline.md:32:## 已知框架陷阱（FastAPI 0.143.0）
docs/plans/e2e-baseline.md:38:## 待清理的技术债（不阻塞当前阶段）
docs/plans/e2e-baseline.md:46:## Flaky 记录
docs/plans/e2e-baseline.md:67:## Flaky 记录：mobile-app.spec.js（2026-10-30 观察到）
docs/plans/e2e-baseline.md:90:## Flaky 记录：pos-offline + pos-quote（2026-10-30 观察到）
docs/README.md:1:# Tostiyk ERP 文档中心
docs/README.md:5:## 🏗️ 架构与设计 (architecture/)
docs/README.md:9:## 🚀 开发与部署指南 (guides/)
docs/README.md:13:## 📝 历史记录与日志 (history/)
docs/README.md:18:## 📋 开发计划与测试 (plans/)
docs/README.md:22:## 📋 商业化与架构规划
docs/architecture/architecture-analysis.md:1:# TOSTIYK ERP 架构分析
docs/architecture/architecture-analysis.md:10:## 0. 阅读前说明
docs/architecture/architecture-analysis.md:25:## 1. 系统上下文
docs/architecture/architecture-analysis.md:53:## 2. 部署拓扑
docs/architecture/architecture-analysis.md:85:## 3. 分层架构
docs/architecture/architecture-analysis.md:132:## 4. 领域模型（ER 图）
docs/architecture/architecture-analysis.md:342:## 5. 核心业务流程
docs/architecture/architecture-analysis.md:533:## 6. 演进痕迹
docs/architecture/architecture-analysis.md:585:## 7. 待确认清单
docs/architecture/architecture-analysis.md:627:## 8. 清理后目录基线
docs/architecture/architecture-analysis.md:740:# Python
docs/architecture/architecture-analysis.md:747:# Node
docs/architecture/architecture-analysis.md:753:# 证书与密钥
docs/architecture/architecture-analysis.md:757:# 本地数据库/日志
docs/architecture/architecture-analysis.md:762:# 临时文件
docs/architecture/architecture-analysis.md:766:# 敏感文件
docs/architecture/architecture-analysis.md:773:# 运行时数据
docs/architecture/architecture-analysis.md:778:# macOS / IDE
docs/architecture/architecture.md:1:# Tostiyk ERP 架构文档
docs/architecture/architecture.md:9:## 0. TL;DR
docs/architecture/architecture.md:22:## 1. 架构拆分与设计：核心通用 + 行业插件
docs/architecture/architecture.md:65:## 2. 数据库 Schema 设计
docs/architecture/architecture.md:158:## 3. 离线同步方案
docs/architecture/architecture.md:220:## 4. 重构路线图
docs/architecture/architecture.md:255:## 5. 关键约束与教训
docs/architecture/architecture.md:296:## 6. 附录：文件索引
docs/architecture/architecture.md:321:## 7. 大段 6.2 追加（MobileLayout 插件化）
docs/architecture/architecture.md:348:## 8. print-agent 多税率拆分（配套大段 3.A）
docs/architecture/handover.md:177:## 三、2026-10-29 至 10-30：财务账龄分析（AR/AP）与跨组件业务闭环大重构
docs/architecture/handover.md:202:## 三、2026-10-30：全站 i18n 深度改造（9 批次 + 15 个 bug 修复）
docs/architecture/handover.md:254:## 四、2026-10-31：i18n + 多行业中立化 全站改造收工（21 commit · ~340 处）
docs/architecture/handover.md:295:## 五、2026-10-31：PageHeader 组件化与全站标题图标统一
docs/architecture/handover.md:363:## 六、2026-10-31：Phase A - Toast/Console 提示 emoji 前缀清理
docs/architecture/handover.md:399:## 七、2026-10-31：Phase B - 表格/标签/按钮字符串 emoji 前缀清理
docs/architecture/handover.md:424:## 八、2026-10-31：Phase C - 装饰性 emoji 替换为 Lucide 图标
docs/architecture/handover.md:461:## 九、2026-10-31：Phase D - 注释与 E2E 日志 emoji 清理
docs/architecture/handover.md:493:## 九、2026-10-31：Phase D + D.5 - 注释与 E2E 日志 emoji 清理
docs/architecture/handover.md:561:## 十、2026-10-31：供应商应付账单进阶 — 未付单据明细 + Dashboard 应付概览
docs/architecture/handover.md:616:## 十一、2026-10-31：付款后 FIFO 核销结果详细反馈
docs/architecture/handover.md:662:## 十二、2026-10-31：P0 弱口令状态澄清 + .gitignore 加固
docs/architecture/handover.md:683:## 十三、2026-10-31：PWA 版本感知 + 主动更新提示
docs/architecture/handover.md:727:## 十四、2026-10-31 凌晨大收官：12 个 commit 的全面进化
docs/architecture/handover.md:751:## 十、2026-10-31 晚：Phase 1d-e-fix4 - 纯硬编码中文与 Vue 语法盲区排查及教训总结
docs/architecture/handover.md:778:## 十、2026-10-31 晚：Phase 1d-e-fix4 - 纯硬编码中文与 Vue 语法盲区排查及教训总结
docs/architecture/handover.md:806:## 十五、2026-10-31：A1-A4 三档定价闭环（Taller / Mayorista）
docs/architecture/handover.md:844:## 十六、2026-10-31：B1-B3 商品条码闭环（生成 / 校验 / 扫码加购）
docs/architecture/handover.md:883:## 十七、2026-10-31：全站 UI 骨架大统一、多级定价/条码闭环、智能搜索落地与 GitHub 交付
docs/guides/ONBOARDING.md:1:# 🚀 TOSTIYK ERP 开发者接手与 AI 协作指南
docs/guides/ONBOARDING.md:6:## 1. 项目背景
docs/guides/ONBOARDING.md:11:## 2. 最近完成的史诗级重构
docs/guides/ONBOARDING.md:20:## 3. 核心开发铁律（敲黑板）
docs/guides/ONBOARDING.md:30:## 4. 发版发布流程（必读）
docs/guides/ONBOARDING.md:37:## 5. 下一步计划（待办）
docs/history/CHANGELOG.md:1:# 更新日志 (Changelog)
docs/history/CHANGELOG.md:7:## [Unreleased] - 待发布
docs/history/CHANGELOG.md:10:## [4.5.0] - 2026-10-30
docs/history/CHANGELOG.md:33:## [4.4.0] - 2026-10-26
docs/history/migration-history.md:1:# Alembic 迁移链历史与异常记录
docs/history/migration-history.md:3:## 迁移链现状（截至 2026-10-29）
docs/history/migration-history.md:9:## ⚠️ 异常记录：`2a213f4f4a7e` 原始迁移文件丢失（不可删除）
docs/history/migration-history.md:18:## 本次新增迁移：`cleanup_orphans_01`
docs/history/migration-history.md:26:## 维护原则
docs/history/migration-history.md:34:## 已完成（2026-10-29 迭代）
docs/history/migration-history.md:39:## 未规划功能（非技术债）
docs/history/migration-history.md:73:## 已知未完成（TODO）
docs/history/DEVLOG.md:1:# 📝 开发日志 (DEVLOG)
docs/history/DEVLOG.md:5:## 2026-11-01 (深夜) - 全站抽屉交互与视觉统一重构
