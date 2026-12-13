# 在 VS Code 继续 Copilot 审计

本文是 `docs/COPILOT_FULL_AUDIT.md` 的操作版：同样的审计口径，按“只读审计 → 分诊 → 最小补丁 → 回归”的顺序执行。

## 1. 打开工程

1. VS Code 打开 `/Users/elias/NOVA-POS`（必须打开仓库根目录，不要只打开 `app/` 或 `frontend/`）。
2. 信任工作区；确认左下角已登录 GitHub Copilot。
3. Copilot Chat 里先确认当前是 **Ask（只读）**，不要一上来用 Agent 自动改文件。

## 2. 第一轮：全量只读审计

在 Copilot Chat 输入：

```text
#codebase #file:docs/COPILOT_FULL_AUDIT.md
按文档第 9 节主提示词执行一次只读审计。
硬约束：
- 不要修改任何文件，不要执行数据库迁移、不要启动/停止服务。
- 每个问题必须给出 文件:行号、触发条件、实际结果、期望结果、影响面、最小修复、回归测试。
- 按 P0/P1/P2/P3 分组；没有证据的猜测单独放在“不确定项”，不要混进问题清单。
- 不要复述 .env、密钥、密码值。
```

如果 Copilot 开始输出泛泛而谈的建议，补一句：

```text
只保留能从当前代码直接证明的问题；每条给出可点击的文件路径和行号。
```

## 3. 第二轮：让它先给补丁计划

对确认要修的问题，继续用 Ask：

```text
针对 P1-4、P2-3、P2-4，先给最小补丁计划，不要改文件。
每个补丁列出：要改的文件、要加的测试、是否涉及迁移、回滚方式、可能影响的旧账号/旧客户端。
```

重点看它有没有：

- 把“安全提示”和“启动阻断”分开；
- 把幂等键放在同一个数据库事务里；
- 把 uploads 失败标成 `partial`，而不是继续报完整成功；
- 改 IGTF 时是否同时处理历史测试和前端展示。

## 4. 第三轮：一次只改一个模块

确认计划后，再切到 **Agent** 或手动应用补丁。建议按这个顺序，一次只做一个：

1. 权限/异常脱敏；
2. 严格模式启动自检；
3. 库存/盘点幂等；
4. 备份恢复部分成功；
5. IGTF；
6. 打印降级测试。

给 Copilot 的改码提示词：

```text
只修改我指定的模块，不要顺手重构其他文件。
先改后端与测试，再改前端；每改完一个模块停下来，列出 git diff --stat 和需要运行的测试命令。
不要改 .env、不要提交、不要执行 alembic upgrade。
```

## 5. 本地验证

在 VS Code 终端执行：

```bash
cd /Users/elias/NOVA-POS
.venv/bin/python -m pytest -q
cd frontend
npm run build
```

需要跑前端 E2E 时，先启动后端和前端，并设置管理员密码环境变量：

```bash
export PW_ADMIN_PASS='<本机管理员密码>'
npx playwright test e2e/pos-igtf.spec.js e2e/pos-print-fallback.spec.js
```

物理打印、税控机、扫码枪仍然要现场验收；浏览器预览和 mock WebSocket 不能替代真实硬件。

## 6. 审查补丁，不要直接信 Copilot

提交前至少检查：

- `git diff` 里有没有把 `.env`、密钥、备份文件、`dist/` 带进来；
- 新增迁移的 `down_revision` 是否和当前 head 对得上（`alembic heads` 只能有一个 head）；
- 新测试是否真的会在修复前失败；
- 前端是否把 `igtf_rate`、`request_id` 这类字段接上了，而不是只改后端；
- 异常响应是否仍然泄露 `str(e)` 或堆栈。

## 7. 下一轮审计怎么接着做

全量审计不要每天重跑。按模块用 `docs/COPILOT_FULL_AUDIT.md` 第 10 节的分模块提示词：

```text
#codebase 只审计 POS 结账与 IGTF：
- 服务端是否权威计算，客户端是否能任意改税；
- 支付拆分、找零、退款、历史订单是否同口径；
- 现有测试是否覆盖 3% 与 0% 两种场景。
只输出问题和证据，不改文件。
```

其他模块同理：权限与认证、库存与采购、客户 PII、前端 UI、数据库迁移与并发。

## 8. 不要把这几件事交给 Copilot 自动做

- 不要让它自动执行 `alembic upgrade`、恢复数据库、替换 `uploads/`；
- 不要让它读取或改写 `.env`、`keys/`、`backups/`；
- 不要在 Agent 模式下一次批准跨多个模块的大补丁；
- 不要让“测试通过”替代现场硬件验收。

## 9. 当前断点（2026-12-01，下次从这里继续）

- 代码基线：`b8a35e7`；审计文档同步 `38e4b37`；PR #17 已合入，merge commit `f67b7a2`。
- 基线：后端 `595 passed / 4 skipped`；前端 `npm run build` 通过；主 E2E `41 passed`；报表 E2E `7 passed`；`main` CI 三项全绿。P1 修复后后端全量 `596 passed / 4 skipped`，前端 build 通过。
- 本轮已完成：Copilot 审计有效项、POS 选客电话/RIF、客户 PII 与开票资料、离线 IndexedDB 隔离、Dashboard 已收口径、审计日志仅 `superadmin`、Caja 简化与 E2E 对齐。
- 已确认口径：
  1. 盘点：检测盘点期间的库存变更，冲突整批 409，要求重盘；
  2. CORS：只允许精确来源；
  3. 退款：Bs/卡/Pago 优先原订单 `bcv_rate` 快照，老订单无快照取当前但拒绝 stale；
  4. 备份：加密失败永远失败并删除明文；
  5. IGTF：只对 `cashUsd` 计 3%，银行卡/BS/移动支付不计；
  6. 审计日志：仅 `superadmin` 可见，其他角色前后端都隐藏。
- 未完成：物理打印/标签/扫码枪/Windows 安装包现场验收；HKA80 真票与 SENIAT 联调。
- 补充审计顺序：`10.6 数据层/迁移/并发` → `10.5 前端 UI/交互` → 税控/打印。不要重跑全量审计；先读 `docs/COPILOT_FULL_AUDIT.md` 第 7.1 节和 `docs/LOG.md` 最新条目。
- 补充审计静态结果已出：`docs/archive/AUDIT_10_5_10_6_FINDINGS.md`。三个 P1 已修复：Mock 小票标识、工资付款行锁+`request_id` 幂等、客户回款订单行锁。P2-1 审计日志已按“全量同事务”完成，提交 `45bff33`；92 个调用点迁移，审计失败业务回滚。P2/P3 收口提交 `4640ce1`：金额 4 位写入口径+对账脚本、工资期唯一约束、幂等键长度、迁移自包含、SQLite 外键默认开启、报表入口移除 `users:manage`。后端全量 `601 passed / 4 skipped`；主 E2E `41 passed`、报表 E2E `7 passed`，均用 `frontend/playwright.main-local.config.js` / `playwright.reportes.config.js` 的独立 SQLite 后端重跑。不要再重新全量审计。
