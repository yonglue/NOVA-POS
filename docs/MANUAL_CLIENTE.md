# NOVA POS — Manual del usuario

**Versión 4.12.4 · Edición 2026-12-13** · Sistema de punto de venta e inventario para comercios en Venezuela

**NOVA POS — 用户手册** · 4.12.4 版 · 2026-12-13 · 委内瑞拉零售与库存管理系统

> Esta guía está pensada para el personal de la tienda. Cada sección trae primero el texto en español para el usuario final y después un bloque **中文对照** para el proveedor.
> 本手册给门店一线使用；每节先西语，后接中文对照，方便交付方培训。

> **Novedades de esta edición / 本版更新：** el `Resumen` muestra solo el día de hoy; la caja debe abrirse antes de vender; las diferencias de cierre y las devoluciones requieren una autorización real; se documentan los cinco canales de pago; el inventario queda en seis pestañas; y el cierre diario (ACTA del día) está en `Cierre de Caja → Cierre del día`.
> 本版补充：总览只看今日、先开班再销售、关班差异与退货必须真实授权、五个收款渠道、库存六个页签，以及 `Cierre de Caja → Cierre del día` 的全天汇总 ACTA。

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

El archivo `C:\NovaPOS\superadmin.txt` contiene la cuenta de rescate del proveedor. **No es una cuenta para el trabajo diario**: guárdelo en un lugar seguro y no lo comparta con el personal de caja. Si el sistema fue actualizado, la contraseña válida puede ser la que ya existía; si no puede entrar, contacte al proveedor antes de intentar reinicios.

### 中文对照

- 首次打开是「初始设置」页，用户名默认 `admin`，密码至少 8 位；设置完成后用该账号登录。
- 局域网内其他电脑/手机用 `http://主机IP:8000` 访问。
- 忘记 admin 密码：登录页「¿Olvidó su contraseña?」+ 安全 PIN；其他员工由管理员重置。
- `C:\NovaPOS\superadmin.txt` 是厂商救援账号，不是日常账号；不要让收银员使用，也不要外传。
- 升级后该文件里的密码可能与库中旧密码不一致，以升级前能登录的密码为准；进不去就找交付方，不要自行重置数据库。

### 1.3 Barra superior

Arriba a la derecha encontrará: selector de idioma, selector de tema, la tasa **BCV** del día, y el menú de cuenta.

En la aplicación de escritorio (Windows), el menú de tres puntos incluye **«Cerrar Sesión»** y **«Salir de la aplicación»**. Cerrar la ventana **no detiene el servidor**: el sistema sigue disponible para las demás cajas y teléfonos. Para apagar el equipo por completo, use **«Salir de la aplicación»**.

### 中文对照

- 右上角：语言、主题、当天 BCV 汇率、账号菜单。
- 桌面版三点菜单里有两项：`Cerrar Sesión`（退出登录）和 `Salir de la aplicación`（退出软件）。
- **只关窗口不会停服务**，其他收银机和手机还能用；要彻底关闭用「退出软件」。

### 1.4 Conceptos que debe conocer

| Concepto | Qué significa en la operación |
|---|---|
| `Detal` | Venta al detal en el mostrador. Es la pantalla de `Facturación` cuando el modo fiscal está apagado. |
| `Mayor` | Venta al mayor, normalmente a crédito. El cliente debe tener `Plazo` y `Límite de Crédito`. |
| `Caja` / turno | Dinero físico de un cajero durante un período. Se abre contando el fondo y se cierra contando cada canal. |
| `BCV` | Tasa oficial del día. Cada venta guarda la tasa con la que se cobró; cambiarla después no altera facturas anteriores. |
| `IVA` | Impuesto incluido en el precio de venta. El ticket separa base e IVA; las tasas configuradas son 16 %, 8 % o 0 %. |
| `IGTF` | 3 % sobre la parte pagada en efectivo USD de una **factura fiscal**. No se cobra en ventas internas, notas de entrega ni crédito. |
| `RIF` / `Cédula` | Identificación fiscal del cliente. La factura fiscal exige un cliente registrado con RIF. |

Los precios que usted carga en el producto **ya incluyen IVA**. No sume el IVA otra vez al cobrar: el sistema lo separa internamente para el ticket y los libros.

### 中文对照

- `Detal`：零售开单；税控模式关闭时就是 `Facturación` 里的收银页。
- `Mayor`：批发/赊账；客户必须有账期和信用额度。
- `Caja / turno`：一个收银员一个班次的现金抽屉；开班点钞，关班逐渠道点钞。
- `BCV`：当天汇率；每单保存成交时汇率，事后改汇率不影响历史单据。
- `IVA`：商品售价已含 IVA，系统在票面拆出底税和税额；税率 16% / 8% / 0%。
- `IGTF`：只对税控发票里的美元现金部分按 3% 计征；内部销售、送货单、赊账不计。
- `RIF / Cédula`：客户税号；开税控发票必须选已建档且带 RIF 的客户。
- 不要在收款时再手动加一次 IVA；售价已经含税。

---

## 2. Menú principal / 主菜单

