# NOVA POS — Manual del usuario

**Versión 4.12.0** · Sistema de punto de venta e inventario para comercios en Venezuela

**NOVA POS — 用户手册** · 4.12.0 版 · 委内瑞拉零售与库存管理系统

> Este manual tiene dos partes en cada sección: primero el texto en español para el usuario final, después el bloque **中文对照** para el personal del proveedor.
> 每节先西语（给客户看），后接「中文对照」（给你和实施同事看）。

---

## 1. Antes de empezar / 开始之前

### 1.1 Roles y accesos

El sistema tiene cinco plantillas de rol. La plantilla solo precarga permisos: después puede marcar o desmarcar permiso por permiso.

- **Gerente** (dueño / encargado): resumen, finanzas, reportes, usuarios, configuración.
- **Cajero**: facturación, cobros, pedidos en espera, historial, cierre de su caja.
- **Almacén**: productos, existencias, ajustes, compras y recepción.
- **Contador**: finanzas, gastos, reportes, libros de ventas y compras, cartera.
- **Empleado**: solo lo que se le habilite expresamente.

Un usuario sin el permiso de costos o de ganancias **no ve** precios de compra, costos ni márgenes.

### 中文对照

- 五个角色只是权限模板，建完账号仍可逐项勾选。
- 没有「看成本」「看利润」权限的账号看不到进价、成本和毛利率——收银员默认不给这两项。
- 老板/店长：总览、财务、报表、用户、系统设置；收银员：开单收款；仓管：商品库存采购；会计：财务、费用、台账、往来账。

### 1.2 Primer inicio de sesión

1. Abra el navegador en la computadora donde se instaló el sistema: `http://localhost:8000`
2. La primera vez aparece **«Primer inicio. Configure su super administrador.»**
3. Escriba el usuario (por defecto `admin`) y una contraseña de al menos 8 caracteres, y pulse **«Configurar contraseña»**.
4. En las siguientes ocasiones entre con ese usuario y contraseña.

Desde otras computadoras o teléfonos en la misma red: `http://IP-DEL-EQUIPO:8000`

Si olvida la contraseña del administrador, en la pantalla de acceso pulse **«¿Olvidó su contraseña?»** e introduzca el PIN de seguridad. Los demás usuarios deben pedir el cambio a un administrador.

### 中文对照

