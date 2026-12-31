# PayPOS 功能卖点深挖报告（公开资料版）

> 配套报告：`PayPOS-3.3.1-安装器与界面分析报告.md`  
> 分析日期：2026-12-30  
> 分析范围：在无安装码条件下，基于 PayPOS 官网公开的真实系统截图、40 个官方视频教程（西语/中文）、公开教程 API、客户门户登录页、站点公开配置和安装器静态信息。  
> 限制说明：  
> 1. 未获得 6 位安装码，未完成主程序安装；未绕过授权。  
> 2. 官网 Android APK 下载在下载页被 Cloudflare Turnstile 人机校验拦截，未绕过校验，也未拆包 PayPOS Móvil APK。  
> 3. 下文功能与界面判断来自官方公开截图和教程视频截帧，实际版本可能存在差异；涉及“是否稳定、是否有隐藏限制”的结论仍需真实安装或 APK 验证。

---

## 1. 核心结论

**PayPOS 不是“带库存的收银软件”，而是面向委内瑞拉市场、覆盖前台收银 + 后台管理 + 财税 + 餐饮 + 线上订单 + 客户门户 + 移动设备的一体化零售操作系统。**

它的真正卖点可以归纳为六条：

1. **委内瑞拉本地化极深，不只是“翻译成西语”**：多币种同单、BCV 汇率、分类汇率与舍入、IGTF、IVA 8%/16%/31%、预扣税、SENIAT 账簿、Forma 30 工作底稿、Art. 177 库存、6 个 fiscal 打印机品牌。
2. **本地支付方式覆盖到“防欺诈”层**：Pago Móvil 银行核验 + 查询历史、同一转账参考号不可重复使用、Cashea、Biopago、Efectivo Bs/USD、Divisa、Transferencias、Tarjeta、混合支付与自动找零。
3. **三套工作台按角色分工**：Caja 是传统高密度键盘流收银（F1–F12 快捷键、扫码/称重、极速开单）；Admin 是现代卡片式后台；Restaurante 是现代触屏餐饮 POS + 厨房屏。三端通过 `Alt+B` 快捷切换。
4. **进销存和餐饮不是摆设**：采购建议按 7/15/30 天销量生成、供应商发票扫描入口、IVA/ISLR 预扣、批次到期日、价签打印、颜色尺码矩阵、盘点/报损/调拨、餐厅桌台/预订/厨房分轮/拆单结账/分账（split bill）/Delivery。
5. **多语言与培训体系是隐形护城河**：应用支持 **Español / English / 简体中文 / Português (Brasil)**；官网公开 40 个视频教程，西语总时长约 77 分钟、中文总时长约 80 分钟，并按收银/商品/餐厅/管理/颜色尺码分类。
6. **卖的不只是软件，是“能开店的一整套”**：本地离线 + 收银机本地副本、自动更新/救援、安装器环境自检、客户门户、线上订单、价格查询机、移动盘点/价签、Telegram 告警、推荐计划、视频培训。

**最值得 NOVA POS 警惕的一点：** PayPOS 用 **简体中文界面 + 40 个中文教程 + 委内瑞拉财税/本地支付深度**，明显在争夺委内瑞拉华人商户（超市、百货、餐饮）市场。

---

## 2. 证据来源

| 来源 | 内容 | 价值 |
|---|---|---|
| 官网首页/系统页/价格页/下载页 | 产品定位、模块清单、报价方式、系统要求 | 官方口径 |
| `https://mipaypos.app/api/site-config` | 真实界面素材清单、教程开关、下载版本、联系方式 | 找到官方高清截图和宣传视频 |
| 官网公开真实截图（2940×1912） | 首页、收银、库存、销售报表、餐厅、财税中心 | 观察真实 UI 与业务字段 |
| `https://mipaypos.app/api/tutorials` | 40 个教程的代码、分类、标题（es/en/zh）、时长、对应页面路由 | 还原完整功能地图 |
| `https://mipaypos.app/tutoriales` 及视频 | 西语/中文教程、真实操作界面 | 验证具体工作流 |
| `https://portal.mipaypos.app/` | 客户门户登录页 | 验证门户存在与定位 |
| `PayPOS-3.3.1.exe` 静态信息 | Flutter Windows + Python Assistant + MySQL 5.7 + 本地副本 | 部署架构与限制 |

---

## 3. 产品结构与三套工作台

从界面看，PayPOS 实际包含至少三套交互风格：

### 3.1 Caja：传统高密度键盘流收银

界面特征：

- 深蓝顶栏显示门店、收银员、时间、参考号、当日汇率；底部固定两行快捷键，几乎每个动作都有 F 键/组合键。
- 左侧大表格是购物车，右侧是总额、双币种、IVA、件数、BCV 汇率、支付快捷按钮、扫码/编码输入框、最近商品大图与单价。
- 主色是传统蓝/灰/白，信息密度极高，视觉风格接近老一代 Windows 行业软件，而不是官网的现代 SaaS 风。
- 屏幕底部状态栏显示 `SERVER · Usuario: PASS (9999)`、`PayPOS v1.0.0` 等测试信息（公开截图仍出现旧版本号/测试账号，说明宣传素材维护不够统一）。

核心功能线索：

