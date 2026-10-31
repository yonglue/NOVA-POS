
---

## 八、执行日志（2026-10-30 完成）

### 已完成批次总账

| 批 | commit | 文件数 | 处理处数 | 关键修复 |
|---|---|---|---|---|
| 批 1 | `a63a6cd` | 8 | 17 | 修 `pos.processingBtn` P0 + `t.pos.keyBack === '返回'` 反模式 |
| 批 1 修复 | `d4a1980` | 1 | 1 | 修孤立 `v-else`（v-if 删除后遗留） |
| 批 1 修复 | `a933ecf` | 2 | 4 | 删 zh 块重复 4 行 + 记录 mobile flaky |
| 批 2 | `610e87a` | 4 | 9 | 6 个 common key + TrendChart 兜底 |
| 批 3 主体 | `7fee34d` | 4 | 13 | 修 2 运算符优先级 bug（`client.store_name` / `selectedPart.category`） |
| 批 3.5 | `267d69d` | 2 | 24 | 修 `MobileScannerModal.isZh` P0 |
| 批 4.1 | `2cd4206` | 3 | 21 | 修 2 两语缺 en + 1 嵌套三元式 |
| 批 4.2 | `63dafe4` | 1 | 14 | 修 `InventoryAuditView.t` P0 + 2 处保护点 |
| 批 5 | `bd51e0b` | 3 | 26 | 修 3 两语缺 en + 1 处保护点 |
| 批 6.1 | `8b5a506` | 4 | 29 | 修 4 两语缺 en + actionLabelMap 保护 |
| **批 6.2** | **待提交** | **1** | **9** | 语言选项 UX 保护 |

**总计**：31 文件改动 · ~167 处处理 · 约 22 个 commit

### 修复的 bug 总表（15 个真 bug）

| 类型 | 数量 | 位置 |
|---|---|---|
| **P0（运行时错误）** | **3** | `pos.processingBtn` 缺 key / `MobileScannerModal.isZh` 未定义 / `InventoryAuditView.t` 未定义 |
| **运算符优先级** | 3 | `client.store_name \|\|` ×2 / `selectedPart.category \|\|` |
| **嵌套三元式** | 1 | `tExt.uncategorized` |
| **两语缺 en** | **8** | `exportSuccess` / `statementFailed` / `L70` / `L416` / `L529` / `QuotationView` ×3 / `L794` / `L796` / `L1025` |

### 绝对保护点（4 处，保持原样 + 注释）

1. `InventoryAuditView.vue:452` — `'库存盘点调整'` 数据库过滤词
2. `InventoryAuditView.vue:432` — 文件名前缀（用户搜索习惯）
3. `PosView.vue:1612` — `'信用额度'/'Límite'` 后端错误匹配（PIN 授权触发条件）
4. `GastosView.vue:336-341` — 类别枚举 key（历史 CSV 兼容）
5. `AuditLogsView.vue:252-263` — `actionLabelMap` 三语映射（合法设计）
6. `App.vue:58` — 语言选项 `中文`（UX 惯例：本语言文字）

### 已确认的"暂时不修"清单

- **三元式 `isZh ? '中' : isEs ? '西' : '英'`**：功能上已三语，只是代码风格。`useI18n.js` 之外散落在 20+ 组件，统一改造留 Phase 3。
- **注释/console 里的中文**：开发者日志，最终用户看不到。
- **后端 docstring**：不影响 UI。

### 2026-10-30 教训

1. **`append_tExt` 必须补末尾 key 逗号**：批 6.1 第一版漏了，导致 4 个文件语法错。后续所有批量插入脚本必须：
   - 检查插入点前一个非空字符是否为逗号
   - 插入后立即 `node --check` 单文件验证
   - 失败立即回滚单文件
2. **锚点必须唯一**：批 1 用 `date:` 做锚点（不唯一，触发 zh 块重复插入）
3. **`v-if/v-else` 必须成对替换**：批 1 `PosPaymentPanel` 只改 v-if 行导致孤立 v-else
4. **`placeholder="xxx"` 锚点不适用**：`BaseSearchInput` 用 attribute，不是标签。要用 `placeholder="..."` 而非 `<input placeholder="...">` 做锚点

---

## 九、Phase 2-5 执行日志补录（2026-10-30 至 2026-10-31）

### Phase 2（后端 i18n，4 commit）
| 子阶段 | commit | 处数 | 内容 |
|---|---|---|---|
| 2.1 | bd6b239 | — | i18n.py + ContextVar + 中间件 + api.js Accept-Language |
| 2.2a | 80f76f0 | 25 | pos.py 全流程 |
| 2.2b | 1a5b357 | 13 | deps.py + auth.py |
| 2.3 | 7ed7c45 | 38 | transactions + PO + quotations |
| 2.4 | ad23eb1 | 43 | exports + backup + clients + parts + fx.py 根治 |

### Phase 5（日期，2 commit）
| 子阶段 | commit | 处数 | 内容 |
|---|---|---|---|
| 5.1 | 5275e5f | 12 | utils/date.js + toLocaleString 替换 |
| 5.2 | 7f83cbf | 9 | input:lang 补齐 |

### Phase 4（行业中立化，2 commit）
| 子阶段 | commit | 处数 | 内容 |
|---|---|---|---|
| 4.1 | 12d0df5 | 30 | 配件→商品 全站术语替换 |
| 4.2 | 871aebf | 6 | 英文/西语 Repuesto/Part 精修 |

### 最终验证
- **29/29 E2E 全绿**（25 桌面 + 4 mobile/offline）
- 完整请求链路三语闭环验证
- 零功能回归