- 首次打开是「初始设置」页，用户名默认 `admin`，密码至少 8 位。
- 局域网内其他电脑/手机用 `http://主机IP:8000` 访问。
- 忘记 admin 密码：登录页「¿Olvidó su contraseña?」+ 安全 PIN；其他员工由管理员重置。
- 安装时生成的 `superadmin.txt` 是厂商救援账号，放在 `C:\NovaPOS\`，务必让客户保存好，丢了无法找回。

### 1.3 Barra superior

Arriba a la derecha encontrará: selector de idioma, selector de tema, la tasa **BCV** del día, y el menú de cuenta.

En la aplicación de escritorio (Windows), el menú de tres puntos incluye **«Cerrar Sesión»** y **«Salir de la aplicación»**. Cerrar la ventana **no detiene el servidor**: el sistema sigue disponible para las demás cajas y teléfonos. Para apagar el equipo por completo, use **«Salir de la aplicación»**.

### 中文对照

- 右上角：语言、主题、当天 BCV 汇率、账号菜单。
- 桌面版三点菜单里有两项：`Cerrar Sesión`（退出登录）和 `Salir de la aplicación`（退出软件）。
- **只关窗口不会停服务**，其他收银机和手机还能用；要彻底关闭用「退出软件」。

---

## 2. Menú principal / 主菜单

| Grupo | Menú | Para qué sirve |
|---|---|---|
| Principal | `Resumen` | Tablero: valor del inventario, ventas acumuladas, SKU, alertas de stock bajo |
| Principal | `Finanzas` | Ingresos, costos, gastos, nómina y ganancia neta |
| Principal | `Gastos` | Alquiler, servicios, transporte y demás gastos del día |
| Principal | `Reportes` | Ventas, compras, libros fiscales y cartera |
| Almacén | `Inventario` | Productos, existencias, ajustes, precios, categorías, unidades, movimientos |
| Almacén | `Compras` | Órdenes de compra, proveedores, reabastecimiento, recepción, pagos |
| Ventas | `Facturación` | Punto de venta (la página se titula `Detal`), pedidos en espera, historial |
| Ventas | `Clientes` | Fichas, saldos, cobros, estados de cuenta |
| Ventas | `Cotizaciones` | Cotizaciones pendientes e historial, conversión a venta |
| Ventas | `Cierre de Caja` | Fondo inicial, arqueo, cuentas por cobrar del turno, actas |
| Sistema | `Sistema` | Empresa, tasas, usuarios, respaldos, exportación, hardware, seguridad, versión |
| Sistema | `Auditoría` | Quién hizo qué y cuándo |

Los menús que un usuario no tiene permitidos simplemente no aparecen.

### 中文对照

- 侧边栏分四组：Principal（总览/财务/费用/报表）、Almacén（库存/采购）、Ventas（开单/客户/报价/交班）、Sistema（设置/审计）。
- 没有权限的菜单直接不显示，不是灰掉。
- 开单页的页面标题是 `Detal`（零售），批发赊账入口在开单页顶部 `Mayor`。

---

## 3. Rutina de apertura / 每天开店三件事

1. **Revise el tablero**: alertas de stock bajo y cómo cerró el día anterior.
2. **Confirme la tasa BCV**: se muestra arriba a la derecha; para cambiarla vaya a `Sistema` → `Tasas BCV`.
3. **Confirme impresora y red**: el ticket de 80 mm se imprime solo por el agente local; si el agente no responde, el sistema vuelve a la impresión del navegador y avisa.

Cada venta guarda la tasa BCV del momento. Cambiar la tasa después **no** altera las facturas anteriores, y una reimpresión usa la tasa original.

### 中文对照

- 开店三件事：看总览预警、确认 BCV 汇率、确认打印机和网络。
- 每张单保存成交时汇率；事后改汇率不会改历史单据，重打也按原汇率。

---

## 4. Facturación (`Detal`) / 开单收银

### 4.1 Venta normal

1. Entre a `Facturación` (título `Detal`).
2. Escanee el código de barras o escriba código, nombre o referencia del producto.
3. Pulse el producto en la lista para agregarlo al carrito.
4. Ajuste cantidad, precio o descuento directamente en la línea del carrito.
5. Pulse **«Cobrar»** para abrir el panel de pago.
6. Elija la forma de pago y escriba el monto:
   - `Punto de venta` (tarjeta)
   - `Pago Móvil`
   - `Efectivo Bs`
   - `Efectivo USD`
7. Puede **mezclar formas de pago**: el sistema calcula pagado, pendiente y vuelto.
8. Si necesita número de comprobante, llénelo en el campo opcional.
9. Pulse **«Recibir»** y saldrá el ticket.

**IGTF**: solo se calcula en la **factura fiscal** de `Facturación`, sobre la parte pagada en efectivo en dólares, al 3 %. No aparece en ventas internas de mostrador, notas de entrega ni pedidos a crédito.

### 中文对照

- 扫码或输入编码/名称 → 点下拉结果加入购物车 → 行内改数量/单价/折扣 → `Cobrar`。
- 支付方式四种可混用，系统自动算已付/待收/找零。
- **IGTF 只对财政发票里的美元现金部分按 3% 计征**；普通 POS 内部销售、送货单、批发挂账不计。这条是财务口径，别在别处加。

### 4.2 Venta a crédito al mayor (`Mayor`)

1. En `Detal` pulse **`Mayor`** arriba.
2. Elija el cliente. El cliente **debe tener plazo** (`Plazo`); si no, no se puede emitir a crédito.
3. Agregue productos y verifique el precio de mayor.
4. Pulse **«Confirmar pedido»**.
5. El sistema abre la nota de entrega en PDF (A4). **Permita las ventanas emergentes**: si se bloquean, el pedido no se registra.

### 中文对照

- `Mayor` 是批发赊账入口。客户没设账期（`Plazo`）就开不了赊账单。
- 提交会在新窗口打开 A4 送货单 PDF，**必须允许弹窗**，被拦截则订单不成立。

### 4.3 Pedidos en espera / 挂单

Mientras el carrito tiene productos, pulse **«挂单»** para dejarlo en espera. Con **«挂单池»** lo recupera o lo borra. Si el carrito actual ya tiene productos, el sistema preguntará antes de reemplazarlo.

### 中文对照

- 购物车有货时点「挂单」进挂单池；取回时若已有商品会先确认是否替换。

### 4.4 Cotizaciones / 报价单

Solo para cuentas con permiso de exportar cotizaciones (gerente, contador).

1. Entre a `Cotizaciones` (o al historial desde la barra de `Mayor`).
2. Dos pestañas: `Cotizaciones Pendientes` e `Historial Completado`.
3. Puede ver o descargar el PDF.
4. Para cerrar la venta pulse **«Cargar a Caja»**: la cotización pasa al mostrador y se cobra normalmente.

### 中文对照

- 报价要 `quotations:export` 权限；收银员看不到入口，也不能删报价。
- 成交方式：`Cargar a Caja` 把报价加载回开单台再收款，转成销售单。

### 4.5 Historial, reimpresión y devoluciones

En `Detal` pulse **`Historial`**:

- Filtre por fecha o cliente.
- `Detal` reimprime **tickets de 80 mm**; el historial de `Mayor` imprime **notas de entrega A4**.
- Puede iniciar una devolución: el sistema devuelve el inventario y revierte el cobro o el crédito.
- Si la devolución supera el monto autorizado, hará falta un autorizador. El umbral se configura en `Sistema` → `Empresa`.

En el filtro de fechas, la `X` cierra solo el panel de fechas, no toda la ventana del historial.

### 中文对照

- `Historial` 按日期/客户查单；Detal 只能补打 80mm 热敏票，要 A4 送货单去 `Mayor` 的历史。
- 退货会回库存并回冲收款或欠款；超过退款阈值需要授权人，阈值在 `Sistema` → `Empresa`。
- 日期筛选弹层的 `X` 只收起日期面板，不会关掉整个历史窗口。

### 4.6 Cuentas vencidas / 逾期应收

Arriba en `Detal`, **`Vencidas`** muestra cuántos clientes tienen facturas vencidas. Al pulsarlo ve la lista y puede pasar a cobrar.

### 中文对照

- `Vencidas` 显示逾期客户数，点进去看名单，再跳客户页收款。

---

## 5. Inventario / 商品与库存

Ocho pestañas: `Productos`, `Existencias`, `Ajustes de Cantidad`, `Ajustes de Precios`, `Departamentos`, `Unidades`, `Movimientos`, `Historial`.

### 5.1 Producto nuevo

Pulse **«Nuevo Producto»**. Como mínimo:

- `Código` (obligatorio) y nombre del producto (obligatorio)
- Marca y departamento
- Unidad de venta; si también vende por caja o paquete, active la opción de empaque e indique cuántas unidades trae
- Precio de venta; con permiso, costo, precio de mayor y precio especial
- Existencia inicial (solo al crear; el sistema registra una entrada)
- Ubicación, tasa de IVA (16 % / 8 % / 0 %)
- Foto, código de barras y referencias cruzadas (opcional)

Después de guardar puede imprimir la etiqueta del producto.

### 中文对照

- 新建商品必填：编码、名称；选填品牌、分类、单位、包装单位/每包数量、零售价、进价、批发价、特殊价、初始库存、库位、IVA 税率（16/8/0）、图片、条码、交叉参考号。
- 初始库存只能在新建时填，系统会记一笔入库流水。保存后可打印价签。

### 5.2 Entradas y salidas

En `Movimientos` pulse **«Registrar Movimiento»**:

- Elija entrada o salida
- Busque o escanee productos (varias líneas a la vez)
- Indique cantidad, unidad, costo y motivo
- Al confirmar se genera un lote y se actualizan existencia y kardex

Una salida **no puede superar la existencia actual**: el sistema la bloquea.

### 中文对照

- `Movimientos` → `Registrar Movimiento`，可多行，填数量/单位/单价/原因，提交生成批次号，库存和流水同时更新。
- 出库超过现有库存会被直接拦截。

### 5.3 Toma física

En `Ajustes de Cantidad`:

1. Escanee o escriba el código.
2. Escriba la **cantidad real**.
3. El sistema calcula la diferencia.
4. Indique el motivo de cada diferencia y pulse **«Confirmar y Enviar Resultados»**.

La toma física ajusta **solo las diferencias**, no reescribe toda la existencia. Nunca corrija el inventario editando la base de datos.

### 中文对照

- 盘点只调差异，不覆盖全量库存；差异行必须填原因。
- 库存不准一律走盘点，不要直接改数据库。

### 5.4 Cambio de precios

`Ajustes de Precios` permite cambiar el precio de venta por departamento o por producto, y deja registro del cambio. Antes de aplicar, revise el margen: no deje el precio por debajo del costo.

### 中文对照

- `Ajustes de Precios` 可按分类或指定商品批量改零售价，留调价日志；改前确认加成，别把售价调到成本以下。

---

## 6. Compras / 采购

Tres pestañas: `Órdenes de Compra`, `Proveedores`, `Reabastecimiento`.

### 6.1 Orden de compra

1. Pulse **«Nueva Orden»**.
2. Elija el proveedor (o créelo).
3. Agregue líneas: producto, cantidad y costo unitario **sin IVA**.
4. Complete número de factura del proveedor y fecha estimada de llegada.
5. Pulse **«Confirmar Orden»**.

Estados: `PENDING` (por recibir), `PARTIALLY_RECEIVED` (recibida parcial), `RECEIVED` (recibida), `CANCELLED` (anulada).

### 中文对照

- 采购单价按**不含税底价**录入；供应商发票的 IVA 和 IGTF 另填。
- 状态：待收货 / 部分收货 / 已收货 / 已取消。

### 6.2 Recepción

1. En la línea de la orden pulse el icono de recepción, o abra el detalle y pulse **«Recibir mercancía»**.
2. Escriba la cantidad **realmente recibida**: solo esa cantidad entra al inventario.
3. **«Recibir todo»** completa la orden.
4. Si el costo se sale del rango normal, el sistema pedirá confirmación o autorización.
5. Al confirmar se actualizan inventario, monto recibido y cuenta por pagar.

### 中文对照

- 只把「本次实收数量」入库；可一键 `Recibir todo` 收满。
- 采购价异常会提示确认/授权；提交后库存、采购单已收金额、供应商应付同步更新。

### 6.3 Pagos a proveedores

En `Proveedores` pulse **«Pagar»** y registre monto, forma de pago y referencia. Puede ver antigüedad de saldos por proveedor y descargar el estado de cuenta.

### 中文对照

- `Proveedores` → `Pagar` 记录金额/方式/参考号；可看账龄明细、下载供应商对账单。

### 6.4 Reabastecimiento

`Reabastecimiento` lista los productos bajo mínimo. Selecciónelos y pulse **«Añadir a Orden»** para generar la orden de compra.

### 中文对照

- `Reabastecimiento` 筛出低库存商品，勾选后 `Añadir a Orden` 直接生成采购单。

---

## 7. Clientes / 客户

Tres pestañas: `Clientes` (fichas), `Saldos` (solo con deuda, con antigüedad), `Cobros` (historial de cobros de todos los clientes).

### 7.1 Cliente nuevo

Pulse **«Nuevo Cliente»**:

- Nombre (obligatorio) y nombre del local
- Tipo: `Normal` (detalle) o `Mayorista` (mayor)
- Teléfono, dirección, RIF / cédula
- `Límite de Crédito` (cupo de crédito)
- `Plazo` (días de crédito) — **sin plazo no se puede vender a crédito**

Los clientes de mayor pagan precio de mayor automáticamente.

### 中文对照

- 客户三个页签：档案 / 欠款（带账龄五档）/ 收款流水（可按单号、收款号、日期、方式、经手人翻账并导出）。
- 必填名称；账期 `Plazo` 没填就不能赊账，信用额度 `Límite de Crédito` 控制超额。
- 类型 `Normal` 走零售价，`Mayorista` 走批发价。

### 7.2 Cobrar deuda / 收欠款

1. En la lista de clientes o en `Saldos` pulse **«Cobrar»**.
2. Escriba el monto.
3. Elija `USD` o `Bs.`; si elige bolívares, se convierte con la tasa BCV del día.
4. Elija la forma de pago y escriba la referencia.
5. Confirme: la deuda baja y se genera el recibo.

La deuda se lleva en **dólares**. Si el cliente paga en bolívares, la conversión se hace con la tasa que usted escriba **en ese momento** y queda registrada; no se recalcula con tasas históricas.

### 中文对照

- 欠款账户按美元记账；客户付 Bs 时按**收款当场手输的汇率**折成美元入账并留痕，不按历史汇率回算。
- 收多了可以在弹窗里直接退现，或逐行指定这笔钱冲哪张单。
- 收款流水在 `Cobros` 页，展开能看到这笔钱冲了哪些单。

### 7.3 Estado de cuenta / 对账单

En el detalle del cliente puede descargar el estado de cuenta y enviarlo por WhatsApp. La lista de clientes permite ver antigüedad y vencidos por rango de fechas.

### 中文对照

- 客户详情可下载对账单 PDF，也可通过 WhatsApp 发给客户。
- 对账单页眉只印客户自己的店铺名、RIF、地址电话，不印 NOVA POS 字样。

---

## 8. Cierre de Caja / 交班关账

### 8.1 Abrir caja

1. En la barra del POS abra **Caja**. Si no hay turno abierto, escriba **Fondo USD / Fondo Bs** (puede ser 0) y pulse **«Abrir caja»**.
2. La primera venta abre el turno automáticamente como respaldo, pero aparecerá un aviso **Fondo pendiente** con punto rojo: debe registrar el fondo antes de cerrar.
3. Un cajero solo puede tener **una caja abierta** a la vez. Un día puede tener varios turnos, cada uno con su acta.

### 中文对照

- 开班填期初备用金（可填 0）；第一笔销售会自动兜底开班，但会提示 `Fondo pendiente`，关班前必须补录，否则后端返回 409、关班按钮不可用。
- 一个收银员同一时间只能有一个 OPEN 钱箱；一天可以多个班次，每班一张 ACTA。

### 8.2 Cerrar caja

1. La columna izquierda muestra la cuenta teórica **desde la apertura del turno hasta ahora**: ventas, devoluciones, cobros, gastos, IVA, IGTF y movimiento de efectivo.
2. La columna derecha es el **arqueo real** por canal: efectivo USD, efectivo Bs, Pago Móvil, Card POS, Transferencia, Zelle, USDT. Con **«Usar sistema»** trae el monto del sistema y usted lo corrige.
3. El sistema calcula la diferencia: `Cuadrado`, `Sobrante` o `Faltante`. Si hay diferencia, escriba el autorizador o la referencia.
4. Pulse **«Confirmar y Cerrar Caja»**: se genera el **Cierre Z (ACTA de Cierre de Caja)** en PDF y el turno queda bloqueado.

### 中文对照

- 左列是系统理论账（从开班到当下），右列按渠道填实盘；`Usar sistema` 可带入系统金额再改。
- 差异会标 `Cuadrado / Sobrante / Faltante`，有差异必须填授权人或参考号。
- 确认后生成 `Cierre Z` 的 ACTA PDF，班次锁定不可改。

### 8.3 Cierre diario / 日汇总

En `Cierre de Caja` → `Cierre Diario`:

1. Elija la **fecha de operación** (se agrupa por fecha de apertura del turno).
2. **«Consultar»** muestra turnos, ventas, total del sistema, total real y diferencia.
3. Si queda algún turno abierto, el botón **«Generar ACTA diaria»** está deshabilitado: primero cierre todos los turnos.
4. Genere el **ACTA DE CIERRE DIARIO**: lista cada turno Z con cajero, sistema, real y diferencia, más el total del día.

El cierre diario no redistribuye dinero ni cambia la propiedad de ningún turno.

### 中文对照

- 日汇总按开班日期归日；还有 OPEN 班次时「生成日 ACTA」不可用，必须先关完。
- 日汇总是财务留档，不重新分配现金，也不改变各班次归属；生成后又开了新班次，要重新查询再生成。

### 8.4 Supervisión / 管理员代管

Un administrador con permiso de turnos puede:

- **«Abrir caja para un cajero»**: abre el turno a nombre del cajero.
- Corregir el fondo inicial, registrar entradas o salidas de efectivo y cerrar el turno por el cajero.

La caja sigue perteneciendo al cajero; el administrador queda registrado como quien ejecutó la acción, y cada intervención deja rastro en auditoría.

### 中文对照

- 有 `shift:manage` 的管理员可以代开班、补改备用金、登记现金存取、代关班。
- 钱箱归属不变（operator 仍是收银员），执行人记在 opened_by / closed_by，分别写 `SHIFT_*_PROXY` 审计。

---

## 9. Reportes / 报表

Pestañas principales: `Resumen`, `Ventas`, `Libro de Ventas`, `Libro de Compras`, `Resumen IVA`, `Compras`, `Cartera`.

Para cualquier reporte:

1. Elija pestaña y sub-reporte (por ejemplo ventas por producto, por día, por vendedor, por forma de pago, devoluciones, detalle de pedidos).
2. Elija el rango de fechas.
3. **«Actualizar»** para refrescar.
4. **«Exportar actual»** exporta el reporte en pantalla; **«Exportar reportes»** exporta varios a la vez.
5. Formatos: Excel, CSV y PDF, con opción de idioma del archivo.

### 中文对照

- 七个一级页签：汇总 / 销售 / 销售台账 / 采购台账 / IVA 汇总 / 采购 / 往来账（应收 + 应付）。
- 通用操作：选子报表 → 选日期 → 刷新 → 导出当前或批量导出；支持 Excel / CSV / PDF，导出前可选文件语言。

### 9.1 Libro de Ventas

Para contabilidad y declaración: por día de operación lista facturas y notas de crédito, con número, cliente, RIF / cédula, base, IVA, IGTF, tasa BCV y montos en USD y Bs.

Las notas de crédito descuentan base, IVA e IGTF en la proporción de la devolución, de modo que en cada línea **base + IVA + IGTF = total**.

### 中文对照

- 销售台账按营业日列出已开发票与红字贷项，含单据号、客户、RIF、底税、IVA、IGTF、BCV 汇率、双币金额。
- 红字按原单退款比例冲减，保证每行「底税 + IVA + IGTF = 总额」。

### 9.2 Libro de Compras

Lista las facturas de proveedores por día de operación con número de factura, orden de compra, proveedor, RIF, base, IVA, IGTF, tasa BCV y montos en USD y Bs.

- El IVA y el IGTF se toman **del monto real de la factura del proveedor**, no se calculan automáticamente.
- Solo entran las órdenes **recibidas (total o parcialmente) con número de factura**.
- El IVA y el IGTF de compras **no son deducibles**: se suman al costo del inventario y a la cuenta por pagar.

### 中文对照

- 只有「已收货（含部分收货）且填了供应商发票号」的采购单进台账；待收货或没收货的无票单据不计入。
- 采购 IVA / IGTF 按供应商发票实际金额录入，不做 3% 自动计算；两者不可抵扣，计入库存成本和应付。

### 9.3 Resumen IVA

Resume por mes la base, IVA e IGTF de ventas y compras, en USD y Bs, para la conciliación contable. El IVA de compras se muestra al lado pero **no se resta** del IVA de ventas.

### 中文对照

- 按月汇总销售与采购的底税/IVA/IGTF，双币展示；采购 IVA 并列显示但不冲减销售 IVA，也不进「应缴税额」。

---

## 10. Finanzas y Gastos / 财务与费用

### 10.1 Finanzas

Muestra para el rango de fechas: ingresos, costo de ventas, gastos operativos, costo de nómina, ganancia neta (ya descontada la nómina), tendencia diaria y detalle. **«Exportar Reporte»** genera el reporte de resultados.

### 中文对照

- 收入、成本、日常费用、工资成本、净利润（已扣工资）；含每日趋势和明细，可导出利润表。

### 10.2 Gastos

**«Registrar Gasto»** pide fecha, categoría (alquiler, servicios, transporte, impuestos, varios), concepto, monto, moneda, forma de pago y responsable.

Los gastos entran en finanzas y en el cierre de caja del turno. **La nómina no se registra aquí**: los sueldos van por `Nómina`.

### 中文对照

- 费用进财务账和班次关账，影响净利润。
- 工资不要记在 `Gastos`，一律走 `Nómina`；后端也会拒绝「工资/薪资/Nómina」类日常费用，避免重复计入。

---

## 11. Usuarios y permisos / 用户与权限

Entrada: `Sistema` → pestaña `Usuarios` (requiere permiso de gestión de usuarios).

- Izquierda: lista de cuentas (usuario, rol, cantidad de permisos, fecha de creación); se puede buscar y filtrar por rol.
- Derecha: detalle de la cuenta seleccionada con sus permisos agrupados.
- **«Nuevo usuario»**: usuario, contraseña (mínimo 8 caracteres, dos veces) y rol. Luego marque los permisos en la matriz de la derecha, que permite buscar por nombre y seleccionar o limpiar por grupo.

Los datos personales del empleado (nombre completo, cédula, cargo, departamento) se editan en `Nómina` → `Empleados`, no en la cuenta.

Recomendación: al cajero **no** dé permisos de costos, ganancias ni gestión de usuarios.

### 中文对照

- 入口在 `Sistema` → `Usuarios`，需要 `users:manage`。
- 左列表右详情；新建走两栏弹窗（左账号、右权限矩阵），可按名称搜索、按组全选/清空。
- **员工档案（姓名、Cédula/RIF、岗位、部门）改在 `Nómina` → `Empleados`**，Users 页只读展示，点「Abrir ficha en Empleados」跳过去改。
- 最小权限原则：收银员不给「看成本/看利润」和用户管理。

---

## 12. Sistema / 系统设置

| Pestaña | Contenido |
|---|---|
| `Empresa` | Nombre, RIF, teléfono, dirección, umbral de autorización de devoluciones y de costo anormal |
| `Tasas BCV` | Tasa del día: manual o descarga en línea |
| `Usuarios` | Cuentas, roles y permisos |
| `Respaldos` | Respaldo inmediato, descarga, restauración y limpieza |
| `Exportación` | Exportar productos y clientes a CSV |
| `Hardware` | Información del equipo, estado del agente de impresión y descarga del icono para otras cajas |
| `Seguridad` | Cambiar la contraseña propia |
| `Versión` | Versión instalada, fecha de compilación y búsqueda de actualizaciones |

### 12.1 Impresión (agente local)

El ticket de 80 mm se imprime con un **agente local** que corre en la caja y escucha en `ws://127.0.0.1:8899`. El agente busca automáticamente la cola de impresión cuyo nombre contenga `POS-80`.