| Grupo | Menú | Para qué sirve |
|---|---|---|
| Principal | `Resumen` | Tablero de **hoy**: ventas, cobros, margen, pedidos y alertas; la tendencia muestra los últimos 7 días |
| Principal | `Finanzas` | Ingresos, costos, gastos, nómina y ganancia neta |
| Principal | `Gastos` | Alquiler, servicios, transporte y demás gastos del día |
| Principal | `Reportes` | Ventas, compras, libros fiscales y cartera |
| Almacén | `Inventario` | Productos, existencias, ajustes, precios, categorías, unidades, movimientos |
| Almacén | `Compras` | Órdenes de compra, proveedores, reabastecimiento, recepción, pagos |
| Ventas | `Facturación` | Con el modo fiscal apagado: POS `Detal` / `Mayor`. Con el modo fiscal encendido: facturación fiscal |
| Ventas | `Presupuestos` | Solo con el modo fiscal encendido: POS no fiscal `Detal` / `Mayor` y presupuestos |
| Ventas | `Facturación fiscal` | Solo si está habilitada: pendientes de facturar, facturas emitidas y reportes X / Z |
| Ventas | `Clientes` | Fichas, saldos, cobros, estados de cuenta |
| Ventas | `Cotizaciones` | Cotizaciones pendientes e historial, conversión a venta |
| Ventas | `Cierre de Caja` | Caja del día, fondo inicial, arqueo, historial de turnos y ACTA por turno |
| Sistema | `Sistema` | Empresa, tasas, usuarios, respaldos, exportación, hardware, seguridad, versión |
| Sistema | `Auditoría` | Quién hizo qué y cuándo |

Los menús que un usuario no tiene permitidos simplemente no aparecen.

> **Importante:** si su instalación usa facturación fiscal, el menú `Facturación` es el de la máquina fiscal y el POS normal se llama `Presupuestos`. Si no usa facturación fiscal, solo verá `Facturación` como POS normal. Pregunte al proveedor cuál es su caso antes de capacitar al personal.

### 中文对照

- 侧边栏分四组：Principal（总览/财务/费用/报表）、Almacén（库存/采购）、Ventas（开单/客户/报价/交班）、Sistema（设置/审计）。
- **税控模式关闭**：`Facturación` 就是普通 POS（Detal / Mayor）。
- **税控模式开启**：`Facturación` 是税控开票；普通 POS 改叫 `Presupuestos`；另有 `Facturación fiscal` 看待开票、已开票和 X/Z 报表。
- `Cierre de Caja` 是当班钱箱、点钞、历史班次和每班 ACTA，不是税控 Z 报表。
- 没有权限的菜单直接不显示，不是灰掉。

---

## 3. Rutina de apertura / 每天开店四件事

1. **Abra la caja y cuente el fondo**: entre a `Cierre de Caja` o al botón `Caja` del POS, cuente el efectivo real en USD y Bs y pulse **«Abrir caja»**. Sin caja abierta el sistema **no permite vender ni cobrar**.
2. **Revise el tablero**: el `Resumen` muestra solo las ventas y cobros de **hoy**; la tendencia es de los últimos 7 días. Revise también las alertas de stock bajo.
3. **Confirme la tasa BCV**: se muestra arriba a la derecha; para cambiarla vaya a `Sistema` → `Tasas BCV`.
4. **Confirme impresora y red**: el ticket de 80 mm se imprime solo por el agente local; si el agente no responde, el sistema vuelve a la impresión del navegador y avisa.

Cada venta guarda la tasa BCV del momento. Cambiar la tasa después **no** altera las facturas anteriores, y una reimpresión usa la tasa original.

Si hay una caja abierta de un día anterior, el sistema bloquea la venta de hoy: primero cierre esa caja en `Cierre de Caja`.

### 中文对照

- 开店四件事：**先开班点钞**（POS 顶栏 `Caja` 或 `Cierre de Caja`，填 USD/Bs 期初备用金）→ 看今日总览 → 确认 BCV → 确认打印机和网络。
- 4.12 起**没有开班就不能卖、不能收款（任何渠道）**；不再靠第一笔销售自动兜底开班。
- 总览只看今天（委内瑞拉时区），趋势图是近 7 天；不是任意日期范围。
- 如果昨天有未关的班次，今天开单会被拦截，先去 `Cierre de Caja` 关掉旧班次。
- 每张单保存成交时汇率；事后改汇率不会改历史单据，重打也按原汇率。

---

## 4. Facturación (`Detal`) / 开单收银

### 4.1 Venta normal

1. Entre a `Facturación` si el modo fiscal está apagado, o a `Presupuestos` si el modo fiscal está encendido. La pantalla de venta se titula `Detal`.
2. Confirme que su caja está abierta (sección 8.1). Si no hay caja abierta, el sistema bloquea el cobro.
3. Escanee el código de barras o escriba código, nombre o referencia del producto.
4. Pulse el producto en la lista para agregarlo al carrito.
5. Ajuste cantidad, precio o descuento directamente en la línea del carrito.
6. Pulse **«Cobrar»** para abrir el panel de pago.
7. Elija la forma de pago y escriba el monto:
   - `Punto de venta` (tarjeta)
   - `Biopago`
   - `Pago Móvil`
   - `Efectivo Bs`
   - `Efectivo USD`
8. Puede **mezclar formas de pago**: el sistema calcula pagado, pendiente y vuelto.
9. Si necesita número de comprobante, llénelo en el campo opcional.
10. Pulse **«Recibir»** y saldrá el ticket.

**IVA:** el precio del producto ya incluye IVA. El ticket separa base, IVA y total; no sume el IVA otra vez al cobrar.

**IGTF:** solo se calcula en la **factura fiscal**, sobre la parte pagada en efectivo en dólares, al 3 %. No aparece en ventas internas de mostrador, notas de entrega ni pedidos a crédito.

### 中文对照

