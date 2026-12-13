# USER GUIDE — 日常使用手册

最后核对：2026-12-13（对应版本 `4.12.4`；对照 `frontend/src/App.vue`、`plugins/registry.js`、`components/` 与 `useI18n.js`）

> 界面默认是西班牙语。本手册用中文说明，括号里是界面上的西语按钮/菜单名。
> 这份是**业务用户手册**；清库、注入演示数据请看 `DATA_TOOLS.md`。

## 1. 谁用哪部分

| 角色 | 主要用 |
|---|---|
| 老板 / 店长 | 总览、财务、报表、员工权限、系统设置 |
| 收银员 | 开单、收款、挂单、`Historial`、退出登录 |
| 仓管 | 商品库存、入库/出库、盘点、采购收货 |
| 采购 | 供应商、采购订单、补货建议、付款 |
| 会计 | 财务、费用、`Contabilidad` 台账/IVA、报表、客户/供应商对账 |

角色只是权限模板，创建员工后仍可逐项勾选权限。没有 `data:cost_view` / `data:profit_view` 的账号看不到成本、进价和利润。

## 2. 登录与首次设置

打开系统后：

1. 首次使用、还没有管理员时，页面显示 **“Primer inicio. Configure su super administrador.”**
2. 用户名默认 `admin`，设置一个强密码，点 **“Configurar contraseña”**。
3. 之后用该账号登录。
4. 忘记密码：登录页点 **“¿Olvidó su contraseña?”**，输入安全 PIN 可重置 `admin`；其他员工找管理员重置。

登录后右上角可以：

- 切换语言（中文 / 西语 / 英语）
- 切换主题（浅色 / 深色 / 跟随系统）
- 查看当前 BCV 汇率
- 退出登录（`Cerrar Sesión`）

## 3. 桌面端菜单

| 分组 | 菜单 | 用途 |
|---|---|---|
| Principal | `Resumen` 总览 | 库存资产、累计销售、SKU、低库存预警、快捷入口 |
| Principal | `Finanzas` 财务 | 收入、成本、费用、净利润 |
| Principal | `Gastos` 费用 | 房租、水电、物流等日常支出；工资请在 `Nómina` 登记 |
| Principal | `Reportes` 报表 | 销售、采购、税务台账、往来账 |
| Almacén | `Inventario` 商品与库存 | 商品、库存、盘点、调价、分类、单位、流水 |
| Almacén | `Compras` 采购 | 采购订单、供应商、补货建议、收货、付款 |
| Ventas | `Facturación` 开单（页面标题 `Detal`） | POS 收银、挂单、`Historial` |
| Ventas | `Clientes` 客户 | 客户档案、欠款、收款、对账单 |
| Ventas | `Cotizaciones` 报价单 | 待处理报价、历史报价、转销售 |
| Ventas | `Cierre de Caja` 交班 | 班次备用金、现金盘点、应收挂账、历史 ACTA |
| Sistema | `Sistema` 系统设置 | 公司资料、BCV、**用户账号**、备份恢复、导入导出、打印、密码、版本 |
| Sistema | `Auditoría` 操作日志 | 谁在什么时候做了什么 |

## 4. 每天开店先做 3 件事

1. **看总览**：有没有低库存预警，昨天销售是否正常。
2. **确认 BCV 汇率**：右上角显示当前汇率；需要修改去 `Sistema` → `Tasas BCV`。
3. **确认打印和网络**：`Presupuestos` 的 Detal 结账默认只出 80mm 内部小票，Mayor 结账默认只出 A4 订单/送货单；另一种纸型可从历史补发。小票由本机 `print-agent` 静默打印；A4 在代理报告 A4 打印机就绪时静默打印，否则浏览器预览/下载。`Facturación` 税控入口只由税控机出票。离线时仍可出 80mm 小票。

> 每张销售单会保存成交时的 BCV 汇率。以后改汇率不会改历史单据，重打也按原汇率。

## 5. 开单 / 收银（菜单 `Facturación`，页面标题 `Detal`）

### 5.1 标准现金销售

1. 从侧边栏进入 `Facturación`；打开后页面标题显示 `Detal`。
2. 在搜索框扫商品条码，或输入编码 / 商品名 / 参考号。
3. 从下拉结果点商品，加入购物车。
4. 需要改数量、单价、折扣，直接在购物车行内修改。
5. 点右侧 **“Cobrar”** 打开收款面板。
6. 选支付方式，输入金额（POS 收款面板五个渠道）：
   - `Punto de venta` 刷卡机
   - `Biopago` 指纹/生物识别支付
   - `Pago Móvil` 手机支付
   - `Efectivo Bs` 玻利瓦尔现金
   - `Efectivo USD` 美元现金