- 键盘流：`F1 Idioma`、`F2 Pagar`、`F3 Crédito`、`F4 Borrar Línea`、`F5 Borrar Todos`、`F6 Cantidad`、`F7 Precio`、`F8 Buscar Factura`、`F9 Buscar Artículos`、`F10 Usuario`、`F11 Descuento`、`F12 Cliente`、`Ctrl+F Buscar Línea`、`Ctrl+Shift+F FISCAL`、`Ctrl+G Gaveta`、`Ctrl+K Pesar`、`Ctrl+S Serial`、`Ctrl+B Pedidos Web`、`Alt+X Cerrar`。
- 多币种同单：总价同时显示 Bs 与 USD，显示 `Tasa BCV`；商品行显示 `PRECIO`、`IVA%`、`CANT`、`TTL LÍNEA`。
- 商品价格档：教程中可看到 `P.Detal`、`Precio 2`、`Precio 3`、`Descuento`，对应多价格档/折扣场景。
- 客户与积分：`C.I/RIF` + 客户搜索/快速新建、客户名、`Puntos` 积分。
- 挂单、查单、重印、退货：教程 E06/E07 明确覆盖“挂单”“查单、重印与退货”。
- 序列号：E08 展示发票行内带 `SN:` 序列号，且支持按序列号检索/追踪。
- 称重：`Ctrl+K Pesar`，对应条码秤/称重商品。
- 支付方式：`FORMAS DE PAGO` 画面里可见 `Efectivo`、`Cashea`、`PagoMóvil`、`Biopago`、`Efectivo 2`、`Transferencias`、`Divisa` 等；支持一笔订单拆成多种支付方式和两种币种，自动计算找零。
- 支付风控：Pago Móvil 核验会在界面里向银行发起查询，记录 `Confirmados por el banco` / `Rechazados`，并提示“同一笔转账不能重复使用”；每次查询都有历史记录（日期、时间、收银台、用户、银行、付款人、参考号、金额、结果、单据、银行响应）。
- 开单前账号确认：首次用某个账号在本会话开票时会弹出“¿Con qué cuenta está facturando?”，显示账号/收银台/当前购物车件数，要求确认“Sí, soy yo”或切换账号——防止收银员串号。
- 快捷入口：`DEPOSIT...`、`V001`、`P1`、`Ref`、`GAVETA`、价签/票据类按钮；底部有 `Pedidos Web` 入口，说明线上订单和线下收银是同一工作流。

**卖点解读：** Caja 不追求现代美观，而是为“熟练收银员 + 高峰期速度”设计。功能键、混合支付、双币种、自动找零、账号确认、Pago Móvil 核验都直接对应委内瑞拉门店的真实痛点。

### 3.2 Admin：现代后台管理工作台

UI 特征：

- 蓝色侧边栏 + 白色工作区，顶部面包屑/页面标题/用户；卡片式 KPI、表格筛选、彩色状态按钮，整体是较现代的 Web/Flutter 管理后台风格。
- 侧边栏模块非常多：`Panel Principal`、`Pedidos Web`、`Delivery`、`Centro Fiscal`、`Contabilidad`、`Inventario`、`Depósito`、`Compras`、`Clientes`、`Reportes`、`Configuración`、`Restaurante`、`Novedades`、`Volver a Caja (Alt+B)`；不同版本的截图里出现 `Delivery` 是否在主导航的差别。
- 后台菜单层级深，实际是“把 ERP 塞进 POS”。

典型页面：

1. **Panel Principal**
   - KPI：`Ventas de Hoy`（Bs + USD）、`Ganancia de Hoy`（Bs + USD）、`Total Pedidos`、`Stock Bajo`、`Por Vencer`、`Total Productos`。
   - 示例数据：`Bs 164375.52 / $202.00`、`Stock Bajo 4034 / Total Productos 8251`；日期选择、刷新 FAB。
   - 注意：低库存 4034 占总商品 8251 的近一半，明显是演示数据，不能当真实业务比例。

2. **Inventario / Gestión de Productos**
   - 顶部：`Nuevo Producto [F1]`、Excel 导入/导出图标、分类/供应商/品牌/类型/库存筛选。
   - 标签页：`Activos` / `Desactivados`。
   - 搜索框：按名称/编码搜索。
   - 表格列：图片、编码/名称、税率、`Caja(Cant)`、库存、成本、售价、操作（打印价签、编辑、停用）。
   - 成本与售价同时显示 USD 与 Bs；0 库存红色高亮；支持分页。
   - 侧边子菜单：Productos、Categorías、Marcas、Tipos de Producto、Unidades de medida、Etiquetas、Códigos de Barras、Balances、Ofertas、Ajuste Masivo de Precios、Productos por Vencer、Compras、Depósito 等。
   - 商品支持图片、多价格档、税率、条码、价签、库存上下限。

3. **Reportes de Ventas**
   - 筛选：`Fecha Inicio`、`Fecha Fin`、`Caja / Estación`、`Usuario`、`Actualizar [F5]`。
   - KPI 卡：`Ingresos Reales`（Bs + USD，注明 Efectivo/Débito/Pago Móvil 等）、`Ganancia Total (Bs)`（成本、毛利率、日期）、`Créditos Pendientes`（笔数）。
   - `Ventas Realizadas (Total Facturado)`：Ventas Totales Bs/USD、Total USD、Documentos、税种明细 `Exento`、`BI IGTF`、`IGTF (3%)`、`Alicuota R (8%)`、`G (16%)`、`A (31%)`、`Base Imp.`、`IVA`。
   - `Notas de Crédito / Devoluciones` 是独立红色区块，同样带税种拆解。
   - Reportes 侧边子菜单：Resumen、Historial、Ganancias por Vendedor、Productos Más Vendidos、Análisis de Ventas、Servicios por técnico（说明还有按技术员统计的服务/维修业务维度）、Pagos、Gaveta、Inventario、Stock por Depósito、Historial de Traspasos、Reporte de Mermas（损耗/报损）、Auditoría de Aperturas、Auditoría de Operaciones。