- 税控关闭走 `Facturación`，税控开启走 `Presupuestos`；开单页标题都是 `Detal`。
- 先开班再开单；没开班时 `Cobrar` 会被后端拦截。
- 五种支付方式可混用：刷卡机、Biopago、Pago Móvil、Bs 现金、USD 现金；系统自动算已付/待收/找零。
- 商品售价已含 IVA，票面拆出底税和税额，不要重复加税。
- **IGTF 只对税控发票里的美元现金部分按 3% 计征**；普通 POS 内部销售、送货单、批发挂账不计。这条是财务口径，别在别处加。
- 如果这台机器启用了税控，普通销售走 `Presupuestos`，税控发票走 4.7。

### 4.2 Venta a crédito al mayor (`Mayor`)

1. En `Detal` pulse **`Mayor`** arriba (use `Facturación` o `Presupuestos` según el modo fiscal de su instalación).
2. Elija el cliente. El cliente **debe tener plazo** (`Plazo`); si no, no se puede emitir a crédito.
3. Agregue productos y verifique el precio de mayor.
4. Pulse **«Confirmar pedido»**.
5. El sistema registra el pedido y genera la nota de entrega A4. Ya no imprime el ticket de 80 mm automáticamente; si necesita ese formato, reimprímalo desde `Historial`. Si el navegador bloquea la ventana A4, el PDF se descarga automáticamente; el pedido sí queda registrado.

### 中文对照

- `Mayor` 是批发赊账入口。客户没设账期（`Plazo`）就开不了赊账单。
- 提交后默认只出 A4 送货单，不再自动出 80mm 内部小票；需要 80mm 时从 `Historial` 补打。A4 弹窗被拦截时自动下载 PDF，订单仍会成立。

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
- En `Presupuestos`, tanto `Detal` como `Mayor` permiten reimprimir **ticket de 80 mm** y **nota de entrega A4** desde `Historial`. En `Facturación` fiscal, la factura se reimprime desde `Facturación`.
- Si no ve `Historial`, su usuario no tiene el permiso `transactions:history`; pídalo al administrador.

**Devoluciones**

1. Abra la venta en `Historial` y pulse **«Devolver»**.
2. Seleccione las líneas y cantidades que realmente regresan. No puede devolver más de lo vendido.
3. Elija cómo se devuelve el dinero: efectivo USD, efectivo Bs, tarjeta, Biopago o Pago Móvil.
4. **Toda devolución requiere autorización de administrador.** Si usted no es administrador, el sistema pedirá la contraseña de un administrador; un cajero o un gerente sin rol de administrador no puede autorizar su propia devolución.
5. El sistema devuelve el inventario y revierte el cobro o el crédito **una sola vez**. Una devolución total no se descuenta dos veces en el cierre ni en el tablero.
6. Si la devolución es en efectivo, debe tener una caja abierta **del día de hoy**. Si hay una caja abierta de un día anterior, ciérrela antes de devolver.

El antiguo «umbral de devoluciones» de `Sistema` → `Empresa` ya no autoriza devoluciones: esos límites ahora solo controlan las alertas de precio al recibir compras. **Todas las devoluciones requieren autorización de un administrador; si su usuario ya es administrador, su propia sesión autoriza.**

En el filtro de fechas, la `X` cierra solo el panel de fechas, no toda la ventana del historial.

### 中文对照

- `Presupuestos` 的 `Historial` 按日期/客户查单；Detal 与 Mayor 都可补打 80mm 热敏票和 A4 送货单。`Facturación` 的税控发票在 `Facturación → Facturas emitidas → Reimprimir` 由税控机补打。
- 看不到 `Historial` 是缺 `transactions:history` 权限，找管理员开。
- 退货可选行/数量，不能超过原单已售数量；可退现金、刷卡、Biopago、Pago Móvil。
- **所有退货都要管理员授权**；收银员或没有管理员角色的店长不能自己授权，管理员本人当前登录即视为授权。
- 现金退款必须有当天已开班次；如果昨天还有未关班，先关旧班再退。
- 全单退款只冲一次，不会在关班或今日净销售里重复扣减。
- `Sistema → Empresa` 里的旧“退款阈值”已不再放行退货，只用于采购收货价格提醒。
- 日期筛选弹层的 `X` 只收起日期面板，不会关掉整个历史窗口。

### 4.6 Cuentas vencidas / 逾期应收

Arriba en `Detal`, **`Vencidas`** muestra cuántos clientes tienen facturas vencidas. Al pulsarlo ve la lista y puede pasar a cobrar.

### 中文对照

- `Vencidas` 显示逾期客户数，点进去看名单，再跳客户页收款。

### 4.7 Facturación fiscal (si está habilitada)

Si su instalación tiene una máquina fiscal, el menú `Facturación` emite **facturas fiscales**; el POS normal se llama `Presupuestos`. La emisión consume numeración SENIAT y **no se puede deshacer**.

