"""把 $tv() 已用、词库缺失的 101 条补进 phrasebook.js（zh / en）。

词库的 key 就是西语原文，$tv() 直接拿字符串查表，所以这里只追加
zh / en，key 必须与组件里的源文案逐字一致（含省略号、重音符号）。
"""
import pathlib

ENTRIES = [
    # App.vue
    ("Resumen no disponible para esta cuenta", "该账号无权查看此概览", "Summary not available for this account"),
    ("Tu cuenta no tiene acceso a los indicadores financieros. Usa una de las entradas permitidas para seguir trabajando.", "你的账号没有财务指标权限。请从允许的入口继续操作。", "Your account has no access to financial indicators. Use one of the allowed entries to continue."),
    ("Presupuestos", "报价单", "Quotes"),

    # BackupView
    ("Correo de la empresa", "公司邮箱", "Company email"),
    ("Se usa como correo de contacto en documentos y respaldos.", "用作单据和备份中的联系邮箱。", "Used as the contact email on documents and backups."),
    ("Estos límites controlan las alertas de precio al recibir compras.", "这两个阈值控制收货时的价格提醒。", "These limits control price alerts when receiving purchases."),
    ("Las devoluciones no usan estos límites: toda devolución requiere autorización de un administrador.", "退货不走这两个阈值：所有退货都需要管理员授权。", "Refunds do not use these limits: every refund requires administrator approval."),
    ("Complete la razón social y el RIF tal como aparecen en el registro fiscal.", "按税务登记填写公司名称和 RIF。", "Fill in the legal name and RIF exactly as they appear in the tax registry."),
    ("Ajuste las alertas de precio de compra; las devoluciones siempre piden autorización admin.", "调整采购价格提醒；退货始终需要管理员授权。", "Adjust purchase price alerts; refunds always require admin approval."),
    ("Guarde los cambios para aplicarlos en las próximas facturas y tickets.", "保存后对之后开出的发票和票据生效。", "Save the changes to apply them to future invoices and tickets."),
    ("Dónde se usa", "用在哪里", "Where it is used"),
    ("La razón social y el RIF salen en la factura fiscal.", "公司名称和 RIF 会印在税务发票上。", "The legal name and RIF appear on the fiscal invoice."),
    ("El correo de la empresa se usa como contacto en documentos y respaldos.", "公司邮箱用作单据和备份中的联系方式。", "The company email is used as contact on documents and backups."),
    ("Las alertas de precio se validan al recibir mercancía.", "收货时会校验价格提醒。", "Price alerts are checked when receiving goods."),
    ("Cambiar estos datos no altera las facturas ya emitidas; solo aplica a documentos nuevos.", "修改这些资料不影响已开出的发票，只对之后的新单据生效。", "Changing this data does not alter invoices already issued; it only applies to new documents."),
    ("Descargue un respaldo antes de restaurar o compactar la base.", "恢复或压缩数据库前先下载一份备份。", "Download a backup before restoring or compacting the database."),
    ("Use .zip para base + imágenes; .sql solo reemplaza la base.", ".zip 含数据库和图片；.sql 只替换数据库。", "Use .zip for database + images; .sql only replaces the database."),
    ("Tras restaurar, verifique caja, inventario y últimas ventas.", "恢复后核对钱箱、库存和最近几笔销售。", "After restoring, check the register, inventory and latest sales."),
    ("Qué hace la compactación", "压缩做什么", "What compaction does"),
    ("Reorganiza el espacio interno que PostgreSQL ya no usa.", "重整 PostgreSQL 中已不再使用的内部空间。", "It reorganizes internal space that PostgreSQL no longer uses."),
    ("No elimina ventas, clientes, productos ni movimientos.", "不会删除销售、客户、商品或流水。", "It does not delete sales, customers, products or movements."),
    ("Puede no reducir el tamaño del archivo; solo deja espacio reutilizable.", "文件体积可能不会变小，只是腾出可复用的空间。", "It may not shrink the file; it only frees reusable space."),
    ("Restaurar reemplaza los datos actuales. Confirme que el archivo corresponde a este negocio.", "恢复会覆盖当前数据。请确认文件属于这家店。", "Restoring replaces current data. Confirm the file belongs to this business."),
    ("Descargue primero una copia de seguridad antes de importar en masa.", "批量导入前先下载一份备份。", "Download a backup before bulk importing."),
    ("Use la plantilla y revise que las columnas coincidan antes de subir el archivo.", "先下载模板，上传前核对列是否对得上。", "Use the template and check that the columns match before uploading the file."),
    ("Ejecute Vista previa y confirme solo si los conteos son correctos.", "先跑预览，数量对了再确认。", "Run Preview and confirm only if the counts are correct."),
    ("Buenas prácticas", "建议做法", "Best practices"),
    ("Exportar productos y clientes no modifica datos.", "导出商品和客户不会改动数据。", "Exporting products and customers does not modify data."),
    ("La importación actualiza por OEM/marca; no borra los productos que no aparecen en el archivo.", "导入按 OEM/品牌更新，文件里没有的商品不会被删除。", "Import updates by OEM/brand; it does not delete products that do not appear in the file."),
    ("Si activa sincronizar stock, se generarán movimientos de ajuste.", "勾选同步库存会生成调整流水。", "If you enable stock sync, adjustment movements will be generated."),
    ("No cierre la pestaña durante una importación. Si algo falla, restaure el respaldo descargado.", "导入过程中不要关闭标签页。出问题就用刚下载的备份恢复。", "Do not close the tab during an import. If something fails, restore the downloaded backup."),
    ("Es el código CAJERO dentro de la máquina fiscal, no la contraseña de NOVA POS.", "这是税控机里的 CAJERO 代码，不是 NOVA POS 的密码。", "This is the CAJERO code inside the fiscal machine, not the NOVA POS password."),
    ("Acceso desde otras computadoras", "从其它电脑接入", "Access from other computers"),
    ("Varias cajas, una misma tienda: cada equipo entra por la red local", "多台收银机同一家店：各机走局域网接入", "Multiple registers, one store: each computer connects over the local network"),
    ("Dirección de esta computadora (servidor)", "本机地址（服务器）", "This computer's address (server)"),
    ("Icono para las demás cajas", "给其它收银机的图标", "Shortcut for the other registers"),
    ("Descargar icono NOVA POS", "下载 NOVA POS 图标", "Download NOVA POS shortcut"),
    ("Archivo .bat: en la otra computadora se ejecuta con doble clic y crea el icono en el escritorio.", ".bat 文件：在另一台电脑双击运行，桌面就会生成图标。", ".bat file: run it with a double click on the other computer and it creates the shortcut on the desktop."),
    ("En el router de la tienda, reserve una IP fija por MAC para esta computadora (se hace una sola vez).", "在店里路由器上为本机 MAC 绑定固定 IP（只需做一次）。", "On the store router, reserve a fixed IP for this computer's MAC (done once)."),
    ("En cada caja, abra esta misma página y descargue el icono, o copie el archivo que viene en la carpeta client-setup de la instalación.", "在每台收银机上打开这个页面下载图标，或从安装目录的 client-setup 文件夹拷贝。", "On each register, open this same page and download the shortcut, or copy the file from the client-setup folder in the installation."),
    ("Doble clic en el archivo: se crea NOVA POS en el escritorio y se abre en modo aplicación, sin barra de direcciones.", "双击该文件：桌面生成 NOVA POS，以应用模式打开，没有地址栏。", "Double click the file: NOVA POS is created on the desktop and opens in app mode, without an address bar."),

    # CashRegisterView
    ("Guía de cierre", "关账指引", "Closing guide"),
    ("Cuente cada forma de pago y escriba el monto real; el esperado ya está calculado.", "按付款方式逐一清点并填实际金额；应收数已经算好。", "Count each payment method and enter the real amount; the expected figure is already calculated."),
    ("Si hay diferencia, indique el motivo antes de cerrar.", "有差异时必须先填原因才能关账。", "If there is a difference, state the reason before closing."),
    ("El cierre se hace una sola vez; los módulos son subtotales de la misma caja.", "只需关一次账；各模块是同一个钱箱的分项小计。", "Closing is done once; the modules are subtotals of the same register."),
    ("La tasa BCV queda bloqueada al abrir el día; el cierre usa ese mismo valor.", "BCV 汇率在开班时锁定，关账沿用同一个值。", "The BCV rate is locked when the day is opened; closing uses that same value."),
    ("Cada fila es un cierre; puede filtrar por cajero, nota o estado.", "每行是一次关账；可按收银员、备注或状态筛选。", "Each row is a closing; you can filter by cashier, note or status."),
    ("Buscar cajero o nota", "搜索收银员或备注", "Search cashier or note"),
    ("Cerrados", "已关", "Closed"),
    ("En curso", "进行中", "In progress"),
    ("Cierres", "关账记录", "Closings"),
    ("Auditoría del turno", "班次审计", "Shift audit"),

    # 其它页面
    ("NOVA POS - Estado de Cuenta", "NOVA POS - 对账单", "NOVA POS - Account Statement"),
    ("¡Bienvenido a NOVA POS!", "欢迎使用 NOVA POS！", "Welcome to NOVA POS!"),
    ("Venta a crédito: cobre el saldo antes de facturar", "赊销：先收款再开票", "Credit sale: collect the balance before invoicing"),
    ("PRUEBA", "测试", "TEST"),
    ("Histórico", "历史记录", "History"),
    ("Los salarios se registran en Nómina, no en Gastos.", "工资记在“工资”模块，不记在开支里。", "Salaries are recorded in Payroll, not in Expenses."),
    ("¿Eliminar pedidos fallidos?", "删除失败的订单？", "Delete failed orders?"),
    ("Estos pedidos se eliminaron del equipo y no podrán recuperarse. Primero exporte una copia si fueron cobrados en efectivo.", "这些订单会从本机删除且无法恢复。如果已收现金，请先导出一份。", "These orders will be removed from this device and cannot be recovered. Export a copy first if cash was collected."),
    ("Sí, eliminar", "是，删除", "Yes, delete"),
    ("Tarjeta / Punto", "刷卡 / 刷卡机", "Card / POS"),
    ("Selecciona...", "请选择…", "Select..."),

    # UsersView
    ("Cómo gestionar cuentas sin romper accesos.", "如何管理账号而不打乱现有权限。", "How to manage accounts without breaking access."),
    ("Cree la cuenta con usuario y contraseña; la ficha de empleado se genera sola.", "建账号只需用户名和密码；员工档案会自动生成。", "Create the account with a username and password; the employee record is generated automatically."),
    ("Elija el puesto: la plantilla trae los permisos habituales y puede ajustarlos.", "选岗位：模板会带出常用权限，可以再调整。", "Choose the role: the template brings the usual permissions and you can adjust them."),
    ("Haga clic en una fila para ver identidad, perfil y permisos en el panel lateral.", "点一行可在侧栏查看身份、资料和权限。", "Click a row to see identity, profile and permissions in the side panel."),
    ("Qué puedes hacer", "可以做什么", "What you can do"),
    ("Crear, editar y eliminar cuentas de usuario.", "新建、修改和删除用户账号。", "Create, edit and delete user accounts."),
    ("Ajustar permisos por grupo y buscar por nombre de permiso.", "按分组调整权限，并可按权限名搜索。", "Adjust permissions by group and search by permission name."),
    ("Abrir la ficha de empleado en Nómina para completar datos personales.", "到“工资”里打开员工档案补全个人信息。", "Open the employee record in Payroll to complete personal data."),
    ("Los cambios de cuenta y permisos se aplican al guardar. Si el usuario está en línea, deberá volver a iniciar sesión para refrescar el menú.", "账号和权限改动保存后生效。该用户若在线，需要重新登录才能刷新菜单。", "Account and permission changes apply on save. If the user is online, they must sign in again to refresh the menu."),
    ("Mínimo 8 caracteres. Debe repetirse abajo para confirmar.", "至少 8 个字符。需在下方重复一次确认。", "At least 8 characters. Repeat it below to confirm."),
    ("Mínimo 8 caracteres. Debe coincidir con la contraseña de arriba.", "至少 8 个字符。必须与上面的密码一致。", "At least 8 characters. Must match the password above."),

    # PartEditForm
    ("Escanee o escriba el código...", "扫码或输入编码…", "Scan or type the code..."),
    ("Nombre del producto...", "商品名称…", "Product name..."),
    ("Se registra como carga inicial (IN), en unidades de venta.", "按销售单位记为初始入库（IN）。", "Recorded as an initial load (IN), in sales units."),
    ("El inventario se cuenta en la Unidad de venta. El Empaque solo agrupa unidades; no tiene precio propio.", "库存按销售单位计。包装只用于合并单位，没有独立价格。", "Inventory is counted in the sales unit. Packaging only groups units; it has no price of its own."),
    ("Unidad mínima que descuenta inventario.", "扣减库存的最小单位。", "The smallest unit that deducts inventory."),
    ("El bulto que agrupa varias unidades de venta (Caja, Paquete…).", "合并多个销售单位的整箱（箱、包…）。", "The bulk pack grouping several sales units (Box, Pack...)."),

    # POS 弹窗
    ("Buscar por nombre, código o tienda…", "按名称、编码或门店搜索…", "Search by name, code or store..."),
    ("Biopago", "Biopago", "Biopago"),
    ("↑↓ elegir · Enter recuperar · Supr descartar", "↑↓ 选择 · Enter 取回 · Del 丢弃", "↑↓ select · Enter recall · Del discard"),
    ("↑↓ elegir · Enter ver facturas", "↑↓ 选择 · Enter 查看发票", "↑↓ select · Enter view invoices"),
    ("Cajero / Caja", "收银员 / 钱箱", "Cashier / Register"),

    # ShiftAuditModal
    ("Registrado", "已记录", "Recorded"),
    ("Recalculado", "已重算", "Recalculated"),
    ("Hallazgos", "发现的问题", "Findings"),
    ("Sin hallazgos", "未发现问题", "No findings"),
    ("Canales", "渠道", "Channels"),
    ("Atribución de documentos", "单据归属", "Document attribution"),
    ("Documentos después del cierre", "关账后的单据", "Documents after closing"),
    ("Solo lectura: la auditoría no modifica el turno", "只读：审计不会修改班次", "Read-only: the audit does not modify the shift"),

    # 其它
    ("Procesando…", "处理中…", "Processing..."),
    ("Generado por NOVA POS", "由 NOVA POS 生成", "Generated by NOVA POS"),
]


def esc(text: str) -> str:
    return text.replace('\\', '\\\\').replace('"', '\\"')


def main() -> None:
    path = pathlib.Path("frontend/src/locales/phrasebook.js")
    text = path.read_text(encoding="utf-8")

    # 已存在的 key 不重复追加
    existing = set()
    for line in text.split("\n"):
        stripped = line.strip()
        if stripped.startswith('"') and '":' in stripped:
            existing.add(stripped.split('":')[0][1:])

    added, skipped = [], []
    lines = []
    for key, zh, en in ENTRIES:
        if key in existing:
            skipped.append(key)
            continue
        lines.append(f'  "{esc(key)}": {{ zh: "{esc(zh)}", en: "{esc(en)}" }},')
        existing.add(key)
        added.append(key)

    assert text.rstrip().endswith("});")
    text = text.rstrip()[: -len("});")] + "\n" + "\n".join(lines) + "\n});\n"
    path.write_text(text, encoding="utf-8")

    print(f"新增 {len(added)} 条，跳过已存在 {len(skipped)} 条")
    if skipped:
        print("跳过：", skipped)


if __name__ == "__main__":
    main()
