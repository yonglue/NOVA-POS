# TOS ERP — Copilot 全量审计手册

> 适用版本：`4.12.x`（2026-12-07；最新补丁 4.12.2）
>
> 用途：把本文件作为 VS Code Copilot Chat 的上下文，让 Copilot 对 TOS ERP 做**全量代码审查、安全审计、业务一致性核对和回归测试建议**，而不是只做局部补全。
>
> 重要：本文件不包含任何真实密码、PIN、Token、`.env` 值或私钥。审计过程中也不要让 Copilot 读取或输出这些内容。

---

## 0. 在 VS Code 里怎么用

1. 用 VS Code 打开仓库根目录 `/Users/elias/NOVA-POS`。
2. 打开 Copilot Chat，把本文件加入上下文（`#file:docs/COPILOT_FULL_AUDIT.md`）。
3. 先粘贴第 9 节“主提示词”，让 Copilot 按模块输出完整审计报告。
4. 再按第 10 节的分模块提示词逐块深挖。
5. 要求 Copilot **先审查、后改代码**；不要让它在一次回答里全仓库重写。

推荐的工作方式：

- 第一轮：只输出问题清单和证据，不改代码。
- 第二轮：按 P0 → P1 → P2 顺序，一次只修一个模块。
- 第三轮：每修一个模块，补对应 pytest / build 验证。
- 最后一轮：用第 12 节验收清单复核。

---

## 1. 给 Copilot 的硬约束

Copilot 必须遵守：

- **只报可验证的问题**：每个结论必须有 `文件:行号`、触发条件、实际行为、期望行为。不能凭“看起来可能”下结论。
- **分级**：P0 数据/资金/权限/可启动性；P1 重要业务错误或安全弱点；P2 一般正确性/性能/UX；P3 代码质量。
- **不擅自改业务口径**：如果代码与测试冲突，先查 `docs/ARCHITECTURE.md`、`docs/HANDBOOK.md`、`docs/FINANCIAL_RULES.md`（如存在）和本文件，不能为了让测试变绿而改业务规则。
- **不输出秘密**：`.env`、`.jwt_secret`、`.backup_key`、`license.json`、私钥、Token、密码、PIN 一律脱敏。
- **不执行破坏性命令**：不跑 `db_data.py clear`、不跑生产迁移、不删表、不重置用户数据、不 `git push`。
- **可运行的最小验证**：允许 `pytest`、`npm run build`、`npm run ui:check`、只读 SQL、`/api/health`。需要数据库写入的验证必须先说明影响范围。
- **证据优先**：找不到证据就标记“待确认”，不要编造行号、接口或测试结果。

---

## 2. 项目骨架

### 2.1 技术栈

| 层 | 技术 | 关键事实 |
|---|---|---|
| 后端 | Python 3.12 + FastAPI + SQLModel + Pydantic | `app/main.py` 装配路由；`app/models.py` 单文件模型 |
| 数据库 | PostgreSQL 16（开发也兼容 SQLite） | SQL 必须跨方言；生产表结构由 Alembic 管理 |
| 迁移 | Alembic | 启动时自动检查迁移；不要依赖 `create_all` |
| 前端 | Vue 3 + Vite + Tailwind CSS v4 + reka-ui | `App.vue` 是单页 tab 外壳，`activeTab` 切换视图 |
| 图表 | ECharts | `TrendChart.vue`、Dashboard/Reports |
| 桌面端 | pywebview + PyInstaller | `TOSERP.spec`、`packaging/` |
| 打印 | 浏览器打印 + Print Agent | `print-agent/`、`app/services/printer.py` |
| 授权 | RSA-4096 PSS + 机器指纹 | `app/license/`、`keys/` 私钥不进包 |

### 2.2 目录与职责