1. Entre a `Facturación` y elija un **cliente registrado con RIF**. La factura fiscal no se emite a “consumidor final” sin RIF.
2. Agregue los productos y cobre normalmente. Si la venta es a crédito, primero cobre el saldo: el botón `Facturar` queda bloqueado mientras haya saldo pendiente.
3. Revise el estado del terminal arriba: `TERMINAL LISTO` es el único estado para emitir una factura real. Si dice `SIN TERMINAL FISCAL` o `MODO PRUEBA`, no emita una factura real: avise al proveedor.
4. Al cobrar, pulse **«Facturar»**. La factura sale por la máquina fiscal.
5. Si necesita pausar una venta, use **F8** o el botón **`Pendientes`**. Es la misma bolsa de ventas pendientes que usa `Detal`: puede recuperarla desde cualquiera de las dos cajas. No existe una cola separada de `Pendientes de facturar`.
6. Si la emisión falla, **no repita la venta ni emita otra factura a mano**: conserve el número de pedido y el mensaje de error y avise al proveedor.
7. `Facturas emitidas` muestra el historial de facturas con búsqueda y filtro por fecha. Los reportes fiscales ya no están dentro de `Facturas`: pulse **`Cierre Z`** arriba (abre **`Cierre de caja`**) y entre a la pestaña **`Fiscal`**. Allí verá el último Z; el historial completo X/Z está en **`Sistema → Terminal Fiscal`**. `Reporte X` es una lectura del día y se puede repetir; `Reporte Z` cierra el día fiscal, **requiere contraseña de administrador y no se puede deshacer**. Hágalo al final del día.

Si tiene dudas sobre una factura fallida, no borre ni altere documentos: llame al proveedor con el número de pedido y el mensaje de error.

### 中文对照

- 税控开启时，`Facturación` 是税控开票，普通 POS 叫 `Presupuestos`；开票会消耗 SENIAT 号段，不能撤销。
- 税控发票必须选已建档、带 RIF 的客户；不能开给无 RIF 的“散客”。
- 赊账单有余额时 `Facturar` 不可用，先收款。
- 顶部 `TERMINAL LISTO` 才能开真票；`SIN TERMINAL FISCAL` / `MODO PRUEBA` 不要开真票，找交付方。
- 收款时点 `Facturar`，税控发票由税控机打印；需要挂起销售时按 F8 或点 `Pendientes`，与 `Detal` 共用同一个挂单池，可以从任一收银台取回。
- `Facturas emitidas` 是发票历史，支持搜索和日期筛选。税控报表已从这里移出：点顶栏 **`Cierre Z`** 打开 **`Cierre de caja`**，再进 **`Fiscal`** 页签；那里只看最近一次 Z，完整 X/Z 历史在 **`Sistema → Terminal Fiscal`**。`Reporte X` 可反复打，`Reporte Z` 是日结，需管理员密码且不可撤销，放在一天最后做。
- 税控异常不要删单、不要改库；带上订单号和错误信息找交付方。

---

## 5. Inventario / 商品与库存

Seis pestañas por defecto: `Productos`, `Cargar y descargar`, `Conteo físico`, `Ajustes de Precios`, `Movimientos`, `Configuración`. Las antiguas `Existencias`, `Ajustes de Cantidad`, `Categoría` y `Unidades` se integraron: la existencia se ve en `Productos`, el ajuste se hace en `Conteo físico`, y categorías/unidades están en `Configuración`. Si el build habilita el historial antiguo, aparece una séptima pestaña `Movimientos de inventario`.

### 5.1 Producto nuevo

Pulse **«Nuevo Producto»**. Como mínimo:

- `Código` (obligatorio) y nombre del producto (obligatorio)
- Marca y departamento
- Unidad de venta; si también vende por caja o paquete, elija el empaque e indique cuántas unidades trae
- Si la unidad de venta está marcada **«Permite decimales»** (por ejemplo Litro o Metro), puede vender y ajustar fracciones hasta 3 decimales; el empaque siempre se cuenta en enteros
- Precio de venta (ya incluye IVA); con permiso, costo, precio de mayor y precio especial
- Existencia inicial (solo al crear; el sistema registra una entrada)
- Ubicación, tasa de IVA (16 % / 8 % / 0 %)
- Foto y referencias cruzadas (opcional)

Después de guardar puede imprimir la etiqueta del producto. Si va a importar productos por CSV, la columna `IVA (%)` se llena con `16`, `8` o `0`, no con `0.16`.

### 中文对照

- 新建商品必填：编码、名称；选填品牌、分类、单位、包装单位/每包数量、零售价（已含 IVA）、进价、批发价、特殊价、初始库存、库位、IVA 税率（16/8/0）、图片、交叉参考号。
- 销售单位若标记“允许小数”（如 Litro / Metro），库存、销售、盘点、采购可按最多 3 位小数操作；包装数量始终为整数。
- 初始库存只能在新建时填，系统会记一笔入库流水。保存后可打印价签。
- CSV 导入时 `IVA (%)` 列填 `16` / `8` / `0`，不要填 `0.16`。

### 5.2 Cargar y descargar

En `Cargar y descargar` elija `Por lote` (varias líneas: `Confirmar entrada` / `Confirmar salida`) o `Individual` (**«Registrar Movimiento»** para una sola línea):

- Elija entrada o salida
- Busque o escanee productos
- Indique cantidad, unidad, costo y motivo
- Al confirmar se genera un lote y se actualizan existencia y kardex

Una salida **no puede superar la existencia actual**: el sistema la bloquea.

### 中文对照

- `Cargar y descargar` 分 `Por lote`（批量，按钮 `Confirmar entrada` / `Confirmar salida`）和 `Individual`（单笔，按钮 `Registrar Movimiento`），提交后生成批次号，库存和流水同时更新。
- 出库超过现有库存会被直接拦截。

### 5.3 Toma física

En `Conteo físico`:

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

### 5.5 Eliminar o archivar un producto

Cuando un producto ya tiene ventas o movimientos, el sistema no lo borra físicamente: lo **archiva** para conservar el historial. El producto archivado deja de aparecer en el POS.