- Si el agente está detenido o falla, el sistema **avisa y vuelve a la impresión del navegador**; no falla en silencio.
- El estado de la impresora aparece arriba a la derecha en la pantalla de ventas.
- El agente arranca con la sesión de Windows del cajero (no requiere permisos de administrador).

### 中文对照

- 80mm 小票由本机打印代理静默打印，地址 `ws://127.0.0.1:8899`，自动匹配名字含 `POS-80` 的打印队列。
- 代理掉线或失败会提示并自动降级到浏览器打印，不会静默失败；POS 页右上角显示连接状态。
- 代理是**自启动程序，不是 Windows 服务**，以当前用户身份运行，不需要管理员权限。

### 12.2 Respaldos / 备份与恢复

- Se recomienda un respaldo **al final de cada día**.
- El sistema también respalda automáticamente todos los días a las 03:00 en `C:\NovaPOS\backups\`.
- Descargue el respaldo a un pendrive o a la nube; la carpeta local no protege contra un daño del disco.
- **Restaurar sobrescribe la base de datos y las imágenes**: si falla, el sistema vuelve al estado anterior, pero haga un respaldo manual antes.
- Borre los respaldos viejos desde la misma pantalla.

### 中文对照

- 建议每天营业结束手动备份一次；系统每天 03:00 也会自动备份到 `C:\NovaPOS\backups\`。
- **恢复会覆盖数据库和上传图片**；失败会自动回滚，但仍要先手动备份。
- 备份文件要下载到 U 盘或网盘，别只留在本机。

### 12.3 Importar productos / 商品导入

`Exportación` ofrece la plantilla CSV: descárguela, llénela, use **«Vista previa»** para revisar y luego **«Importar»**. El informe final muestra filas importadas, omitidas y con error.

### 中文对照

- `Exportación` 下载 CSV 模板 → 填好 → 先「预览」检查 → 再「导入」；导入报告会列出成功/跳过/错误行。

### 12.4 Varias cajas en la misma tienda / 同店多台收银机

Solo **una** computadora tiene NOVA POS instalado: esa es el servidor. Las demás cajas solo abren el navegador; no se instala nada en ellas.

1. Al terminar la instalación, el instalador muestra la dirección de esta computadora (por ejemplo `http://192.168.1.50:8000`). También está en `Sistema → Sistema → «Dirección de esta computadora»`.
2. En el router de la tienda, reserve una **IP fija por MAC** para esa computadora. Se hace una sola vez; sin esto, cuando el router cambia la IP las otras cajas dejan de conectar.
3. En cada caja, abra esa dirección, vaya a `Sistema → Sistema` y pulse **«Descargar icono NOVA POS»**. Ejecute el archivo descargado con doble clic: se crea el icono en el escritorio y abre en modo aplicación, sin barra de direcciones.
4. Sin red o sin permisos de descarga: copie por USB `C:\NovaPOS\client-setup\crear-acceso-novapos.bat` a la otra computadora y ejecútelo; pide la IP del servidor.