```text
app/
  main.py            FastAPI 装配、CORS、启动检查、路由注册
  config.py          路径、默认凭据、严格模式、生产开关
  database.py        引擎、Session、依赖注入
  models.py          全部 SQLModel 表与枚举
  schemas.py         请求体模型
  deps.py            Actor、权限、PII/成本/利润门禁
  security.py        JWT、密码哈希、token_version
  i18n.py            后端错误文案
  routers/           按业务域拆分的 HTTP 入口
  services/          可复用业务能力
  fiscal/            税控终端、队列、文档、Mock/Real
  license/           机器指纹、授权校验、试用
  plugins/           行业插件声明

frontend/src/
  App.vue            页面外壳、tab 路由、全局状态、权限门禁
  components/        桌面端业务页与共享 UI
  components/pos/    POS 购物车、收款、扫码、客户选择
  components/ui/     AppButton、AppSegmented、BaseTable 等
  mobile/            移动端页面
  composables/       auth、permissions、pos cart、print、offline queue 等
  utils/             api、money、searchUtils、staffPermissions 等
  locales/           phrasebook 与 i18n
  plugins/registry.js 桌面/移动 tab 注册表

alembic/versions/    迁移
tests/               pytest 后端测试
scripts/             开发、数据、License、Windows 构建
deploy/              Windows 安装器、NSSM、PG 脚本
docs/                项目文档
print-agent/         Print Agent
```

### 2.3 主要后端模块

| 域 | 路由/服务 | 审计重点 |
|---|---|---|
| 鉴权/员工 | `app/routers/auth.py` | 登录限流、JWT token_version、reset PIN、员工越权授予 |
| 权限 | `app/deps.py` | `super_admin/admin` 旁路、PII、成本/利润门禁 |
| 商品 | `parts.py`、`categories.py`、`units.py`、`services/search.py` | 搜索字段一致性、条码、重复、成本可见性 |
| 库存 | `inventory.py`、`transactions.py`、`services/inventory` | 负库存、FIFO、批量变动、盘点幂等 |
| POS | `pos.py`、`services/pos_checkout.py` | 金额、折扣、支付拆分、欠款、找零、退款、班结 |
| 客户 | `clients.py`、`services/client_repayment.py`、`aging.py` | PII 裁剪、lookup、开票资料、对账单、IDOR |
| 采购 | `purchase_orders.py`、`services/purchase_receive.py` | 收货、成本、多级价、应付 |
| 报价 | `quotations.py`、`services/doc_pdf.py` | 下载归属、转单、PDF/图片 |
| 财务/报表 | `reports.py`、`report_center.py`、`report_exports.py`、`financial_export.py` | 收入/成本/毛利口径、日期范围、权限 |
| 工资 | `payroll.py`、`services/payroll_*` | 参数版本、期间、社保/税前税后、重复发放 |
| 税控 | `fiscal.py`、`fiscal/service.py` | 真机/模拟、队列归属、补开票、SENIAT 序列 |
| 审计 | `audit_logs.py`、`exports.py` | **仅 super_admin**、导出同门禁 |
| 备份/恢复 | `backup.py`、`services/backup*` | 加密、路径穿越、恢复回滚 |
| 系统/设置 | `settings.py`、`system.py`、`license.py`、`printer.py` | 汇率、License、打印 Agent、只读期 |

---

## 3. 核心业务口径（不能改错）

审计时先确认代码是否仍满足这些不变量：

### 3.1 金额与币种

- 订单/商品金额以 **USD 基准**存储；Bs 仅展示和支付折算。
- BCV 汇率来自系统设置/服务；汇率缺失时收银应被阻止，不能用 0 或猜测汇率。
- 美元/玻利瓦尔混付必须按同一汇率折算；IGTF 只对境外/外币支付部分计算（以现有代码口径为准）。
- `formatMoney` 是展示；服务端 `Decimal`/分单位才是结算真源。
- 支付拆分：现金/卡/Pago Móvil 的合计必须等于应收；超出部分只有在现金覆盖时才能找零。
- `Falta` 为欠款时必须红色；`Vuelto` 为正时必须绿色/可用。
- 收款面板总额超长时必须自适应缩小，不能穿出左栏。

### 3.2 折扣、价格层级

- 零售/DETAL、批发/MAYOR、特殊/ESPECIAL 三档价格；缺档回退到零售（以代码为准）。
- 客户折扣、临时折扣、手工改价必须有权限和审计；不能前端改价后端照单全收。
- 毛利率统一按 **成本加成**：`(售价 - 成本) / 成本`，不是销售毛利率。
- 成本缺失时不能显示伪造毛利；应显示“成本不完整/不可计算”。