7. 可混合支付：多个通道分别输入金额，系统自动算已付、待收、找零。
8. IGTF 只在 **Facturación 财政发票** 计征：对现金美元部分按 3% 自动计算，计入应收总额和小票。普通 POS 内部销售、送货单和批发挂账不显示、不计 IGTF。
9. 需要回执号就填 `回执号`（选填）。
10. 点 **“收款”**，确认后按入口出单：`Presupuestos` 的 Detal 默认只出 80mm 内部小票，Mayor 默认只出 A4；`Facturación` 税控入口只由税控机出票。

### 5.2 赊账 / 批发订单

POS 收款面板用于现结。需要挂账时：

1. 开单页顶部点 **`Mayor`**（批发赊账入口；客户类型内部仍是 `Mayorista`）。
2. 选择客户；客户必须设置了账期（`Plazo`），否则不能下赊账单。
3. 加商品，确认批发价/特殊价。
4. 点 **“Confirmar pedido”**。
5. 系统生成挂账订单，默认打开/打印 A4 送货单 PDF；不再自动出 80mm。A4 被拦截时会自动下载 PDF，订单仍会提交；需要 80mm 时从历史补发。

### 5.3 挂单与取单

- 购物车有商品时点 **“挂单”**，当前单进入挂单池。
- 点 **“挂单池”** 可取回或删除。
- 取回时如果当前购物车还有商品，系统会提示是否替换。

### 5.4 报价单

`Detal` 开单页不再保留报价入口。报价历史只对有 `quotations:export` 权限的账号开放（店长、会计等）：

1. 从侧边栏进入 `Cotizaciones`，或在 `Mayor` 顶栏点报价历史。
2. 页面分 `Cotizaciones Pendientes` 待处理和 `Historial Completado` 已完成。
3. 可预览/下载 PDF；需要成交时点 **“Cargar a Caja”** 加载到开单台，再正常收款，即转为销售单。
4. 收银员与普通员工不显示这些入口，也不能删除报价单。

### 5.5 交易记录、重打、退货

开单页点 **`Historial`**（交易记录 / 发票历史）：

- 可按日期/客户查历史单。
- 日期筛选弹层：点空白、按 `Esc`、点面板右上角 `X` 都只收起日期面板；点 `X` 不会关闭整个 `Historial` 弹窗。
- `Presupuestos` 的 Detal/Mayor 历史都支持 A4 预览/打印和 80mm 预览/补打；`Facturación` 税控发票请在 `Facturación → Facturas emitidas` 点 `Reimprimir`，由税控机重打。
- 可发起退货：系统回库存、回冲收款/欠款。
- 超过退款审批阈值时，需要授权人；阈值在 `Respaldos` → `Empresa` 里设置。

### 5.6 逾期应收

开单页顶部 **`Vencidas`** 会显示逾期客户数量。点进去可看到逾期名单，转到客户页面收款。

## 6. 商品与库存（Inventario）

`Inventario` 默认 6 个页签（`VITE_UNIFIED_INVENTORY_HISTORY=false` 回退时会多出旧流水入口 `Movimientos de inventario`，共 7 个）：

| 页签 | 用途 |
|---|---|
| `Productos` 商品 | 新增/编辑商品、看库存和价格、打印标签 |
| `Cargar y descargar` 出入库 | 按批（`Por lote`）或单个（`Individual`）登记入库/出库 |
| `Conteo físico` 实盘 | 盘点：输入实际数量，系统算差异并生成调整 |
| `Ajustes de Precios` 调价 | 按分类/商品批量调零售价 |
| `Movimientos` 流水 | 入库/出库/盘点/销售/采购流水，可按商品与日期筛选 |
| `Configuración` 配置 | 商品分类、销售单位、包装单位维护 |

> 旧的 `Existencias`、`Ajustes de Cantidad`、`Categoría`、`Unidades` 页签已合并：库存分布看 `Productos`，数量调整走 `Conteo físico`，分类和单位都在 `Configuración`。

### 6.1 新增商品

点 **“Nuevo Producto”**，至少填：