**No se puede archivar un producto que todavía tiene existencia.** Si intenta hacerlo, el sistema lo bloquea. Primero ajuste la existencia a cero con un movimiento autorizado o transfiérala; después archívelo. Nunca borre ni edite registros directamente en la base de datos.

### 中文对照

- 有销售/库存流水的商品，删除会变成“归档”，历史保留；归档后 POS 不再显示。
- **还有库存的商品不能归档**，系统会拦截；先把库存调整到 0 或调拨走，再归档。
- 任何情况下都不要直接改数据库删商品。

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

1. Entre a `Cierre de Caja` desde el menú, o pulse **`Caja`** en la barra del POS.
2. Si no hay turno abierto, cuente el efectivo real del cajón y escriba **`Fondo inicial USD`** y **`Fondo inicial Bs`** (puede ser 0). Pulse **«Abrir caja»**.
3. **Sin caja abierta no se puede vender ni cobrar, por ningún canal.** El sistema bloquea la operación; ya no se abre un turno automáticamente con la primera venta.
4. Un cajero solo puede tener **una caja abierta** a la vez. Un día puede tener varios turnos, cada uno con su acta.
5. Si hay una caja abierta de un día anterior, ciérrela antes de vender hoy. Si aparece **`Fondo pendiente`** en un turno heredado de una versión anterior, complete el fondo antes de cerrarlo.
6. Si el POS dice que no hay caja abierta pero en `Historial` su turno sigue **ABIERTO** en otro terminal, abra `Cierre de Caja`: verá el aviso **«Caja abierta en otro terminal»** con el terminal y la hora. Pulse **«Reclamar esta caja para este terminal»** para reasignar la caja a este puesto; queda registro de auditoría. Si no aparece, avise al proveedor: no abra una segunda caja ni invente el fondo.

### 中文对照

- 入口：侧边栏 `Cierre de Caja`，或 POS 顶栏 `Caja`。
- 没有 OPEN 班次时，先点清抽屉里的 USD/Bs 实数，填 `Fondo inicial USD/Bs`，再点 `Abrir caja`。
- **4.12 起没有开班就不能卖、不能收款（任何渠道）**；不再靠第一笔销售自动兜底开班。
- 一个收银员同一时间只能有一个 OPEN 钱箱；一天可以多个班次，每班一张 ACTA。
- 昨天还有未关班次时，今天开单会被拦截，先去 `Cierre de Caja` 关旧班。
- 旧版本遗留的 `Fondo pendiente` 班次，关班前先补录期初。
- 如果 POS 说未开班、但 `Historial` 里你的班次仍显示在另一个终端 OPEN，去 `Cierre de Caja` 会看到 **«Caja abierta en otro terminal»**（含终端号和时间）；点 **«Reclamar esta caja para este terminal»** 把该钱箱改绑到当前终端，系统会写审计。没有这个提示就联系交付方，不要重复开班或乱填期初。

### 8.2 Cerrar caja

1. Abra `Cierre de Caja` → `Caja del día` (o el botón `Caja` del POS) y seleccione el turno que va a cerrar.
2. Cuente **los cinco canales**: `Punto de venta`, `Biopago`, `Pago Móvil`, `Efectivo Bs` y `Efectivo USD`. Escriba el monto real de cada uno.
3. Si su usuario **no** tiene permiso de gestión de caja (`shift:manage`), el sistema hace **conteo ciego**: no muestra el esperado antes de enviar; solo después de confirmar aparece la diferencia. Si tiene el permiso, puede ver el esperado y usar **«Usar sistema»** para traerlo, corrigiéndolo con el conteo físico.
4. El sistema marca `Cuadrado`, `Sobrante` o `Faltante`. Si la diferencia total en USD supera **0.01**, debe escribir el **motivo de la diferencia** y autorizar:
   - Con `shift:manage`: su propio usuario queda como autorizador y el botón dice **«Cerrar caja y guardar»**.
   - Sin `shift:manage`: el botón dice **«Cerrar con autorización»**; pida a un administrador que escriba su contraseña, o use un código de empleado con permiso de cierre. **No se acepta un nombre escrito a mano.**
5. Pulse **«Confirmar y cerrar caja»**: se genera el **Cierre Z (ACTA de Cierre de Caja)** en PDF y el turno queda bloqueado. Puede usar **«Imprimir resumen»** antes o después.

### 中文对照

- `Cierre de Caja` → `Caja del día`（或 POS `Caja`）选中要关的班次。
- 五个渠道逐一实点：刷卡机、Biopago、Pago Móvil、Bs 现金、USD 现金。
- 没有 `shift:manage` 权限的收银员是**盲点**：提交前看不到系统应有多少，提交后才显示差异；有权限的店长可看理论数并用 `Usar sistema` 带入再改。
- 差异总额（折 USD）超过 **0.01** 时，必须填差异原因并真实授权：
  - 有 `shift:manage`：本人即授权人，按钮是 `Cerrar caja y guardar`。
  - 没有 `shift:manage`：按钮是 `Cerrar con autorización`，由管理员输入密码，或扫有权限员工的条码；**不能手填一个授权人名字**。
- 确认后生成 `Cierre Z` 的 ACTA PDF，班次锁定不可改；`Imprimir resumen` 可打印汇总。