4. **Inventario → 商品临期/采购建议**
   - `Productos por Vencer / Vencidos`：显示 Vencidos / Por Vencer 计数，表格列 Producto、Departamento、Stock、Fecha Vencimiento、Días Rest.。
   - `Sugerencias de Reabastecimiento`：
     - 统计 `6 Productos`、`3 Bajo mínimo`、`3 No se vende`、`$79 Costo estimado`；
     - 按供应商分组（BEBIDAS CARIBE C.A.、DISTRIBUIDORA EL SOL C.A.、LACTEOS DEL VALLE C.A.）；
     - 列：Producto、Stock/Mín.、Ventas 30 días、Días Stock、Pedir、Unit. Precio；
     - 可按 7 / 15 / 30 天覆盖天数计算，支持“隐藏无供应商/仅激活/隐藏已满足”等过滤；
     - 一键 `Crear compras` 生成采购草稿、`Generar PDF` 导出建议；
     - 可直接生成对应供应商的采购单草稿并进入收货流程。

5. **Centro Fiscal 财税中心**
   - 页签：`Perfil fiscal`、`IVA / Forma 30`、`Retenciones`、`IGTF`、`Vencimientos`、`Inventario · Art. 177`。
   - 顶部期间选择 `2026-09-01 — 2026-09-30`，PDF 导出：`Libro de Ventas IVA - PDF`、`Libro de Compras IVA - PDF`、`Forma 30 - PDF`。
   - 卡片：Débito fiscal IVA、Crédito fiscal IVA、IVA por pagar antes de ajustes、Retenciones recibidas、Retenciones emitidas。
   - 合规提示：`Forma 30 es un papel de trabajo; no se marca como declaración SENIAT presentada.`（Forma 30 是工作底稿，不会标记为已向 SENIAT 申报）——文案克制且降低误导风险。
   - 下方有 Libro de Ventas、Libro de Compras 明细表：Fecha、Tipo de documento、N.º documento、N.º control、Documento afectado、RIF contraparte、Razón social 等。

6. **Compras 采购**
   - 子菜单：Compras、Sugerencias de Compra、Precios por Proveedor、Proveedores、Cuentas por Pagar。
   - `Nueva Compra (Borrador)`：
     - Información de compra：Proveedor、Almacén、Referencia、Fecha、Tasa、Forma de pago（如 Créditos por pagar）、Fecha Vencimiento、Moneda、N° de control fiscal；
     - 申报/预扣选项：`Porcentaje de retención de IVA según la regla vigente`、`Aplicar retención de ISLR`、`Aplicar retención de IVA`（按企业是否存在及规则判断）；
     - 商品表：Código、Producto、Empaque、Costo、Descuento、Cant.、Fecha Vencimiento、Subtotal、Acciones；支持逐行填写到期日；
     - 入口：`Escanear factura`、`Escanear códigos`、`Buscar [Enter]`、`Nuevo Producto`、`Guardar borrador`、`Guardar compra [Ctrl+S]`、`Cancelar [Esc]`；
     - 采购入库后可弹出 `Imprimir Etiquetas`：按供应商发票/收货数量打印商品价签（含份数、按数量生成等选项）。

7. **Clientes / Cuentas por Cobrar 客户与应收**
   - `Estado de Cuenta`：客户姓名、ID、电话、地址、Deuda Total（USD + Bs），明细列：Fecha Vencimiento、Usuario/Estación、Total、Abonado、Restante、Días Vencido、Acciones `Registrar Pago`。
   - 支持赊销、部分还款、到期日与逾期天数展示。
   - 客户菜单还有其他子项（Clientes、Ctas. por Cobrar、Ranking de ... 等）。

8. **Gaveta / Caja 现金柜与交接班**
   - `Gaveta: entradas, salidas y cierres`：过滤日期、Estación、Usuario、Forma de pago、Tipo、Motivo、Estado；
   - 汇总：Saldo Inicial、Saldo、Neto、Discrepancias；
   - 对账：Efectivo（Declarado vs Calculado vs Diferencia）与 Tarjeta Débito 等；
   - Movimientos 列表：Fecha、Estación、Usuario、Forma de pago、Tipo、Motivo、Monto；
   - `Cupo del turno`、`Cajas del turno`；支持开柜/闭柜、差异提醒、权限控制。

9. **Auditoría de Operaciones & Auditoría aleatoria**
   - 操作审计日志：ID、Fecha、Usuario、Tipo de operación、Descripción、Referencia、Estación；分页。
   - 随机抽查摘要：`Seleccionados`、`Autorizados`、`Forzados`、`Escapes`，可按日期/类型筛选。
   - 教程 S11 专门演示“随机抽查（Auditoría aleatoria）”，结合操作日志可形成防内盗管理闭环。

10. **Configuración del Sistema 系统设置**
    - 页签：`Empresa`（Razón social、RIF / ID Fiscal、Teléfono、Correo）、`General`、`Utilidad`、`Respaldo y Restauración`。
    - 设置侧边栏还出现：`Permisos`、`Gestión de Usuarios`、`Vendedores`、`Sistema`、`Formas de Pago`、`Imprenta Digital`、`Configuración de Restaurante`、`Terminales / Dispositivos`、`Alertas de Telegram`、`Programa de referidos`、`Ventas sin conexión`、`Tiendas en Línea`；另有 `Monedas`、`Tasas de Cambio`、`Tasas y Redondeo` 等。
    - 这些设置项至少证明产品在“支付方式、数字开票、餐厅参数、设备配对、告警、推荐、离线销售、线上商店”上均有配置入口；部分功能深度未在教程中展开。

### 3.3 Restaurante：独立现代触屏餐饮 POS

界面特征：