### 3.3 库存

- 库存变动必须写 `InventoryTransaction`，并保留 `balance_after`。
- 销售扣库存、退款回库存、采购入库、盘点调整、批量出入库必须走服务层，不允许路由里手改数量。
- 并发下不能出现负库存（除非业务明确允许）；重复请求要幂等。
- 批量调价、批量出入库必须保留原业务口径，不能与 POS 销售逻辑混用。

### 3.4 POS / Cierre

- Detal 与 Mayor 共用同一套收款面板；模式差异只在价格/入口。
- 关账（Cierre）必须能按日期筛选已关闭班次；起止日期包含当天；结束日期不能早于开始。
- 退款必须有 `pos:refund`，并且仍保留管理员密码红线。
- 销售历史默认只给本人；`sales:history_all` 才看全店。
- 挂单/取单、价格审批、离线队列都必须有测试。

### 3.5 客户与 PII

- 无 `clients:pii` 时：`phone/address/rif_or_cedula/notes` 一律不下发。
- `search_words` 永不下发。
- POS 选客走最小 `lookup`；开票只取 `invoice-profile` 的 RIF/名称。
- 客户导出必须 `clients:pii`。
- 客户对账单/账龄/未结清订单必须限定权限与客户归属，不能按 ID 越权。

### 3.6 税控

- `driver_key` 决定 Mock/Real/无终端；未知终端不能确认开真票。
- 真机必须额外确认；队列与文档默认按 `Order.operator` 收口。
- 文档重试/补开票必须校验订单归属；不能按单号猜 PDF。
- fiscal 失败不能静默当成功；要有明确状态和审计。

---

## 4. 权限与安全边界

### 4.1 账号模型

| 账号 | 存储 | 角色 | 说明 |
|---|---|---|---|
| 管理员 | `AdminUser` | `super_admin` / `admin` | 两角色都旁路业务权限；**审计只认 `super_admin`** |
| 员工 | `StaffUser` | `staff/cashier/warehouse/manager/accountant` | 权限来自 `permissions_json` |
| 员工档案 | `Employee` | — | HR 真源；`StaffUser` 旧字段只做兼容 |

关键规则：

- `get_current_actor` 实时查库，不信任 Token 里的 role。
- `token_version` 变更后旧 Token 立刻 401。
- `has_permission`：`super_admin` / `admin` / `*` 直接通过。
- `require_admin`：`super_admin` 或 `admin`。
- `require_super_admin`：只允许 `super_admin`；已用于 `/api/audit-logs` 和 `/api/export/audit-logs`。
- `audit:view` 已从前端权限颗粒移除；即使旧账号还带着它，也不能读审计。
- `clients:manage` 通过 `PERMISSION_IMPLICATIONS` 隐含 `clients:pii`。
- 前端权限只做体验；服务端必须继续以 DB 为准。

### 4.2 高风险接口清单

审计时必须逐个检查：

- `/api/auth/login`、`/api/auth/reset-admin`、`/api/auth/password`、`/api/auth/setup`
- `/api/staff`、`/api/staff/{id}`、`/api/employees/*`
- `/api/pos/orders*`、`/api/pos/orders/{id}/refund`、`/api/pos/shift-records`
- `/api/clients*`、`/api/clients/{id}/invoice-profile`、`/api/clients/lookup`
- `/api/export/*`、`/api/report-exports/*`、`/api/reports/*`
- `/api/fiscal/*`、`/api/quotations/download/*`
- `/api/backup/*`、`/api/system/*`、`/api/settings/*`、`/api/license/*`
- `/api/printer/*`、`/api/parts/{id}/images`

### 4.3 安全审计清单

