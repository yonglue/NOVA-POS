# 错误处理、迁移链修复、E2E 恢复与 PartsView 重构记录

**日期**: 2026-11-07
**执行人**: 前后端与架构组
**目标**: 闭环一轮从"422 报错看不懂"开始的系统性修复——错误可读性、迁移链健康、E2E 基础设施、契约收敛、巨型组件拆分。

## 一、起点：422 报错不可读

**现象**: 前端提交配件表单时偶发 422，界面只显示 `[object Object]`，无法定位是哪个字段。

**根因（与最初文档判断不同）**: 不是"漏了必填字段"，而是 **FastAPI/Pydantic v2 把空串报成 missing**——字段都在，是某个框的值是空串。文档里"先查缺哪些必填"的方向会把人带偏。

**修复**:
- `frontend/src/utils/api.js` 新增 `formatApiError` / `readApiError`：把 `detail[]` 数组渲染成 `field: msg`，非 JSON 响应（网关 502）兜底成 `HTTP <status>`。
- 全仓 **47 处** `err.detail` 拼接统一改用上述函数，`err.detail` 清零。
- 资金路径 **7 处** `print(f"err: {e}")` 改为 `logger.exception(...)`，保留 traceback。
- `PartsView` 提交前校验 `oem` / `name` 非空，用 `BaseInput` 的行内 `error` 位标红，不再等 422。
- 新增契约测试，把"空串 = missing"这条坑固化下来。

**顺带修的真 bug**: `PosView.vue` 结账错误路径上，422 时 `errMsg` 是数组，`errMsg.toLowerCase()` 会直接崩溃。

## 二、迁移链修复

**现象**: `alembic upgrade head` 在 SQLite 上第一步就挂。

**根因**:
1. `6d2af256b9e7` 用了 PG 专有的 `ADD COLUMN IF NOT EXISTS`；
2. `dda732b170ca` 是 autogenerate 产物，末尾把上一版刚建的 5 个索引又 drop 掉；
3. `24a553950624` / `39ae7a74192d` 全是 PG 语法；
4. `f1a2b3c4d5e6` 在历史库上无条件 `ADD COLUMN` -> duplicate column。

**修复**:
- 4 个迁移改为"先探针、再变更"：`sa.inspect` 检查列/索引是否存在，SQLite/PG 双通，可重复执行。
- 新增 `c9f3a1b7e2d4`（收敛版）：缺列补列、缺索引补索引。
- 新增 `e2b8f1c3a9d7`（SQLite 专用）：6 个 `VARCHAR -> DATETIME` 用 batch 重建；4 个外键真正建出来。
- 新增 `b5d9e3f7a1c8`：用倒推法回填 `inventorytransaction.balance_after`。
- 新增 `app/db_migrate.py`：历史库（`create_all` 建的、无 `alembic_version`）先 `stamp` 到 baseline，再增量升级。
- 新增 `app/db_migrate.assert_known_revision`：识别"版本号不在当前链里"，给出可操作路径而不是 Alembic 原始报错。
- 删除 `alembic/versions.bak/`（旧链 23 个文件），stub 坑归档到 README。

**验证**: 全新 SQLite / PG 双通、`alembic check` 干净、降级再升级往返、历史库 stamp 后升级、数据零丢失（重建 6 张表逐条比对）。

## 三、E2E 从长期红修到绿

**现象**: 连续 3 次 push 的 E2E 全红，每次失败都是同一批 Playwright 用例。

**根因**: **vite proxy 硬编码 `127.0.0.1:8000`，而 E2E CI 里后端起在 `8001`**。所有用例都在 `ECONNREFUSED 127.0.0.1:8000` 上挂掉——**和业务代码无关**。

**修复**: `frontend/vite.config.js` 改为 `BACKEND = process.env.PW_API_BASE || 'http://127.0.0.1:8000'`，本地开发默认仍是 8000，E2E 复用已有的 `PW_API_BASE=8001`。

**关键教训**: 这个端口错位让连续 3 次 E2E 红都被误判为"业务回归"（两次 `style(login)` + 一次 `err.detail`）。**修掉它之后，E2E 才真正成为有效反馈**。

**配套**: E2E 结束后加 `alembic check`，校验 E2E 写完数据后 schema 无漂移。

## 四、断裂类名清理

**现象**: 全仓 102 处 Tailwind 类名中间被插了空格（`bg-surface-raised /50`），导致 `/50` 被丢弃、只有前半段生效。

**修复**: 分 3 批（13 个小文件 34 处 / `PosView` 26 处 / `QuotationView` 42 处），每批 `git diff` 确认无误后 build + commit。

**注意**: 修复后这些类真正生效，**视觉会变**（从"不透明白底"变成"半透明底"）——这是修复的意义，但需要在页面确认效果符合预期。

## 五、`POST /api/parts` 契约收敛

**原状**: `create_part` / `update_part` 各写一遍 13 个 `Form(...)`，加一个字段要改 4 处；两处语义不一致。

