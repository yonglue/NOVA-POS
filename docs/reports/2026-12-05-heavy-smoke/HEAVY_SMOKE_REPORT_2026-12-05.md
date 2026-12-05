# TOS ERP 4.11.2 清库重度冒烟报告

**执行时间：** 2026-12-05 00:07–00:18（America/Caracas，跨过当地午夜）  
**代码基线：** `main` @ `7d1b15f`，版本 `4.11.2`  
**数据库：** 本地开发 PostgreSQL `tos_erp`，Alembic `a7c1e9f2b6d4`（84 条迁移）  
**最终结论：** **API 36/36 通过，UI 页面 24/24 通过，关键交互 9/9 通过。** 未发现阻断性缺陷；发现 1 个轻微 API 契约问题，已在“问题与风险”中列明。

> 清空范围仅限本机开发库。PythonAnywhere 生产库未触碰；`uploads/` 未整体清空；`backups/` 未删除；未执行会保留税控关联记录的 `scripts/factory_reset.py`。

---

## 一、清库与恢复保障

### 1.1 重置前备份

| 项目 | 值 |
|---|---|
| 备份文件 | `backups/_legacy/tos_erp_pre_heavy_smoke_20261204_234327.dump` |
| 格式 | PostgreSQL custom dump（`pg_dump -Fc`） |
| 大小 | 343 KB |
| 内容校验 | `pg_restore -l` 含 55 个 `TABLE DATA` 条目 |
| 用途 | 需要回到“清库前本地状态”时的恢复点 |

### 1.2 清库方式

1. 停止占用 8000/5173 的开发服务。
2. 对本地 `tos_erp` 执行 `pg_terminate_backend`。
3. `DROP DATABASE IF EXISTS tos_erp`。
4. `CREATE DATABASE tos_erp OWNER tos`。
5. 从空库执行 Alembic 到 `a7c1e9f2b6d4`，共 84 条迁移。
6. 通过 `app.main.bootstrap()` 按 `.env` 创建 `admin / super_admin`。
7. 执行 `scripts/seed_year_standard.py --apply` 灌入一年期经营数据。
8. 执行 `scripts/seed_payroll_demo.py --activate --count 10` 灌入工资参数、概念和 10 名 DEMO 员工。

**没有**删除 `uploads/`、`backups/`，**没有**连接或修改 PythonAnywhere。

### 1.3 清库后的种子数据

| 表 | 数量 | 说明 |
|---|---:|---|
| `products` | 600 | 含多包装单位与价格 |
| `suppliers` | 25 | 供应商 |
| `client` | 80 | 客户 |
| `orders` | 4,500 | 一年期销售单 |
| `order_items` | 10,849 | 销售明细 |
| `inventorytransaction` | 13,531 | 库存流水 |
| `purchase_orders` | 150 | 采购单 |
| `cashregistersession` | 311 | 班次 |
| `clientpaymentrecord` | 301 | 客户回款 |
| `expenses` | 249 | 费用 |
| `quotationrecord` | 180 | 报价 |
| `held_orders` | 15 | 挂单 |
| `employee` / `payroll_profile` | 10 | DEMO 工资员工 |
| `payroll_parameter` | 18 | 已激活工资参数 |
| `payroll_concept` | 8 | 工资概念 |

---

## 二、API 重度冒烟结果

**36 个断言组全部通过，0 失败。** 本轮不是只核对 seed 计数，而是通过公开 HTTP API 真实写入了商品、采购、客户、POS、税控、回款、费用、报价、工资、关班、日结、备份等业务数据。

| 模块 | 覆盖内容 | 结果 |
|---|---|---|
| 健康与认证 | `/api/health`、admin 登录、员工列表、全权限 manager 登录、受限收银员 403 | 4/4 |
| Sistema 与汇率 | 企业设置保存/回读、BCV 300 手工锁定、当日历史 | 3/3 |
| 分类与单位 | 新建/重命名分类、单位；列表回读 | 1/1 |
| 商品与库存 | 新建库存/销售商品、编辑、入库、手工出库、批量出入库、盘点、批量调价 | 3/3 |
| 供应商与采购 | 供应商、采购单、分次收货、采购 PDF、付款凭证上传、AUTO 核销、应付清零 | 1/1 |
| 客户与应收 | 客户建档、选客查询、赊账销售、混合回款、账龄、对账单 PDF | 2/2 |
| POS / 税控 / 挂单 / 退款 | 现金、Biopago 空参考号、Mayor 赊账、税控客户红线、MOCK 成功/失败重试/UNKNOWN 人工回填、三渠道挂单池、整单退款 | 5/5 |
| 费用与报价 | 费用新增/修改/删除/月度列表；报价生成、PDF、历史、转订单 | 2/2 |
| 工资 Nómina | 10 人银行账户、预支、prestaciones、VE_LEGAL 期间、LOTTT 编辑门禁、LEGACY 奖金/扣款、审批过账、银行 TXT、A4/80mm 工资单、15 条付款腿、自动 PAID | 8/8 |
| 关班与日结 | 零差异关班、班次汇总、流水 PDF、日关账 ACTA 与 PDF | 2/2 |
| 报表与导出 | Dashboard、财务、销售、日结、报表中心、CSV/XLSX | 1/1 |
| 审计/备份/压缩/盘点 | 审计日志、手动备份与下载、VACUUM 压缩、最终表计数 | 4/4 |