> **No confundir:** el «Cierre Z» de esta sección es el **ACTA de caja** del turno. El botón superior **`Cierre Z`** abre esta misma ventana **`Cierre de caja`**; el «Reporte Z» fiscal está en su pestaña **`Fiscal`**, no en `Facturas`. Son dos documentos distintos.
> **不要混淆：** 本节的 `Cierre Z` 是钱箱交班 ACTA；顶栏的 `Cierre Z` 按钮打开的就是 `Cierre de caja` 弹窗，税控机日结在弹窗的 `Fiscal` 页签里，不在 `Facturas`。两者是不同文件。

### 8.3 Historial de cajas / 历史班次

1. Entre a `Cierre de Caja` → `Historial`.
2. Filtre por fecha, estado, operador o texto.
3. Abra una fila para ver el detalle, descargar el PDF del cierre y abrir la auditoría del turno.
4. Cada turno conserva su propia Z / ACTA, aunque el mismo día tenga varios turnos. El consolidado del día se genera en `Cierre de Caja` → `Cierre del día` (solo `shift:manage`): la pestaña muestra el día en curso y el botón **«Generar ACTA del día»** se habilita cuando no queda ninguna caja abierta.

### 中文对照

- `Cierre de Caja` → `Historial`，可按日期、状态、收银员或关键字筛选。
- 点开一行看明细、下载关班 PDF、打开班次审计。
- 一天多个班次时，每个班次保留自己的 Z / ACTA；全天汇总到 `Cierre de Caja` → `Cierre del día` 页签生成（仅 `shift:manage` 可见）：页签固定显示当天，所有班次关完后 **`Generar ACTA del día`** 才可用。
- 历史班次只读，不能改数；发现差异先看审计，再按流程处理。

### 8.4 Supervisión / 管理员代管

Un administrador con permiso `shift:manage` puede:

- **«Abrir caja para un cajero»**: abre el turno a nombre del cajero.
- Seleccionar otro turno abierto y cerrarlo por el cajero.
- Revisar el detalle y la auditoría de cualquier turno.

La caja sigue perteneciendo al cajero; el administrador queda registrado como quien ejecutó la acción, y cada intervención deja rastro en auditoría.

### 中文对照

- 有 `shift:manage` 的管理员可以：为收银员代开班、选中其他 OPEN 班次代关、查看任意班次明细和审计。
- 钱箱归属不变（operator 仍是收银员），执行人记在 opened_by / closed_by，分别写 `SHIFT_*_PROXY` 审计。

---

## 9. Reportes / 报表

Cuatro pestañas principales: `Resumen`, `Ventas`, `Compras`, `Cartera`.

Los libros fiscales (`Libro de Ventas` / `Libro de Compras`) y el `Resumen de IVA` están en el módulo **`Contabilidad`** (requiere `accounting:view`): configure la `Identidad fiscal`, elija el período, pulse `Generar libro`, revise el `Resumen de IVA` y luego `Bloquear` / `Exportar`. Las `Retenciones de IVA` también están allí.

Para cualquier reporte:

1. Elija pestaña y sub-reporte (por ejemplo ventas por producto, por día, por vendedor, por forma de pago, devoluciones, detalle de pedidos).
2. Elija el rango de fechas.
3. **«Actualizar»** para refrescar.
4. **«Exportar actual»** exporta el reporte en pantalla; **«Exportar reportes»** exporta varios a la vez.
5. Formatos: Excel, CSV y PDF, con opción de idioma del archivo.

### 中文对照

- 四个一级页签：汇总 / 销售 / 采购 / 往来账（应收 + 应付）。
- 税务台账（销售台账 / 采购台账）和 IVA 汇总在独立模块 **`Contabilidad`**（需 `accounting:view`）：配税号身份 → 选期间 → `Generar libro` → 核对 `Resumen de IVA` → `Bloquear` / `Exportar`；IVA 预扣也在那里。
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
| `Empresa` | Nombre, RIF, teléfono, dirección, logo de la tienda y umbral de alerta de costo anormal (no autoriza devoluciones) |
| `Tasas BCV` | Tasa del día: manual o descarga en línea |
| `Usuarios` | Cuentas, roles y permisos |
| `Respaldos` | Respaldo inmediato, descarga, restauración y limpieza |
| `Exportación` | Exportar productos y clientes a CSV |
| `Dispositivos` | Terminales POS registradas, vinculación, cambio de equipo y equipos pendientes de reclamar (requiere `settings:manage`) |
| `Terminal Fiscal` | Modelo, puerto y modo de la máquina fiscal, prueba de conexión y estado (requiere `settings:manage`) |
| `Impresora` | Diagnóstico del agente: conexión, colas de 80 mm y A4, autoprueba |
| `Seguridad` | Cambiar la contraseña propia |
| `Versión` | Versión instalada, fecha de compilación y búsqueda de actualizaciones |

### 12.1 Impresión (agente local)

El ticket de 80 mm se imprime con un **agente local** que corre en la caja y escucha en `ws://127.0.0.1:8899`. El agente busca automáticamente la cola de impresión cuyo nombre contenga `POS-80`.

- Si el agente está detenido o falla, el sistema **avisa y vuelve a la impresión del navegador**; no falla en silencio.
- El estado de la impresora aparece arriba a la derecha en la pantalla de ventas.
- El agente arranca con la sesión de Windows del cajero (no requiere permisos de administrador).
- Varias cajas pueden compartir una sola impresora USB: la PC conectada por USB es el **servidor de impresión**; las demás son **clientes** y usan la misma IP.
- En la instalación, si esta PC tiene la impresora USB marque `Esta PC tiene la impresora térmica USB`; si imprime a través de otra PC, escriba la IP de esa PC. El instalador configura la cola, el agente y hace un autodiagnóstico.
- Si el instalador muestra `doctor.passed=false`, revise `C:\NovaPOS\logs\print-agent-doctor.log`; no siga cobrando sin probar un ticket.

