# 打印格式模板（Print Templates）实施方案

**日期**：2026-12-23　**状态**：决策已锁定（全都要），进入 P1
**范围**：除税控发票（Factura / 税控机链路）外的全部打印输出——
A4 / A5 / Letter、预印纸套打（Control Interno）、热敏 80 mm / 58 mm、价格标签（含自定义尺寸）；
三条渲染通道：**PDF**（reportlab）、**HTML**（浏览器打印）、**ESC/POS**（本地打印代理）。

---

## 一、已锁定决策

| # | 事项 | 决定 |
| :--- | :--- | :--- |
| 1 | 58 mm 热敏 | **做**：字符宽 32（80 mm 为 42），与 80 mm 共用 `thermal` 家族，只在默认模板上少几项 |
| 2 | 标签自定义尺寸 | **做**：`paper_size` 宽高 mm 可调，内置 30×50 / 40×60 / 50×30 三个预设 |
| 3 | 静默直打 ESC/POS | **也走模板**：字符版式（行宽 / 对齐 / 字号档 / 区块开关），由 `print-agent` 读取 |
| 4 | 税控发票 | **不在范围**：与模板完全解耦，模板怎么改都不影响 fiscal 报文与税控机指令 |

---

## 二、总体结构

```
单据数据（order / quotation / statement / shift / payroll / label …）
   │
   ├─ 解析模板  resolve(doc_type, paper, renderer)
   │       ├─ 有 active 自定义模板 → 用自定义
   │       └─ 没有            → 内置默认模板（= 今天的版式）
   │
   ├─ 保存时严格校验 validate()：区块 / 选项 / 数值范围 / 标签尺寸 / 热敏字符宽
   │
   └─ 渲染器
        ├─ pdf     app/services/doc_pdf.py、control_interno_pdf.py、quotation_pdf.py、client_statement_pdf.py
        ├─ html    frontend/src/utils/print/receipt.js、frontend/src/mobile/labelPrint.js
        └─ escpos  print-agent/agent.js 的 renderReceipt()
```

三条硬规则：

1. **默认模板 = 当前版式**。客户不配置、或点「恢复默认」时，输出必须与升级前一致（逐字节 / 逐像素）。
2. **模板只存开关、顺序、数值**；任何文案都走词条与数据，不把西语 / 中文写死进模板。
3. **模板不改金额**。开关只影响「印不印」，合计、税、折扣的计算与模板无关。

---

## 三、数据模型

### 3.1 表 `print_template`

```sql
CREATE TABLE print_template (
    id           SERIAL PRIMARY KEY,
    doc_type     VARCHAR(64)  NOT NULL,              -- sales_order / quotation / control_interno / ...
    paper        VARCHAR(64)  NOT NULL,              -- a4 / a5 / letter / preprint / thermal80 / thermal58 / label
    renderer     VARCHAR(16)  NOT NULL,              -- pdf | html | escpos
    store_id     INTEGER      NULL,                  -- NULL = 全店通用（P2 按门店覆盖）
    version      INTEGER      NOT NULL DEFAULT 1,    -- 同一组合内自增
    status       VARCHAR(16)  NOT NULL DEFAULT 'draft',  -- draft | active | archived
    name         VARCHAR(120) NOT NULL DEFAULT '',
    body         TEXT         NOT NULL DEFAULT '{}', -- 模板 JSON（见第四节）
    note         VARCHAR(255) NOT NULL DEFAULT '',
    updated_by   VARCHAR(64)  NOT NULL DEFAULT '',
    created_at   TIMESTAMP    NOT NULL,
    updated_at   TIMESTAMP    NOT NULL
);
CREATE INDEX ix_print_template_key
    ON print_template (doc_type, paper, renderer, store_id, version);
```

### 3.2 状态机

```
保存（PUT） → 新行 version = max+1，status = draft
发布（activate） → 该行 active，同 key 原 active → archived
回滚（activate 旧版本） → 同 key 原 active → archived，旧版本 → active
恢复默认（reset） → 同 key 所有 active → archived；解析回落到内置默认模板
```

- 只有 `active` 参与解析；`draft` 可预览、可试打，不影响真实打印。
- 同一 `(doc_type, paper, renderer, store_id)` 任一时刻最多一条 `active`，在事务内保证。
- 模板变更写审计日志：`PRINT_TEMPLATE_SAVE` / `PRINT_TEMPLATE_ACTIVATE` / `PRINT_TEMPLATE_RESET`。

### 3.3 权限

- 读取：`settings:manage`（与系统设置同权）。
- 保存 / 发布 / 回滚 / 重置：`settings:manage`。

---

## 四、模板 JSON Schema v1

```json
{
  "schema": 1,
  "paper_size": { "width_mm": 40, "height_mm": 60 },
  "blocks": [
    { "type": "header", "enabled": true, "options": { "show_company": true, "show_doc_no": true, "title_color": "#c00000" } }
  ]
}
```

- `schema`：必填，固定 `1`。
- `paper_size`：仅 `label`（自定义尺寸）需要；范围宽 20–120 mm、高 20–150 mm；缺省用 40×60。
- `blocks`：有序数组，**顺序即打印顺序**；同一类型不可重复；未列出的类型视为关闭。
- 每个 block：`type`（必填）、`enabled`（bool，默认 true）、`options`（对象，可省略）。
- `options` 严格校验：未知 key 直接拒绝（400），避免模板里堆垃圾字段。
- `options` 值类型：`bool` / `int(min,max)` / `text(max_len)` / `color(#rrggbb 或空)`。

示例（销售单 A4，默认）：

```json
{
  "schema": 1,
  "blocks": [
    { "type": "header", "enabled": true, "options": { "show_company": true, "show_doc_no": true, "title_color": "#c00000" } },
    { "type": "parties", "enabled": true, "options": { "show_company": true, "show_client": true } },
    { "type": "meta", "enabled": true, "options": { "show_status": true, "show_terms": true, "show_due_date": true, "show_delivery": true } },
    { "type": "items", "enabled": true, "options": { "show_code": true, "show_unit_price": true, "show_qty": true, "show_total": true, "rows_per_page": 25, "compact": true } },
    { "type": "totals", "enabled": true, "options": { "dual_currency": true, "pin_to_footer": true, "show_bcv_rate": true } },
    { "type": "payments", "enabled": true, "options": { "show_reference": true } },
    { "type": "notes", "enabled": true, "options": {} },
    { "type": "signatures", "enabled": false, "options": {} },
    { "type": "footer", "enabled": true, "options": { "show_page_numbers": false, "text": "" } }
  ]
}
```

---

## 五、纸张与区块目录

### 5.1 纸张（`PAPERS`）

| key | 名称 | 家族 | 尺寸 | 可用渲染器 | 专属参数 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `a4` | A4 | pdf | 210×297 mm | pdf | — |
| `a5` | A5 | pdf | 148×210 mm | pdf | — |
| `letter` | Letter | pdf | 215.9×279.4 mm | pdf | — |
| `preprint` | 预印纸套打（Control Interno） | preprint | A4 | pdf | 只打可变层，坐标不动 |
| `thermal80` | 热敏 80 mm | thermal | 80 mm 连续纸 | html / escpos | 字符宽 42 |
| `thermal58` | 热敏 58 mm | thermal | 58 mm 连续纸 | html / escpos | 字符宽 32 |
| `label` | 价格标签 | label | 自定义 mm | html | 尺寸范围 20–120 × 20–150，默认 40×60 |

### 5.2 单据类型（`DOC_TYPES`，不含税控）