- 认证：弱密码、默认密码、登录限流、reset PIN 限流、Token 过期、token_version、CORS。
- 授权：IDOR、按 ID 枚举、前端隐藏但后端放行、导出与页面门禁不一致。
- 数据：PII 裁剪、客户导出、销售历史范围、fiscal 文档归属。
- 输入：上传类型/大小/路径穿越、CSV/Excel 注入、SQL 拼接、XSS、SSRF。
- 文件：备份下载/恢复、图片路径、Print Agent 回连、License 私钥。
- 并发：重复提交、重复退款、重复关账、库存负数、工资重复发放。
- 秘密：`.env`、`.jwt_secret`、`.backup_key`、`license.json`、Token 不得进日志/响应/Git。

---

## 5. 前端与 UI 事实

### 5.1 设计系统

- 统一按钮：`AppButton`；尺寸 `xs/sm/md/lg/xl`，其中 `xl` 为 48px 高、`text-base sm:text-lg`，用于收银确认。
- 页面级 tab：统一走 `AppSegmented`，尺寸 `sm 32 / md 36 / lg 44`；不要再造第二套页面 tab。
- 侧栏展开宽 `240px`，菜单行高约 40px；顶部 tab 与侧栏已放大一轮。
- 全局颜色/圆角/边框走 `line`、`surface`、`surface-raised`、`accent` 等 token。
- 金额、日期、数量必须走 `utils/money` 与统一格式化，不在组件里散落 `toFixed`。
- 面向用户的文案走 `$tv()` / `phrasebook`；新增文案必须补中/英译。
- 页面必须支持边缘回弹橡皮筋；移动端键盘弹起时底部 Tab 不能被顶起。

### 5.2 本轮已改的组件

| 组件 | 事实 |
|---|---|
| `components/pos/PosPaymentPanel.vue` | `Total a cobrar` 根据容器宽度自动缩字号；`Cobrar` 按钮用 `size="xl"`；`Falta` 欠款红色 |
| `components/parts/PartLabelModal.vue` | 竖版标签预设 `30×50 / 40×60 / 50×70`；默认 `40×60`；80mm 热敏单张居中；A4 按预设自动排格；无条码时名称铺满标签 |
| `components/ui/AppButton.vue` | 新增 `xl` 尺寸 |
| `components/ui/BarcodeSvg.vue` | SVG 最大宽度限制，避免条码溢出 |
| `components/Sidebar.vue`、`App.vue` | Auditoría 只对 `super_admin` 显示 |
| `components/UsersView.vue`、`utils/staffPermissions.js` | 移除 `audit:view` 权限颗粒与 manager 模板 |

### 5.3 搜索一致性

- 商品核心搜索字段：`legacy_code / name / brand / cross_references / barcode`。
- 带上下文搜索额外：`category / bin_location`。
- 已接入：库存商品页、全局搜索、POS 扫码、POS 行内搜索、批量调价。
- 批量出入库/盘点仍走服务端 `/api/parts/search` 的前缀+排序搜索；不要强行改成 POS 销售搜索。

---

## 6. 测试与运行

### 6.1 本地命令

```bash
# 后端
cd /Users/elias/NOVA-POS
.venv/bin/python -m pytest
.venv/bin/python -m pytest tests/test_pos_history_scope.py -q

# 前端
cd /Users/elias/NOVA-POS/frontend
npm run build
npm run ui:check
```

- 后端端口 `8000`，前端 `5173`。
- 当前基线：后端 `721 passed / 4 skipped`；前端 build、`ui:check` 通过；主 E2E `75 passed`、报表 E2E `7 passed`。
- 不要依赖 `npm run dev` 的热更新做验收；关键 UI 变更要重新 build 或强制刷新。

### 6.2 推荐新增回归

- 收款总额：大额 USD/Bs 在 1440/1024/900 宽度不溢出；切换币种后仍自适应。
- 收款按钮：`xl` 尺寸与可点击状态不变。
- 标签：三种预设的热敏/A4 页数与排版；有条码/无条码；长名称；USD/Bs/BOTH。
- 审计：`super_admin` 200；`admin`/manager/旧 `audit:view` 全部 403。
- 重置：指定 `username` + `new_password` 可重置 superadmin；错误 PIN 403；短密码 400。
- Cierre：日期范围、结束日期含当天、起止倒置、非法格式。

---

## 7. 最近变更（必须纳入回归）