**三步走**:
1. **收敛**: 新增 `PartCreate` / `PartUpdate` 两个 Pydantic 模型，端点改为 `Depends(part_create_form)`，前端/测试零改动。
2. **切 JSON**: 新增 `POST /api/parts/json`、`PUT /api/parts/{id}/json`、`POST /api/parts/{id}/images`；前端 `savePart` 切 JSON + 图片两步上传；旧 multipart 端点保留。
3. **删旧端点**: 旧 multipart 端点彻底移除，JSON 成为唯一入口；迁移旧测试 + 两个 E2E spec 的 fixture。

**顺带修的真 bug**: `update_part` 不传 `cost_price` 会覆盖成 `"0.00"`。`PartUpdate.cost_price: Optional[str] = None` 修正为"不传 = 保持原值"。

## 六、PartsView 拆分（1581 -> 1059 行）

按"一刀一块、每刀独立验证"的节奏，抽了 4 个组件：

| 组件 | 行数 | 接口 |
|---|---|---|
| `RestockSuggestions.vue` | 169 | 0 props / 2 emit |
| `PartLabelModal.vue` | 95 | `defineExpose({ open })` |
| `PartReadView.vue` | 268 | 1 prop / 1 emit |
| `PartEditForm.vue` | 137 | 3 props / 1 emit |

**保留在父组件的**: `savePart`、`closeDrawer`、`switchToEdit/Read`、`pendingAction`（未保存拦截）——它们是协调者，抽出去只会变成"8 个 props + 5 个 emit"或"换个文件名的巨无霸"。

**新增保护**: `frontend/e2e/parts-edit.spec.js`，覆盖"利润率联动售价 + 保存后回到 read 视图"这条跨组件链路。

**顺带清理**: 抽屉里悬空的 `<button>` 与空的底部操作栏（死代码）。

## 七、PosView 保持原样（有意决定）

PosView 2831 行、58 个 ref、19 个 computed、27 个函数。扫描了"客户快速搜索 Modal"作为候选切口，发现 `quoteClientId` / `quoteClientName` 各被引用 **23 次**，横跨购物车、定价、保存、打印。

**结论**: 拆出去会得到"父组件一堆胶水 + 子组件一堆 props"，比现在更难读。**等它因为改功能必须动的时候再处理，不为拆而拆。**

## 八、提交清单

style(tailwind): 修复 13 个组件 34 处断裂类名
style(tailwind): 修复 PosView 26 处断裂类名
style(tailwind): 修复 QuotationView 42 处断裂类名
ci(e2e): E2E 结束后校验 schema 无漂移
ci(test): 测试库改由 alembic 迁移建表（PG 路径）
chore(migrate): 删除旧迁移链 versions.bak，归档 stub 坑位说明到 README
fix(logging): 资金路径异常改用 logger.exception，保留 traceback
fix(frontend): 11 处 err.detail 拼接改用 readApiError
fix(frontend): 14 处 err.detail 拼接改用 readApiError/formatApiError
fix(frontend): SuppliersView/QuotationView 5 处 err.detail 改用 readApiError
fix(frontend): PosView 3 处错误体改用 formatApiError；修 422 数组致 .toLowerCase() 崩溃
fix(frontend): mobile 8 处 err.detail 改用 readApiError，全仓 err.detail 清零
refactor(parts): create/update 入参收敛到 PartCreate/PartUpdate 模型；修 update 不传 cost_price 被重置为 0
feat(parts): 新增 JSON 端点与图片端点，旧 multipart 端点保留（第 1/3 步）
feat(parts): 前端 savePart 切到 JSON 端点 + 图片两步上传（第 2/3 步）
refactor(parts): 删除旧 multipart 端点，JSON 端点成为唯一入口（第 3/3 步）
test(e2e): 两个 spec 的造商品 fixture 切到 /api/parts/json
refactor(parts): 抽出 RestockSuggestions 组件（PartsView 1581->1419 行）
refactor(parts): 抽出 PartLabelModal 组件（PartsView 1419->1384 行）
refactor(parts): 抽出 PartReadView 组件（PartsView 1384->1165 行）
refactor(parts): 抽出 PartEditForm 组件（PartsView 1165->1065 行）
test(e2e): 配件编辑抽屉 E2E（利润率联动售价 + 保存链路）
chore(parts): 清理抽屉里悬空的 <button> 与空的底部操作栏

## 九、核心教训

1. **"修错误提示"要先把出口修对**：47 处 `err.detail` 各写各的，先给公共函数再增量替换，比逐个修快且不会漏。
2. **迁移链的方言兼容要靠"先探针"**：`ADD COLUMN IF NOT EXISTS` 在 SQLite 上直接挂，改成 `sa.inspect` 检查 + 条件执行才双通。
3. **CI 长期红是最贵的债**：端口错位让 3 次 E2E 红都被误判为业务回归。**基础设施红了，业务反馈就是噪音**。
4. **契约收敛与切 JSON 分三步**：先收敛模型（零风险）-> 新旧端点并存（可回滚）-> 删旧端点（等 CI 绿）。一次到位会让出问题难以定位。
5. **拆组件要先验独立性**：`PartEditForm` 3 个 props 能拆；`PosView` 的客户 Modal 12 个依赖 23 次引用，硬拆只会更糟。**为拆而拆是反工程**。
6. **切片脚本要按内容不按行号，或先 dry-run 看边界**：本会话两次切错都是行号/字符串边界没对齐，靠 `git diff` + build 才发现。
