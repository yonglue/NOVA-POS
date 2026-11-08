# 提交工作流（Commit Workflow）

改完代码，怎么提交才不把项目搞坏？按改动类型分三种情况。

一句话：本地先跑 pytest（13 秒），绿了再提交。CI 是最后一道，不是第一道。

## 一、三种改动，三种流程

| 你改了什么 | 本地要做 | 推送后 |
|---|---|---|
| 普通代码（页面、接口逻辑、组件） | pytest -q | 想起来查一眼即可 |
| 数据库字段（app/models.py） | pytest + alembic upgrade head + alembic check | 必须等 CI 绿 |
| 钱的逻辑 / 日期时区 / 接口格式 | pytest | 必须等 CI + E2E 都绿 |

## 二、日常改动（最常走）

1. 改完代码后，本地验证：cd ~/tos-erp && pytest -q（13 秒，全绿才继续）
2. 如果改了前端，再跑：cd frontend && npm run build
3. 提交：git add <改动的文件> && git commit -m "type(scope): 说明"
4. 推送：git push origin main
5. 想起来查一次：gh run list -R yonglue/TOS-ERP --limit 2

type 用这几个：fix（修 bug）、feat（新功能）、refactor（重构）、test（测试）、docs（文档）、chore（杂项）。

## 三、改了数据库字段（最容易翻车）

改了 app/models.py 里的字段后，必须写迁移文件。不写的话，CI 会在 alembic check 那步红——因为代码说「有这一列」，数据库里没有。

1. 生成骨架：alembic revision -m "add xxx_column to yyy_table"
2. 编辑生成的 alembic/versions/xxxx_*.py，写 upgrade() 和 downgrade()
   ⚠️ 参照 e2b8f1c3a9d7 的写法：用 sa.inspect 先探针，保证 SQLite 和 PostgreSQL 都能跑
3. 本地验证：alembic upgrade head && alembic check（必须输出 No new upgrade operations detected.）
4. pytest -q
5. 推送后必须等 CI 绿

三条铁律（详见 docs/history/migration-history.md）：
- 不改历史迁移文件的 revision / down_revision
- 不在 head 之前插入迁移，只在末尾追加
- alembic check 必须干净

## 四、改了钱的逻辑 / 日期时区 / 接口格式

这几类错了是真损失，必须等 CI + E2E 都绿：

| 文件 | 为什么 | 等什么 |
|---|---|---|
| pos.py / pos_checkout.py / client_repayment.py | 钱算错 | CI + E2E |
| 日期/时间字段（见 docs/architecture/timezone-policy.md） | 时区链 | CI + E2E |
| POST /api/parts 这类接口格式 | 前后端联动 | CI + E2E |
| .github/workflows/* | CI 自身 | CI + E2E |

推送后：git push origin main && gh run watch

## 五、什么时候不用等 CI

| 改动 | 理由 |
|---|---|
| 纯文档（docs/、*.md） | 不影响运行时 |
| 纯样式（Tailwind class） | build 过了基本对，E2E 验不了视觉 |
| 注释、格式化 | 同上 |

推完还是查一眼——用事实确认，别凭感觉。

## 六、CI 红了怎么办

1. 看哪一步挂了：gh run view <run_id> -R yonglue/TOS-ERP --json jobs
2. 拉失败日志：gh run view <run_id> -R yonglue/TOS-ERP --log-failed 2>&1 | grep -E "FAILED|Error|assert" | head -20
3. 本地复现：pytest tests/test_xxx.py -v

三种典型红：
- pytest 挂 → 本地也能复现，改代码
- alembic check 挂 → 改了模型没写迁移，按第三节写
- Run Playwright 挂 → 先重跑一次看是不是 flaky；再判断真回归

## 七、当前模式与代价

现在是直接 push main，没有 PR 流程。

优点：快，一个人开发不折腾。
代价：CI 红了 main 就是红的，没有隔离区；出问题只能 revert 或 hotfix。

什么时候该上 PR：有第二个人写代码时。现在这个规模直推 main 是合理的。

## 八、速查表

改代码 → pytest -q（13 秒）→ commit → push →
  ├─ 普通代码 → 想起来查一眼
  ├─ 改了 models.py → 写迁移 + 等 CI
  └─ 改了钱/时区/接口 → 等 CI + E2E