### 2.1 关键金额与状态

| 项目 | 结果 |
|---|---|
| 班次 `#312` | 期初 USD 200.00；系统/实盘现金 USD 230.00；Biopago Bs 15,600.00；**差异 USD 0.00** |
| 日关账 2026-12-05 | 1 个班次；营业额 USD 87.00；**差异 USD 0.00** |
| 工资期间 `#1` | `VE_LEGAL`；10 人；净额 USD 360.00 / Bs 24,663.61；15 条付款腿；**状态 PAID** |
| 工资期间 `#2` | `LEGACY` 测试期间；用于验证奖金/手工扣款编辑；保留为 DRAFT |
| 税控 | 3 张 document；1 个 `MOCK-01` 终端；覆盖 SUCCESS、FAILED→retry、UNKNOWN→manual |
| 最终备份 | `backups/backup_20261205_001118.zip.enc`，10.23 MB，已实际下载校验 10,721,725 B |

### 2.2 本轮新增的关键业务 ID

| 对象 | ID / 编号 |
|---|---|
| 库存商品 / 销售商品 | `601` / `602` |
| 供应商 / 采购单 | `26` / `151` |
| 客户（赊账/税控） / 零售客户 | `81` / `82` |
| POS 现金单 / Biopago 单 / 赊账单 | `4501` / `4502` / `4503` |
| 税控订单 | `4504`、`4505`、`4506` |
| 税控 document | `1`（成功）、`2`（重试成功）、`3`（UNKNOWN 人工回填） |
| 班次 | `312` |
| 工资期间 | `1`（PAID）、`2`（LEGACY DRAFT） |

---

## 三、前端页面冒烟结果

### 3.1 页面清单

**24/24 通过**，浏览器无业务相关 `console error`、无 `pageerror`、无 API 5xx。

覆盖页面：

`Resumen`、`Finanzas`、`Gastos`、`Nómina`、`Reportes`、`Inventario`、`Compras`、`Clientes`、`Cotizaciones`、`Cierre de Caja`、`Auditoría`、`Sistema`，以及 Sistema 内部的 `Empresa`、`Tasas BCV`、`Usuarios`、`Respaldos`、`Exportación`、`Terminal fiscal`，最后检查 `POS` 与 `Facturación` 整屏页。

### 3.2 关键交互断言（9/9）

- Usuarios 点击账号行，右侧详情抽屉打开。
- Empresa 出现 `Correo de la empresa`。
- Respaldos 出现“Compactación de base de datos”，文案明确 VACUUM 不删除业务数据。
- Caja del día 出现 Biopago 渠道。
- POS 出现 F2 快捷键提示。
- POS 扫码加购成功。
- POS 付款面板出现 Biopago（`Shift + F2`）且参考号显示“Opcional”。
- Facturación 出现“Seleccionar cliente”，税控客户选择入口可见。
- 关键 UI 页面无 JS 异常。

### 3.3 截图证据

![Resumen 四卡摘要](assets/dashboard.png)

![Usuarios 账号详情抽屉](assets/users-drawer.png)

![Respaldos 数据库压缩文案](assets/respaldos-compactacion.png)

![POS 付款面板 Biopago 与可选参考号](assets/pos-biopago.png)

![Caja del día Biopago 渠道与零差异](assets/caja-biopago.png)

![Facturación 客户选择](assets/fiscal-client.png)

---

## 四、最终数据库快照