| key | 名称 | 纸张 | 渲染器 |
| :--- | :--- | :--- | :--- |
| `sales_order` | 销售单 FORMA LIBRE | a4 / a5 / letter | pdf |
| `quotation` | 报价单 | a4 / a5 / letter | pdf |
| `control_interno` | 预印交收据 Control Interno | preprint | pdf |
| `purchase_order` | 采购单 | a4 / a5 / letter | pdf |
| `sales_receipt` | 收银小票 | thermal80 / thermal58 | html / escpos |
| `label` | 价格标签 | label | html |

> P1 实施时收窄为以上 6 种（共 15 个组合）。`client_statement`（独立横向 canvas PDF）、`shift_close` / `daily_close` / `payroll_slip` / `shift_flow` 留到 P2 再接入注册表与渲染器。

### 5.3 区块目录（按纸张家族）

| 家族 | 区块（默认顺序） | 主要 options |
| :--- | :--- | :--- |
| `pdf` | `header` → `parties` → `meta` → `items` → `totals` → `payments` → `notes` → `signatures` → `footer` | 见下 |
| `preprint` | `header` → `client_block` → `meta` → `items` → `totals` → `notes` → `signature` | `items.rows_per_page`(≤18)、`totals.dual_currency`、`notes` 开关 |
| `thermal` | `header` → `meta` → `items` → `totals` → `payments` → `footer` | `items.name_lines`(1–3)、`show_code`、`show_unit_price`、`footer.text`(≤120) |
| `label` | `name` → `barcode` → `price` → 编码区块 → `type` | `name.lines`(1–4)、`barcode.format`(auto/ean13/code128)、`barcode.height_mm`(5–25)、`price.show_usd` / `show_bs` |

`pdf` 家族 options 明细：

| 区块 | options |
| :--- | :--- |
| `header` | `show_company` bool、`show_doc_no` bool、`title_color` color（默认 `#c00000`） |
| `parties` | `show_company` bool、`show_client` bool |
| `meta` | `show_status`、`show_terms`、`show_due_date`、`show_delivery`（均 bool） |
| `items` | `show_code`、`show_unit_price`、`show_qty`、`show_total`（bool）、`rows_per_page`（int 1–60）、`compact`（bool） |
| `totals` | `dual_currency`、`pin_to_footer`、`show_bcv_rate`（bool） |
| `payments` | `show_reference`（bool） |
| `notes` | — |
| `signatures` | — |
| `footer` | `show_page_numbers`（bool）、`text`（≤200 字） |

热敏（`thermal`）默认差异：`thermal58` 默认 `header.show_address=false`、`items.name_lines=1`；其余与 80 相同。

---

## 六、API

| 方法 | 路径 | 说明 |
| :--- | :--- | :--- |
| GET | `/api/print-templates/meta` | 编辑器目录：单据、纸张、渲染器、区块与 options 定义、默认模板 |
| GET | `/api/print-templates` | 全部组合列表：每个组合的生效来源（builtin / custom）、active 版本号、是否有草稿 |
| GET | `/api/print-templates/{doc_type}/{paper}/{renderer}` | 生效模板 body + 版本信息（`?version=N` 取指定版本） |
| PUT | `/api/print-templates/{doc_type}/{paper}/{renderer}` | 校验并存一版草稿（`{"body": {...}, "activate": true}` 可直接发布） |
| POST | `/api/print-templates/{doc_type}/{paper}/{renderer}/activate` | 发布指定版本 `{"version": N}` |
| POST | `/api/print-templates/{doc_type}/{paper}/{renderer}/reset` | 恢复内置默认（停用全部自定义版本） |
| GET | `/api/print-templates/{doc_type}/{paper}/{renderer}/versions` | 版本历史（倒序） |

错误约定：组合不存在 → 404；校验失败 → 400，`detail` 为第一条错误说明（`{"code": "...", "message": "..."}`）。

---

## 七、渲染器改造点

### 7.1 PDF（reportlab）

| 文件 | 改造 |
| :--- | :--- |
| `app/services/doc_pdf.py` | `build_a4_document(..., layout=None)`：按 `layout` 决定 header 是否画公司名 / 单号、`title_color`、`items.rows_per_page`、`totals.pin_to_footer` / `dual_currency`、`footer.show_page_numbers` / `text`；`_items_table` 支持按 key 去掉列（`unit_price` / `code` / `qty` / `total`）并重算列宽。`build_order_pdf` / `build_quotation_pdf`（`quotation_pdf.py`）/ `build_client_statement_pdf` / `build_purchase_order_pdf` / `build_shift_close_pdf` / `build_daily_close_pdf` / `build_payroll_slip_pdf` 增加 `layout=None`，由调用方 `resolve()` 传入。 |
| `app/services/control_interno_pdf.py` | `build_control_interno_pdf(..., layout=None)`：`MAX_ROWS_PER_PAGE` 改读 `items.rows_per_page`（上限 18）；`notes` 区块关闭时不画 `_draw_notes`；`totals.dual_currency=false` 时不画 Bs 列。坐标、预印底图、只打可变层全部不变。 |
| `app/routers/quotations.py` 等调用方 | 生成 PDF 前 `resolve(session, doc_type, paper, renderer)` 取 `layout` 传入；无自定义模板时传 `None`（走现有默认，零行为变化）。 |

### 7.2 HTML（浏览器打印）

| 文件 | 改造 |
| :--- | :--- |
| `frontend/src/utils/print/receipt.js` | `renderThermalHtml(data)` 读 `data.template`（新增可选字段）：按 `blocks` 顺序与 `options` 拼 HTML；无 `template` 时走现有默认输出（逐字符不变）。`@page size` 取 `thermal80` / `thermal58`。 |
| `frontend/src/mobile/labelPrint.js` | `LABEL_PRESETS` 之上加一层 `template.paper_size` 覆盖；`blocks` 控制 name / barcode / price / 编码区块 / type 是否渲染与行数、条码高度。`PartLabelModal.vue` 与 `MobileLabelsSheet.vue` 复用同一函数。 |
| 模板拉取 | 新增 `frontend/src/composables/usePrintTemplate.js`：内存缓存 + `fetch('/api/print-templates/...')`，离线回退 `localStorage` 上一次生效模板；拉不到就 `null`（走默认）。 |

### 7.3 ESC/POS（打印代理 `print-agent/agent.js`）

| 位置 | 改造 |
| :--- | :--- |
| `renderReceipt(data)`（`agent.js:288`） | 接受 `data.template`：行宽 `LINE_WIDTH` 按纸张取 42 / 32；按 `blocks` 顺序与开关输出（`show_address`、`name_lines`、`show_code`、`show_unit_price`、`show_change`、`footer.text`、`show_thanks`）；字号档只用 ESC/POS 的 1×/2× 两档（`GS !`）。无 `template` 时输出与现在一致。 |
| `print-agent/receipt.test.js` | 增加 58 mm（32 字符）与「关掉单价」两份 golden。 |

### 7.4 设置页（前端）

- 入口：`Respaldos > Empresa` 下新增「Formatos de impresión」分区（或独立 tab，P1 先放分区内折叠）。
- 列表：9 个单据 × 可用纸张/通道；每行显示「默认 / 自定义 vN」徽章。
- 编辑抽屉：左侧字段开关 + 区块上移/下移 + 数值项；右侧实时预览（`GET /api/print-templates/.../preview?doc_type=...`，P1 预览用样例数据或最近一单；P2 加试打）。
- 操作：保存草稿 / 保存并发布 / 版本历史 / 恢复默认。

---

## 八、兼容与升级策略