- `Código` 编码（必填，商品编码）
- `商品名称`（必填）
- 品牌、分类
- 销售单位；如果也按箱/包卖，在 `Empaque` 选择包装单位并填每包数量（`Sin empaque` 表示只按基础单位卖）
- 销售单位若在 `Configuración` 里勾选“Permite decimales”（如 Litro / Metro），库存、销售、盘点、采购可填最多 3 位小数；包装数量始终是整数
- 零售价；有权限时填进价、批发价、特殊价
- 初始库存（只在新建时可填，系统记一笔入库）
- 库位、IVA 税率（16% / 8% / 0%）
- 图片、交叉参考号（可选）

保存后可在商品详情里打印标签。

### 6.2 入库 / 出库

`Cargar y descargar` 页分 `Por lote`（批量）和 `Individual`（单笔）：

- `Por lote` 选 `Entrada de mercancía`（入库）或 `Salida de mercancía`（出库），一次录多行
- `Individual` 单笔登记一笔出入库
- 扫码/搜索商品
- 填数量、单位、单价、原因
- 提交后生成批次号，库存和流水同时更新

出库不能超过现有库存；数量不足会直接拦截。

### 6.3 盘点

`Conteo físico`：

1. 扫码或输入编码。
2. 填“实际数量”（`Cant. Real`）。
3. 系统自动算 `Diferencia`。
4. 差异行填原因，点 **“Confirmar y Enviar Resultados”**。
5. 盘点只调整差异，不覆盖全部库存。

### 6.4 调价

`Ajustes de Precios` 可按分类或指定商品批量改零售价，并留下价格调整日志。调价前确认成本加成率，避免把售价调到成本以下。

## 7. 采购（Compras）

`Compras` 有 3 个页签：

- `Órdenes de Compra` 采购订单
- `Proveedores` 供应商
- `Reabastecimiento` 补货建议

### 7.1 新建采购订单

1. 点 **“Nueva Orden”**。
2. 选供应商；没有就点新建供应商。
3. 加商品行：商品、数量、采购单价。
4. 填供应商发票号、预计到货日等。
5. 点 **“Confirmar Orden”**。
6. 订单状态：`PENDING` 待收货、`PARTIALLY_RECEIVED` 部分收货、`RECEIVED` 已收货、`CANCELLED` 已取消。

### 7.2 收货

1. 在订单行点收货图标，或打开订单详情点 **“Recibir mercancía”**。
2. 填“本次实际收到数量”；**只把这里填的数量入库存**。
3. 可点 **“Recibir todo”** 一次收满。
4. 采购价异常时系统会提示，按提示确认/授权。
5. 提交后库存、采购单收货金额、供应商应付同时更新。

### 7.3 供应商付款

`Proveedores` 页：

- 点 **“Pagar”** 记录付款：金额、方式、参考号。
- 点账龄/未付单据可看某供应商的到期和逾期明细。
- 可下载供应商对账单。

### 7.4 补货建议

`Reabastecimiento` 会筛出低库存商品。勾选后点 **“Añadir a Orden”** 可直接生成采购单。

## 8. 客户（Clientes）

客户页分三个页签：

| 页签 | 用途 |
|---|---|
| `Clientes` | 客户档案：新增、编辑、导入导出，点行打开客户详情 |
| `Saldos` | 只列有欠款的客户，带账龄五档卡片，点 `Cobrar` 直接收款 |
| `Cobros` | 跨客户收款流水：按客户 / 单号 / 收款号 / 日期 / 付款方式 / 经手人翻账，可导出；展开看这笔钱冲了哪些单 |

### 8.1 新增客户

点 **“Nuevo Cliente”**，重点填：

- 客户名称（必填）、门店名
- 类型：`Normal`（内部 `Regular`，零售）/ `Mayorista`（批发）
- 电话、地址、RIF/证件
- 信用额度（`Límite de Crédito`）
- 账期天数（`Plazo`）

批发类型使用批发价；历史 `Especial/Taller` 客户仅保留后端兼容，新建/编辑不再提供该选项。

### 8.2 收欠款

客户行点 **“Cobrar”**：

1. 输入收款金额。
2. 选 USD 或 Bs.；选 Bs. 时按当天 BCV 折算。
3. 选支付方式，填参考号。
4. 提交后客户欠款减少，并生成收款记录。

账只认美元：欠款按 USD 记，还 Bs. 时按**收款当场手输的汇率**折成美元入账并留痕，不按历史汇率回算。收多时可在弹窗里直接退现，或逐行改这一笔冲哪张单。