- 顶栏显示 `PayPOS Restaurante`、仓库、收银员、服务员、客户、价目表 P1、在线状态、时间、深浅色模式。
- 模式切换：`Mesa`、`Para llevar`、`Delivery`；桌台选择；全局搜索“Buscar producto o escanear código”。
- 左侧品类（Todos / Bebida / Comida / Entradas / Hamburguesas / Platos / Postres 等），中间带图片的商品卡片（加号快捷加购），右侧当前订单、商品备注、数量步进器、整单备注、小计/税费/合计（Bs + USD + 汇率）、`Guardar`、`Más`、`Cobrar Bs ...`。
- 菜品图片在官方截图中是真实菜品图，非占位图。

餐厅功能：

- **桌台地图**：Salón 16、Privado 6、Terraza 8 等区域；状态 Libre（绿）/ Ocupada（蓝）/ Reservada / Por cobrar / Por limpiar；卡片显示桌号、容纳人数、服务员、消费金额、占用时长；操作：`Abrir mesa`、`Marcar reservada`、`Liberar mesa`、`Marcar para limpiar`、`Continuar pedido`。
- **预订**：桌台可标记 Reservada，显示人数、时间、负责人；A08 示例显示 Reservada 状态。
- **分账/拆单**：`Dividir cuenta` 弹窗支持按人数均分（2 人 Bs 2258.53），也支持勾选部分商品立即结账；按钮 `Cobrar por partes (una factura)` 与 `Cobrar selección`，可处理多人分开付款但合并/部分开票。
- **厨房屏（Pantalla de cocina）**：按桌号/轮次（如 A03 #1、A03 #2）显示菜品、数量、时间；状态“A punto”等；`Todo listo` 按钮；`Voz activada`（语音播报）、`Ver servidores`（服务员屏）、轮次切换。
- **其他**：菜品做法/备注、整单备注、外送、折扣（教程 R05）；`Otras funciones`（R06）覆盖桌台与分账等补充能力。
- 顶栏还可见工具箱图标、翻译图标、月亮图标等，符合触屏操作习惯。

**卖点解读：** 餐厅模块不是“给普通 POS 加个桌号”，而是带桌台地图、预订、厨房 KDS、分轮出餐、语音提醒、拆单/分账的独立餐饮系统；这套 UI 也是 PayPOS 三套界面中最现代、最适合触摸屏的一套。

---

## 4. 按模块的功能全景

### 4.1 收银 Caja

- 双币种标价与结算：Bs / USD 同屏，实时 BCV 汇率。
- 多支付方式：Efectivo Bs、Efectivo USD/Divisa、Cashea、Pago Móvil、Biopago、Transferencias、Tarjeta、其他自定义 `Forma de Pago`。
- 混合支付 + 自动找零：教程演示 5 美元现金 + 剩余玻利瓦尔现金，系统自动计算找零和 IGTF。
- 多价格档与折扣：`P.Detal`、`Precio 2`、`Precio 3`、`Descuento`。
- 客户管理：RIF/CI 搜索、快速建客户、客户积分、赊销。
- 挂单/取单、查单、重印、退货/贷记单。
- 序列号销售与发票追溯。
- 称重商品（`Ctrl+K Pesar`）。
- 商品快速查询弹窗：图片、编码、描述、现存（EXIST）、包装（EMPAQ）、IVA、P. Detal / Precio 2 / Precio 3 / Descuento，支持 Enter 搜索。
- 登录/账号确认、收银员权限、班次开关柜（教程 S10）。
- `Pedidos Web` 入口：网页订单直接进入收银流程。
- Pago Móvil 核验与防重复使用。

### 4.2 商品与库存

- 商品主数据：图片、编码、名称、税费、成本/售价（USD+Bs）、库存、包装、分类、品牌、类型、计量单位、条码。
- 分类/品牌/类型/单位管理。
- 多仓库/Depósito：仓库调拨、库存按仓、Stock por Depósito、Historial de Traspasos。
- 价格管理：改价、批量调价、按供应商价格、导出价目表、价签打印。
- 促销/优惠（Ofertas）；教程 E04 覆盖价格档与折扣。
- 临期管理：按产品/部门/库存/到期日/剩余天数展示 Vencidos 与 Por Vencer。
- 采购建议：按销量、最低库存、库存天数、7/15/30 天覆盖期自动计算建议数量。
- 盘点/报损：Reporte de Mermas、库存调整、盘点（网站称手机盘点调整需审批）。
- 变体：颜色 + 尺码矩阵生成 SKU、条码、库存（C01 教程 3:19，针对服装/鞋类/百货）。
- 标签打印：按部门筛选、标签总数、标签打印机、币种、1/2 价格样式、库存>0 过滤、字体、品名字号、实时预览、60mm 标签纸与 42mm 省纸提示。

### 4.3 采购与供应商

- 采购草稿/采购单/草稿箱。
- 供应商、供应商价格表、应付账款。
- 供应商发票扫描入口、扫码录入。
- 采购行到期日、预扣 IVA/ISLR 规则、税率、外币汇率、付款条件（Créditos por pagar）。
- 采购入库后打印价签。
- 采购建议一键转采购单、按供应商分组生成 PDF。
- 账户/应付账款、供应商按揭/往来。

### 4.4 财税与报表

- **Centro Fiscal**：Perfil fiscal、IVA/Forma 30、Retenciones、IGTF、Vencimientos、Inventario Art. 177。
- PDF：Libro de Ventas IVA、Libro de Compras IVA、Forma 30。
- **Reportes**：销售日报/汇总、历史、按收银员/收银台筛选、按销售员业绩/提成、畅销商品、销售分析、技术员服务统计、支付方式、现金柜、库存、仓库调拨、损耗、开柜审计、操作审计。
- 销售报表税种拆分：Exento、BI IGTF、IGTF 3%、Alicuota R 8%、G 16%、A 31%、Base Imp.、IVA。
- 毛利：Ventas Totales、Costo Total、Margen %、Ganancia Total。
- 客户信用：Créditos Pendientes、客户对账单、逾期天数、收款。
- 会计模块入口（Contabilidad）存在，但未抓到详细界面，深度待验证。