Todo lo que se cobra en cualquier caja se ve al instante en las demás, porque hay una sola base de datos en el servidor.

### 中文对照

- 只有一台电脑装 NOVA POS，它是服务器；其他收银机只用浏览器打开，不装程序。
- 装完会给出本机地址（如 `http://192.168.1.50:8000`），界面上「系统设置 → 系统」同屏显示。
- 必须在路由器里给服务器绑一次固定 IP（按 MAC）；不做这步，IP 一变所有客户端就失联。
- 每台收银机打开该地址 → 系统设置 → 系统 → 「下载 NOVA POS 图标」→ 双击下载的 `.bat`，桌面生成无地址栏的应用图标。
- 没有网络时用 U 盘拷 `C:\NovaPOS\client-setup\crear-acceso-novapos.bat`，运行后输入服务器 IP 即可。
- 所有收银机共用服务器上的一个数据库，任何一台收银，其他台立即可见。

---

## 13. Nómina / 工资台账

Módulo aparte, con permisos propios: ver, gestionar, aprobar y pagar.

1. **Empleados**: ficha del empleado. El código se genera solo (`EMP-0001`) si lo deja vacío. Estado `Activo`, `Inactivo`, `Con permiso` o `Retirado`; solo los activos entran en un período nuevo.
2. **Perfiles salariales**: tipo de salario, monto, moneda, frecuencia, forma de pago y datos bancarios, con fecha de vigencia.
3. **Nuevo período**: elija `Desde` / `Hasta`; el sistema propone a los empleados con perfil vigente y usted puede desmarcar.
4. **Conceptos**: aquí se cargan los aportes y deducciones legales (porcentaje o monto fijo, con base y tope). El sistema **no trae tasas preestablecidas**: cárguelas con su contador. Los valores se copian al período al crearlo.
5. En el detalle ajuste sueldo base, bonificaciones y otras deducciones. El sistema calcula: total salario, deducciones, neto y costo total del patrono.
6. **«Aprobar y costear»** bloquea los montos y registra el costo en finanzas. Para corregir hace falta **«Reabrir período»** con motivo.
7. **«Pagar saldo»** por empleado: pago total o parcial, por cualquier canal. Al terminar, el período pasa a `Pagada`.
8. **PDF**: recibo de pago A4 con encabezado de la empresa, período, aprobador, detalle y espacio para firmas.