### 8.3 对账单 / 催款

- 客户详情可下载账户对账单。
- 可通过 WhatsApp 发送对账单。
- 客户列表支持按日期范围看账龄和逾期。

## 9. 交班 / 班次关账（Cierre de Caja）

### 9.1 收银员开班与关班

1. 在 POS 顶栏打开 **Caja**；没有 OPEN 班次时，填写 **Fondo USD / Fondo Bs** 期初备用金（可为 0），点 **“Abrir caja”** 开班。
2. 第一笔销售仍会自动开本人班次作为兜底，但顶栏出现红点、弹窗提示 **Fondo pendiente**。关班前必须先补录期初备用金；未补录时后端返回 409，关班按钮不可用。
3. 关班时左列显示 **从本班次开班到当前** 的系统理论账：销售额、退款、客户回款、费用、IVA、IGTF，以及现金流动。
4. 右列按渠道填实际清点金额（与收款面板一致，五个渠道）：USD 现金、Bs 现金、Pago Móvil、Biopago、Card POS。点 **“Usar sistema”** 可带入系统金额，再按实物修改。
5. 系统实时计算差异：`Cuadrado` 平账、`Sobrante` 长款、`Faltante` 短款；有差异必须填写授权人/参考。
6. 点 **“Confirmar y Cerrar Caja”** 后生成 **Cierre Z（ACTA de Cierre de Caja）** PDF，班次锁定。
7. 一个收银员同一时间只能有一个 OPEN 钱箱。一天可以有多个 turno，每个 turno 各自一张 ACTA；全天汇总在 `Cierre de Caja` → `Cierre del día` 页签生成（需 `shift:manage`），见 9.5。

> 旧接口 `GET /api/reports/daily-close?date=` 仅保留为按自然日的兼容查询，不是关账动作，也不会生成 Z。

### 9.2 管理员后台代管

后台 **Cierre de Caja** 顶部有 **Abrir caja para un cajero**：选择具备 POS 权限、当前没有 OPEN 钱箱的收银员，填写期初 **Fondo USD / Fondo Bs**，点 **“Abrir caja para cajero”**。新钱箱归该收银员，开班人记录为实际管理员，并写 `SHIFT_OPEN_PROXY` 审计。若该收银员已有 OPEN，系统拒绝再开第二个。

**Turno abierto** 下拉列出所有 OPEN 班次。拥有 `shift:manage` 的管理员可以：

- 选中某个收银员的钱箱，代补/修改期初备用金；
- 代登记现金存入/取出；
- 逐渠道盘点后代关班。

代管不会改变钱箱归属：`operator` 仍是原收银员，执行管理员记录在 `opened_by` / `closed_by`；代开班、补备用金、现金流动、关班分别写 `SHIFT_*_PROXY` 审计。

### 9.3 应收挂账

`Cuentas por Cobrar (Fiado)` 页看当天/历史挂账和收款情况，可核对未收金额。

### 9.4 历史与报表

- POS 的 **Mis turnos** 查看本人历史班次、逐笔流水，并可打印流水 PDF。
- 后台 **Caja** 报表可按收银员筛选，点班次行可钻取逐笔流水。
- 后台 **Historial** 查全部关账记录，点开可看明细、重打 ACTA PDF。
- 每行右侧的盾牌按钮打开 **班次审计**（只读弹层，不是新页签）：把「签账时的数字」「按库里单据重算的数字」「实际清点」三方并排，并列出挂在本次班次但发生在关账之后的单据、没有挂班次只按时间窗计入的单据。差异说不清时先看这里，它不改任何数据。

### 9.5 日汇总 ACTA

后台 `Cierre de Caja` → **`Cierre del día`** 页签（仅 `shift:manage` 可见）用于财务每天留一张汇总单：

1. 页签固定显示**当天营业日**（`America/Caracas`），打开即自动查询，没有单独的日期选择或“Consultar”按钮。
2. 页面顶部四个卡片：`Turnos abiertos`（未关班数）、`Cierres`（已关班数）、`Ventas`、`Diferencia`；下方 `Turnos del día` 列出当天每个班次的系统/实盘/差额。
3. 如果还有 OPEN 班次，页面提示先关班，**“Generar ACTA del día”** 不可用。
4. 全部班次关闭后，点生成，得到 **ACTA DE CIERRE DIARIO（D-YYYYMMDD）**，列出每个 Z-班次的收银员、系统、实盘与差额，以及全天合计。
5. 日汇总不改变各班次归属，也不重新分配现金；每个班次的原 Z 和差异授权仍然有效。
6. 如果生成后当天又开了新班次，需要先关班，再重新生成日汇总。

