# NOVA POS — Manual del usuario

> **Versión 4.12.8 · 23 de diciembre de 2026**
>
> Dirigido a: cajeros, encargados de almacén, gerentes y personal administrativo.
>
> Los nombres corresponden a la interfaz en español. Los menús visibles dependen de los permisos de cada cuenta.

## 1. Inicio de sesión e interfaz

- Abra el acceso directo de NOVA POS en el escritorio o la dirección que le indique el administrador en el navegador.
- Inicie sesión con su usuario y contraseña. **Use una cuenta por persona; no comparta usuarios.**
- Si olvida su contraseña, pida al administrador que la restablezca. Cierre sesión al dejar la caja.
- El menú lateral solo muestra las opciones permitidas para su cuenta.
- Arriba a la derecha puede cambiar idioma y tema, y consultar la tasa **BCV** del día; los montos se muestran en USD y Bs.
- Menús principales:
  - `Resumen`, `Finanzas`, `Gastos`, `Nómina`, `Reportes`, `Contabilidad`
  - `Inventario`, `Compras`
  - `Ventas` (o `Presupuestos` si el modo fiscal está activado), `Facturación` (si está habilitado), `Clientes`, `Historial`, `Cierre de caja`
  - `Sistema` (administración); `Auditoría` (solo superadministrador)

### Conceptos básicos

| Concepto | Significado |
|---|---|
| `Detal` | Venta al detal en mostrador |
| `Mayor` | Venta al mayor o a crédito, con precio de mayorista y plazo del cliente |
| `Caja` | Turno y caja del cajero: se abre contando el fondo y se cierra contando cada canal |
| `BCV` | Tasa del día; cada venta guarda la tasa con la que se cobró y cambiarla después no altera documentos anteriores |
| `IVA` | El precio **ya incluye IVA** (16 % / 8 % / 0 %); el ticket separa base e IVA, no sume IVA otra vez |
| `IGTF` | 3 % únicamente sobre la parte pagada en efectivo USD de una **factura fiscal**; no aplica en ventas internas, notas de entrega ni crédito |

---

## 2. Apertura y cierre de caja

### 2.1 Abrir caja

1. Verifique la tasa **BCV** del día, el papel y la impresora.
2. Entre a `Cierre de caja` (o pulse **`Caja`** en la barra de ventas), cuente el efectivo y escriba **`Fondo inicial USD`** y **`Fondo inicial Bs`** (puede ser 0).
3. Pulse **«Abrir caja»**.

Importante:

- **Sin caja abierta no se puede vender ni cobrar** por ningún medio.
- Un cajero solo puede tener una caja abierta a la vez; si quedó una caja de ayer sin cerrar, ciérrela antes de vender hoy.
- Si el sistema dice que no hay caja abierta pero su turno figura abierto en otro terminal, siga el aviso **«Caja abierta en otro terminal»** y pulse **«Reclamar esta caja para este terminal»**. No abra una segunda caja.

### 2.2 Cerrar caja

1. En `Cierre de caja` → `Caja del día` (o `Caja` arriba), seleccione el turno a cerrar.
2. Cuente y escriba el monto real de los cinco canales: `Punto de venta`, `Biopago`, `Pago Móvil`, `Efectivo Bs` y `Efectivo USD`.
3. El sistema indica cuadrado, sobrante o faltante. Si la diferencia en USD supera 0.01, escriba el motivo y pida autorización a un administrador (contraseña o código de empleado autorizado). **No se acepta un nombre escrito a mano.**
4. Confirme el cierre: se genera el **Cierre Z (ACTA de Cierre de Caja)** en PDF y el turno queda bloqueado.

- `Historial` permite consultar turnos anteriores y descargar su PDF; los turnos cerrados son de solo lectura.
- `Cierre del día` (administrador) genera el resumen consolidado de todos los turnos del día.
- El `Cierre Z` de caja es el ACTA del turno; no es el `Reporte Z` de la máquina fiscal.

---

## 3. Ventas

### 3.1 Venta al detal (Detal)

1. Entre a `Ventas` (o `Presupuestos` con modo fiscal activo) y confirme que la caja está abierta.
2. Escanee o busque por código o nombre y pulse el producto para agregarlo.
3. Ajuste la cantidad; cambiar precio o descuentos requiere permisos.
4. Pulse **«Cobrar»** y elija la forma de pago:
   - `Punto de venta`
   - `Biopago`
   - `Pago Móvil`
   - `Efectivo Bs`
   - `Efectivo USD`