### 中文对照

- 五个环节：员工主数据 → 薪资档案 → 建期（自动带默认金额）→ 法定概念（不预置费率，必须和会计确认后录）→ 审批成本 → 逐人付款。
- 审批后金额锁定并计入财务工资成本；要改只能「重开期间」并填原因，已付款的不能重开。
- 付款可部分付，明细显示 Neto / Pagado / Saldo；不生成第二笔费用，全部付完自动变 `Pagada`。
- 纯员工不需要登录账号也能发工资；`Cuenta de sistema` 只做关联，一个账号只能连一个员工。

---

## 14. Uso desde el teléfono / 手机与平板

Abra la misma dirección desde el teléfono: entra en modo móvil con cinco pestañas: `Inicio`, `Productos`, `Compras`, `Pedidos`, `Clientes`.

Sirve para consultar existencias, escanear y recibir mercancía, ver pedidos y cobrar deudas. **Para facturar con pagos mixtos use la computadora.**

### 中文对照

- 手机/平板打开同一地址即进移动布局：首页、商品、采购、订单、客户。
- 适合查库存、扫码收货、看订单和客户；完整开单和混合支付仍建议用桌面端。

---

## 15. Cierre del día / 每日收尾清单

- [ ] Todas las ventas cobradas o correctamente a crédito
- [ ] Caja cerrada, diferencias justificadas y acta archivada
- [ ] Recepciones de compra registradas y existencias cuadradas
- [ ] Cuentas por cobrar y por pagar revisadas
- [ ] Respaldo del día generado y descargado
- [ ] Productos bajo mínimo agregados al reabastecimiento