## 10. 报表（Reportes）

报表页按权限显示 4 个一级页签：

`Resumen` 汇总、`Ventas` 销售、`Compras` 采购、`Cartera` 往来账。

税务台账（`Libro de Ventas` / `Libro de Compras`）和 `Resumen de IVA` 已移到独立模块 **`Contabilidad`**（侧栏财务组，需 `accounting:view`）：先配 `Identidad fiscal`，选期间后 `Generar libro`，核对 `Resumen de IVA`，再 `Bloquear` / `Exportar`；`Retenciones de IVA` 也在同一页。下面 10.1–10.3 说的都是这个模块。

`Cartera` 下分 `Cuentas por Cobrar`（客户应收账款）和 `Cuentas por Pagar`（供应商应付账款）。库存流水、收银班次、费用明细和操作日志的日常查询分别在 `Inventario`、`Cierre de Caja`、`Gastos`、`Auditoría` 模块完成；费用页保留按日期和搜索词直接导出 Excel 的入口。

常用操作：

1. 选页签和子报表，例如销售下的“商品 / 按日 / 销售员 / 支付 / 退款 / 订单明细”。
2. 选日期范围。
3. 点 **“Actualizar”** 刷新。
4. 点 **“Exportar actual”** 导出当前报表。
5. 点 **“Exportar reportes”** 一次导出多个报表。

导出格式支持 Excel、CSV、PDF；导出前可选文件语言。

### 10.1 Libro de Ventas（销售台账）

会计/报税用：按营业日列出已开发票与红字贷项，含单据号、客户、RIF/C.I.、底税、IVA、IGTF、BCV 汇率和 USD/Bs 双币金额。

- 红字按原单退款比例冲减底税、IVA、IGTF，保证每行 `底税 + IVA + IGTF = 总额`。
- 在 `Contabilidad` 选期间，点 **“Generar libro”** 生成销售台账；核对后点 **“Exportar”** 导出 XLSX、CSV 或 PDF 交会计。
- 采购台账见下方 `Libro de Compras`。

### 10.2 Libro de Compras（采购台账）

按委内瑞拉营业日列出供应商采购发票，含发票号、采购单号、供应商、RIF/C.I.、底税、IVA、IGTF、BCV 汇率和 USD/Bs 双币金额。

- 新建采购单时，商品单价按**不含税底价**录入，在 `IVA (USD)` 填供应商发票 IVA，在 `IGTF (USD)` 填供应商发票实际收取的 IGTF；采购总额 = 底价 + IVA + IGTF。
- IGTF 不做 3% 自动计算：仅按供应商发票实际金额录入，避免在适用规则未确认时臆造税额。
- 只有**已收货（含部分收货）且填写供应商发票号**的采购单才进入台账；`PENDING` 待收货单和收货但无发票号的单据不计入，避免把内部采购单当成税务发票。
- 客户不抵扣采购 IVA 和 IGTF，两者均计入库存成本和供应商应付；台账单列 IVA、IGTF 供会计核对。
- 历史采购单 `IVA = 0`，成本不变。
- 支持 XLSX、CSV、PDF 导出；PDF 使用横向 A4，含 Base/IVA/IGTF/Total 的 USD 与 Bs 双币列，便于直接交税核对。

### 10.3 Resumen IVA（IVA 汇总）

按月汇总销售与采购的底税、IVA、IGTF，并给出 USD 与 Bs 金额，供会计做月度核对。

- 销售 IVA 来自 `Libro de Ventas`，含红字贷项冲减。
- 采购 IVA 来自 `Libro de Compras`。本账套采购 IVA **不可抵扣**，所以只并列展示，不冲减销售 IVA，也不计入“应缴税额”计算。
- Bs 金额按每张单据成交时的 BCV 汇率折算后汇总，不按当前汇率重算历史单据。
- 在 `Contabilidad` 顶部切到 `Resumen de IVA` 查看；两个台账都生成后点 **“Exportar”** 导出 XLSX、CSV 或 PDF。台账确认无误后点 **“Bloquear”**，锁账后不能改，只能 `Reemitir` 新版本。

## 11. 财务与费用