- 新增表，不改任何既有表；`alembic upgrade` 只多一张 `print_template`，空表即「全部默认」。
- 渲染器全部以「`layout is None` 时保持现有代码路径」为第一原则，确保升级当天的打印输出零变化。
- 备份 / 恢复：备份已整库导出，`print_template` 自动随库进出，无需单独处理。
- 模板里不存金额、不存文案；`body` 有 `schema` 字段，未来升级 schema 时按 `schema` 迁移。

---

## 九、金样测试清单

| # | 用例 | 断言 |
| :--- | :--- | :--- |
| G1 | `sales_order` A4 默认模板 | 与改造前 PDF 文本逐行一致、页数一致 |
| G2 | `sales_order` 关闭 `items.show_unit_price` | 单价列文本消失、合计与税额不变 |
| G3 | `sales_order` `rows_per_page=18` | 分页数 = ⌈行数/18⌉，续页有表头 |
| G4 | `quotation` / `client_statement` / `purchase_order` / `shift_close` / `payroll_slip` 默认 | 各生成 1 份 PDF 不报错、关键字段存在 |
| G5 | `control_interno` 默认 | 每页 ≤18 行、合计只在最后一页、不含预印内容（`include_preprint=False`） |
| G6 | `control_interno` `include_preprint=True` | 底图存在且抬头取系统设置 |
| G7 | 标签 30×50 / 40×60 / 自定义 55×35 | `@page` 尺寸正确；条码可被 zxing 解码为原码 |
| G8 | `thermal80` / `thermal58` HTML | snapshot 一致；58 mm 每行 ≤32 字符（`footer.text` 等） |
| G9 | ESC/POS 默认 / 58 mm / 关闭单价 | `receipt.test.js` golden 字符串一致 |
| G10 | 模板 API | 保存/发布/回滚/重置/校验失败/权限不足 全链路 |

---

## 十、任务拆分

### P1 · 骨架 + 三类纸可配置（先做）

- [x] P1-1 `PrintTemplate` 模型 + 迁移 `print_template`
- [x] P1-2 `app/services/print_templates.py`：注册表、默认模板、严格校验、解析、版本、激活/回滚/重置
- [x] P1-3 `/api/print-templates` 路由 + 挂载 + pytest（本文档同批完成）
- [x] P1-4 设置页「Formatos de impresión」列表 + 编辑器 + 预览（`components/PrintTemplatesPanel.vue`，挂载在 BackupView 新页签；含热敏纸宽 80/58 切换）
- [x] P1-5 PDF 渲染器接模板（`doc_pdf.py` A4 家族 + `quotation_pdf.py` + `control_interno_pdf.py`；`template_layout()` 仅 custom 返回 body，内置默认走旧路径零变化）
- [x] P1-6 HTML 渲染器接模板（`receipt.js` 热敏 80/58 + 区块顺序、`labelPrint.js` 标签自定义尺寸/区块/条码选项、`usePrintTemplate.js` 缓存、`thermalPaper.js`、`usePosPrint.js` 与移动端标签面板接入）
- [x] P1-7 ESC/POS 渲染器接模板（`print-agent/agent.js`：42/32 列按纸宽、区块顺序与全部选项；旧无模板输出不变）
- [x] P1-8 单测与回归（后端打印相关 58 例、前端全量 184 例、`npm run build`；G1–G10 金样脚本与全量回归留待后续批次）

### P2 · 精细化

- [x] 列宽比例（auto / 等宽 / 首列加宽）、对齐方式（auto / left / center）、字号档（small / normal / large）——PDF 类（订单/报价/采购）与 report 类（班结/日结）明细表生效
- [x] 每页行数、续页表头、固定页脚组合（2026-12-25 验收补齐自由排版分页）
- [x] ~~按门店绑定模板（`store_id`）~~ —— 2026-12-23 用户确认单店不需要，取消
- [x] 导入导出模板 JSON（设置页：导出当前草稿 / 导入 JSON 载入编辑器）
- [x] 试打样张（设置页预览区「Probar muestra」：HTML 小票/标签走浏览器打印；PDF 单据由 `POST /api/print-templates/sample/{doc}/{paper}/{renderer}` 用当前草稿 body + 假数据生成样张在新标签页打开，不落账不占号）
- [x] 版本 diff 与回滚界面（版本列表「对比」显示与当前编辑区差异；载入+发布即回滚）

### P3 · 高级

- [x] 预印纸可视化坐标校准（预览纸面直接拖动 + 0.5 mm 方向微调 + 双击居中，支持小数 X/Y 偏移补偿，换打印机不改代码）
- [x] 拖拽排版（仅 A4 与标签）：纸面拖动 / 缩放 / 0.5 mm 吸附 / 重置，保存进模板 positions 并同步预览与真实打印（默认模板输出不变）
- [x] 统一预览器：同一单据一键切 A4 / 预印 / 80 mm / 58 mm
- [x] 模板市场 / 预设库（内置经典 / 紧凑 / 极简 / 完整版式，按单据家族自适应）

---

## 十一、验收标准

- **A4**：关掉单价重打同一单，合计仍对、列不错位、续页表头存在；默认模板输出与改造前一致。
- **预印纸**：默认仍只打可变层，坐标不动；`rows_per_page`、备注开关生效。
- **热敏 80 / 58**：浏览器打印与代理直打字段一致；58 mm 42→32 字符宽不串行；切纸 / 钱箱仍触发。
- **标签**：任意尺寸下条码仍可扫（EAN-13 校验位正确）；自定义 55×35 正常出纸。
- **全局**：空表（不配置任何模板）时输出与升级前逐字节一致。
## 十一、P1 实施结果（2026-12-23）

- 已接入模板的渲染器：PDF（sales_order / quotation / purchase_order / control_interno）、HTML（sales_receipt 热敏 80/58、label 标签）、ESC/POS（sales_receipt）。
- 前端：`api/printTemplates.js`、`composables/usePrintTemplate.js`（localStorage 缓存，只认 `source === "custom"`）、`utils/print/thermalPaper.js`、`components/PrintTemplatesPanel.vue`；`usePosPrint.js` 结账/补打/预览均带 `paper` 与模板。
- 已知未接：PC 端 `components/parts/PartLabelModal.vue` 的标签仍走自带旧版式（与移动端 `labelPrint.js` 独立），留待 P2 统一；PDF 预览在设置页不渲染，靠打印样张验证。

## 十二、P2 实施结果（2026-12-23，进行中）

- **PC 标签统一**：`components/parts/PartLabelModal.vue` 删除自带 `LABEL_PRESETS` / 价格 / 标签 HTML 生成代码，改用 `mobile/labelPrint.js`（`getLabelPreset` / `priceFor` / `displayPrice` / `flattenLabels` / `buildLabelPrintDocument`）；打开时 `refreshPrintTemplate("label","label","html")`，预览与 A4 / 浏览器打印吃 `template`；80 mm 静默位图 `drawLabelCanvas` 也按模板区块开关与 name.lines / show_brand / barcode.format / height_mm / show_text / price.show_usd·show_bs / 编码区块.show_code 绘制。
- **其余单据接入模板（+4 单据 / 4 组合，共 10 单据 / 19 组合）**：`print_templates.py` 注册 `client_statement`（a4，pdf）、`shift_close`（a4，pdf）、`daily_close`（a4，pdf）、`payroll_slip`（a4，pdf）；`client_statement_pdf.generate_client_statement(layout=)` 按 pdf 家族区块开关与顺序组版（header/parties/totals/items/footer）；`doc_pdf.build_shift_close_pdf` / `build_daily_close_pdf` 直接透传 `layout` 给 `build_a4_document`；`build_payroll_slip_pdf` 的 A4 画布按 header.show_company / items / totals / signatures / footer.text / footer 开关绘制；路由 `clients.py`、`pos_shift_reports.py`、`pos_shifts.py`、`payroll_payslips.py` 调用点传 `template_layout(session, "...", "a4")`。
- **金样 G4/G7**：新增 `tests/test_print_templates_docs_render.py` 4 例（四种单据默认可生成 + 自定义模板开关/页脚文本生效）；`frontend/src/mobile/labelPrint.test.js` 加 G7 用例（30×50 / 40×60 预设与 55×35 自定义模板的 `@page`、标签尺寸、A4 网格列数）。G1/G2/G3/G5/G6 在 `tests/test_print_templates_render.py`，G8 在 `receipt.template.test.js`，G9 在 `print-agent/receipt.test.js`，G10 在 `tests/test_print_templates.py`。
- **P2 已完成**：导出 / 导入模板 JSON（面板工具条，导出当前草稿，导入后载入编辑器待保存）、版本对比（版本条「对比」列出 enabled / 选项 / 顺序 / paper_size 差异）。新增词条 9 条写入 `phrasebook.js`。
- **P2 未完成**：列宽比例 / 对齐 / 字号档、试打样张（不落账）、按门店绑定模板（store_id）仍在清单待做。