- 价格标签改为竖版预设；默认 `40×60`，热敏页 `80×60`，A4 `4×4`；无条码时名称居中铺满。
- `PosPaymentPanel` 总额自动缩字号；`Cobrar` 按钮 `xl`。
- `superadmin` 账号已在本机创建；`admin` 已降为 `admin`；审计前端和后端都只认 `super_admin`。
- `/api/auth/reset-admin` 支持可选 `username` 与 `new_password`；忘记密码可用安全 PIN 重置指定管理员。
- 主安全 PIN 在本机 `.env` 的 `TK_MASTER_PIN` 中维护；**不要把值写进仓库或文档**。
- IGTF 改为服务端权威计算：`TK_IGTF_RATE` 默认 `0.03`，只对 `cashUsd`（外币现金）部分计 3%，Bs/卡/移动支付不计；且只有 `document_kind=FISCAL_INVOICE` 才算，Detal/Mayor 内部销售恒为 0；客户端传的 `igtf_amount` 只做一致性校验，不一致 400。
- 前端 IGTF 只读展示，按 `systemConfig.igtf_rate` 自动算，不再允许手工改写税。
- 盘点与批量出入库支持 `request_id`/`X-Request-Id` 幂等；同键同请求回放，同键不同请求 409。迁移 `9c1d2e3f4a5b` 新增 `operation_requests`。
- 数据库恢复的 uploads 替换失败会标记 `partial=true`/`uploads_ok=false`，前端显示“部分成功”，不再报完整成功。
- 打印代理离线降级新增 Playwright 用例 `e2e/pos-print-fallback.spec.js`。

### 7.1 新审计报告有效项收口（2026-12-01）

新 Copilot 报告中的 P1-5、P2-1、P2-5、P3-1、P3-2 生成时点早于 `ea7364c`，当前已修复；其余有效项已处理：

- **CORS**：`CORS_ORIGINS` 改为启动期精确校验，拒绝 `*`、通配符域名、路径、查询串、用户信息和非 http(s) 来源；`allow_credentials=True` 不再可能叠加入射通配源。
- **备份明文**：加密失败时不再保留 `.zip` 降级包，删除 zip/sql/半成品 `.enc`，`last_success=false`，并把错误写入 `last_error`。生产口径为“绝不留明文备份”。
- **移动端极速入库**：先对商品行 `with_for_update()`，在同一事务内直接累加 ORM 库存并写流水，`balance_after` 与提交后库存一致；新增 `request_id`/`X-Request-Id` 幂等，重复提交回放原结果。
- **盘点**：提交必须带 `expected_stock`（开始盘点时看到的系统库存）；服务端按商品 ID 批量 `with_for_update()` 后逐项比对，任一商品已被 POS/采购/入库改动就整批 409 `AUDIT_STOCK_CONFLICT`，返回最新库存，前端回填后要求重新确认，不再用盘点值直接覆盖并发变更。
- **恢复前置快照**：快照生成后尝试 `chmod 0600`；Windows/无 POSIX 权限时记录告警并继续，不阻断恢复。
- **退款汇率**：Bs/卡/Pago Móvil 退款优先使用原订单 `bcv_rate` 快照；老订单无快照才取当前汇率，当前汇率不可用或 `stale` 时 400 `FX_RATE_UNAVAILABLE`。

口径已确认（2026-12-01）：盘点采用冲突检测（1B）；生产 CORS 只允许精确来源（2A）；退款仅 Bs/卡/Pago 强制原订单快照，老订单无快照取当前但拒绝 stale（3B）；备份加密失败永远失败并删除明文（4A）。