### 11.1 财务

`Finanzas` 看指定日期范围的：

- 收入
- 成本
- 日常费用
- 工资成本（Nómina）
- 净利润（已扣工资成本）
- 每日趋势和明细

点 **“Exportar Reporte”** 可导出利润报表。

### 11.2 费用

`Gastos` 点 **“Registrar Gasto”**：

- 日期、分类（房租/水电/物流/税费/杂费）
- 摘要、金额、币种、支付方式
- 经办人

日常费用会进入财务账和班次关账，影响净利润。**Gastos 不提供工资分类，工资请在 `Nómina` 登记**；后端也会拒绝新建“Nómina / Salarios / Sueldo”等工资类日常费用，避免和工资成本重复计入。

历史工资类费用会由迁移自动标记为 `is_payroll_legacy`：仍在 `Gastos` 列表里可查（分类后显示“历史记录”），但不再计入日常费用合计，而是归入 Finanzas 的工资成本；如果该费用关联了现金班次，现金扣减仍保留，不会凭空多出或减少钱箱。

系统还会按期间自动去重：如果这条历史工资费用的日期落在某个已过账工资周期的 `Desde ~ Hasta` 内，该费用不再重复计入工资成本，只保留 `PayrollCost` 一次；同一期间的现金实际支付仍保留在 Caja。

## 12. 用户与权限（Sistema → `Usuarios` 页签）

入口在 `Sistema` 页签栏里的 `Usuarios`（侧边栏不再单独放员工入口）。页面是左右分栏，不再用抽屉：

- 左：账号列表（ID、用户名、角色、权限数、创建时间），可按用户名搜索、按角色筛选。
- 右：点某一行显示该账号详情——身份块、角色、创建时间、权限总数、状态，以及按分组列出的已授予权限。
- 新建/编辑走居中的两栏弹窗：左栏账号 + 员工档案只读摘要，右栏权限矩阵。
- **Users 页不再编辑员工档案**：姓名、Cédula/RIF、电话、岗位、部门等 HR 字段只读展示；有 `payroll:manage` 时可点 **Gestionar en Empleados / Abrir ficha en Empleados** 直接跳到 `Nómina → Empleados` 修改。后端也会拒绝通过 `/api/staff` 写这些字段。
- 弹窗内改过账号或权限直接关闭会先确认「放弃修改」；`Esc` 同样走这条确认。

点 **“Nuevo usuario”**：

1. 左栏填用户名、密码（≥8 位，需二次确认）、角色：`Empleado` / `Cajero` / `Almacén` / `Gerente` / `Contador`。
2. 保存账号时会自动生成员工档案（姓名默认取用户名）；个人资料稍后到 `Nómina → Empleados` 补全。
3. 右栏权限矩阵：可按名称搜索、勾选「只看已选」、按组全选/清空；顶部显示 `已选/总数`。
4. 切角色会套用岗位模板；若已手动改过权限，会先确认再覆盖。也可点「Restablecer plantilla」显式重置。
5. 保存后弹窗关闭并自动选中新账号。

编辑账号时只改账号、角色和权限；员工档案区域显示只读摘要，点 **Abrir ficha en Empleados** 跳到员工页编辑。

> **员工主数据与登录账号已拆开**：`Nómina → Empleados` 管理 HR 档案（工号、姓名、Cédula/RIF、岗位、部门、入职日期、状态），有 `payroll:manage` 即可维护，不要求 `users:manage`。Users 页只负责登录账号与权限；新建账号会自动生成一个关联员工，已有员工也可以在 Empleados 页选择“Cuenta de sistema”反向关联。没有系统账号的员工同样可以发工资。

权限分组：

- 开单与收银：开单、收款、退货、挂单、折扣
- 库存：查看、编辑商品/价格、调库存、导入导出
- 客户：查看、编辑、收挂账
- 采购：查看、建单、收货、取消、付款、供应商维护
- 报价：导出 PDF
- 财务：查看、费用、交班 Z、流水历史、查看薪资、管理薪资
- 敏感数据：看成本、看利润
- 系统：公司设置、BCV、数据库维护、员工管理

> 最小权限原则：收银员不要给“看成本/利润”和“用户管理”。

## 13. 系统设置与备份（Sistema）

侧边栏 `Sistema` 是系统设置中心（原 `Respaldos`），页签按权限显示，最多 10 个：