## 十三、P2 参数补齐（2026-12-23）

- **专属区块家族**：`print_templates.py` 增加 `DOC_FAMILY`（client_statement→statement、shift_close/daily_close→report、payroll_slip→payslip）与 `doc_family(doc_type, paper)`；`get_meta()` 返回 `doc_families`，前端面板按单据家族取 `block_defs`。四种单据不再复用 PDF 的 21 项通用参数，只暴露真实生效的选项：
  - statement（5 区块 / 7 项）：`header.show_title / show_date / title_color`、`parties.show_company / show_client`、`totals`、`items`、`footer.text`。
  - report（8 区块 / 12 项）：`header.show_company / show_doc_no / title_color`、`parties.show_company / show_client`、`meta`、`items.rows_per_page / compact / font_size / align / column_width`、`totals`、`notes`、`signatures`、`footer.show_page_numbers / text`。
  - payslip（5 区块 / 2 项）：`header.show_company`、`items`、`totals`、`signatures`、`footer.text`。
- **PDF 明细表精细化**：`doc_pdf._items_table(..., font_size, text_align, width_mode)`；`build_a4_document` 读取模板 items 的 `font_size`（0.88 / 1.0 / 1.16 缩放字号与行距）、`align`（全部列强制左/居中）、`column_width`（auto / equal / first_wide 42%+58% 均分）。
- **对账单**：`generate_client_statement` 额外支持 `header.show_title` / `show_date` 开关。
- **测试**：新增 `test_items_table_font_align_and_column_width_options`、`test_g4_client_statement_header_title_date_switches`；打印模板与对账单/工资条测试 47 例通过，前端 49 文件 / 185 例通过。
- **仍未做**：按门店绑定模板（API 尚无 store_id 参数）、试打样张、A5/Letter 实际出纸尺寸（A4 渲染器固定）。

## 十四、A5 / Letter 与试打样张（2026-12-23）

- **A5 / Letter 实际出纸**：`doc_pdf._fit_pdf_to_paper(pdf_path, paper)` 用 PyMuPDF 把 A4 排版结果等比缩放到 A5 / Letter 页面并居中；`build_a4_document`、`build_order_pdf`、`build_purchase_order_pdf`、`quotation_pdf.build_quotation_pdf` 增加 `paper` 参数并在构建后调用缩放。
- **接口**：`quotations.py` 的 `generate_and_save_quotation` / `download_existing_pdf` / `download_a4_pdf` / `download_quotation_image` 与 `purchase_orders.get_purchase_order_pdf` 增加可选 `?paper=a4|a5|letter`（非法值 400），按所选纸张解析模板（`template_layout(..., paper)`）并传给构建器；默认仍为 a4。前端打印入口暂未加纸张选择器，目前默认 a4。
- **试打样张**：`PrintTemplatesPanel.vue` 预览区新增「Probar muestra」按钮，把当前预览 HTML（热敏小票 80/58 或价格标签）写入隐藏 iframe 调用浏览器打印，纯样例数据、不落账不占号；PDF 单据在设置页无预览，未提供试打。
- **按门店绑定**：未做——仓库没有门店（Store）模型，`PrintTemplate.store_id` 仅预留列。
- **测试**：`tests/test_print_templates_render.py` 新增 `test_order_paper_a5_and_letter`（断言 A5 ≈ 419.53×595.28pt、Letter 612×792pt、A4 不变）；后端模板/对账单/工资条 47+1 例通过，前端全量 49 文件 / 185 例通过。

## 十五、前端纸张选择器与 PDF 试打（2026-12-23 收尾）

- **纸张选择**：`utils/print/pdfPaper.js` 用 localStorage `novapos_pdf_paper` 保存 PDF 纸张（a4 / a5 / letter，默认 a4）；设置页「Formatos de impresión」顶部新增「Papel PDF」分段选择。`orderA4.js`（订单/报价单 A4 打印）与采购单两处 PDF 请求（`ProcurementCenterView.vue`、`PurchaseOrderModal.vue`）自动追加 `&paper=`（a4 不追加）。
- **PDF 试打样张**：新增 `app/services/print_samples.py`（固定假数据覆盖全部 8 种 PDF 家族单据、14 个组合，A5/Letter 走 `_fit_pdf_to_paper`）；路由 `POST /api/print-templates/sample/{doc_type}/{paper}/{renderer}`（settings:manage，body 传当前未保存草稿 `{ body }`，返回 `application/pdf`）。设置页选中 PDF 组合时「Probar muestra」调用该接口并在新标签页打开样张。
- **测试**：`tests/test_print_template_sample.py` 4 例（全组合可出 PDF / 草稿 footer 生效且页面是 A5 尺寸 / 接口返回 PDF 且不写库 / 非法组合 404、非法 body 400）。

## 十六、P3 可视化排版：A4 / 标签自由布局（2026-12-24）

- **模板模型**：`body.positions` 可选映射——A4（pdf 家族：销售单 / 报价单 / 采购单）支持 `header / parties / items / totals / notes / signatures` 的 `x_mm / w_mm`；标签（label 家族）支持 `name / barcode / price / 编码区块 / type` 的 `x_mm / y_mm / w_mm / h_mm`。后端 `_validate_positions` 按家族白名单校验区块、字段与范围；默认模板不写 positions，缺失时仍走流式版式。
- **A4 PDF**：`doc_pdf.py` 通过 ContextVar 把区块左偏移 / 宽传给 header、parties、items、totals、notes、signatures；表格显式左对齐，items 左侧加前导空列实现 x 偏移；totals 在指定宽度时直接填满区块并随之移动 / 缩放。默认输出保持原路径。
- **预览 / 标签**：`pdfPreview.js` 对 `sales_order / quotation / purchase_order` 区块输出 `margin-left / width`；`labelPrint.js` 只有全部启用区块都有合法盒模型时切换 `.label.positioned` 绝对定位，否则回退流式版式。
- **编辑器交互**：工具栏「Diseño libre」进入自由排版；A4 水平拖动区块 + 拖右侧手柄改宽；标签 2D 拖动 + 拖右下角改宽高；0.5 mm 吸附，实时 mm 提示，双击恢复初始 / 自动，重置排版清空 positions 并退出；模板导入导出与版本对比保留并展示 positions。
- **测试**：后端 `test_print_templates.py` 新增 positions 校验用例、`test_print_templates_render.py` 新增 A4 位移 / 宽度 / 合计定位与默认输出不变用例；前端 `labelPrint.test.js` 新增绝对定位与缺失回退用例、`pdfPreview.test.js` 新增样式用例。打印相关后端 103 passed，前端全量通过，vite build 通过。

