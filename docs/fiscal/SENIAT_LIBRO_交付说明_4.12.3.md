# SENIAT 税务账本 4.12.3 交付说明

- 版本：`4.12.3`
- 交付日期：2026-12-08
- 范围：`Contabilidad` / `Libros fiscales`，含 `Libro de Ventas`、`Libro de Compras`、`Resumen de IVA` 与 `Retenciones de IVA`
- 状态：PR1–PR6 已完成；PR7-A 代扣凭证手工/CSV/XLS/XLSX、数据库幂等兜底、UI 与 Playwright 冒烟已完成，真实外部对接待 D8 接口规范
- 注意：本轮未构建 `NovaPOS_Setup_4.12.3.exe`；本文档按源码部署/升级交付编写

---

## 1. 交付内容

1. **税务身份与账本数据层**
   - `tax_profile`、`tax_book_run`、`tax_book_entry`、`tax_withholding_record` 四张表。
   - 客户、税票、采购单补齐 RIF / 代扣 / 税务身份快照字段。
   - 迁移：`a9b8c7d6e5f4_tax_books.py`、`f6a7b8c9d0e1_tax_book_run_audit.py`，当前 HEAD 为 `f6a7b8c9d0e1`。

2. **后端服务**
   - 期间解析：月度自然月；双周 1–15 / 16–月末；SPE 强制双周。
   - 销售账本：只取税控票 `ISSUED` / `MANUAL_ENTERED`，排除 `INTERNAL_SALE`、`TEST_ISSUED`、`VOIDED`。
   - 采购账本：已收货且登记供应商发票号的采购单。
   - 代扣：销售侧看客户身份，采购侧看本店身份；75% / 100% / 0 三档，贷项按原票比例冲回。
   - 锁版、重出、版本哈希、Z 差异例外、空期 `NO_HUBO_ACTIVIDAD`、作废 `Anuladas` 清单。
   - 导出：PDF / TXT / XML 三格式同源，当前统一标记 `BORRADOR` / `PROVISIONAL-2026-12-08`。

3. **前端 `Contabilidad`**
   - 侧栏入口 `Contabilidad`，副标题固定 `Libros de IVA y retenciones`。
   - 期间选择、三页签、生成/锁版/重出/导出、Z 对账卡、版本历史、税务身份设置。
   - 亮色/暗色、中文/西语、空期/含行账本、Z 与导出弹窗均已验收。
   - `Resumen de IVA` 页签下新增 `Retenciones de IVA` 区块：按期间加载、方向过滤、手工登记、CSV/XLS/XLSX 导入、逐行错误展示和代扣合计。

4. **历史回填工具**
   - `scripts/backfill_tax_data.py`：补 `Order.client_rif` 和采购单供应商快照。
   - `scripts/backfill_tax_books.py`：按完整期间一次性生成历史 `FIRST` / `REISSUE` 草稿。
   - 两个脚本默认只预检；`--apply` 前自动备份；均写审计日志。

5. **测试**
   - 新增 `tests/test_tax_backfill_service.py` 4 条。
   - 新增 `tests/test_tax_book_backfill_service.py` 4 条。
   - SQLite 与 PostgreSQL 双库全量测试见第 7 节。

---

## 2. 升级步骤

1. 备份数据库。
2. 更新源码到 `4.12.3`，安装依赖。
3. 执行迁移：

   ```bash
   .venv/bin/alembic upgrade head
   .venv/bin/alembic current
   ```

   预期输出包含 `c7d8e9f0a1b2 (head)`。
4. 重启后端与前端。
5. 用店主账号进入 `Contabilidad`，首次必须完成税务身份配置，否则页面只显示配置引导。

> 迁移新增 nullable 列、表和代扣凭证外部幂等部分唯一索引，不重建业务表；SQLite 与 PostgreSQL 均可升级。升级前若 `external_id` 已有重复，迁移会列出重复键并中止，需先清理。

---

## 3. 首次配置

必须由管理员确认，不能默认：

| 字段 | 说明 |
|---|---|
| `legal_name` / `rif` | 本店法定名称与 RIF |
| `taxpayer_type` | `ORDINARY` / `SPE` / `STATE` / `PRECIOUS_METALS`；不确定选 `UNKNOWN` |
| `period_frequency` | `MONTHLY` / `BIWEEKLY`；SPE 必须是 `BIWEEKLY`，未确认不要填默认值 |
| `tax_start_date` | 税务初始化日；首期取包含该日期的完整期间 |
| `default_aliquot` | 默认 16，允许 8 / 0 |

配置入口：`Contabilidad` 右上角“税务身份”。未配置前不生成任何账本。

---

## 4. 日常操作

### 4.1 生成账本

1. 选择期间与 `Libro de Ventas` / `Libro de Compras`。
2. 点“生成”；系统生成 `DRAFT` 并写入快照行。
3. 核对六张汇总卡、行表、`Anuladas` 清单和代扣警报。
4. 销售账本必须做 Z 对账；差异非零默认禁止锁版。
5. 点“锁版”；锁版后行数据只读。