### 中文对照

- 销售单都已收款或正确挂账；班次已关、差异有授权、ACTA 已归档；采购收货已录、库存对得上；应收应付无异常；当天备份已生成并下载；低库存已进补货建议。

---

## 16. Preguntas frecuentes / 常见问题

**El lector de código no responde.** Confirme que el cursor esté en el buscador; el lector funciona como teclado. Si sigue igual, escriba el código a mano.

**No abre el sistema en ninguna computadora.** Revise en `services.msc` que el servicio **NOVA POS Backend Service** esté *En ejecución*; si está detenido, inícielo y espere un minuto. Si vuelve a detenerse, llame al proveedor.

**No imprime.** Revise que el agente local esté corriendo, que exista una cola de impresión con `POS-80` en el nombre y que el navegador permita imprimir. `Detal` solo imprime 80 mm; para A4 use la nota de entrega de `Mayor`.

**El botón de cobro está deshabilitado.** Verifique que haya productos, que el monto sea mayor que cero y que lo pagado cubra el total (o que el vuelto esté bien calculado).

**El cliente no puede comprar a crédito.** Falta `Plazo` o se agotó el `Límite de Crédito`.

**La existencia no coincide.** Haga una toma física en `Ajustes de Cantidad` con motivo; no edite la base de datos.