## 十七、P3 统一预览器：跨纸张与打印引擎一键切换（2026-12-24）

- **切换模型**：新增 `frontend/src/utils/print/previewSwitcher.js`，将销售单（`sales_order`）、预印 Control Interno（`control_interno`）、收银小票（`sales_receipt`）归入同一「销售单据」预览组；编辑器顶部统一显示「Formato de impresión」纸张 chips，一键在 A4 / A5 / Carta / Preimpreso / 80 mm / 58 mm 间切换；其他单据仍只显示自己的纸张。
- **打印引擎**：当前纸张存在多个渲染器时显示「Motor de impresión」chips（如收银小票的 Navegador / ESC/POS）；跨单据切纸张时优先沿用当前引擎，否则选择可直接预览的 HTML 引擎。切换前若有未保存草稿会先确认放弃；异步切换增加请求序号，防止快速连点套用过期的响应。
- **统一预览体验**：预览区标题旁增加当前纸张 · 引擎徽标；ESC/POS 模板与 HTML 热敏共用同一份热敏 HTML 近似预览并标注「Vista aproximada」，纸面拖拽 / 缩放 / 校准 / 自由排版 / 试打样张统一在同一工具栏。
- **词条与测试**：`phrasebook.js` 新增 Motor de impresión / Navegador / Vista aproximada / Seleccione un formato para ver la vista previa. 并重建 JSON；新增 `previewSwitcher.test.js` 4 例。前端全量 53 文件 / 234 tests passed，i18n:check、vite build 通过；后端打印相关回归通过。

## 十八、P3 模板预设库：经典 / 紧凑 / 极简 / 完整（2026-12-24）

- **预设服务**：新增 `app/services/print_template_presets.py`，按单据家族（pdf / preprint / thermal / label / report / statement / payslip）从内置默认模板生成 4 套完整且通过 `validate_body` 的预设：`classic`（与默认完全一致）、`compact`（紧凑字号 / 更少字段与更窄页边距）、`minimal`（只保留核心区块与列）、`detailed`（完整信息 / 更多区块和可读行高）。所有组合均保证 4 套互不相同，默认模板零改动。
- **接口**：`GET /api/print-templates/presets/{doc_type}/{paper}/{renderer}` 返回预设列表与 body，任意已登录账号可读；前端 `printTemplatesApi.presets()` 在编辑器载入组合时并行加载，失败不影响正常编辑。
- **编辑器**：左侧栏顶部新增「Diseños predefinidos」2×2 预设卡片（带迷你版式线框示意 + 当前选中态 + 说明），点一下把版式应用到草稿，支持撤销（Ctrl+Z）后再保存；保留用户已填写的页脚 / 感谢语 / 标题 / 自定义列名 / 列宽对齐 / 标签纸尺寸 / 打印份数，清除手工 positions；内容与预设版式不一致时显示「Personalizado」。
- **测试**：后端新增 `tests/test_print_template_presets.py` 5 例（全组合校验、各家族字段、接口与 404）；前端新增 `templatePresets.test.js` 3 例。前端全量 54 文件 / 237 tests passed，i18n:check、vite build 通过；后端打印相关 108 passed。

## 十九、行业通用化彻底清理（2026-12-24）

按「NOVA POS 行业通用」定位，完成一轮全仓库清理，移除界面、示例、种子数据、测试夹具与文档中的行业限定词（旧行业零件名、编码缩写、适用车型、维修厂称呼等）：

- **打印模板与样张**：标签区块文案改为「Código y referencia」「Mostrar código del producto」「Tipo / categoría」「Mostrar categoría」；A4/标签样张、PDF 预览与前端打印样例统一为 `Comercial Ejemplo, C.A.` / `Producto de ejemplo` / `SKU-xxx`。
- **演示种子**：`scripts/seed_year_standard.py` 重写为通用零售批发目录（食品饮料、清洁、文具、个护、家居、五金、电子、纺织、玩具、宠物、园艺 12 类），供应商与客户名称全部通用化。
- **词库**：`phrasebook.js` 清除全部旧行业术语与行业示例词条（含 9 条重复旧词条），并新增 4 条打印标签译文；已重建 `phrasebook-{zh,en,es}.json`。
- **导入兼容**：商品导入与标签名单只接受通用表头（`Código / SKU / Código interno / Referencia`），移除旧行业表头别名；错误码同步改名。
- **文案与测试**：库存审计日志前缀由旧词改为 `Código:`；后端/前端/e2e 测试夹具和文档统一通用化。
- **验证**：后端受影响 37 个测试文件 `328 passed, 1 skipped`（另打印与导入专项 85 passed）；前端 `i18n:check`、Vitest `237 passed`、`vite build` 通过；已重启 8000 后端。

## 二十、内部字段与接口彻底通用化（2026-12-24 续）

在十九节可见层清理之后，把 API JSON 与代码内部沿用的旧行业命名也全部改成通用字段：

- **API / 模型字段**：商品编码统一为 `code`（不再附带旧别名键）；`InventoryTransaction.part_code`、`OrderItem.code`、`OrderRefundLine.code`；第二档批发价统一为 `mayor2_price`（原列与接口字段同步改名）。`/api/parts` 与 `/api/products` 路径别名保留。
- **打印模板 schema**：标签编码区块键改为 `product_code`，选项改为 `show_product_code`（内部编码选项仍为 `show_code`）；预设、移动端标签、标签编辑弹窗与 PDF 预览同步更新。
- **价格档位与旧客户类型**：移除历史维修厂型客户类型别名映射，保留 `Normal / Mayor 1 / Mayor 2 / Mayor 3 / Especial`；FMCG 档位值如存在旧值同步迁到 `mayor2`。
- **数据库迁移**：新增 `alembic/versions/c8e4f0a2d3b5_generic_field_names.py`：重命名四组旧列（商品第二档批发价、订单/退款明细商品编码、库存流水商品编码）及对应索引/约束；把报价单、采购单、挂单、审计快照、打印模板 JSON 内的旧键迁移为新键；`downgrade` 可逆。
- **前端本地缓存**：IndexedDB 版本升到 v4，重建商品与移动快照只读缓存，并原地迁移待同步离线单中的旧商品字段键；打印模板 localStorage 缓存前缀升到 v2。
- **测试与验证**：后端受影响 130+ 测试文件分批回归；前端全量 Vitest、i18n:check、vite build 通过；迁移在真实 Postgres 克隆库升降级验证后执行。

## 二十一、A4 区块二维自由排版（2026-12-24 续）

- **坐标模型**：`body.positions` 的 pdf 家族区块（header / parties / items / totals / payments / notes / signatures）支持 `x_mm / y_mm / w_mm / h_mm`；坐标原点为页边距内内容区左上角，默认页边距 16mm、底部预留 34mm，内容区 178×247mm。任意区块带 `y_mm` 或 `h_mm` 即启用 A4 二维排版。
- **后端渲染**：`doc_pdf.build_a4_document` 新增绝对定位分支：固定区块用 `KeepInFrame` 按坐标/宽高绘制（内容超框自动缩放），`items` 明细表放入独立 Frame，行数超出框高自动续页；`payments` 纳入可定位区块；缺失二维坐标的区块按原有顺序向下占位。原有 x/w 流式排版路径保持不变。
- **预览**：`pdfPreview.js` 对启用二维排版的 A4 模板输出 `.pdf-canvas.positioned` 绝对定位预览，页边距与真实 PDF 对齐（16mm 默认 / header 自定义 5–20mm），隐藏已并入 header 的 meta 与页脚区块，并补齐缺失坐标区块的顺序占位。
- **编辑器**：`PrintTemplatesPanel.vue` A4「Diseño libre」升级为二维自由排版——首次进入自动采集当前流式区块坐标（0.5mm 网格），区块可上下左右拖动、拖右下角手柄调宽高；带内容边缘/中心与其它区块边线/中线的吸附辅助线（约 2mm 阈值）、越界钳制并提示「Límite de página」、区块重叠检测标红并在工具栏显示「Bloques superpuestos: N」、双击恢复进入排版前的初始盒模型、重置排版清空 positions 并退出。标签排版沿用同一套交互（修复缩放累计位移）。
- **词条**：`phrasebook.js` 新增二维拖动说明、重叠提示、页面边界提示并重建 `phrasebook-{zh,en,es}.json`。
- **测试与验证**：后端 `test_print_templates.py` / `test_print_templates_render.py` 更新并新增 A4 二维移动/缩放/付款区块渲染与明细超框续页测试，58 passed；前端 `pdfPreview.test.js` 新增二维绝对定位、payments、缺失坐标占位测试，全量 54 文件 / 239 tests passed；`i18n:check`、`vite build` 通过；后端已重启并返回 ready。