### 4.2 Z 报告

- 支持手工登记和 CSV / TXT / XLSX 导入。
- 幂等键：`terminal_id + z_no`；重复且核心字段一致不新建，冲突拒绝。
- 当前税控机 Z 打印端点**不会自动写 `FiscalZReport`**，Contabilidad 的 Z 依赖手工或导入；这是已知限制。

### 4.3 重出

- 只有 `LOCKED` 版本可重出。
- 必须填原因；新版本 `version+1`，`previous_run_id` 指向旧版，旧版状态改为 `REISSUED`。
- 旧版本仍可在“版本历史”查看。

### 4.4 导出

- `Exportar` 可选 PDF / TXT / XML。
- 文件名含 `_BORRADOR`，页眉/根节点含 `BORRADOR` / `PROVISIONAL-2026-12-08`。
- **官方模板未冻结前，不得作为正式申报件提交。**

### 4.5 代扣凭证

- 入口：`Contabilidad → Resumen de IVA → Retenciones de IVA`。
- 手工登记：填写方向、状态、代扣方/对方 RIF 与名称、凭证号/日期、基数、IVA、比例、期间；代扣金额留空时按 `IVA × 比例` 计算，显式填写允许 0.05 以内分差。
- 导入：支持 CSV / XLS / XLSX，表头兼容西语/英语，金额兼容 `1.600,00` 和 `1,600.00`，日期兼容 `dd/mm/yyyy` 和 `yyyy-mm-dd`，百分比可写 `75` / `75%` / Excel 的 `0.75`。旧 `.xls` 由 `xlrd` 读取，日期单元格会转成日期。
- 同一 `凭证号 + 代扣方 RIF + 对方 RIF` 重复提交，核心字段一致时提示“已存在”，不新建；金额/方向等核心字段冲突返回 409。
- 导入先校验整批；任意一行失败则不写入，弹窗展示行号和错误。文件内重复同数据跳过。
- 期间起止必须在文件或表单中显式提供；只有凭证日期不会自动推期间。CSV/XLS/XLSX/XLSM 均可导入。
- `/api/accounting/withholdings/integration` 仅外部适配器骨架，要求 `external_id`；真实认证、签名、重试、回执未接，等 D8 接口规范。

---

## 5. 权限

| 权限 | 能力 | 默认角色 |
|---|---|---|
| `accounting:view` | 查看账本、Z、VAT | manager / accountant |
| `accounting:manage` | 配置税务身份、生成、锁版、登记/导入 Z | manager / accountant |
| `accounting:reissue` | 重出已锁版本 | manager / accountant |
| `accounting:export` | 导出 PDF/TXT/XML | manager / accountant |

`super_admin` 全有；`cashier` 默认无。权限仍可在 `Usuarios` 逐人调整。锁版/重出每次写审计日志。

---

## 6. 历史回填（一次性，默认 dry-run）

### 6.1 先预检

```bash
.venv/bin/python scripts/backfill_tax_data.py --json
.venv/bin/python scripts/backfill_tax_books.py --json
```

`backfill_tax_data.py` 只补空值：

- `Order.client_rif`：用 `Client.rif_or_cedula` 当前值，标记 `RIF_ESTIMADO`；逐户对账。
- `PurchaseOrder.supplier_name_snapshot` / `supplier_rif_snapshot`：用 `Supplier` 当前值，RIF 来源写 `RIF_ESTIMADO`。
- `FiscalDocument.client_rif` 只输出复核清单，**不自动改**；税票 RIF 属于票面快照，改了会改变已申报口径。

`backfill_tax_books.py` 只处理已结束期间：

- 没有 run 的期间生成 `FIRST` 草稿。
- 已有 `DRAFT` 跳过；已有 `LOCKED` / `REISSUED` 默认跳过。
- 显式加 `--reissue-existing` 才对已锁版期间生成 `REISSUE` 草稿。
- 只生成 `DRAFT`，不自动锁版；是否有 Z、能否申报必须人工复核。

### 6.2 执行

```bash
.venv/bin/python scripts/backfill_tax_data.py --apply
.venv/bin/python scripts/backfill_tax_books.py --apply
```

- 默认先 `pg_dump` 到 `backups/pre-tax-*.dump`（SQLite 为文件拷贝）。
- 备份失败会中止，不写库。
- 两个脚本都在一个事务里执行；失败回滚。
- `TAX_BOOK_HISTORY_BACKFILL` 审计日志是 single-use 开关：存在即拒绝第二次执行。

> 历史已出账期默认不重算。`backfill_tax_books.py` 是显式 opt-in；执行前必须确认 `tax_start_date` 和期间频率。

---

## 7. 验收结果（2026-12-08）