5. Puede mezclar formas de pago; el sistema calcula pagado, pendiente y vuelto. **El vuelto solo puede salir de efectivo (USD o Bs).**
6. Si lo necesita, escriba la referencia y pulse **«Recibir»** para emitir el ticket.

> El precio ya incluye IVA; no calcule IVA adicional. El IGTF solo se calcula en la factura fiscal sobre la parte pagada en efectivo USD (3 %).

### 3.2 Venta al mayor / crédito (Mayor)

1. Cambie a **`Mayor`** arriba en ventas (atajo `Ctrl+M`); si hay productos en el carrito le preguntará antes de vaciarlo.
2. Seleccione un cliente que tenga **`Plazo`** (días de crédito); sin plazo no se puede fiar.
3. Agregue productos, revise el precio de mayorista y pulse **«Confirmar pedido»**.
4. Se genera el pedido y la nota de entrega A4. Si necesita ticket de 80 mm, reimprímalo desde `Historial`. Si el navegador bloquea la ventana A4, el PDF se descarga y el pedido queda guardado igualmente.

### 3.3 Atajos de teclado

| Atajo | Función |
|---|---|
| `F8` | Dejar pendiente / abrir pedidos pendientes (con carrito lleno deja pendiente; vacío abre la lista) |
| `F9` | Abrir el panel de cobro |
| `F10` | Reimprimir el último ticket (requiere permiso de historial) |
| `F11` | Abrir el cajón de dinero (sin imprimir) |
| `F12` | Cobro rápido: solo ventas normales pagadas exactas en efectivo USD, sin vuelto; no aplica a facturación fiscal |
| `Ctrl+M` | Alternar `Detal` / `Mayor` |
| `Alt+C` | Abrir `Cierre de caja` |

### 3.4 Pendientes y cotizaciones

- Con productos en el carrito, pulse **«Pendientes»** para dejar la venta en espera; con el carrito vacío, ábralo para recuperar o eliminar. `Detal` y `Mayor` comparten los pendientes.
- Las cotizaciones requieren permiso `quotations:export`; en `Historial` puede ver o descargar el PDF y usar **«Cargar a Caja»** para pasarla al mostrador y cobrarla.

### 3.5 Historial y devoluciones

- En ventas, pulse **`Historial`** para buscar órdenes por fecha o cliente y reimprimir tickets o notas de entrega. Si no ve `Historial`, su cuenta no tiene permiso de historial.
- **Devolución:**
  1. Abra la venta original en `Historial` y pulse **«Devolver»**.
  2. Seleccione productos y cantidades (no más de lo vendido) y el medio de reembolso.
  3. **Toda devolución requiere autorización de un administrador**; si quien opera no es administrador, el sistema pedirá su contraseña.
  4. El inventario se devuelve y el cobro o crédito se revierte una sola vez.
  5. Las devoluciones en efectivo requieren una caja abierta **de hoy**; si hay una caja de ayer abierta, ciérrela primero.

### 3.6 Cuentas vencidas y facturación fiscal

- El indicador **`Vencidas`** en ventas muestra clientes con cuentas vencidas; al pulsarlo puede ver la lista y ir a cobrar.
- Si la tienda usa máquina fiscal, `Facturación` emite facturas fiscales y el POS normal se llama `Presupuestos`. La factura fiscal consume numeración fiscal y **no se puede deshacer**:
  - exige un cliente registrado con RIF;
  - si un pedido a crédito tiene saldo pendiente, `Facturar` permanece bloqueado hasta cobrar;
  - solo emita con el estado `TERMINAL LISTO`; en cualquier otro estado no emita facturas reales;
  - al final del día imprima el `Reporte Z` (requiere contraseña de administrador y no se puede deshacer) en `Cierre de caja → Fiscal`;
  - si falla la emisión, no repita la venta ni invente números: conserve el número de pedido y el mensaje de error y avise al administrador.

---

## 4. Inventario

`Inventario` incluye: `Productos`, `Cargar y descargar`, `Conteo físico`, `Ajustes de Precios`, `Movimientos` y `Configuración`.

### 4.1 Producto nuevo

Pulse **«Nuevo Producto»** e indique código, nombre y precio de venta (ya incluye IVA); complete según necesite categoría, marca, unidad de venta, empaque y unidades por paquete, costo, precio de mayorista, existencia inicial, ubicación, tasa de IVA (16 % / 8 % / 0 %), foto y referencias.

- Una unidad marcada **«Permite decimales»** admite hasta 3 decimales; el empaque siempre se cuenta en enteros.
- La existencia inicial se carga solo al crear el producto. Al guardar puede imprimir la etiqueta.