## 二十二、A4 自由排版多页预览与超框提示（2026-12-24 续）

- **多页预览**：`pdfPreview.js` 预览页改为 `.page-wrap` + 页码标签结构，新增导出 `paginateItemRows(rowHeights, headerHeight, firstCapacity, laterCapacity)`；`PrintTemplatesPanel.vue` 在预览 iframe 加载后按实际 DOM 行高把 A4 二维模板中超出 `items` 区块框高的明细行拆到后续整页（每页重复表头、沿用 items 的 x/宽度、整页内容区高度，与 PDF `later_frame` 一致），页码自动更新为 `Página 1 / N`。
- **超框提示**：新增 `refreshPreviewOverflow` 检测每个 `.pdf-canvas.positioned .pdf-block` 的滚动尺寸是否超过盒模型；超框区块显示琥珀色警示边框和「Excede el bloque」角标，工具栏下方显示超框数量提示，拖动/缩放时实时更新（拖拽结束后重新分页）。
- **测试与验证**：`pdfPreview.test.js` 新增明细分页单元测试（首块容量 + 后续整页容量 / 全部放得下 / 单行超高强制推进）与页面包裹断言，27 tests passed；前端全量 54 文件 / 242 tests passed，`i18n:check`、`vite build` 通过。

## 二十三、A5 / Letter 自由排版（2026-12-24 续）

- **语义对齐后端**：订单 / 报价单 / 采购单的 A5、Letter PDF 仍由 A4 逻辑版式等比缩放居中生成（`_fit_pdf_to_paper`），因此自由排版坐标统一使用 A4 逻辑内容区 178×247mm；`positions` 校验与 PDF 渲染天然兼容，无需改模板 schema。
- **前端入口**：`PrintTemplatesPanel.vue` 的「Diseño libre」从仅 A4 扩展到 `a4 / a5 / letter`（销售单 / 报价单 / 采购单）；A4 逻辑画布坐标拖动、调整宽高、吸附、越界/重叠、双击复位同样生效，后端 PDF 按纸张缩放输出。
- **预览缩放**：`pdfPreview.js` 对订单类模板新增 `.paper-stage` + `.paper-page` 结构：内部始终按 A4 逻辑页面（794×1123px、页边距/内容区与后端一致）排版，再按目标 A5/Letter 纸张尺寸等比缩放并居中（Letter 保留左右留白）；多页预览续页也克隆同样的缩放舞台；继续与真实 PDF 的缩放比例一致。
- **测试与验证**：后端 `test_print_templates_render.py` 新增 `test_positions_2d_scale_on_a5_and_letter` 验证 A5/Letter 纸张尺寸、VALERY 缩放坐标与付款/合计文本，打印模板测试 59 passed；前端 `pdfPreview.test.js` 新增 A5/Letter 逻辑画布缩放与二维坐标样式测试，28 passed，全量 54 文件 / 243 tests passed；`i18n:check`、`vite build` 通过；后端无需改动，现有服务健康检查 200。

## 二十四、区块样式参数（字号 / 对齐 / 内边距 / 边框 / 底色）（2026-12-24 续）

- **数据模型**：`positions[block]` 在原有 `x_mm / y_mm / w_mm / h_mm` 基础上新增样式字段（仅 PDF 订单类模板开放）：`font_scale`（70–150，默认 100）、`align`（auto/left/center/right）、`padding_mm`（0–10）、`border`、`border_width_mm`（0.1–2）、`border_color`、`background_color`（#RRGGBB 或留空）。标签模板仍只允许 x/y/w/h。
- **后端 PDF**：`doc_pdf.py` 的二维绝对定位分支按区块生成独立样式：`_styled_block_styles` 等比缩放 ParagraphStyle 字号并按对齐覆盖文本对齐；`_wrap_block_flow` 给固定区块加内边距/边框/底色；明细表在 `_items_table` 内通过 TableStyle 处理内边距/边框/底色并允许 `text_align=right`。旧模板没有样式字段时输出不变。
- **预览与编辑**：`pdfPreview.js` 把样式写进 `.pdf-block` 的行内样式（字号百分比、text-align、padding、border、background）并输出 `data-block-align`，预览与 PDF 使用同一套配置；`PrintTemplatesPanel.vue` 的自由排版工具栏新增区块选择按钮与区块样式面板（字号、对齐、内边距、边框开关/粗细/颜色、底色开关/颜色、重置样式），样式与位置/宽高一起保存到 `positions`，拖动/缩放/双击复位不会丢失样式。
- **多语言**：新增 `Bloque`、`Estilo del bloque`、`Seleccione un bloque para ajustar su estilo`、`Tamaño de fuente`、`Alineación`、`Relleno interior (mm)`、`Borde`、`Grosor (mm)`、`Color de fondo`、`Restablecer estilo` 等西/中/英词条并重建 JSON。
- **测试与验证**：后端新增 `test_positions_style_fields_validate`（含范围/枚举/颜色/标签拒绝）与 `test_positions_2d_block_style_applies_to_pdf`（字号放大、内边距位移、红色边框、浅色底色、付款区块样式），打印模板测试 61 passed；前端 `pdfPreview.test.js` 新增 2 个样式断言（共 30 tests），全量测试、`i18n:check`、`vite build` 通过；本地后端已重启并健康检查 200。

## 二十五、删除草稿功能（2026-12-24 续）

- **后端**：`print_templates.delete_drafts()` 仅删除 `status=draft` 的记录，不影响 `active` 与 `archived`；`DELETE /api/print-templates/{doc_type}/{paper}/{renderer}/draft` 支持可选 `?version=N` 删除单个草稿，不传则删除该组合全部草稿，写 `PRINT_TEMPLATE_DELETE_DRAFT` 审计日志，需要 `settings:manage` 权限。
- **前端**：模板编辑器底部新增「Eliminar borrador」按钮（存在草稿时显示），版本历史里每个草稿版本也新增「Eliminar」按钮；删除前二次确认并提示会丢弃未保存修改，删除后自动重新加载当前生效/内置默认版本并刷新草稿标记。
- **验证**：后端新增 `test_delete_draft_deletes_only_drafts_and_keeps_active_history` 覆盖单草稿删除、全部草稿删除、幂等空删除、拒绝删除 active 版本、权限 403 与审计日志，打印模板测试 62 passed；前端全量 245 tests、`i18n:check`、`vite build` 通过；本地后端已重启健康检查 200。

## 二十六、模板编辑器三栏布局重构（2026-12-24 续）