| 页签 | 用途 |
|---|---|
| `Empresa` 公司 | 公司名、RIF、电话、地址、Logo、退款审批阈值、采购价异常阈值 |
| `Tasas BCV` 汇率 | 手动改 BCV，或在线获取；可查历史锁定表 |
| `Usuarios` 用户 | 账号列表、账号详情、角色与权限、新建/编辑/删除（需 `users:manage`） |
| `Respaldos` 备份 | 立即备份、下载、恢复、清理旧备份 |
| `Exportación` 导出 | 导出商品/客户 CSV、下载数据库备份 |
| `Dispositivos` 设备 | POS 终端注册、绑定/换机、待认领设备（需 `settings:manage`） |
| `Terminal Fiscal` 税控机 | 选机型、端口、运行模式，试连与状态探测（需 `settings:manage`） |
| `Impresora` 打印机 | 打印代理诊断：连接状态、80mm/A4 队列、自检（需 `settings:manage` 或 `db:maintenance`） |
| `Seguridad` 安全 | 修改自己的密码 |
| `Versión` 版本 | 检查更新、查看版本号与编译日期 |

### 打印（本地代理）

在收银电脑上部署 `print-agent`（源码版，需 Node）：

```bash
cd print-agent
npm install
npm start        # 常驻，监听 127.0.0.1:8899
npm test         # 打一张测试小票
```

代理会自动找系统里名字含 `POS-80` 的队列（也可在 `agent.config.json` 写死）；POS 页右上角显示打印机连接状态。代理掉线或打印失败时，会提示并退回浏览器打印，不会静默失败。

Windows 用 Winspool RAW 队列打印（`print-agent/windows/raw-print.ps1`），同样自动匹配 `POS-80`。自启动脚本：macOS 用 `print-agent/macos/install-autostart.sh`，Windows 用 `print-agent/windows/install-autostart.ps1`（当前用户级，不需要管理员）。

### 备份与恢复

- 建议每天营业结束点一次备份。
- 备份文件可下载保存到U盘/网盘。
- **恢复会覆盖当前数据库和 uploads 图片**；失败会自动回滚到恢复前状态，但仍建议先手动备份。
- 只保留最近需要的备份，旧备份可在清理功能里删除。

### 商品导入

`Exportación` 页提供商品 CSV 模板：

1. 下载模板。
2. 按模板填商品。
3. 先“预览”检查，再“导入”。
4. 导入报告会显示成功/跳过/错误行。

## 14. 工资台账（Nómina）

侧边栏独立入口 `Nómina`（查看需 `payroll:view`；档案/草稿/概念需 `payroll:manage`；审批/重开需 `payroll:approve`；登记付款需 `payroll:pay`）。工资采用**权责发生制成本 + 实际付款**两层闭环：

1. **Empleados**：先建员工主数据。工号可留空自动生成 `EMP-0001`；姓名必填，Cédula/RIF、岗位、部门、入职日期、联系方式、紧急联系人、地址、备注都可选。状态分 `Activo / Inactivo / Con permiso / Retirado`，只有 `Activo` 能进入新周期。**Cuenta de sistema** 可留空：纯员工不需要登录账号也能发薪；有账号的员工可在这里关联，一个账号只能关联一个员工。已有薪资档案或工资记录时不能删除员工，应改为 `Inactivo` 或 `Retirado`。
2. **Perfiles salariales**：为员工配置薪资类型、默认金额、币种、发薪频率、付款方式、银行/账号/户名、生效/失效日期和启停状态。只有在职、启用且在有效期内的档案会进入新周期。右上角 **Gestionar empleados** 直接切到 Empleados 页。
3. 点 **Nuevo período**，选 `Desde` / `Hasta` 和备注；弹窗会按日期列出可发薪员工，默认全选，可取消个别员工或全选/取消全选。系统只为勾选员工生成明细，默认金额直接带入，之后可逐人调整。若没有适用档案，弹窗会提示并给有 `payroll:manage` 的用户 **Configurar perfiles** 入口。
4. **Conceptos** 页签配置法定项目：代码、名称、类型（员工扣款 / 雇主缴费）、计算方式（百分比 / 固定金额）、基数（工资总额 / 基本工资）、数值、基数上限（0=不封顶）、生效区间和启停。系统不预置 IVSS、FAOV、INCES 等默认费率，必须与会计确认后录入；建期时会把当期费率快照到该周期，之后改概念不影响已建周期。
5. 点周期行打开明细，逐人调整基本工资、奖金、其他扣款、币种（USD/VES）、付款方式。系统自动算：`工资总额 = 基本工资 + 奖金`；`员工扣款 = 法定扣款 + 其他扣款`；`实发 = 工资总额 − 员工扣款`；`企业总成本 = 工资总额 + 雇主缴费`。只有 `Borrador` 可改。
6. **Guardar detalle** 一次提交整批明细；实发为负会整批拒绝。
7. **Aprobar y costear** 后金额锁定，记录审批人和时间，并在 Finanzas 确认工资成本（含雇主缴费）。需要改金额时由有 `payroll:approve` 的账号 **Reabrir período**，必须填写原因；已有付款记录时禁止重开。重开会冲销当前成本，再次审批生成新版本。
8. 审批后按员工逐人 **Pagar saldo**：可修改本次金额、选择付款方式、填参考号；支持部分付款，明细显示 `Neto / Pagado / Saldo`。现金付款要求本人已开班；该笔现金目前不会自动写入班次现金流水，关账时需手工核对（见 `NOMINA_ISSUES.md` P0-1）。转账、Pago Móvil、刷卡、Zelle、USDT 按实际方式记录。付款不会生成第二笔费用。全部员工付完后周期自动变为 `Pagada`。
9. **PDF** 导出 A4 工资单（含公司抬头、期间、审批人、员工明细、法定扣款、雇主缴费、企业总成本、付款状态与签字位）。

