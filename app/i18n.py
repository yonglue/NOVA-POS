"""
全局 i18n 基础设施（单语版：仅西班牙语）

设计原则：
- 保持 HTTPException(detail=...) 返回字符串（前端无需改动）
- 固定返回西班牙语，忽略 Accept-Language
- 用 ContextVar 保持请求生命周期内的一致性（中间件签名不变）

使用方式：
    from app.i18n import t
    raise HTTPException(status_code=400, detail=t("INSUFFICIENT_STOCK", part=oem, available=5))
"""
from contextvars import ContextVar
from typing import Any

_current_lang: ContextVar[str] = ContextVar("current_lang", default="es")

SUPPORTED_LANGS = ("es",)
DEFAULT_LANG = "es"

# 消息字典：key -> 西班牙语模板（str.format 占位符语法）
MESSAGES: dict[str, str] = {'INTERNAL_ERROR': 'Error desconocido del servidor',
 'PERMISSION_DENIED': 'Permiso denegado',
 'UNAUTHORIZED': 'No autenticado o sesión expirada',
 'INVALID_REQUEST': 'Parámetros de solicitud inválidos',
 'PART_NOT_FOUND': 'Producto no encontrado',
 'OEM_AMBIGUOUS_BRAND': 'OEM {oem} tiene múltiples marcas, especifique el brand correcto',
 'UNIT_CONVERSION_FAILED': 'Error de conversión de unidad: {error}',
 'CLIENT_NOT_FOUND': 'Cliente no encontrado',
 'DUPLICATE_CLIENT_NAME': 'Hay varios clientes con el nombre {client_name}, use client_id para cargar',
 'ORDER_EMPTY': 'El pedido no puede estar vacío',
 'ITEM_QTY_POSITIVE': 'La cantidad del producto {oem} debe ser mayor que 0',
 'INSUFFICIENT_STOCK': 'Stock insuficiente de {part_name} (actual: {available})',
 'ITEM_PRICE_POSITIVE': 'El precio del producto {oem} debe ser mayor que 0',
 'IGTF_NEGATIVE': 'El monto IGTF no puede ser negativo',
 'IGTF_EXCEEDED': 'El monto IGTF excede el máximo (hasta ${max_igtf:.2f})',
 'RATE_POSITIVE': 'El tipo de cambio debe ser mayor que 0',
 'ORDER_CREATE_CONFLICT': 'Conflicto al crear pedido, intente de nuevo',
 'CREDIT_LIMIT_EXCEEDED': 'Se excedió el límite de crédito del cliente o el perfil cambió, actualice e intente',
 'ORDER_SAVE_CONFLICT': 'Conflicto al guardar pedido, intente de nuevo',
 'DATE_FORMAT_INVALID': 'El formato de fecha debe ser YYYY-MM-DD',
 'ORDER_NOT_FOUND': 'Pedido no encontrado',
 'ORDER_ALREADY_REFUNDED': 'Este pedido ya fue reembolsado, no repetir',
 'REFUND_ITEM_AMBIGUOUS': 'La línea {oem} no identifica un producto único, reembolso cancelado',
 'REFUND_PART_GONE': 'El producto {oem} ya no existe, reembolso cancelado',
 'REFUND_CLIENT_GONE': 'El perfil del cliente a crédito fue eliminado, no se puede revertir la deuda',
 'REFUND_CLIENT_AMBIGUOUS': 'No se puede identificar al cliente {client_name}, reembolso cancelado',
 'REFUND_CLIENT_MISSING': 'El perfil del cliente ya no existe, reembolso cancelado',
 'HELD_ORDER_EMPTY': 'El pedido en espera no puede estar vacío',
 'HELD_ORDER_NOT_FOUND': 'Registro de pedido en espera no encontrado',
 'AUTH_NO_TOKEN': 'No autenticado o falta token',
 'AUTH_TOKEN_INVALID': 'Token inválido o expirado',
 'AUTH_TOKEN_BAD_PAYLOAD': 'Carga de token inválida',
 'AUTH_ACCOUNT_GONE': 'Cuenta no existe o está deshabilitada, inicie sesión de nuevo',
 'AUTH_FORBIDDEN': 'Operación no permitida',
 'AUTH_PERMISSION_MISSING': 'Permiso denegado: requiere [{permission}]',
 'AUTH_RATE_LIMITED': 'Demasiados intentos, reintente en {wait} segundos.',
 'AUTH_LOGIN_FAILED': 'Usuario o contraseña incorrectos',
 'AUTH_LOGIN_FAILED_WARN': 'Usuario o contraseña incorrectos (intentos fallidos: {failed}, se bloqueará al llegar a '
                           '{max} por {minutes} min)',
 'AUTH_MASTER_KEY_WRONG': '¡Clave de seguridad incorrecta, reinicio denegado!',
 'AUTH_STAFF_EXISTS': 'La cuenta del empleado ya existe',
 'AUTH_STAFF_NOT_FOUND': 'Empleado no encontrado',
 'AUTH_STAFF_DELETED': 'Empleado eliminado',
 'AUTH_ALREADY_INITIALIZED': 'El sistema ya está inicializado',
 'TX_PART_OEM_NOT_FOUND': 'Producto OEM [{oem}] no existe, no se puede operar inventario',
 'TX_OEM_AMBIGUOUS': 'OEM [{oem}] tiene múltiples marcas, no se puede identificar el producto. Use POS o recepción de '
                     'compra con marca',
 'TX_INVALID_TYPE': "Tipo de movimiento inválido, solo 'IN' o 'OUT'",
 'TX_QTY_POSITIVE': 'La cantidad del movimiento debe ser mayor que 0',
 'TX_PART_CHANGED': 'El producto ha cambiado, actualice e intente de nuevo',
 'TX_STOCK_INSUFFICIENT': '¡Stock insuficiente, no se puede egresar!',
 'TX_NOT_FOUND': 'Registro de movimiento no encontrado',
 'TX_DELETE_ONLY_MANUAL': 'Solo movimientos manuales IN/OUT pueden eliminarse; los de reembolso/compra deben seguir su '
                          'flujo',
 'TX_ROLLBACK_AMBIGUOUS': 'OEM [{oem}] tiene múltiples marcas, no se puede determinar qué fila revertir; separe el '
                          'archivo de producto',
 'SUPPLIER_NAME_EXISTS': 'El nombre del proveedor ya existe',
 'SUPPLIER_NOT_FOUND': 'Proveedor no encontrado',
 'SUPPLIER_HAS_DEBT': 'El proveedor tiene deuda pendiente ${amount}, no se puede eliminar',
 'SUPPLIER_HAS_PO': 'El proveedor tiene órdenes de compra históricas, eliminación denegada para preservar integridad',
 'PO_PAYMENT_POSITIVE': 'El monto del pago debe ser mayor que 0',
 'PO_PAYMENT_EXCEEDED': 'El monto ${amount} excede la deuda ${debt}',
 'PO_PAYMENT_CONFLICT': 'La cuenta por pagar ha cambiado, actualice e intente de nuevo',
 'PO_NO_EXISTS': 'El número de orden {po_no} ya existe, use otro',
 'PO_NOT_FOUND': 'Orden de compra no encontrada',
 'PO_MUST_BE_PENDING': 'Solo órdenes pendientes de recibir pueden anularse',
 'PO_ALREADY_RECEIVED': 'Esta orden ya fue recibida o está en proceso, no repetir',
 'PO_PARSE_FAILED': 'Error al analizar detalles de la orden: {error}',
 'PO_MISSING_OEM': 'La orden {po_no} tiene líneas sin OEM',
 'PO_INVALID_NUMBER': 'Valor no válido en línea de orden (OEM={oem})',
 'PO_QTY_POSITIVE_INT': 'La cantidad debe ser un entero positivo (OEM={oem})',
 'PO_PRICE_POSITIVE': 'El precio unitario debe ser mayor que 0 (OEM={oem})',
 'PO_PART_STOCK_ABNORMAL': 'Estado de stock anormal para {oem}, reintente',
 'PO_PART_CONFLICT': 'Conflicto de archivo de producto (OEM + marca ya existe), actualice e intente de nuevo',
 'PO_RECEIVE_FAILED': 'Recepción fallida, revertido de forma segura: {error}',
 'QUOTE_NOT_FOUND': 'Cotización no encontrada',
 'QUOTE_QTY_POSITIVE': '❌ Operación inválida: la cantidad de {oem} debe ser mayor que 0',
 'QUOTE_CREDIT_LIMIT_EXCEEDED': '⚠️ ¡Alerta de límite de crédito! Deuda actual ${debt}, cargo actual ${total}, total '
                                '${projected} excede el límite (${limit}), fiado rechazado',
 'QUOTE_CREDIT_CONFLICT': 'Límite de crédito excedido, conflicto de concurrencia',
 'QUOTE_INVALID_NO': 'Formato de número inválido',
 'QUOTE_PDF_NOT_FOUND': 'Archivo PDF no encontrado',
 'QUOTE_MISSING_ORDER_ID': 'Falta order_id',
 'EXPORT_NO_DATA': 'No se leyeron datos, verifique que el archivo tenga contenido',
 'EXPORT_EXCEL_HEADER': "Encabezado Excel incorrecto: no se encuentra 'OEM编号'. Descargue la plantilla estándar",
 'EXPORT_CSV_HEADER': "Encabezado CSV incorrecto: no se encuentra 'OEM编号'. Descargue la plantilla estándar",
 'EXPORT_PARSE_FAILED': 'Error al analizar archivo: {error}',
 'EXPORT_NO_ROWS': 'No hay filas de datos en el archivo; guarde el archivo o verifique que estén en la primera hoja',
 'EXPORT_DUPLICATE_PAIR': 'Hay pares duplicados (OEM编号, marca) en el archivo, elimine duplicados primero',
 'EXPORT_DB_NOT_FOUND': 'Archivo de base de datos no encontrado',
 'BACKUP_FAILED': 'Respaldo fallido, verifique que el archivo de base de datos exista',
 'BACKUP_LIST_FAILED': 'Error al leer lista de respaldos: {error}',
 'BACKUP_BAD_FILENAME': 'Nombre de archivo inválido',
 'BACKUP_NOT_FOUND': 'Archivo de respaldo no encontrado',
 'EXPENSE_NOT_FOUND': 'Registro de gasto no encontrado',
 'CLIENT_PHONE_FORMAT': 'Formato de teléfono inválido: solo dígitos, + y guiones, longitud 8-15',
 'CLIENT_RIF_FORMAT': 'Formato de RIF inválido: debe comenzar con V/E/J/G, seguido de 8-9 dígitos, guiones opcionales',
 'CLIENT_REPAY_EXCEEDED': 'El monto (${amount}) no puede exceder la deuda actual (${debt})',
 'CLIENT_REPAY_FAILED': 'Reembolso fallido: cliente no existe o la deuda cambió, actualice e intente',
 'PART_OEM_BRAND_EXISTS': 'Ya existe un producto OEM {oem} + marca {brand}, edítelo directamente',
 'PO_OEM_BRAND_CONFLICT': 'El OEM {oem} ya existe con otra marca ({existing}), la marca de esta orden es {brand}; confirme la marca antes de recibir o cree el producto manualmente',
 'PART_FILE_UNSUPPORTED': 'Formato de archivo no soportado: {filename}',
 'PART_SAVE_FAILED': 'Error al guardar: faltan datos o formato incorrecto. Verifique los campos obligatorios',
 'PART_UPDATE_FAILED': 'Error al actualizar: faltan datos o formato incorrecto',
 'PART_AUDIT_QTY_NEGATIVE': 'La cantidad física del producto ID {part_id} no puede ser negativa',
 'PART_STOCKIN_EMPTY': 'La lista de ingreso no puede estar vacía',
 'PART_STOCKIN_NOT_FOUND': 'Producto ID {part_id} no existe',
 'PART_UPDATE_CONFLICT': 'Conflicto al actualizar {name}, reintente',
 'PART_STOCKIN_FAILED': 'Ingreso fallido, revertido de forma segura',
 'SETTINGS_CLEANUP_FAILED': 'Limpieza de base de datos fallida: {error}',
 'FX_RATE_UNAVAILABLE': 'Tipo de cambio no disponible, no se puede liquidar en bolívares',
 'FX_UNSUPPORTED_CURRENCY': 'Moneda no soportada: {currency}'}


def normalize_lang(raw: str) -> str:
    """单语部署：始终返回 es，忽略 Accept-Language 头。"""
    return DEFAULT_LANG


def set_lang(lang: str) -> Any:
    return _current_lang.set(DEFAULT_LANG)


def get_lang() -> str:
    return _current_lang.get()


def reset_lang(token: Any) -> None:
    _current_lang.reset(token)


def t(key: str, **params: Any) -> str:
    """返回西班牙语文本，找不到 key 时回退 key 本身。"""
    text = MESSAGES.get(key, key)
    try:
        return text.format(**params)
    except (KeyError, IndexError):
        return text