- 本轮提交：`5beb5ca`（`fix: 收口 CORS、明文备份、移动入库并发与退款汇率`）；`641848f`（`fix: 盘点提交检测并发库存变更`）。
- 当前断点（2026-12-01 历史快照，最新状态看 `docs/LOG.md` 顶部）：PR #17 已合并到 `main`，merge commit `f67b7a2`；后续审计文档提交 `ddd3c09`、`06153a1`；P1 修复提交 `b8a35e7`；审计日志全量同事务提交 `45bff33`；P2/P3 收口提交 `4640ce1`。基线 `601 passed / 4 skipped`，前端 build、`ui:check`、主 E2E `41 passed`、报表 E2E `7 passed`、`main` CI 全绿。第 10.5/10.6/税控打印补充审计的三个 P1 已修复：Mock 小票标识、工资付款行锁+`request_id` 幂等、客户回款订单行锁。P2-1 审计日志已按“全量同事务”完成：92 个调用点迁移，审计失败业务回滚，新增回滚回归测试。P2-2 金额已建立统一 4 位写入口径与对账脚本（历史列仍为 Float，全表 `Numeric` 迁移待独立评估）；P2-3 工资期唯一约束、P3 幂等键/迁移自包含/SQLite 外键、报表入口 `users:manage` 均已收口。主 E2E/报表 E2E 已用独立 SQLite 后端重跑通过。物理验收仍待完成。
- 下次对话开场提醒：先说“继续 TOS ERP 审计收口”，再读本节与 `docs/LOG.md` 最新条目，不要重新全量审计。

---

## 8. Copilot 输出格式

每个问题按下面格式输出：

```markdown
### [P1] 审计导出仍可被 admin 访问
- 位置：app/routers/exports.py:203
- 触发：admin 角色携带有效 Token 请求 GET /api/export/audit-logs
- 实际：403 / 200（填写实际）
- 期望：仅 super_admin 可访问
- 影响：审计日志泄露
- 证据：路由依赖、权限函数、测试
- 最小修复：...
- 回归：新增/修改哪个测试
- 风险：是否影响历史账号/前端
```

最后给出：

- 问题统计：P0/P1/P2/P3 各多少。
- 修复顺序：先数据/资金/权限，再正确性，再性能/UX。
- 不确定项：列出需要人工确认的业务口径。

---

## 9. 主提示词（直接粘贴给 Copilot）