| 表 | 最终数量 |
|---|---:|
| `products` | 602 |
| `suppliers` | 26 |
| `client` | 82 |
| `orders` | 4,506 |
| `order_items` | 10,855 |
| `inventorytransaction` | 13,546 |
| `purchase_orders` | 151 |
| `cashregistersession` | 312 |
| `clientpaymentrecord` | 302 |
| `client_payment_allocations` | 599 |
| `expenses` | 250 |
| `quotationrecord` | 181 |
| `held_orders` | 17 |
| `fiscal_document` | 3 |
| `fiscal_terminal` | 1 |
| `payroll_period` | 2 |
| `payroll_item` | 20 |
| `payroll_payment` | 15 |
| `payroll_advance` | 1 |
| `auditlog` | 1,324 |
| `staffuser` | 5 |
| `daily_exchange_rate` | 1 |

数据库大小约 **29 MB**。测试数据按约定暂时保留在本地库中。

---

## 五、问题与风险

### 5.1 已确认的轻微 API 契约问题

**`PUT /api/units/{id}` 返回 `{}`，但数据库实际已更新。**

- 复现：`PUT /api/units/4` body `{"name":"SMOKE-UNIT-...-EDIT"}` → 200 `{}`。
- 回读 `GET /api/units` 可看到新名称，说明写入成功，只是响应体没有返回实体。
- 影响：当前前端在重命名后重新拉列表，不阻塞业务；如果外部调用方依赖 PUT 返回体，会取不到 `id/name`。
- 建议：让该路由返回更新后的 `Unit` 实体，或统一返回 `{status, unit}`。

### 5.2 LOTTT 双币净额需要分币种付款

`VE_LEGAL` 工资期间可能同时存在 VES 和 USD 净额。API 按币种分别累计，**只付 VES 时，即使 VES 已付清，行状态仍会是 `PARTIAL`，期间不会自动变 `PAID`**。

- 本轮 10 名员工实际产生 **15 条付款腿**：部分员工需要 VES + USD 各付一次，之后期间才自动关为 `PAID`。
- 前端付款弹层支持切换 VES/USD，功能可用；但“逐人付款”不是一次点击完成双币，操作员需要知道要切换币种。
- 建议：在工资行或付款弹层增加“尚有 USD 余额”的显式提示，或提供一键双币结算。

### 5.3 本轮未覆盖的边界

- **未执行备份恢复**：只测试了备份生成、列表、下载。恢复会覆盖当前库，属于破坏性操作，未在本轮执行。
- **未测试真实税控硬件**：税控使用 `MOCK-01`，覆盖成功、失败重试、UNKNOWN 人工回填，但未连接真实打印机。
- **未做移动端深度回归**：页面冒烟在 1440×960 桌面视口完成；API 全链路与桌面 UI 已覆盖，移动端布局未逐页点击。
- **PythonAnywhere 生产环境未参与**：本轮所有写入均在 `127.0.0.1:8000` 的本地开发库。

---

## 六、清理与当前状态

### 6.1 已保留

- 清库前备份：`backups/_legacy/tos_erp_pre_heavy_smoke_20261204_234327.dump`
- 本轮最终加密备份：`backups/backup_20261205_001118.zip.enc`
- 本报告与证据：`docs/reports/2026-12-05-heavy-smoke/`
  - `assets/api-results.json`：36 个 API 断言原始结果
  - `assets/ui-page-results.json`：24 个页面结果
  - `assets/ui-targeted-results.json`：9 个关键交互结果
  - 6 张关键截图

### 6.2 已清理

- `/tmp/tos-heavy-*` 测试日志与原始结果
- `/tmp/tos_heavy_smoke.py`、`/tmp/tos_ui_smoke.js`、`/tmp/tos_ui_targeted.js` 临时脚本
- `/tmp/tos-ui-smoke/` 临时截图目录
- `/tmp/tos-acceptance/`、`/tmp/tos-checkout-error.png`、`/tmp/tos-users-guide.png` 等旧验收临时图
- `/tmp/openapi.json`、`/tmp/tos-final-*.log`

### 6.3 报告生成时服务

| 服务 | 地址 | 状态 |
|---|---|---|
| 后端 | `http://127.0.0.1:8000` | 报告生成时运行，`/api/health` 200 |
| 前端 | `http://127.0.0.1:5173` | 报告生成时运行，页面 200 |
| 数据库 | `127.0.0.1:5432/tos_erp` | 报告生成时 29 MB，HEAD `a7c1e9f2b6d4` |

> 报告交付后已按用户指示停止服务并恢复数据库，最终状态见 6.5。

### 6.4 恢复到清库前（需要时）