**No veo costos, ganancias o finanzas.** Su cuenta no tiene esos permisos; pídalos al administrador.

**El reporte sale vacío.** Revise el rango de fechas y que su cuenta tenga permiso del módulo.

**Olvidé la contraseña de admin.** Use «¿Olvidó su contraseña?» con el PIN; si el PIN no funciona, contacte al proveedor.

**Aparece aviso de licencia o modo solo lectura.** La licencia venció o el equipo cambió; contacte al proveedor para renovarla. En modo solo lectura no se puede guardar nada.

### 中文对照

- 扫码没反应：确认光标在搜索框，扫码枪等同键盘；不行就手输编码。
- 所有电脑都打不开：在 `services.msc` 里看服务 **NOVA POS Backend Service** 是否「正在运行」，停了就启动并等一分钟；反复停就找交付方。
- 打不出来：查打印代理是否在运行、有没有 `POS-80` 队列、浏览器是否允许打印。
- 收款按钮点不了：确认有商品、金额大于 0、已付覆盖应收。
- 客户不能赊账：缺账期或超信用额度。
- 库存对不上：走盘点填原因，不要改数据库。
- 看不到成本/利润/财务：账号缺权限，找管理员勾。
- 报表空：先看日期范围，再看模块权限。
- 忘记 admin 密码：登录页 + 安全 PIN；PIN 不对找交付方。
- 提示授权到期/只读：联系续授权，只读模式下不能写入。

---

## 17. Soporte / 技术支持

Antes de llamar, tenga a mano: nombre del local y RIF, versión del sistema (`Sistema` → `Versión`), qué estaba haciendo, el mensaje exacto en pantalla y una foto si es posible.

**Proveedor:** Elias Liang · **Correo:** l19928921314@gmail.com · **Teléfono / WhatsApp:** ______________________

### 中文对照

- 报障前先收集：店名与 RIF、版本号（`Sistema` → `Versión`）、当时在做什么、屏幕上的原话、能截图就截图。
- 供应商写 Elias Liang，邮箱 l19928921314@gmail.com；电话与 WhatsApp 还是空的，交付前要填。

---

*NOVA POS 4.12.0 · Manual del usuario · 本文档随版本更新，界面以实际西语版本为准。*