### 4.5 餐厅

- 桌台/区域/人数/服务员/状态。
- 预订、清台、释放、继续订单。
- 点单：图片菜单、分类、备注、数量、整单备注。
- 厨房 KDS：分轮出餐、状态、语音、服务员屏。
- 分账/拆单/部分结账、单张发票内部分/多次支付逻辑。
- Delivery、外送与折扣。
- 餐厅设置（Configuración del Restaurante）。

### 4.6 线上订单、价格查询机、移动端与客户门户

- **Pedidos Web**：
  - 列表/详情、状态筛选、搜索；订单来自网页/线上；
  - 详情包含客户、RIF/CI、电话、配送地址、备注；
  - 商品行对比“客户当时支付的单价” vs “POS 当前价” vs “库存”；
  - 可 `Rechazar` 或 `Confirmar y facturar`；
  - 可匹配已有客户/新建客户/收银散客；
  - 登记付款方式，支持 `Sin registrar pago` 到已付款。
- **Consultor de precios**：
  - 设备配对弹窗：二维码、服务器局域网 IP:端口、ID、PIN（10 分钟、一次性）；
  - 价格档位、币种、仓库选择；
  - 侧边栏 `Terminales / Dispositivos` 可管理价格查询机、移动设备、本机本地副本安装状态。
- **PayPOS Móvil**：
  - 手机/PDA 访问本机 HTTP 和 HTTPS 地址；界面显示 `0/3` 设备数（上限/余量口径待确认）；
  - 官网称用于“手机/ PDA 上的库存与价签”，通过店内网络连接。
- **客户门户**：
  - `portal.mipaypos.app` 公开登录页：`Bienvenido de nuevo`、`Tus ventas, inventario y clientes en un solo lugar.`，标签 Ingresos / Inventario / Clientes；邮箱密码登录、记住邮箱、忘记密码、语言切换、主题切换；
  - 登录后页面未验证，官网描述可查询目录、库存和销售。
- **其他**：`Tiendas en Línea`、`Ventas sin conexión`（线上销售离线设置/同步）、`Alertas de Telegram`、`Programa de referidos`。

---

## 5. 核心卖点地图（按竞争壁垒排序）

| # | 卖点 | 具体证据 | 为什么值钱 | 壁垒 / 可复制性 |
|---|---|---|---|---|
| 1 | **委内瑞拉财税合规闭环** | Centro Fiscal 6 个页签；Libro Ventas/Compras、Forma 30 PDF；IVA 8/16/31%、IGTF 3%、预扣税、Art. 177；6 个 fiscal 打印机品牌 | 直接减少商户报税/查税风险，是刚需 | 高：税规细节、打印机适配、票据格式需长期打磨 |
| 2 | **本地支付 + 反欺诈** | Pago Móvil 银行查询与历史、同一参考号不可重复使用；Cashea、Biopago、Divisa、Transferencia、Efectivo USD/Bs；混合支付自动找零 | 委内瑞拉日常收款的真实方式，减少假付款/重复付款 | 高：银行/支付渠道对接和风控经验 |
| 3 | **多币种/多汇率精细运营** | 同单 Bs+USD、BCV 汇率、P1/P2/P3 价格档、分类汇率（Bebidas/Charcutería/Confitería/General 可单独设率）、舍入规则 | 高通胀、双币种、非正式汇率场景下商户必须天天处理 | 高：通用 POS 很难做好本币/外币/分类汇率 |
| 4 | **三套工作台覆盖前台/后台/餐厅** | Caja 键盘流 + Admin 现代后台 + Restaurante 触屏 POS + 厨房屏；Alt+B 切换 | 收银要快、老板要看报表、餐厅要触屏 | 中高：需要多团队/多端一致维护 |
| 5 | **采购补货自动化** | 采购建议按 7/15/30 天、近 30 天销量、最低库存计算；供应商分组、一键生成采购单、PDF；扫描供应商发票；收货打印价签 | 减少缺货和压货，直接提升资金周转 | 中高：需要商品/销售/供应商数据闭环 |
| 6 | **完整餐厅能力** | 桌台地图、预订、分轮厨房、语音提醒、拆单/分账、Delivery、菜品图片 | 可卖给餐厅/咖啡馆/快餐，扩大 TAM | 中高：工作流复杂，普通 POS 只做点单不够 |
| 7 | **防内盗与审计** | 操作审计日志；随机抽查（Seleccionados/Autorizados/Forzados/Escapes）；现金柜计算/申报差异；收银员/收银台/班次维度；角色权限 | 老板最关心“钱和货有没有丢” | 中：逻辑可复制，但需要把收银流程管细 |
| 8 | **四语言 + 中文培训护城河** | E11 显示 Español / English / 简体中文 / Português (Brasil)；40 个教程均有中文版（总时长约 80 分钟） | 直接覆盖委内瑞拉华人商户，降低员工培训成本 | 中：翻译可复制，但 40 个中文实操视频是内容资产 |
| 9 | **客户信用与赊销管理** | 客户授信、销售赊账、Estado de Cuenta、到期日、逾期天数、登记还款；Créditos Pendientes 报表 | 社区店/批发店普遍赊账，Excel 难替代 | 中 |
| 10 | **线上线下一体化** | Pedidos Web：比较客户付价 vs 当前价、库存、确认开票；客户门户；Consultor de precios；PayPOS Móvil；Tiendas en Línea | 把 WhatsApp/网页订单接进 POS 开票 | 中：WhatsApp/网页接单是委内瑞拉商户高频场景 |
| 11 | **价签/变体/称重等细分零售能力** | 标签模板预览、省纸模式、60mm 纸；颜色尺码矩阵生成 SKU；称重快捷键；条码枪 | 超市/服装/食品零售的细分需求 | 中：零散但形成“行业通用”印象 |
| 12 | **本地离线部署与完整安装体系** | 本地服务器 + 收银机本地 MySQL 副本 3307；断网销售；自动更新/救援/回滚；安装环境检测 | 网络不稳定地区可用，数据在自己店里 | 中高：工程投入大；**NOVA 无收银机本地副本，不能概括为“已有类似方向”，详见 7.4** |
| 13 | **内容化支持与增长工具** | 教程按角色/场景 1–3 分钟；教程结尾票据式“学完”卡片；Telegram 告警；推荐计划；官网即时报价入口 | 自助上手，降低客服；增长机制内置 | 中 |