### 4.2 Entradas, salidas y conteo

- `Cargar y descargar`: por lote (`Confirmar entrada` / `Confirmar salida`) o individual (`Registrar Movimiento`). Indique producto, cantidad, unidad, costo y motivo; al confirmar se actualizan existencia y kardex. **Una salida no puede superar la existencia actual.**
- `Conteo físico`: escriba la cantidad real, el sistema calcula la diferencia; indique el motivo de cada diferencia y pulse **«Confirmar y Enviar Resultados»**. Solo se ajustan las diferencias. **No corrija el inventario editando la base de datos.**

### 4.3 Precios y archivo

- `Ajustes de Precios` cambia precios por categoría o producto y deja registro; revise el margen para no quedar por debajo del costo.
- Un producto con movimientos no se borra físicamente: se **archiva** y deja de aparecer en el POS. **No se puede archivar si aún tiene existencia**: primero llévela a cero o transfiérala.

---

## 5. Compras

`Compras` tiene tres pestañas: `Órdenes de Compra`, `Proveedores` y `Reabastecimiento`.

### 5.1 Orden y recepción

1. Pulse **«Nueva Orden»**, elija o cree el proveedor.
2. Agregue productos, cantidad y costo unitario **sin IVA**, indique número de factura del proveedor y fecha estimada, y pulse **«Confirmar Orden»**.
3. En la línea de la orden use el icono de recepción o **«Recibir mercancía»** e indique la cantidad **realmente recibida** (o use `Recibir todo`).
4. Si el costo se sale del rango normal, el sistema pedirá confirmación o autorización. Al confirmar se actualizan inventario, monto recibido y cuenta por pagar.

### 5.2 Pagos y reposición

- `Proveedores` → **«Pagar»**: registre monto, forma de pago y referencia; consulte antigüedad y descargue el estado de cuenta.
- `Reabastecimiento` muestra productos bajo mínimo; selecciónelos y pulse **«Añadir a Orden»** para crear la orden de compra.

---

## 6. Clientes y cobros

`Clientes` tiene tres pestañas: `Clientes` (fichas), `Saldos` (deudas y antigüedad) y `Cobros` (historial de cobros).

### 6.1 Cliente nuevo

Pulse **«Nuevo Cliente»** e indique nombre, teléfono, dirección, RIF / cédula, tipo `Normal` o `Mayorista`, y según necesite `Límite de Crédito` y `Plazo`. **Sin `Plazo` no se puede vender a crédito.** Los clientes `Mayorista` usan precio de mayorista en `Mayor`.

### 6.2 Cobrar deuda

1. En la lista o en `Saldos` pulse **«Cobrar»**.
2. Escriba el monto y elija `USD` o `Bs` (Bs se convierte con la tasa BCV del día).
3. Elija forma de pago, indique referencia y confirme: la deuda baja y se genera el recibo.

La deuda se lleva en USD; si paga en Bs se usa la tasa escrita en ese momento y queda registrada. El excedente puede devolverse en efectivo o asignarse a pedidos específicos. `Cobros` muestra cada cobro y los pedidos que canceló.

### 6.3 Estado de cuenta

En el detalle del cliente descargue el estado de cuenta en PDF o envíelo por **WhatsApp**. Solo muestra el nombre, RIF, dirección y teléfono de la tienda del cliente.

---

## 7. Reportes, finanzas y nómina

### 7.1 Reportes

`Reportes` tiene `Resumen`, `Ventas`, `Compras` y `Cartera`. Elija sub-reporte y rango de fechas → **«Actualizar»** → **«Exportar actual»** o **«Exportar reportes»**. Formatos: Excel, CSV y PDF, con idioma seleccionable.

### 7.2 Finanzas, gastos y contabilidad

- `Finanzas`: ingresos, costo de ventas, gastos, costo de nómina, ganancia neta y detalle del período; se puede exportar.
- `Gastos`: **«Registrar Gasto»** con fecha, categoría, concepto, monto, moneda, forma de pago y responsable. **La nómina no va aquí**, va por `Nómina`.
- `Contabilidad` (con permiso): identidad fiscal → período → **«Generar libro»** → revisar `Resumen de IVA` → bloquear o exportar. El libro de ventas lista facturas y notas de crédito por día; el de compras solo incluye órdenes recibidas con número de factura del proveedor; el IVA/IGTF de compras se toma del monto real de la factura, no se calcula ni se deduce; en el resumen de IVA, el IVA de compras no resta al de ventas.

### 7.3 Nómina