### 中文对照

- 80mm 小票由本机打印代理静默打印，地址 `ws://127.0.0.1:8899`，自动匹配名字含 `POS-80` 的打印队列。
- 代理掉线或失败会提示并自动降级到浏览器打印，不会静默失败；POS 页右上角显示连接状态。
- 代理是**自启动程序，不是 Windows 服务**，以当前用户身份运行，不需要管理员权限。
- 多台收银机可共用一台 USB 热敏机：插 USB 的那台是**打印主机**，其余是**客户端**，填同一主机 IP。
- 安装时插 USB 的机器勾 `Esta PC tiene la impresora térmica USB`；客户端不勾，向导里填主机 IP。安装器会建队列、配代理并自检。
- 若自检 `doctor.passed=false`，看 `C:\NovaPOS\logs\print-agent-doctor.log`；未打印测试小票前不要直接开始收款。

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

En la plantilla, la columna `IVA (%)` se llena con `16`, `8` o `0`; no escriba `0.16`. Si importa un precio, recuerde que debe ser el precio final **con IVA incluido**.

### 中文对照

- `Exportación` 下载 CSV 模板 → 填好 → 先「预览」检查 → 再「导入」；导入报告会列出成功/跳过/错误行。
- `IVA (%)` 列填 `16` / `8` / `0`，不要填 `0.16`。
- 导入的售价是**含 IVA 的最终售价**，不是税前价。

### 12.4 Varias cajas en la misma tienda / 同店多台收银机

Solo **una** computadora tiene NOVA POS instalado: esa es el servidor. Las demás cajas solo abren el navegador; no se instala nada en ellas.

1. Al terminar la instalación, el instalador muestra la dirección de esta computadora (por ejemplo `http://192.168.1.50:8000`). También está en `Sistema → Sistema → «Dirección de esta computadora»`.
2. En el router de la tienda, reserve una **IP fija por MAC** para esa computadora. Se hace una sola vez; sin esto, cuando el router cambia la IP las otras cajas dejan de conectar.
3. En cada caja, abra esa dirección, vaya a `Sistema → Sistema` y pulse **«Descargar icono NOVA POS»**. Ejecute el archivo descargado con doble clic: se crea el icono en el escritorio y abre en modo aplicación, sin barra de direcciones.
4. Sin red o sin permisos de descarga: copie por USB `C:\NovaPOS\client-setup\crear-acceso-novapos.bat` a la otra computadora y ejecútelo; pide la IP del servidor.
5. Use **una cuenta por cajero** y **una caja por puesto**. No comparta el mismo usuario entre varias cajas: el sistema registra el terminal de cada turno y advierte si un mismo operador abre demasiadas cajas en el mismo día.
6. Para que el terminal no cambie al limpiar la caché o cambiar de dirección, el proveedor puede dejar el acceso directo con **`?t=caja1`** (caja2, caja3…). No cambie ese parámetro y no use dos terminales distintos en el mismo navegador.

Todo lo que se cobra en cualquier caja se ve al instante en las demás, porque hay una sola base de datos en el servidor.

### 中文对照

- 只有一台电脑装 NOVA POS，它是服务器；其他收银机只用浏览器打开，不装程序。
- 装完会给出本机地址（如 `http://192.168.1.50:8000`），界面上「系统设置 → 系统」同屏显示。
- 必须在路由器里给服务器绑一次固定 IP（按 MAC）；不做这步，IP 一变所有客户端就失联。
- 每台收银机打开该地址 → 系统设置 → 系统 → 「下载 NOVA POS 图标」→ 双击下载的 `.bat`，桌面生成无地址栏的应用图标。
- 没有网络时用 U 盘拷 `C:\NovaPOS\client-setup\crear-acceso-novapos.bat`，运行后输入服务器 IP 即可。
- **一个收银员一个账号、一台收银机一个工位**；不要把同一个账号拿到多台收银机同时用。系统会记录每班的终端，并对同一天开太多终端的情况写审计告警。
- 为防止清缓存/换地址后终端号漂移，交付方可以把快捷方式固定为 **`?t=caja1`**（caja2、caja3…）；不要改这个参数，也不要在同一浏览器里用两个不同终端号。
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
- [ ] Cada turno cerrado; diferencias con motivo y autorización real; no quedan cajas de días anteriores abiertas
- [ ] Devoluciones del día autorizadas por un administrador
- [ ] Recepciones de compra registradas y existencias cuadradas
- [ ] Cuentas por cobrar y por pagar revisadas
- [ ] Respaldo del día generado y descargado
- [ ] Productos bajo mínimo agregados al reabastecimiento
- [ ] Si usa facturación fiscal: el Reporte Z del día está impreso

### 中文对照

- 销售单都已收款或正确挂账。
- 每个班次都已关；差异有原因、有真实授权；昨天没有遗留未关班次。
- 当天退货都有管理员授权。
- 采购收货已录、库存对得上；应收应付无异常。
- 当天备份已生成并下载；低库存已进补货建议。
- 如果使用税控：当天 `Reporte Z` 已打印。

---

## 16. Preguntas frecuentes / 常见问题

**El lector de código no responde.** Confirme que el cursor esté en el buscador; el lector funciona como teclado. Si sigue igual, escriba el código a mano.