---

## 6. 体验与产品问题（竞争对手的破绽）

### 6.1 UI/UX 割裂

- **三套视觉语言**：Caja 是 2010 年代 Windows 行业软件风格；Admin 是蓝紫渐变卡片 SaaS；Restaurante 是白色大图触屏。三者不是同一设计系统，品牌感被削弱。
- **同一产品不同版本/材质**：Caja 宣传截图状态栏写 `PayPOS v1.0.0`，安装器/清单已是 1.0.3.23；至少部分截图较旧。
- **文字截断/换行**：
  - Admin 侧边栏 `Configuració` 被拆成 `Configuració n`；
  - 库存筛选下拉显示 `Todos los Cate`、`Todos los Prov`、`Todas las Marc`；
  - 说明营销截图没有经过严格视觉走查。
- **测试数据外露**：`J88888888 PRUEBA 1`、`CLIENTE GENERICO`、`TEST DRIFT`、重复的 `INVOICE 1`、`harina p`、示例 RIF/客户 MI 等直接出现在官网宣传截图里；对成熟 To B 产品来说显得不够严谨。
- **信息密度高**：Caja 快捷键条两行、表格小字号、右侧多块卡片；对熟练收银员是优势，对新手/触摸屏不友好，培训成本被转移到视频教程。

### 6.2 可能的架构/商业限制

- 官网写明本地网络最多 **3 台终端** 连同一服务器；S08 设备页显示 PayPOS Móvil `0/3`。对多收银台/多仓库/连锁店是明显天花板。
- 官网/截图未提到“多门店云端汇总”能力；从部署看更像单店本地主机，而非总部云平台。
- 询价制、按收银机数量报价，采购透明度和预算确定性弱。
- 安装器无数字签名、默认勾选 Defender 排除、MySQL 5.7、固定 7z 密码等安全问题（详见前一份报告）。
- 仍提供 32 位/Win7 路线，虽利于老设备，但长期维护成本高、性能与 WebView2 固定版兼容性是隐患。
- 无原生 ARM64 支持，在 ARM Windows / Apple Silicon 虚拟机只能 x64 模拟。
- Android APK 仅官网离线分发，不走 Google Play；用户需允许“未知来源”，信任门槛较高。

### 6.3 功能承诺与验证边界

- 官网/教程展示了大量模块，但本次未登录主程序和客户门户，无法验证：
  - 会计模块深度；
  - 线上商店/客户门户实际 UI 与权限；
  - Pago Móvil 对接的银行清单和稳定性；
  - 3 台终端上限具体口径（是否含移动设备/查询机）；
  - Pro/Básico 功能差异；
  - 多收银机离线同步冲突、审批流、审计防篡改机制。

---

## 7. 对 NOVA POS 的启示与建议

### 7.1 产品优先级建议

| 优先级 | 能力 | 建议 |
|---|---|---|
| P0 | **Pago Móvil 核验 + 查询留痕 + 重复参考号拦截** | 这是委内瑞拉收银的高频刚需，建议优先做到“录入参考号→银行确认→结果留痕→不可重复使用”，并与订单绑定。 |
| P0 | **混合支付 + 多币种 + 自动找零 + 外币/本币找零规则** | 对齐其 Efectivo Bs / Efectivo USD / Divisa / Transferencia / Pago Móvil / Tarjeta / Cashea / Biopago 的支付方式矩阵，确保 IGTF 计算口径正确。 |
| P0 | **财税中心仪表盘 + PDF 导出** | 至少做到 Libro de Ventas/Compras IVA、Forma 30、Retenciones、IGTF、Vencimientos、Art. 177 的汇总与 PDF；并学习其“Forma 30 只是工作底稿”的合规免责文案。 |
| P1 | **采购补货建议 + 供应商分组 + 采购单草稿** | 用 30 天销量/最低库存/覆盖天数生成建议，一键建采购；允许采购行到期日、预扣 IVA/ISLR。 |
| P1 | **现金柜交接 + 差异 + 操作审计 + 随机抽查** | 这是老板愿意付钱的内控功能，且实现成本相对可控。 |
| P1 | **标签打印 + 变体 SKU（颜色/尺码）** | 对百货/服装/超市很实用；支持价签模板预览和 60mm/42mm 纸张。 |
| P1 | **四语言（至少中/西/英）** | PayPOS 已用简体中文和 40 个中文视频锁定华人商户；NOVA 必须保证中文母语体验不是“机翻”，并把关键操作做短视频教程。 |
| P2 | **餐厅桌台/厨房/分账** | 如果 NOVA 要打餐饮客户，这是完整套件而非小功能；可先做桌台、厨房分轮、拆单。 |
| P2 | **客户门户 + 网页订单比价开票** | 支持客户线上看价/下单，POS 比较下单价与现价后一键确认开票；与 WhatsApp 接单场景结合。 |
| P2 | **Telegram 告警 / 推荐计划 / 数字开票** | 属于增长/运营增强项，可放后面。 |