| # | 项 | 结果 |
|---|---|---|
| 1 | 内部单隔离 | 通过；`INTERNAL_SALE` 不进 Libro |
| 2 | RIF 快照 | 通过；开票后改客户 RIF，历史账本不变 |
| 3 | 行金额 `base+exempt+IVA+IGTF=total` | 通过 |
| 4 | 销售代扣 75/100/0 | 通过，单测覆盖 |
| 5 | 采购代扣 75/100/0 | 通过，单测覆盖 |
| 6 | 代扣不冲减 `total_bs` | 通过 |
| 7 | 空期 `NO_HUBO_ACTIVIDAD` | 通过；导出保留空期行 |
| 8 | 锁版只读、重出版本可查 | 通过 |
| 9 | Z 对账，差异非零禁止锁版 | 通过；另有 `Z_DIFF_EXCEPTION` 显式例外 |
| 10 | Reportes / Contabilidad 口径分离 | 通过；旧税账页签已移除 |
| 11 | 一店一库隔离 | 通过；`tax_profile_id` 作用域 |
| 12 | 官方模板 golden sample | **待官方样例**；导出仍为工作版 |
| 13 | SQLite / PostgreSQL 全量、`ui:check`、`build`、Playwright smoke | 见下方结果；smoke 全量 10 passed |
| 14 | 作废票 | 暂按“不进合计 + 内部 Anuladas”实现，待官方模板确认 |
| 15 | 锁版/重出权限 | 通过；权限码与审计已接 |
| 16 | 代扣凭证手工/CSV/XLS/XLSX/对接 | 手工、CSV/XLS/XLSX、外部适配器骨架通过；真实对接未完成，等 D8 接口规范 |

### 7.1 测试与构建

- SQLite 全量：`978 passed / 11 skipped`（PR7 服务 8 条 + API 6 条）。
- PostgreSQL 全量：`986 passed / 3 skipped`，使用专用测试库 `tos_erp_pr6_test`；开发库 `tos_erp` 已单独执行 `alembic upgrade head` 到 `c7d8e9f0a1b2`。
- `npm run build`：通过。
- `npm run ui:check`：通过（0 告警）；已修复登录卡片/标签纸写死白底、客显 `toFixed`，并把登录品牌色板与客显暗色设计色板登记为 checker 例外。
- Playwright：新增 `frontend/e2e/contabilidad-withholdings.spec.js`，验证代扣列表、方向过滤、手工/导入弹窗；截图 `docs/reports/2026-12-08-pr7/contabilidad_withholdings.png`。smoke 全量 10 条通过，并修正客显金额断言与报表「Mes completo」旧选择器。

---

## 8. 已知限制

1. 官方 PDF/TXT/XML 字段样例、列序、TXT/XML 结构未冻结（D2/D3）；当前不能作为正式申报件。
2. 作废票官方模板未决（D4）；当前 `VOIDED` 不进合计，只保留内部 `Anuladas`。
3. 税控机 Z 打印端点未写 `FiscalZReport`；Z 依赖手工/导入。
4. 附加 IVA（5%–25%）只留字段，默认 0；没有生效法令前不计算。
5. 采购账本导出 `N° control` 可能为空，取决于供应商发票是否登记控制号。
6. `Contabilidad` 不是完整会计；不做 Libro Diario / Libro Mayor / Balance / Estado de Resultados。
7. 历史回填的 RIF / 供应商快照是“当前档案估算值”（`RIF_ESTIMADO`），必须逐户/逐供应商复核；`FiscalDocument.client_rif` 不自动改。
8. PR7 代扣凭证手工、CSV/XLS/XLSX、外部适配器骨架已完成；真实认证/签名/重试/回执未接，D8 接口未定不排死日期。数据库已有 `(source_channel, external_id)` 部分唯一索引（仅非空 external_id），并发重复由数据库兜底。
9. Z 打印端点仍不自动写 `FiscalZReport`：PP9 `report_z()` 不返回 Z 合计，S1 `total_sales_bs` 口径未在真机确认；需要解析票据或确认协议后再写，不能用 ERP 汇总冒充机器数。
10. 本轮未构建 `NovaPOS_Setup_4.12.3.exe`；版本号保持 `4.12.3`。

---

## 9. 回滚

1. 代码回滚到上一版本。
2. 迁移回滚：

   ```bash
   .venv/bin/alembic downgrade a9b8c7d6e5f4
   ```

   如需完全移除税务账本表，再降到 `ab12cd34ef56`；执行前必须确认没有保留的账本数据。
3. 数据回滚优先使用升级前备份，不要手工删表。
4. 历史回填的 `--apply` 有事务与备份；如只回滚回填，按备份恢复对应表，不要反向覆盖新产生的账本。

---

## 10. 相关文档

- `docs/fiscal/SENIAT_LIBRO_改造报告_v3_2026-12-08.md`
- `docs/fiscal/LEGAL_COMPLIANCE_VE.md`
- `docs/FRONTEND_GUIDELINES.md`
- `docs/LOG.md`