```text
你是 TOS ERP 的高级审计工程师。请在只读审查模式下，对 /Users/elias/NOVA-POS 做一次全量代码审查。

先读：
- docs/COPILOT_FULL_AUDIT.md
- docs/ARCHITECTURE.md
- docs/HANDBOOK.md
- docs/FRONTEND_GUIDELINES.md
- docs/archive/audits/SECURITY_PERMISSIONS_AUDIT.md
- app/main.py、app/deps.py、app/models.py、app/routers/auth.py、app/routers/pos.py、app/routers/clients.py、app/services/pos_checkout.py
- frontend/src/App.vue、frontend/src/components/pos/PosPaymentPanel.vue、frontend/src/components/parts/PartLabelModal.vue、frontend/src/components/Sidebar.vue

审计范围：
1. 启动与配置：main.py、config.py、database.py、startup_checks.py、alembic。
2. 认证与授权：登录、JWT、token_version、reset PIN、AdminUser/StaffUser、deps.py、所有路由的权限依赖。
3. 资金与订单：POS 结算、折扣、支付拆分、欠款/找零、退款、班结、Cierre、报价转单。
4. 库存与采购：FIFO、成本、负库存、批量出入库、盘点、采购收货。
5. 客户与 PII：clients.py、lookup、invoice-profile、导出、对账单、账龄。
6. 税控与打印：fiscal/*、print-agent、printer.py、打印失败回退。
7. 备份/恢复/License/系统设置：路径、加密、权限、只读期。
8. 前端：App.vue 外壳、权限门禁、收款面板、标签、搜索一致性、i18n、响应式。
9. 测试：tests/ 覆盖缺口、flaky、测试是否围绕业务不变量。

硬约束：
- 不执行 db_data.py clear、不跑生产迁移、不 git push、不删除数据。
- 不输出 .env、密钥、Token、密码、PIN。
- 每个问题必须有文件:行号、触发条件、实际/期望、影响、最小修复、回归测试。
- 业务口径冲突时以 docs/ARCHITECTURE.md、docs/HANDBOOK.md 和代码中的既有不变量为准；不确定就标记“待确认”，不要猜。
- 不要为了让测试变绿而改业务规则。

输出：
A. 全量问题清单（P0/P1/P2/P3）。
B. 每个问题的证据与最小修复。
C. 建议的修复顺序。
D. 需要新增/修改的测试清单。
E. 不确定项与需要老板确认的业务口径。
F. 一段“本轮不建议改”的清单，避免过度重构。

---

## 10. 分模块提示词

### 10.1 权限与认证

```text
只审计认证与授权。检查 auth.py、deps.py、AdminUser/StaffUser、token_version、login/reset 限流、CORS、前端 useAuth/usePermissions/Sidebar。
重点：super_admin 与 admin 的差异；Auditoría 是否只有 super_admin；audit:view 旧权限是否仍能绕过；PII、成本、利润、销售历史、退款、用户管理门禁是否前后端一致；是否存在“前端隐藏、后端放行”。
输出问题清单与测试用例，不改代码。
```

### 10.2 POS 与资金

```text
只审计 POS 结算链路。检查 pos.py、services/pos_checkout.py、PosView、PosPaymentPanel、usePosCart、退款、班结、Cierre、报价转单。
重点：USD/Bs 折算、IGTF、折扣、支付拆分、欠款/找零、现金覆盖、重复提交、退款回库存、关账日期范围。
输出资金不变量核对表、P0/P1 问题、回归测试。不改代码。
```

### 10.3 库存、采购、商品

```text
只审计库存与商品。检查 parts.py、inventory.py、transactions.py、purchase_orders.py、相关 services 与前端 PartsView/BatchInventoryModal/PriceAdjustView。
重点：负库存、FIFO、成本、批量变动幂等、盘点、采购收货多级价、搜索字段一致性、条码。
输出问题清单与测试建议。
```

### 10.4 客户 PII 与应收

```text
只审计客户与应收。检查 clients.py、client_repayment.py、aging.py、exports.py、ClientsView、PosClientPicker、ClientStatementModal。
重点：clients:pii 裁剪、search_words、lookup 最小字段、invoice-profile、导出、对账单/账龄归属、IDOR、按 ID 枚举。
输出问题清单与测试建议。
```

### 10.5 前端 UI 与交互

```text
只审计前端。检查 App.vue、Sidebar、AppButton、AppSegmented、PosPaymentPanel、PartLabelModal、GlobalSearchModal、Cierre、i18n。
重点：权限门禁、金额自适应、按钮尺寸、标签 30/40/50 预设、无条码布局、打印页尺寸、键盘/回弹、响应式、重复 tab 组件、文案遗漏。
输出问题清单与截图验收点。不改代码。
```

### 10.6 数据库、迁移、并发

```text
只审计数据层。检查 models.py、alembic/versions、database.py、事务边界、唯一索引、并发测试。
重点：跨方言 SQL、迁移不可逆、默认值、索引、并发重复提交、库存/工资/关账一致性。
输出问题清单与迁移风险，不改迁移。
```

---

## 11. 关键文件索引

### 后端

- `app/main.py`：应用装配、CORS、路由、启动检查。
- `app/config.py`：路径、默认凭据、严格模式。
- `app/database.py`：引擎/Session。
- `app/models.py`：所有表。
- `app/schemas.py`：请求体。
- `app/deps.py`：`Actor`、`has_permission`、`require_super_admin`。
- `app/routers/auth.py`：登录、重置、员工账号。
- `app/routers/pos.py`：订单、班结、历史、退款。
- `app/services/pos_checkout.py`：结算核心。
- `app/routers/clients.py`：PII 裁剪、lookup、invoice-profile。
- `app/routers/audit_logs.py` / `app/routers/exports.py`：审计查看/导出。
- `app/fiscal/service.py`：税控队列/文档。

### 前端

- `frontend/src/App.vue`：tab 外壳、权限门禁。
- `frontend/src/components/Sidebar.vue`：菜单与 audit 特判。
- `frontend/src/components/pos/PosPaymentPanel.vue`：收款面板。
- `frontend/src/components/parts/PartLabelModal.vue`：价格标签。
- `frontend/src/components/ui/AppButton.vue`：按钮尺寸。
- `frontend/src/components/ui/AppSegmented.vue`：页面 tab。
- `frontend/src/utils/searchUtils.js`：商品搜索字段。
- `frontend/src/composables/useAuth.js`：登录/重置/会话。
- `frontend/src/composables/usePermissions.js`：前端权限。
- `frontend/src/locales/phrasebook.js`：文案。

---

## 12. 人工验收清单

> 截至 2026-12-07（4.12.0）：本地 SQLite `914 passed / 11 skipped`、PostgreSQL `922 passed / 3 skipped`、主 E2E `83 passed`、smoke `9 passed`、报表 E2E `7 passed` 已通过；下面人工项仍需逐项勾选，自动测试不能代替现场验收。

- [ ] `pytest` 全量通过；新增测试覆盖审计、重置、收款、标签。
- [ ] `npm run build` 通过。
- [ ] `ui:check` 没有新增告警。
- [ ] `superadmin` 能看到 Auditoría；`admin` 看不到；直接请求两个审计接口均 403。
- [ ] `admin` 仍能完成日常管理（用户、设置、财务）且不被误伤。
- [ ] 忘记密码：指定 `superadmin` + 安全 PIN + 新密码可重置；错误 PIN 403。
- [ ] 收款页大额 USD/Bs 不穿出左栏；切换币种仍正常；Cobrar 按钮明显更大。
- [ ] 标签 30×50 / 40×60 / 50×70 预览正确；80mm 热敏单张居中；A4 排格不越界；无条码时长名称居中铺满。
- [ ] Cierre Historial 日期筛选、结束日含当天、非法日期提示正常。
- [ ] 物理打印只在确认纸张尺寸后进行；不要把浏览器预览当物理验收。
```