### 7.2 差异化打法

- **对“3 台终端上限”**：NOVA 继续强调分机不限数量、每台永久授权，以及多门店/多仓库云端汇总；这是 PayPOS 公开信息里最明显的结构性弱点。
- **对“询价不透明”**：NOVA 用公开透明定价 + 清晰版次差异（不要把 Pro/Básico 做成黑盒）打对手的报价摩擦。
- **对“UI 割裂 + 测试数据外露”**：NOVA 的宣传素材要统一版本、统一设计系统、真实清洁数据；在官网截图里避免出现 `PRUEBA`、`CLIENTE GENERICO`、截断标签。
- **对“中文市场”**：PayPOS 已经有简体中文 UI 和 40 个中文教程；NOVA 需把中文术语、中文客服、中文短视频做成体系，不能只靠界面翻译。
- **对“安全信任”**：签名安装包、透明权限、现代数据库、无默认 Defender 排除，这些可以直接作为与 PayPOS 的对比话术。
- **对“培训成本”**：PayPOS 每条教程 1–3 分钟、按任务分集（开单/收款/查单/改价/盘点/餐厅…），结尾用票据卡片总结快捷键；NOVA 可以复制这种内容结构，做 30–50 条中文+西语短视频，降低上手门槛。

### 7.3 可直接借用的 UX 细节

1. 收银台底部“快捷键两行常驻”，同时保留顶部模式切换；熟练员工效率极高。
2. 支付弹窗用大色块展示各支付方式及当前剩余金额，混合支付时实时显示 `POR PAGAR` 和找零。
3. 首次用某收银员账号开票前确认身份，减少串号。
4. 标签打印提供实时预览、“每张标签耗纸 60mm/省纸 42mm”的提示，直接降低耗材浪费。
5. 采购建议按供应商分组，直接显示供应商、建议采购量、预估成本，并一键生成采购单。
6. 教程结尾用一张“票据式知识卡”总结快捷键（如 `F1 Elegir idioma`、`Ctrl+G Caja`），强化记忆。
7. Pago Móvil 查询历史中明确区分“银行确认/拒绝”，并保留银行响应文本，便于对账和纠纷处理。

### 7.4 NOVA POS“本地运行”口径（避免与 PayPOS 本地副本混淆）

> 更正第 5 节第 12 行的概括：NOVA 与 PayPOS 都不依赖公网，但多 Caja 的故障边界不同。NOVA 是“门店本地部署”，不是“每台 Caja 都能脱离主机独立卖”。

| 场景 | NOVA POS | PayPOS |
|---|---|---|
| 公网/互联网断开 | 门店主机本地运行后端 + PostgreSQL，License 绑机器指纹，正常开单、收款、打印、开钱箱；云端只读镜像和手机查看是可选项 | 本地运行，可正常营业 |
| 单主机收银 | 本机访问 `localhost:8000`，不依赖路由器或局域网 | 服务器/单机本地运行 |
| 多 Caja 时主机关机、服务停止或局域网断开 | 分机是瘦客户端，访问主机 `http://主机IP:8000`；主机不可达时分机不能开单，只提示失败、不静默丢单；主机本机仍可收银（主机正常的前提下） | 每台 Caja 有本地 MySQL 3307 副本，可继续销售，恢复后同步 |
| 数据放置 | 主机一份 PostgreSQL，分机不存业务库 | 主机 3306 + 各 Caja 本地副本 3307 |

**准确说法：** NOVA 是“门店本地运行、不依赖公网”，不是“每台 Caja 都能脱离主机独立卖”。对外沟通应说“外网断了照常营业；多 Caja 依赖店内主机和局域网”，避免把“主机或局域网故障导致分机停卖”简写成“断网即停业”。

依据：`docs/CLOUD_MIRROR.md`（本地断网仍可营业、本地是唯一写入点）、`docs/WINDOWS_INSTALL_ACCEPTANCE.md`（断网/主机关机时分机有失败提示、不静默丢单）、`docs/plans/NOVA_POS_优化排期_定稿_2026-12-06.md`（离线卖货已明确锁定不做）。

---

## 8. 建议的下一步验证

1. **请用户完成一次 Cloudflare 校验后提供 `PayPOS Móvil 1.0.6` APK**（SHA-256 应为 `a696cb8277721386fe88fa6f41b9ebe55c2206e57078cbac97a95000b42837db`），拆包/真机验证：
   - 移动端功能边界（盘点、价签、查询价、订单）；
   - 本地 HTTP/HTTPS 接口鉴权；
   - 3 台设备上限的具体实现。
2. **获取一个有效安装码（24 小时、单机）** 在 UTM Windows 11 ARM 快照中实装，验证：
   - Pro / Básico 功能差异；
   - 收银/后台/餐厅三套 UI 的实际性能与数据一致性；
   - 离线副本 3307 与主机 3306 的同步冲突；
   - 财税报表计算结果与委内瑞拉现行法规口径；
   - 是否存在 PayPOS 官网未公开的模块限制/付费点。
3. **注册客户门户/线上商店测试账户**（若官方允许），验证 Pedidos Web 与客户门户的实际流程。
4. **核对 Pago Móvil 对接银行列表与失败处理**，评估其稳定性和是否适合作为 NOVA 的参考方案。

---

## 附录 A：40 个官方教程目录（功能线索）

> 来源：`https://mipaypos.app/api/tutorials`；中文标题取自官方 API。ES 时长来自官网教程列表；ZH 时长来自 API。