Mantenga empleados, perfiles salariales, períodos y conceptos legales (el sistema no trae tasas preestablecidas; confírmelas con su contador). En el detalle ajuste sueldo base, bonificaciones y deducciones y pulse **«Aprobar y costear»** para bloquear y registrar el costo. Para corregir use **«Reabrir período»** con motivo; **«Pagar saldo»** admite pagos parciales y al completar todos el período queda `Pagada`. Se puede generar el recibo A4.

---

## 8. Teléfono y tablet

Abra la misma dirección desde el teléfono o tablet. Abajo hay cuatro pestañas y el avatar superior derecho abre **`Mi Perfil`**:

- **`Inicio`**: resumen, accesos `Registrar cobro` y `Registrar gasto`, y movimientos recientes.
- **`Inventario`**: buscar productos, ver existencias y alertas de mínimo, escanear, entradas/salidas, conteo, movimientos, ajuste de precios, creación en lote, etiquetas, categorías, unidades y archivados (según permisos).
- **`Pedidos`**: filtrar por estado de pago y fecha, abrir detalle y **«Cobrar Pedido»**.
- **`Clientes`**: ficha, deuda, estado de cuenta, contacto por WhatsApp y cobro.
- **`Mi Perfil`**: modo oscuro, idioma, cambio de contraseña, mi caja y cierre de sesión.

Sin conexión o con red lenta, los cobros y algunas operaciones de inventario se guardan en el equipo y se sincronizan al volver la red; verifique cliente, monto e inventario antes de sincronizar. **Para ventas completas con pagos mixtos y facturación fiscal use la computadora.**

---

## 9. Sistema y respaldos (administrador)

- La configuración del sistema la mantiene el administrador; los operadores no deben modificarla.
- Se recomienda que el administrador genere un respaldo manual al final de cada día y lo descargue a un pendrive o a la nube; restaurar sobrescribe los datos e imágenes actuales, así que respalde antes.
- Otras computadoras y teléfonos usan la dirección indicada por el administrador y su propia cuenta; si algo no funciona, avise al administrador.
- Si la impresora falla, revise energía, papel y conexión; si persiste, avise al administrador.

---

## 10. Lista de cierre diario

- [ ] Todas las ventas cobradas o registradas a crédito correctamente
- [ ] Todos los turnos cerrados, con diferencias justificadas y autorizadas
- [ ] Devoluciones del día autorizadas por un administrador
- [ ] Recepciones de compra registradas y existencias verificadas
- [ ] Cuentas por cobrar y por pagar revisadas
- [ ] Respaldo del día generado y descargado
- [ ] Productos bajo mínimo agregados al reabastecimiento
- [ ] Si usa máquina fiscal: `Reporte Z` del día impreso

---

## 11. Preguntas frecuentes

**¿El lector de código no responde?** Confirme que el cursor esté en el buscador; si sigue igual, escriba el código manualmente.

**¿No hay caja abierta o el cobro está deshabilitado?** Vaya a `Cierre de caja` o `Caja`, cuente el fondo y abra el turno; sin caja abierta no se cobra.

**¿Dice que mi turno está en otro terminal?** En `Cierre de caja` pulse **«Reclamar esta caja para este terminal»**; no abra una segunda caja.

**¿Pide autorización para cerrar?** La diferencia supera 0.01 USD; escriba el motivo y pida a un administrador que ingrese su contraseña o use un código autorizado.

**¿No puedo archivar un producto?** Aún tiene existencia; llévela a cero o transfiérala y luego archívelo.

**¿No veo un menú o `Historial`?** Su cuenta no tiene el permiso; pídalo al administrador en `Sistema → Usuarios`.

**¿El cliente no puede comprar a crédito?** Falta `Plazo` o se agotó el `Límite de Crédito`.

**¿La existencia no coincide?** Realice un `Conteo físico` con motivo; no edite la base de datos.

**¿El reporte sale vacío?** Revise el rango de fechas y los filtros.

**¿Olvidó su contraseña?** Pida al administrador que la restablezca; si el administrador la olvidó, contacte al proveedor.

**¿Aviso de licencia vencida?** Contacte al proveedor para renovar; en modo de solo lectura no se guardan datos.

---

## 12. Soporte técnico

Antes de llamar tenga a mano: nombre del local y RIF, versión del sistema (`Sistema → Versión`), qué estaba haciendo, el mensaje exacto en pantalla y una captura si es posible.

**Proveedor:** Elias Liang · **Correo:** l19928921314@gmail.com · **Soporte:** consulte con su distribuidor

---

*NOVA POS 4.12.8 · Manual del usuario (español)*