---

## 13. 已知风险与待确认

- **审计硬门禁**：后端已改为 `require_super_admin`；但如果数据库里 `admin` 仍是 `super_admin`，它会继续看到。当前无客户部署，只需保证本机至少一个 `superadmin`、日常账号用 `admin`；未来部署其他环境时再核对角色。
- **重置范围**：`/api/auth/reset-admin` 只重置 `AdminUser`，不重置员工；指定不存在账号返回 404。不要把员工密码重置混进这个入口。
- **标签物理尺寸**：当前提供三种预设，默认 40×60；是否匹配实际标签纸仍需现场确认。产品库没有条码时，预览中书码区为空是数据原因。
- **本地缓存**：浏览器可能仍加载旧版 `PartLabelModal`；验收前强制刷新或重启 Vite。
- **旧进程**：如果后端行为与代码不一致，先确认 8000 端口是不是旧 uvicorn。
- **API 文档**：严格模式下默认关闭 `/docs`；不要假设线上可访问。
- **密钥**：`TK_MASTER_PIN`、`TK_ADMIN_PASSWORD`、JWT、备份密钥都只在环境/本机，审计报告不得复述。
- **IGTF 口径**：已确认一般银行卡不付美元，保持只对 `cashUsd` 计 3%；`cashBs`/`cardPos`/`pagoMovil` 不计。若未来出现美元卡渠道，再按银行渠道重新定义税基。
- **幂等键**：只有客户端传 `request_id` 或 `X-Request-Id` 时才生效；旧客户端重复提交仍可能重复执行，迁移期要前端统一带上稳定 ID。
- **恢复部分成功**：数据库已替换、uploads 失败时 `success=true, partial=true`；这仍是“部分成功”，运维必须手工检查 `uploads/`，不要把 `success` 当成全部完成。

---

## 14. 在 VS Code 继续审计

操作步骤、Copilot Chat 提示词、补丁审查和 E2E 命令见 `docs/VSCODE_COPILOT_WORKFLOW.md`。核心顺序：**Ask 只读审计 → 让它出补丁计划 → Agent 一次只改一个模块 → 本地 pytest/build → 人工看 diff**。

---

## 15. 一句话总结

这份文档不是“让 Copilot 随便看看”，而是给它一套**事实边界 + 业务不变量 + 权限红线 + 输出格式**。按第 9 节主提示词执行，才能得到可落地、可回归、不会乱改业务口径的全量审计结果。