**No abre el sistema en ninguna computadora.** Revise en `services.msc` que el servicio **NOVA POS Backend Service** (`NovaPOS-Backend`) esté *En ejecución*; si está detenido, inícielo y espere un minuto. Si vuelve a detenerse, llame al proveedor.

**No imprime.** Revise que el agente local esté corriendo, que `Printer_POS_80` esté habilitada y que el agente tenga una impresora A4 lista (`pdfPrinterName` o la predeterminada del sistema). En `Presupuestos`, `Detal` imprime solo ticket de 80 mm y `Mayor` solo A4; el A4 sale en silencio cuando el agente reporta `pdfPrinterReady=true`; si no, se abre la ventana o se descarga el PDF. Para una factura fiscal, use `Facturación → Facturas emitidas → Reimprimir`.

**El botón de cobro está deshabilitado o dice «Debe abrir la caja».** No hay una caja abierta para su usuario: vaya a `Cierre de Caja` o al botón `Caja`, cuente el fondo y abra el turno. También revise que haya productos y que lo pagado cubra el total.

**Dice que no hay caja abierta, pero mi turno sigue abierto.** Es un cambio de terminal: la caja quedó abierta en otro puesto. Vaya a `Cierre de Caja`, busque el aviso **«Caja abierta en otro terminal»** y pulse **«Reclamar esta caja para este terminal»**. No abra una segunda caja.

**No puedo cerrar la caja y me pide autorización.** Hay una diferencia de más de 0.01 USD. Escriba el motivo y pida a un administrador que ingrese su contraseña, o use un código de empleado con permiso de cierre. No escriba un nombre a mano: el sistema no lo acepta.

**No puedo archivar un producto.** Todavía tiene existencia. Ajuste la existencia a cero con un movimiento autorizado o transfiérala; después archive el producto.

**No aparece `Facturar` o dice `SIN TERMINAL FISCAL`.** El terminal fiscal no está listo. No emita una factura real ni invente números; avise al proveedor y use el modo de prueba solo para capacitación.

**No veo `Historial`.** Su usuario no tiene el permiso `transactions:history`; pídalo al administrador.

**El cliente no puede comprar a crédito.** Falta `Plazo` o se agotó el `Límite de Crédito`.

**La existencia no coincide.** Haga una toma física en `Conteo físico` con motivo; no edite la base de datos.

**No veo costos, ganancias o finanzas.** Su cuenta no tiene esos permisos; pídalos al administrador.

**El reporte sale vacío.** Revise el rango de fechas y que su cuenta tenga permiso del módulo.

**Olvidé la contraseña de admin.** Use «¿Olvidó su contraseña?» con el PIN; si el PIN no funciona, contacte al proveedor.

**Aparece aviso de licencia o modo solo lectura.** La licencia venció o el equipo cambió; contacte al proveedor para renovarla. En modo solo lectura no se puede guardar nada.

### 中文对照

- 扫码没反应：确认光标在搜索框，扫码枪等同键盘；不行就手输编码。
- 所有电脑都打不开：在 `services.msc` 里看服务 **NOVA POS Backend Service**（`NovaPOS-Backend`）是否「正在运行」，停了就启动并等一分钟；反复停就找交付方。
- 打不出来：查打印代理是否在运行、有没有 `POS-80` 队列、浏览器是否允许打印。
- 收款按钮点不了或提示 `Debe abrir la caja`：没有已开班次；去 `Cierre de Caja` / `Caja` 点钞开班。再确认有商品、已付覆盖应收。
- 提示未开班但 `Historial` 里班次仍 OPEN：终端号漂移；去 `Cierre de Caja` 找 **«Caja abierta en otro terminal»**，点 **«Reclamar esta caja para este terminal»** 认领，不要重复开班。
- 关不了班、要求授权：差异超过 0.01 USD；先填差异原因，再由管理员输入密码，或扫有权限员工的条码。不能手填授权人名字。
- 商品不能归档：还有库存；先通过调整/调拨把库存清零，再归档。
- 没有 `Facturar` 或显示 `SIN TERMINAL FISCAL`：税控终端未就绪；不要开真票、不要编票号，找交付方。
- 看不到 `Historial`：缺 `transactions:history` 权限，找管理员开。
- 客户不能赊账：缺账期或超信用额度。
- 库存对不上：走盘点填原因，不要改数据库。
- 看不到成本/利润/财务：账号缺权限，找管理员勾。
- 报表空：先看日期范围，再看模块权限。
- 忘记 admin 密码：登录页 + 安全 PIN；PIN 不对找交付方。`superadmin.txt` 是救援账号，不要日常使用。
- 提示授权到期/只读：联系续授权，只读模式下不能写入。

---

## 17. Soporte / 技术支持

Antes de llamar, tenga a mano: nombre del local y RIF, versión del sistema (`Sistema` → `Versión`), qué estaba haciendo, el mensaje exacto en pantalla y una foto si es posible.

**Proveedor:** Elias Liang · **Correo:** l19928921314@gmail.com · **Soporte:** consulte con su distribuidor

### 中文对照

- 报障前先收集：店名与 RIF、版本号（`Sistema` → `Versión`）、当时在做什么、屏幕上的原话、能截图就截图。
- 供应商写 Elias Liang，邮箱 l19928921314@gmail.com；技术支持写“请联系您的经销商”，手册里不留电话。

---

*NOVA POS 4.12.2 · Manual del usuario · 本文档随版本更新，界面以实际西语版本为准。*