先停止后端，确保没有连接，再执行：

```bash
pg_restore -h 127.0.0.1 -U tos -d tos_erp \
  --clean --if-exists \
  backups/_legacy/tos_erp_pre_heavy_smoke_20261204_234327.dump
```

该操作会用清库前备份覆盖当前测试库；执行前请确认不再需要本轮测试数据。

### 6.5 报告交付后的收尾（2026-12-05 00:24–00:27）

- 5 个业务提交已推送到 `origin/main`（`4df2543..7d1b15f`）；本报告随后的文档提交也已推送。
- 本机 launchd 的 `com.toserp.backend` / `com.toserp.frontend` 已 bootout，`8000` / `5173` 端口已关闭；plist 文件保留，需要时可用 `launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.toserp.backend.plist`（前端同理）恢复。
- 恢复前已另存当前测试库：`backups/_legacy/tos_erp_post_heavy_smoke_20261205_002437.dump`。
- 数据库已从 `backups/_legacy/tos_erp_pre_heavy_smoke_20261204_234327.dump` 恢复；恢复后 `alembic_version=a7c1e9f2b6d4`，55 张表，约 14 MB。
- 恢复后关键计数：2,143 products、27 orders、28 order_items、1 client、6 fiscal_document、10 cashregistersession、1 staffuser、0 expenses、0 payroll_period。本轮重度冒烟新增的测试数据已不在库中。
- 临时启动后端验证 `/api/health` 返回 200，验证后已停止，当前无 `8000` / `5173` 监听。

---

## 附录：API 断言明细

| # | 断言组 | 结果 |
|---:|---|---|
| 1 | 健康检查 `/api/health` | PASS |
| 2 | 管理员登录与会话 | PASS |
| 3 | 员工列表与种子账号 | PASS |
| 4 | 创建全权限 manager 并登录 | PASS |
| 5 | 创建受限收银员并验证权限拒绝 | PASS |
| 6 | Sistema 企业设置保存与回读 | PASS |
| 7 | BCV 每日锁定与历史 | PASS |
| 8 | 分类与单位 CRUD | PASS（含 1 条响应体问题） |
| 9 | 创建库存商品与销售商品 | PASS |
| 10 | 商品编辑、入库、手工/批量出入库、盘点、批量调价 | PASS |
| 11 | 供应商、采购单、分次收货、采购 PDF、凭证上传与付款核销 | PASS |
| 12 | 开班并设置期初备用金 | PASS |
| 13 | 客户建档、列表与选客查询 | PASS |
| 14 | POS Detal 现金、Biopago 空参考号、Mayor 赊账 | PASS |
| 15 | 税控正单强制建档客户（反向用例） | PASS |
| 16 | 税控 MOCK 成功、失败重试、超时 UNKNOWN 人工回填 | PASS |
| 17 | 全店共享挂单池 Detal/Mayor/Facturación + 删除 | PASS |
| 18 | POS Biopago 整单退款 | PASS |
| 19 | 客户混合回款（Biopago+现金）、对账单 PDF、账龄 | PASS |
| 20 | 日常开支新增、修改、删除、月度列表 | PASS |
| 21 | 报价单生成、PDF、历史列表、转订单 | PASS |
| 22 | 工资档案批量补银行账户（10 人） | PASS |
| 23 | 工资预支登记与列表 | PASS |
| 24 | 工资 prestaciones 季度计提与台账 | PASS |
| 25 | 工资期间创建与逐人明细生成 | PASS |
| 26 | 工资明细编辑：LOTTT 门禁 + LEGACY 奖金/扣款 | PASS |
| 27 | 工资期间审批与成本过账 | PASS |
| 28 | 工资银行 TXT、A4/80mm 工资单、期间 PDF、导出历史 | PASS |
| 29 | 工资逐人转账付款并自动关期 | PASS |
| 30 | 关班实盘、零差异、班次汇总与流水 PDF | PASS |
| 31 | 日关账 ACTA 生成与 PDF | PASS |
| 32 | Dashboard、财务/销售/日结/报表中心与 CSV/XLSX 导出 | PASS |
| 33 | 审计日志查询 | PASS |
| 34 | 备份状态、手动备份、列表与下载 | PASS |
| 35 | 数据库压缩 VACUUM（不删除业务数据） | PASS |
| 36 | 最终数据库表计数 | PASS |

---

*报告生成：2026-12-05 00:18（America/Caracas）。原始结果 JSON 见 `assets/`。*