> 口径：工资成本只在审批时进 Finanzas 利润表，实际付款只影响 Caja/银行和应付，不写 `Expense`。因此 `Gastos` 里的日常费用不含工资，`Caja` 会单独显示 **Nómina pagada (-)** 行。旧账号只有 `payroll:manage` 时，迁移会一次性补上 `payroll:approve` / `payroll:pay`；之后可单独撤销，实现制单、审批、付款分权。

## 15. 移动端

手机/平板打开同一地址，登录后进入移动布局，底部 5 个页签：

- `Inicio` 首页
- `Productos` 商品：搜索、扫码、低库存、单品调库存/改价
- `Compras` 采购：查采购单、收货、下载 PDF
- `Pedidos` 订单：查历史销售单
- `Clientes` 客户

移动端适合查库存、扫码收货、看订单和客户；**完整开单/混合支付仍建议用桌面端**。

## 16. 日常收尾清单

- [ ] 当天销售单都已收款或正确挂账
- [ ] 现金班次已关，差异有授权记录，ACTA 已归档
- [ ] 采购收货数量已录，库存对得上
- [ ] 客户欠款、供应商欠款无异常
- [ ] 已生成当天备份
- [ ] 低库存商品已加入补货建议

## 17. 常见问题

**扫码没反应？**
先确认光标在搜索框；扫码枪相当于键盘输入，扫完通常自动回车。仍不行就手动输入编码。

**打印不出来？**
`Presupuestos` 的 Detal 默认只出 80mm、Mayor 默认只出 A4，历史里两种补打入口都在。小票由本机 `print-agent` 静默打印，代理异常时退回浏览器打印；A4 在 `pdfPrinterReady=true` 时由代理静默打印，否则浏览器预览/下载。先检查代理是否运行、`Printer_POS_80` 是否启用、A4 打印机是否在 `pdfPrinterName` 或系统默认队列里，再检查浏览器打印权限。`Facturación` 的税控发票不要在本机补打，回 `Facturación → Facturas emitidas → Reimprimir`。

**收款按钮点不了？**
确认已选商品、金额大于 0；如果用了混合支付，确认已付金额已覆盖应收，或找零逻辑正确。

**客户不能挂账？**
检查客户是否设置了账期（`Plazo`）和信用额度；批发订单必须有账期。

**库存和实际不符？**
用 `Conteo físico` 盘点，不要直接改数据库；差异填原因后提交。

**看不到成本/利润/财务？**
账号缺少 `data:cost_view` / `data:profit_view` 或 `financial:view`，让管理员在 `Usuarios` 里勾选。

**报表是空的？**
先确认日期范围；再确认当前账号有对应模块权限。采购报表需要采购权限，收银报表需要交班权限。

**忘记 admin 密码？**
登录页“¿Olvidó su contraseña?”+ 安全 PIN；PIN 不对找系统交付方。

**系统提示授权到期/只读？**
顶部授权状态条会提示；只读模式下不能写入，联系供应商续授权。