- **三栏结构**：`PrintTemplatesPanel.vue` 桌面端改为「左侧 264px 区块列表 + 中间最大化预览画布 + 右侧 304px 属性面板（`print-inspector`）」；窄屏保持纵向堆叠，编辑器内部独立滚动，页面与编辑器均无横向溢出。
- **左侧去噪**：预设库默认折叠为一行，标题下方显示当前预设；展开后 2×2 卡片改为图标在上、名称换行不截断；区块行只保留拖拽手柄、显示开关、名称（点击展开选项）与「⋯」菜单，展开/收起、恢复选项、上移、下移收进菜单（底部区块自动向上展开）；「Ajustes básicos」保持折叠；版本历史保留。
- **中间画布**：预览工具栏收拢为画布上方单行（纸张 · 引擎徽标、缩放、适应宽度、Diseño libre、试打样张）；PDF 订单类模板首次载入在 100% 缩放时自动按画布宽度适配（不写入本地缩放偏好）；自由排版说明收为一行提示条；预览区高度随三栏撑满视口。
- **右侧属性面板**：未进入自由排版时展示当前单据、纸张/引擎、版本与预设信息；进入后提供重置排版、重叠提示、区块选择网格；选中区块后先显示「Posición y tamaño (mm)」X/Y/宽/高输入，再显示字号、内边距、对齐、边框、底色与重置样式。几何输入修复为按 `x/y/w/h` 写入拖拽保存通道，输入 X/Y 时自动收窄宽/高以留在页面内容区内；内容区尺寸按 header 的 `page_margin_mm` 动态计算（默认 16mm → 178×247mm），与预览和 PDF 渲染保持一致。
- **底部操作分层**：左侧低频/危险操作收进「Más」下拉菜单（导出 JSON、导入 JSON、删除草稿、恢复默认，按现有条件显示），右侧固定「Guardar borrador」次按钮与「Guardar y publicar」主按钮。
- **验证**：`npx vitest run` 54 文件 / 245 tests passed，`npm run i18n:check`、`npm run build` 通过；Playwright 实测 A4 自由排版三栏布局、预设展开、区块菜单、Más 菜单、X/W/Y 几何输入与撤销恢复（预览头部按 12/10mm 定位且无超框）、80 mm 小票编辑器均正常，页面横向滚动宽度等于视口。

## 二十七、编辑器画布最大化与「仅画布」模式（2026-12-25 续）

- **顶部单行合并**：`PrintTemplatesPanel.vue` 把原「标题/操作行 + 纸张/引擎切换行」两行合并为一行（窄屏自动换行）；左侧为单据标题、纸张与引擎芯片，右侧为「Solo lienzo」、撤销/重做、未保存标记与关闭，垂直释放约 42px。
- **画布去噪**：中间栏内边距收紧为 `p-2`；自由排版说明从独立提示条移入预览工具条内并单行截断（悬浮显示全文，`print-layout-bar` 标识保留）；预览工具条在桌面端强制单行不换行；超框提示内边距收紧；底部操作栏 `px-4 py-2`；iframe 注入样式把 `.viewport` 内边距从 18px 收紧为 10px/16px、间距 5px。
- **自动适应宽度**：PDF 预览首次加载不再要求当前缩放为 100%，直接按画布宽度适配（不写入本地偏好）；适配宽度按 `frame.clientWidth - 28` 计算，常规三栏下 A4 由约 80–90% 提升到 105% 满宽。
- **仅画布模式**：顶部新增「Solo lienzo / Mostrar paneles」切换（`print-focus-toggle`，`aria-pressed`），激活后隐藏左右栏并切换为单列网格，画布占满弹窗宽度并重新适配缩放（1512×900 下 A4 实测 180%）；退出后恢复三栏与 105% 缩放，关闭编辑器自动退出仅画布模式。
- **词库与验证**：`phrasebook.js` 新增 `Solo lienzo`（仅画布 / Canvas only）与 `Mostrar paneles`（显示面板 / Show panels），重建 `phrasebook-{zh,en,es}.json`；打印相关 11 文件 / 75 tests、`npm run i18n:check`、`vite build` 通过；Playwright 实测 1512×900 A4 普通模式（预览 iframe 879×672、起点 y=147、缩放 105%）、自由排版（工具条保持单行 46px、提示可见）、仅画布模式（iframe 1447×672、缩放 180%）、恢复三栏与 80 mm 小票切换均正常。

## 二十八、全高悬浮画布与缩放优化（2026-12-25 续）

- **顶部信息全部移入画布悬浮层**：删除编辑器顶部独立的标题/纸张切换栏与预览工具条，主三栏从弹窗顶部直接开始；1512×900 下预览 iframe 由 `879×672 / y=147` 提升为 `897×801 / y=27`（可用高度 +129px、起点上移 120px），左栏、画布、右栏均用满弹窗高度（底部仍保留保存操作栏）。
- **左上角单据胶囊**：`print-preview-switcher-toggle` 默认只显示 `单据 · 纸张 + 引擎` 一枚半透明胶囊；点击展开 `print-preview-switcher-popover`，内含标题/副标题、A4·PDF 徽标（`print-preview-format-badge`）、纸张芯片与引擎芯片（保留原 `print-preview-switcher` / `print-combo-*` / `print-renderer-*` 标识），选择后自动收起。
- **右上角窗口操作**：仅画布/显示面板、撤销/重做、未保存标记、关闭悬浮在弹窗右上角（`print-editor-window-controls`）；普通模式浮于 304px 右栏上方（右栏增加 `pt-12` 避让），仅画布模式浮于画布右上角。
- **底部悬浮工具条**：缩放簇（−、百分比菜单、+）、适应宽度、适应页面（`print-preview-fit-page`）、自由排版、校准、试打样张收进画布底部居中半透明工具条（`print-preview-toolbar`），不再占用独立行；自由排版说明与超框警告改为画布顶部居中悬浮胶囊（`print-layout-bar` / `print-preview-overflow`），校准条改为底部悬浮层。
- **缩放优化**：
  - 步进由 ±25% 细化为 ±10%；点击百分比打开缩放菜单（`print-preview-zoom-menu`）：50/75/100/125/150/200% 预设 + 适应宽度 + 适应页面；Ctrl+滚轮 ±10%，Ctrl+`+`/`-`/`0` 放大/缩小/100%。
  - 新增 `fitPreviewToPage`：按画布宽高同时适配整页（1512×900 下 A4 为 65%，整页与工具栏均可见）；`fitPreviewToWidth` 在常规三栏为 110%、仅画布模式为 180%。
  - 用 `fitMode` 记录「适应宽度 / 适应页面 / 手动」：处于适应模式时窗口缩放或切换仅画布会自动重新适配（1512→1280：宽度 110%→80%，页面 65%→60%），手动缩放（如 150%）后窗口变化保持不变。
  - 预览 `.viewport` 改为 `align-items:flex-start` + 子项左右 `margin:auto` 并加底部 76px 留白：放大超出画布后左边缘仍可完整滚动到（150% 时页面 left=15px，不再出现 flex 居中裁掉左侧的问题），底部可滚过悬浮工具条。
- **词库**：新增 `Ajustar a la página`（适应页面 / Fit to page）、`Zoom`（缩放 / Zoom），重建 `phrasebook-{zh,en,es}.json`。
- **验证**：前端全量 54 文件 / 245 tests、`npm run i18n:check`、`vite build` 通过；Playwright 实测 1512×900 普通/缩放菜单/适应页面/150% 手动缩放/仅画布/自由排版（工具条保持单行 46px、顶部提示不挤压画布）、1280×800 布局、80 mm 小票胶囊切换与自由排版拖拽（头部区块拖动后几何面板 X=0 / Y=3.5mm）均正常，页面无横向溢出。

