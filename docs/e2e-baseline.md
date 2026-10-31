# E2E Baseline Failures（大段 1 结束时记录）

记录时间：2026-10-27（大段 1 插件骨架完成后）
后端：9 passed / 0 failed
E2E：12 passed / 3 failed

## 失败清单（前端 selector 漂移，非逻辑 bug）

1. `app-smoke.spec.js:34` — 侧边栏激活态
   - 断言: `toHaveClass(/bg-blue-600/)`
   - 实际: `bg-blue-50/80 text-blue-700`
   - 原因: Tailwind 配色升级为深色模式友好
   - 修法（大段 4 一并处理）: 改测试为 `/bg-blue-(50\/80|600)/`

2. `pos-quote.spec.js:35` — 结账后购物车为空文案
   - 断言: `/购物车为空|Carrito vacío|Cart is empty/`
   - 原因: UI 文案或结构变化
   - 修法（大段 4 一并处理）: 重写 PosCart 空状态组件时同步 selector

3. `pos-quote.spec.js:76` — 历史补打弹窗
   - 现象: 45s 超时
   - 疑似: print-agent 未在测试环境启动 / PosHistoryModal selector 漂移
   - 修法（大段 4 一并处理）: E2E fixture 里启动 print-agent，或改 selector

## 不在本次修复的原因

大段 4/5 会重写前端路由、组件、selector，现在修会被推翻。


---

## 已知框架陷阱（FastAPI 0.143.0）

- `app.include_router(...)` 不再平铺子路由到 `app.routes`，而是包成 `_IncludedRouter`。
- 检查 app 路由存在性请用 `app.openapi()["paths"]`，不要遍历 `app.routes`。
- 所有"路由数量 / 路径存在性"的新测试已按此约定编写，见 `tests/test_wallet_api.py`。

## 待清理的技术债（不阻塞当前阶段）

- `staff.py` 有 Duplicate Operation ID 警告，疑似路由被注册两次或函数命名冲突
- `AUTO_CREATE_TABLES=1` 会掩盖 Alembic 问题（大段 2 已改用 autogenerate 绕过）
- E2E 3 项 selector 漂移（见上文）

---

## Flaky 记录

### procurement-receive.spec.js（2026-10-27 观察到 1 次偶发失败）

- **现象**：全量跑（29 tests）时 `procurement-receive.spec.js::创建采购单并收货入库` 偶发 45s 超时；单跑 `1 passed (1.5s)` 稳定通过
- **不是业务 bug**：单跑 100% 通过，说明代码逻辑正常
- **可能原因**：测试顺序污染（前面的 spec 留下的 DB 状态 / 资源占用 / vite 热重载残留）
- **缓解**：`playwright.config.js` `retries: 0 → 1`（两次都失败才算真失败，正常全量时长不变）
- **根治方向**（未来）：
  - 检查 `procurement-receive.spec.js` 是否需要 `test.describe.serial` 内的状态隔离
  - 检查 `global-setup.js` 的 admin login 是否污染了后续测试的 session
  - 或加 `beforeEach` 清理采购单/流水

### 全量时长基线

- 29 tests / 1 worker：**~1.0m**（正常）/ **~1.8m**（含 1 次重试）
- 加 retries 后如果全量变成 1.8m，说明这次触发了重试，需要看具体哪个 test 重试了


---

## Flaky 记录：mobile-app.spec.js（2026-10-30 观察到）

### 现象
- **全量跑**：卡在第 10 个测试 `mobile-app.spec.js::底部 5 个 Tab 切换与深色模式`，>60s 超时
- **单独跑**：`2 passed (6.3s)` 稳定通过
- **不是业务 bug**：单跑 100% 通过

### 根因（三层叠加）
1. **vite 按需编译**：前 9 个 desktop 测试只编译 PC 组件；第 10 个测试首次切到 iPhone 视口，vite 冷启动编译 `MobileLayout.vue` + 8 个 mobile 子组件，5–15s 代价恰好落在 `beforeEach` 的 10s 超时内
2. **Playwright context 重建**：`isMobile: true / hasTouch: true` 必须通过 `test.use` 设在新 context，前 9 个 context 全销毁，第 10 个测试首屏全部资源重新加载
3. **login() 里 page.reload()**：reload 会阻塞到 vite 编译完成，与 `expect(nav).toBeVisible({timeout:10000})` 双重挤压超时

### 缓解（当前采用）
- 全量跑加 `--retries=2`：第 10 个测试第一次超时后，mobile chunk 已编译进内存，重试必秒过
- 结果预期：`29 passed` 或 `27 passed (2 flaky)`

### 根治方向（待专项处理，非 i18n 范畴）
- `playwright.config.js` 拆 `projects`：desktop（前 9 spec）+ mobile（mobile-app、mobile-* 单独 project），避免 context 重建
- 或 `mobile-app.spec.js` 的 `beforeEach` 改用 `waitForLoadState('networkidle')` 替代固定 timeout
- 或 `vite.config.js` 关闭 `server.hmr`，减少编译碎片化

---

## Flaky 记录：pos-offline + pos-quote（2026-10-30 观察到）

### 现象（与 mobile-app flaky 同源）
- **全量跑**：多次在不同位置卡住超时
  - 第一次：`[10/29] mobile-app` 卡
  - 第二次：`[21/29] pos-offline::断网结账` 卡
  - 第三次：`[20/25] pos-quote::历史补打` 卡（排除 mobile + pos-offline 后）
- **单跑**：全部通过
  - `mobile-app.spec.js` → 2 passed (6.3s)
  - `pos-offline.spec.js` → 2 passed (8.3s)
  - `pos-quote.spec.js` → 2 passed (11.1s)

### 根因（统一）
**vite 按需编译 + 测试顺序污染**：
- 每个 spec 首次触发某类组件加载（mobile 布局、断网拦截、历史弹窗）
- vite 需 5-15s 冷编译该 chunk
- 落在 `beforeEach` 超时（10s）内 → 首测超时

### 缓解（当前采用）
- 全量跑加 `--retries=2`：首跑超时后 vite 已缓存，重试必过
- 或按 spec 分组跑（`--grep-invert` 排除已知 flaky）

### 根治方向（独立技术债，非 i18n 范畴）
1. `playwright.config.js` 拆 `projects`：
   - `desktop-project`：全量 desktop spec
   - `mobile-project`：`mobile-*.spec.js`
   - 项目间独立 context，避免 viewport 切换触发首编
2. 或 `webServer.command` 改为 `npm run preview`（生产构建 + 静态 server，无按需编译）
3. 或 `mobile-app.spec.js` 的 `beforeEach` 用 `waitForLoadState('networkidle')` + `timeout: 30000`（容忍冷启动）

### 累计 flaky 清单（截至 2026-10-30）
| Spec | 观察日期 | 状态 |
|---|---|---|
| procurement-receive | 2026-10-27 | 已修（`retries: 1` 缓解） |
| mobile-app | 2026-10-30 | 已记录 |
| pos-offline | 2026-10-30 | 已记录 |
| pos-quote（历史补打） | 2026-10-30 | 已记录 |