| 代码 | 分类 | 西语标题 | 中文标题 | 时长(ES/ZH) | 对应页面 |
|---|---|---|---|---|---|
| E01 | 收银 | Facturar una venta | 开单 | 2:10 / 2:22 | sales.checkout |
| E02 | 收银 | Cobrar una venta | 收款 | 1:51 / 2:02 | sales.payment |
| E03 | 收银 | Corregir y buscar productos | 改错与找货 | 1:55 / 2:03 | sales.search |
| E04 | 收银 | Precios y descuentos | 价格档与折扣 | 2:12 / 2:18 | sales.discount |
| E05 | 收银 | Gestionar clientes | 客户管理 | 1:29 / 1:38 | sales.customer |
| E06 | 收银 | Reimprimir y devolver | 查单、重印与退货 | 1:58 / 1:58 | sales.invoices |
| E07 | 收银 | Poner una venta en espera | 挂单 | 1:49 / 1:46 | sales.orders |
| E08 | 收银 | Números de serie | 序列号 | 1:34 / 1:39 | sales.serials |
| E09 | 收银 | Consultar artículos | 查商品 | 1:36 / 1:34 | sales.products |
| E10 | 收银 | Verificar Pago Móvil | Pago Móvil 核验 | 2:02 / 2:07 | sales.pago_movil |
| E11 | 收银 | Cambiar el idioma | 切换语言 | 1:05 / 1:10 | settings.language |
| P01 | 商品/采购 | Registrar un producto | 新增商品 | 3:00 / 3:12 | admin.products.add |
| P02 | 商品/采购 | Cambiar precios | 修改价格 | 1:40 / 1:48 | admin.products.prices |
| P03 | 商品/采购 | Imprimir y desactivar | 打印价签与停用 | 1:44 / 1:54 | admin.products |
| P04 | 商品/采购 | Categorías y marcas | 分类与品牌 | 1:41 / 1:46 | admin.categories |
| P05 | 商品/采购 | Etiquetas e impresora | 价签与打印机 | 1:55 / 2:01 | admin.labels |
| P06 | 商品/采购 | Ajuste masivo de precios | 批量调价 | 1:56 / 2:01 | admin.prices.bulk |
| P07 | 商品/采购 | Actualizar la tasa del día | 更新汇率 | 1:47 / 1:53 | admin.rates |
| P08 | 商品/采购 | Tasa por categoría | 分类汇率 | 1:46 / 1:50 | admin.rates.category |
| P09 | 商品/采购 | Exportar lista de precios | 导出价目表 | 1:21 / 1:25 | admin.prices.export |
| P10 | 商品/采购 | Registrar una compra | 采购单 | 2:03 / 2:15 | admin.purchases |
| P11 | 商品/采购 | Vencimientos y reposición | 临期与采购建议 | 1:46 / 2:00 | admin.reorder |
| R01 | 餐厅 | Tomar un pedido | 点单 | 1:53 / 1:52 | restaurant.orders |
| R02 | 餐厅 | Abrir una mesa | 开台 | 1:56 / 1:52 | restaurant.tables |
| R03 | 餐厅 | Pedidos y cocina | 挂单与厨房 | 2:14 / 2:14 | restaurant.kitchen |
| R04 | 餐厅 | Cobrar una mesa | 餐桌结账 | 1:44 / 1:46 | restaurant.payment |
| R05 | 餐厅 | Delivery y descuentos | 外送与折扣 | 1:45 / 1:43 | restaurant.delivery |
| R06 | 餐厅 | Otras funciones | 餐厅其他功能 | 1:46 / 1:43 | restaurant.settings |
| S01 | 管理 | Gestionar usuarios | 用户管理 | 1:58 / 2:03 | admin.users |
| S02 | 管理 | Roles y permisos | 角色权限 | 1:45 / 1:52 | admin.roles |
| S03 | 管理 | Crear un rol | 新增角色 | 1:38 / 1:47 | admin.roles.add |
| S04 | 管理 | Configuración · 1 | 系统设置（一） | 1:41 / 1:46 | admin.settings |
| S05 | 管理 | Configuración · 2 | 系统设置（二） | 1:49 / 1:56 | admin.settings.sales |
| S06 | 管理 | Reporte de ventas | 销售报表 | 1:34 / 1:35 | admin.reports.sales |
| S07 | 管理 | Reporte de inventario | 库存报表 | 2:11 / 2:05 | admin.reports.inventory |
| S08 | 管理 | Consultor y pedidos web | 查询机与网站订单 | 1:46 / 1:48 | admin.web_orders |
| S09 | 管理 | Crédito a clientes | 客户赊账 | 2:25 / 2:30 | admin.credit |
| S10 | 管理 | Apertura y cierre de caja | 开柜、闭柜与对账 | 2:50 / 2:56 | sales.shift |
| S11 | 管理 | Auditoría aleatoria | 随机抽查 | 2:23 / 2:28 | admin.audit |
| C01 | 颜色尺码 | Colores y tallas | 颜色尺码 | 3:19 / 3:23 | admin.variants |

合计：40 个教程；西语总时长约 77 分钟，中文总时长约 80 分钟。

---

## 附录 B：关键公开来源

- 官网首页：https://mipaypos.app/
- 系统功能：https://mipaypos.app/sistema
- 价格：https://mipaypos.app/precios
- 下载：https://mipaypos.app/descargas
- 支持：https://mipaypos.app/soporte
- 教程列表：https://mipaypos.app/tutoriales
- 教程 API：https://mipaypos.app/api/tutorials
- 站点配置/公开素材清单：https://mipaypos.app/api/site-config
- 客户门户：https://portal.mipaypos.app/
- 更新清单：https://updates.mipaypos.app/v2/manifest