## 二十九、画布平移（手形工具 / 空格 / 鼠标中键）（2026-12-25 续）

- **三种平移方式**：底部悬浮工具条最左侧新增手形工具按钮（`print-pan-toggle`，`aria-pressed` 表示激活，激活时高亮），点击后鼠标左键拖动即可平移画布；任意时刻按住空格并拖动临时平移，松开恢复；鼠标中键拖动随时平移，不切换模式。
- **不与编辑冲突**：平移监听在 iframe 捕获阶段拦截，命中条件为「手形模式 / 空格按住 / 中键」之一；此时阻止原有区块拖拽排序与自由排版拖动，自由排版默认（未开手形、未按空格）左键拖动仍正常移动区块，区块位置与草稿数据不受平移影响。
- **滚动画布与光标反馈**：平移直接修改 iframe 的 `scrollingElement.scrollLeft/scrollTop`，缩放（CSS zoom）下位移与鼠标移动保持 1:1；手形/空格时画布内显示 `grab` 光标，拖动中显示 `grabbing`，关闭编辑器、弹窗隐藏、切换单据或窗口失焦时自动复位状态；空格键在输入框内不拦截，避免影响参数编辑。
- **词库**：`phrasebook.js` 新增 `Mover lienzo`（移动画布 / Pan canvas），重建 `phrasebook-{zh,en,es}.json`。
- **验证**：前端全量 54 文件 / 245 tests、`npm run i18n:check`、`vite build` 通过；Playwright 实测 150% 缩放下手形拖动（0,0→140,120）、中键拖动（140,120→60,50）、空格+拖动（0,0→70,60）；自由排版中普通拖区块仍改变几何（Y=3.5mm），手形模式下拖同一区块改为平移（scroll 60,40）且几何不变；普通/手形/空格状态的光标分别为 auto/grab/auto；1280 宽度下工具条 640px 仍在画布内单行显示。

## 三十、打印模板编辑器页面检查修复（2026-12-25 续）

- **左栏中英西混排**：从 `app/services/print_templates.py` 提取默认模板全部 229 个 `label`（区块名称与区块选项），在 `frontend/src/locales/phrasebook.js` 末尾补齐原缺失的 181 条中文/英文词条（另补 `Mostrar teléfono de la empresa`），重建 `phrasebook-zh.json` / `phrasebook-en.json` 至 4660 条；校验 229 个标签缺译数为 0，打印模板编辑器中不再出现西语原文。
- **开关选项换行错位**：`PrintTemplatesPanel.vue` 中区块选项（含通用区块与「纸张/版式」选项）的布尔类型行改为 `flex items-start justify-between gap-2` 不换行布局，标签 `min-w-0 flex-1`，复选框 `mt-0.5 shrink-0` 固定右对齐；长标签（如「显示公司 Logo（来自设置）」）不再把复选框挤到下一行。
- **自由排版进出误报未保存**：进入自由排版时记录 `layoutEntryDraft` / `layoutEntryPositions` 并标记自动坐标采集；`dirty` 计算在「仅发生进入时的自动采集、几何未改」时按进入前状态比较；退出时若未手动改动则自动还原 `positions` 与草稿/撤销历史（仅当进入前无未保存改动时重置历史）；切换单据、应用预设、清空排版、关闭编辑器等路径均清理该临时状态。
- **适应宽度 / 适应页面不复位滚动**：新增 `resetPreviewScroll`，`fitPreviewToWidth` / `fitPreviewToPage` 在重新适配缩放后把 iframe 的 `scrollingElement.scrollLeft/scrollTop` 归零，修复画布平移后点击适应按钮仍停在原偏移位置的问题。
- **验证**：`npm run i18n:check`、`npx vitest run`（54 文件 / 245 tests）、`npm run build` 通过；Playwright 中文界面实测头部区块文案全中文、长选项行标签与复选框同一行且复选框右对齐、仅进出自由排版期间与退出后均不显示「未保存的更改」且撤销按钮禁用、自由排版拖动区块后仍显示未保存、200% 平移（scroll 120,90）后点适应宽度回到 (0,0)（135%），再次平移（80,70）后点适应页面回到 (0,0)（70%）。


## 三十一、打印模板整体验收与分页补齐（2026-12-25 续）

- **全组合验收**：中文界面逐项打开 10 类单据共 19 个模板组合（销售订单 / 报价单 / 采购单 A4·A5·Carta、预印纸、80/58mm 小票 HTML·ESC/POS、价格标签、客户对账单、交班 Z 单、日结单、工资单），全部组合左栏无西语标签残留、全部布尔选项标签与复选框同行且复选框右对齐、预览非空、支持自由排版的组合仅进出不产生「未保存的更改」。验收过程中未发现其他产品问题；修正了客户对账单逾期天数测试写死「23 天」导致跨天失败的问题（改为按当日日期动态计算）。
- **自由排版每页行数补齐**：此前 `items.rows_per_page` 仅流式 PDF 生效，A4 自由排版分支忽略该选项；`app/services/doc_pdf.py` 现按「首页 items 框高 / 续页整页内容区高 + 每页最多 N 行」对明细行贪心分块，块间插入分页并重建带重复表头的表格，与前端预览 `paginateItemRows` 规则一致。
- **续页模板修复**：自由排版 story 开头加入 `NextPageTemplate("later")`，从第二页起真正使用 `later_frame`，续页只延续明细表并重复表头，不再重复绘制首页的表头/客户/合计/付款/备注等绝对定位区块；固定页脚文本与「第 X 页 / 共 Y 页」在每页保留。
- **前端预览同步**：`renderPdfPreviewHtml` 在自由排版的 items 区块输出 `data-rows-per-page`，`paginateItemRows` 新增每页行数上限参数，`PrintTemplatesPanel.vue` 分页时传入；预览在每页 3 行设置下正确拆成 3+3 行两页且续页保留表头。
- **操作流程验收**：Playwright 在工资单模板上完成编辑 → 保存草稿 → 版本历史/对比 → 导出 JSON → 修改后导入 → 再次保存草稿 → 保存并发布（生成 active 版本且 body 生效）→ 再次编辑保存草稿 → 删除草稿（确认弹窗后草稿清空、active 保留）→ 恢复默认（回到内置且 active 清空）；测试结束后已清理测试产生的版本记录并确认 19 个组合均恢复内置无草稿状态。
- **翻译补齐（复查）**：全量审计元数据 266 个可见标签、`PrintTemplatesPanel.vue` 132 个 `$tv/localize` 字面量、全部模板预设名称/描述后，补齐遗漏的 `Carta`（Letter / Letter）、`Preimpreso`（预印表单 / Preprinted）、`PDF (reportlab)`、`Impresión del navegador (HTML)`、`Impresión directa ESC/POS (agente)`、`SKU / Ref` 词条（zh/en 各 4666 条）；修复顶部默认纸张按钮 `opt.label`、单据卡片纸张摘要、切换器纸张芯片与提示中直接显示西语未走 `$tv` 的问题，中文界面逐层打开切换器/预设/基础设置/版本/更多/全部区块后不再出现西语纸张或引擎名称。
- **验证**：新增 `test_a4_positions_2d_rows_per_page_repeats_header_and_footer`（40 行 / 每页 18 行 → 18+18+4 三页，首页有公司抬头、续页无抬头但有表头和页脚/页码）；前端 `pdfPreview.test.js` 新增每页行数上限与 `data-rows-per-page` 用例。后端全量 `pytest` 1871 passed / 12 skipped（打印模板相关 86 passed）；前端 `i18n:check`、`npx vitest run`（54 文件 / 247 tests）、`npm run build` 均通过。
