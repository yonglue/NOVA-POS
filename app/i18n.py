"""
全局 i18n 基础设施（生产环境仅启用西语，默认 es）

设计原则：
- 保持 HTTPException(detail=...) 返回字符串（前端无需改动）
- 请求文案固定使用西语，避免浏览器语言影响西语市场用户看到的错误提示
- 用 ContextVar 保持请求生命周期内的一致性（中间件签名不变）

使用方式：
    from app.i18n import t
    raise HTTPException(status_code=400, detail=t("INSUFFICIENT_STOCK", part=code, available=5))
"""
from contextvars import ContextVar
from typing import Any

_current_lang: ContextVar[str] = ContextVar("current_lang", default="es")

SUPPORTED_LANGS = ("es", "zh", "en")
DEFAULT_LANG = "es"

# 消息字典：key -> 西班牙语模板（str.format 占位符语法）
MESSAGES: dict[str, dict[str, str]] = {
    'INTERNAL_ERROR': {
        "es": 'Error desconocido del servidor',
        "zh": '服务器未知错误',
        "en": 'Unknown server error',
    },
    'PERMISSION_DENIED': {
        "es": 'Permiso denegado',
        "zh": '权限不足',
        "en": 'Permission denied',
    },
    'UNAUTHORIZED': {
        "es": 'No autenticado o sesión expirada',
        "zh": '未登录或会话已过期',
        "en": 'Not authenticated or session expired',
    },
    'INVALID_REQUEST': {
        "es": 'Parámetros de solicitud inválidos',
        "zh": '请求参数无效',
        "en": 'Invalid request parameters',
    },
    'PART_NOT_FOUND': {
        "es": 'Producto no encontrado',
        "zh": '商品不存在',
        "en": 'Product not found',
    },
    'PART_ARCHIVED': {
        "es": 'El producto {code} está archivado y no admite movimientos de inventario',
        "zh": '商品 {code} 已归档，不能做库存变动',
        "en": 'Product {code} is archived and cannot be moved in inventory',
    },
    'INITIAL_STOCK_NOT_FOUND': {
        "es": 'No se encontró una carga inicial para este producto',
        "zh": '该商品没有期初入库记录',
        "en": 'No initial stock entry was found for this product',
    },
    'INITIAL_STOCK_NEGATIVE': {
        "es": 'La carga inicial no puede ser negativa',
        "zh": '期初数量不能为负数',
        "en": 'Initial stock cannot be negative',
    },
    'INITIAL_STOCK_REASON_REQUIRED': {
        "es": 'Indique el motivo de la corrección',
        "zh": '请填写期初修正原因',
        "en": 'Enter the reason for the correction',
    },
    'INITIAL_STOCK_UNCHANGED': {
        "es": 'La carga inicial ya coincide con la cantidad indicada',
        "zh": '期初数量没有变化',
        "en": 'Initial stock already matches the entered quantity',
    },
    'CODE_AMBIGUOUS_BRAND': {
        "es": 'Código {code} tiene múltiples marcas, especifique la marca correcta',
        "zh": '编码 {code} 有多个品牌，请指定正确的品牌',
        "en": 'Code {code} has multiple brands, please specify the correct brand',
    },
    'UNIT_CONVERSION_FAILED': {
        "es": 'Error de conversión de unidad: {error}',
        "zh": '单位换算失败: {error}',
        "en": 'Unit conversion failed: {error}',
    },
    'CLIENT_NOT_FOUND': {
        "es": 'Cliente no encontrado',
        "zh": '客户不存在',
        "en": 'Client not found',
    },
    'DUPLICATE_CLIENT_NAME': {
        "es": 'Hay varios clientes con el nombre {client_name}. Seleccione el cliente en la lista',
        "zh": '有多个名为 {client_name} 的客户，请在列表中选择',
        "en": 'Several clients are named {client_name}. Choose the client from the list',
    },
    'ORDER_EMPTY': {
        "es": 'El pedido no puede estar vacío',
        "zh": '订单不能为空',
        "en": 'Order cannot be empty',
    },
    'ITEM_QTY_POSITIVE': {
        "es": 'La cantidad del producto {code} debe ser mayor que 0',
        "zh": '商品 {code} 的数量必须大于 0',
        "en": 'Quantity of product {code} must be greater than 0',
    },
    'INSUFFICIENT_STOCK': {
        "es": 'Stock insuficiente: {part_name} · disponible {available}',
        "zh": '库存不足：{part_name} · 可用 {available}',
        "en": 'Insufficient stock: {part_name} · available {available}',
    },
    'ITEM_PRICE_POSITIVE': {
        "es": 'El precio del producto {code} debe ser mayor que 0',
        "zh": '商品 {code} 的价格必须大于 0',
        "en": 'Price of product {code} must be greater than 0',
    },
    'IGTF_NEGATIVE': {
        "es": 'El monto IGTF no puede ser negativo',
        "zh": 'IGTF 金额不能为负数',
        "en": 'IGTF amount cannot be negative',
    },
    'IGTF_MISMATCH': {
        "es": 'IGTF no coincide con el cálculo del servidor: esperado {expected} USD',
        "zh": 'IGTF 与服务端计算不一致：应为 {expected} USD',
        "en": 'IGTF does not match server calculation: expected USD {expected}',
    },
    'IGTF_EXCEEDED': {
        "es": 'El monto IGTF excede el máximo (hasta ${max_igtf:.2f})',
        "zh": 'IGTF 金额超过上限（最多 ${max_igtf:.2f}）',
        "en": 'IGTF amount exceeds maximum (up to ${max_igtf:.2f})',
    },
    'RATE_POSITIVE': {
        "es": 'La tasa de cambio debe ser mayor que 0',
        "zh": '汇率必须大于 0',
        "en": 'Exchange rate must be greater than 0',
    },
    'ORDER_CREATE_CONFLICT': {
        "es": 'Conflicto al crear pedido, intente de nuevo',
        "zh": '创建订单冲突，请重试',
        "en": 'Conflict creating order, please retry',
    },
    'CREDIT_LIMIT_EXCEEDED': {
        "es": 'Se excedió el límite de crédito del cliente o el perfil cambió, actualice e intente',
        "zh": '超出客户信用额度或客户资料已变更，请刷新后重试',
        "en": 'Exceeded client credit limit or profile changed, refresh and retry',
    },
    'ORDER_SAVE_CONFLICT': {
        "es": 'Conflicto al guardar pedido, intente de nuevo',
        "zh": '保存订单冲突，请重试',
        "en": 'Conflict saving order, please retry',
    },
    'DATE_FORMAT_INVALID': {
        "es": 'El formato de fecha debe ser YYYY-MM-DD',
        "zh": '日期格式必须为 YYYY-MM-DD',
        "en": 'Date format must be YYYY-MM-DD',
    },
    'ORDER_NOT_FOUND': {
        "es": 'Pedido no encontrado',
        "zh": '订单不存在',
        "en": 'Order not found',
    },
    'ORDER_ALREADY_REFUNDED': {
        "es": 'Este pedido ya fue reembolsado, no repetir',
        "zh": '该订单已退款，不能重复操作',
        "en": 'This order has already been refunded, cannot repeat',
    },
    'REFUND_ITEM_AMBIGUOUS': {
        "es": 'La línea {code} no identifica un producto único, reembolso cancelado',
        "zh": '{code} 行无法唯一识别商品，退款已取消',
        "en": 'Line {code} does not identify a unique product, refund cancelled',
    },
    'REFUND_PART_GONE': {
        "es": 'El producto {code} ya no existe, reembolso cancelado',
        "zh": '商品 {code} 已不存在，退款已取消',
        "en": 'Product {code} no longer exists, refund cancelled',
    },
    'REFUND_CLIENT_GONE': {
        "es": 'El perfil del cliente a crédito fue eliminado, no se puede revertir la deuda',
        "zh": '挂账客户档案已被删除，无法冲回欠款',
        "en": 'Credit client profile deleted, cannot reverse debt',
    },
    'REFUND_CLIENT_AMBIGUOUS': {
        "es": 'No se puede identificar al cliente {client_name}, reembolso cancelado',
        "zh": '无法识别客户 {client_name}，退款已取消',
        "en": 'Cannot identify client {client_name}, refund cancelled',
    },
    'REFUND_CLIENT_MISSING': {
        "es": 'El perfil del cliente ya no existe, reembolso cancelado',
        "zh": '客户档案已不存在，退款已取消',
        "en": 'Client profile no longer exists, refund cancelled',
    },
    'REFUND_METHOD_INVALID': {
        "es": 'Método de reembolso no válido',
        "zh": '退款渠道无效',
        "en": 'Invalid refund method',
    },
    'REFUND_ITEM_INVALID': {
        "es": 'La línea seleccionada no pertenece a este pedido',
        "zh": '所选退货行不属于该订单',
        "en": 'Selected refund line does not belong to this order',
    },
    'REFUND_ITEM_DUPLICATED': {
        "es": 'La misma línea fue seleccionada dos veces',
        "zh": '同一退货行被重复选择',
        "en": 'The same refund line was selected twice',
    },
    'REFUND_QTY_INVALID': {
        "es": 'La cantidad a devolver debe ser mayor que cero',
        "zh": '退货数量必须大于零',
        "en": 'Refund quantity must be greater than zero',
    },
    'REFUND_QTY_EXCEEDED': {
        "es": 'La cantidad de {name} supera lo pendiente ({remaining})',
        "zh": '{name} 的退货数量超过剩余可退数量（{remaining}）',
        "en": 'Refund quantity for {name} exceeds remaining ({remaining})',
    },
    'REFUND_NOTHING_SELECTED': {
        "es": 'Seleccione al menos una línea o cantidad para devolver',
        "zh": '请至少选择一行或一个退货数量',
        "en": 'Select at least one line or quantity to refund',
    },
    'HELD_ORDER_EMPTY': {
        "es": 'El pedido en espera no puede estar vacío',
        "zh": '挂单不能为空',
        "en": 'Held order cannot be empty',
    },
    'HELD_ORDER_NOT_FOUND': {
        "es": 'Registro de pedido en espera no encontrado',
        "zh": '挂单记录不存在',
        "en": 'Held order record not found',
    },
    'AUTH_NO_TOKEN': {
        "es": 'No autenticado o falta token',
        "zh": '未认证或缺少 token',
        "en": 'Not authenticated or missing token',
    },
    'AUTH_TOKEN_INVALID': {
        "es": 'Token inválido o expirado',
        "zh": 'Token 无效或已过期',
        "en": 'Invalid or expired token',
    },
    'AUTH_TOKEN_BAD_PAYLOAD': {
        "es": 'Carga de token inválida',
        "zh": 'Token 内容无效',
        "en": 'Invalid token payload',
    },
    'AUTH_ACCOUNT_GONE': {
        "es": 'Cuenta no existe o está deshabilitada, inicie sesión de nuevo',
        "zh": '账户不存在或已停用，请重新登录',
        "en": 'Account does not exist or is disabled, please log in again',
    },
    'AUTH_FORBIDDEN': {
        "es": 'Operación no permitida',
        "zh": '操作不被允许',
        "en": 'Operation not permitted',
    },
    'AUTH_PERMISSION_MISSING': {
        "es": 'Permiso denegado: requiere [{permission}]',
        "zh": '权限不足：需要 [{permission}]',
        "en": 'Permission denied: requires [{permission}]',
    },
    'AUTH_RATE_LIMITED': {
        "es": 'Demasiados intentos, reintente en {wait} segundos.',
        "zh": '尝试次数过多，请 {wait} 秒后重试',
        "en": 'Too many attempts, retry in {wait} seconds',
    },
    'AUTH_LOGIN_FAILED': {
        "es": 'Usuario o contraseña incorrectos',
        "zh": '用户名或密码错误',
        "en": 'Incorrect username or password',
    },
    'AUTH_SUPERADMIN_LOCAL_ONLY': {
        "es": 'La cuenta superadmin solo puede entrar desde la computadora del servidor.',
        "zh": 'superadmin 只能在服务器本机登录',
        "en": 'The superadmin account can only sign in from the server computer',
    },
    'AUTH_LOGIN_FAILED_WARN': {
        "es": 'Usuario o contraseña incorrectos (intentos fallidos: {failed}, se bloqueará al llegar a {max} por {minutes} min)',
        "zh": '用户名或密码错误（失败次数: {failed}，达到 {max} 次将锁定 {minutes} 分钟）',
        "en": 'Incorrect username or password (failed: {failed}, will lock for {minutes} min at {max})',
    },
    'AUTH_MASTER_KEY_WRONG': {
        "es": '¡Clave de seguridad incorrecta, reinicio denegado!',
        "zh": '安全密钥错误，拒绝重置！',
        "en": 'Wrong security key, reset denied!',
    },
    'AUTH_STAFF_EXISTS': {
        "es": 'La cuenta del empleado ya existe',
        "zh": '员工账户已存在',
        "en": 'Staff account already exists',
    },
    'AUTH_STAFF_NOT_FOUND': {
        "es": 'Empleado no encontrado',
        "zh": '员工不存在',
        "en": 'Staff not found',
    },
    'AUTH_STAFF_DELETED': {
        "es": 'Empleado eliminado',
        "zh": '员工已删除',
        "en": 'Staff deleted',
    },
    'AUTH_ALREADY_INITIALIZED': {
        "es": 'El sistema ya está inicializado',
        "zh": '系统已初始化',
        "en": 'System already initialized',
    },
    'TX_PRODUCT_CODE_NOT_FOUND': {
        "es": 'Producto con código [{code}] no existe, no se puede operar inventario',
        "zh": '编码 [{code}] 的商品不存在，无法操作库存',
        "en": 'Product code [{code}] does not exist, cannot operate inventory',
    },
    'TX_CODE_AMBIGUOUS': {
        "es": 'Código [{code}] tiene múltiples marcas, no se puede identificar el producto. Use POS o recepción de compra con marca',
        "zh": '编码 [{code}] 有多个品牌，无法唯一识别商品。请使用带品牌的 POS 或采购收货',
        "en": 'Code [{code}] has multiple brands, cannot identify product. Use POS or purchase receive with brand',
    },
    'TX_INVALID_TYPE': {
        "es": "Tipo de movimiento inválido, solo 'IN' o 'OUT'",
        "zh": "流水类型无效，仅支持 'IN' 或 'OUT'",
        "en": "Invalid movement type, only 'IN' or 'OUT' supported",
    },
    'TX_QTY_POSITIVE': {
        "es": 'La cantidad del movimiento debe ser mayor que 0',
        "zh": '流水数量必须大于 0',
        "en": 'Movement quantity must be greater than 0',
    },
    'TX_PART_CHANGED': {
        "es": 'El producto ha cambiado, actualice e intente de nuevo',
        "zh": '商品已变更，请刷新后重试',
        "en": 'Product changed, refresh and retry',
    },
    'TX_STOCK_INSUFFICIENT': {
        "es": '¡Stock insuficiente, no se puede egresar!',
        "zh": '库存不足，无法出库！',
        "en": 'Insufficient stock, cannot issue!',
    },
    'TX_NOT_FOUND': {
        "es": 'Registro de movimiento no encontrado',
        "zh": '流水记录不存在',
        "en": 'Movement record not found',
    },
    'TX_DELETE_ONLY_MANUAL': {
        "es": 'Solo movimientos manuales IN/OUT pueden eliminarse; los de reembolso/compra deben seguir su flujo',
        "zh": '只能删除手动 IN/OUT 流水；退款/采购流水必须走各自流程',
        "en": 'Only manual IN/OUT movements can be deleted; refund/purchase movements must go through their own flows',
    },
    'TX_ROLLBACK_AMBIGUOUS': {
        "es": 'Código [{code}] tiene múltiples marcas, no se puede determinar qué fila revertir; separe el archivo de producto',
        "zh": '编码 [{code}] 有多个品牌，无法确定回滚行；请拆分商品档案',
        "en": 'Code [{code}] has multiple brands, cannot determine which row to rollback; split product file',
    },
    'TX_ROLLBACK_INSUFFICIENT_STOCK': {
        "es": 'No se puede eliminar esta entrada: stock actual {stock}, movimiento {qty}. El stock quedaría negativo.',
        "zh": '无法删除该入库流水：当前库存 {stock}，流水数量 {qty}，删除后库存会变成负数。',
        "en": 'Cannot delete this inbound movement: current stock {stock}, movement {qty}; stock would go negative.',
    },
    'SUPPLIER_NAME_EXISTS': {
        "es": 'El nombre del proveedor ya existe',
        "zh": '供应商名称已存在',
        "en": 'Supplier name already exists',
    },
    'CLIENT_HAS_DEBT': {
        "es": 'El cliente tiene deuda pendiente ${amount}, no se puede eliminar',
        "zh": '客户有欠款 ${amount}，不能删除',
        "en": 'Client has pending debt ${amount}, cannot delete',
    },
    'CLIENT_HAS_ORDERS': {
        "es": 'El cliente tiene ventas registradas; no se puede eliminar',
        "zh": '客户已有销售单据，无法删除',
        "en": 'Client has sales history and cannot be deleted',
    },
    'SUPPLIER_NOT_FOUND': {
        "es": 'Proveedor no encontrado',
        "zh": '供应商不存在',
        "en": 'Supplier not found',
    },
    'SUPPLIER_HAS_DEBT': {
        "es": 'El proveedor tiene deuda pendiente ${amount}, no se puede eliminar',
        "zh": '供应商有欠款 ${amount}，不能删除',
        "en": 'Supplier has pending debt ${amount}, cannot delete',
    },
    'SUPPLIER_HAS_PO': {
        "es": 'El proveedor tiene órdenes de compra históricas, eliminación denegada para preservar integridad',
        "zh": '供应商有历史采购单，为保持完整性拒绝删除',
        "en": 'Supplier has historical POs, deletion denied for integrity',
    },
    'PO_PAYMENT_POSITIVE': {
        "es": 'El monto del pago debe ser mayor que 0',
        "zh": '付款金额必须大于 0',
        "en": 'Payment amount must be greater than 0',
    },
    'PO_PAYMENT_EXCEEDED': {
        "es": 'El monto ${amount} excede la deuda ${debt}',
        "zh": '金额 ${amount} 超过欠款 ${debt}',
        "en": 'Amount ${amount} exceeds debt ${debt}',
    },
    'PO_PAYMENT_CONFLICT': {
        "es": 'La cuenta por pagar ha cambiado, actualice e intente de nuevo',
        "zh": '应付款已变更，请刷新后重试',
        "en": 'Accounts payable changed, refresh and retry',
    },
    'PO_NO_EXISTS': {
        "es": 'El número de orden {po_no} ya existe, use otro',
        "zh": '采购单号 {po_no} 已存在，请换一个',
        "en": 'PO number {po_no} already exists, use another',
    },
    'PO_NOT_FOUND': {
        "es": 'Orden de compra no encontrada',
        "zh": '采购单不存在',
        "en": 'Purchase order not found',
    },
    'PO_MUST_BE_PENDING': {
        "es": 'Solo órdenes pendientes de recibir pueden anularse',
        "zh": '只有待收货的采购单才能作废',
        "en": 'Only pending POs can be cancelled',
    },
    'PO_ALREADY_RECEIVED': {
        "es": 'Esta orden ya fue recibida o está en proceso, no repetir',
        "zh": '该采购单已收货或正在处理，不能重复',
        "en": 'This PO already received or in progress, cannot repeat',
    },
    'PO_STATUS_NOT_RECEIVABLE': {
        "es": 'La orden está {status} y no se puede recibir',
        "zh": '采购单当前状态为 {status}，不能收货',
        "en": 'PO is {status} and cannot be received',
    },
    'PO_RECEIVE_EMPTY': {
        "es": 'Debe indicar al menos una cantidad a recibir',
        "zh": '至少填写一行收货数量',
        "en": 'Enter at least one quantity to receive',
    },
    'PO_RECEIVE_ITEM_NOT_FOUND': {
        "es": 'El producto {code} no pertenece a esta orden',
        "zh": '商品 {code} 不属于该采购单',
        "en": 'Product {code} does not belong to this PO',
    },
    'PO_RECEIVE_EXCEEDS': {
        "es": 'La cantidad recibida de {code} excede lo pendiente ({pending})',
        "zh": '商品 {code} 的收货数量超过待收数量（{pending}）',
        "en": 'Received quantity for {code} exceeds pending ({pending})',
    },
    'PO_PARSE_FAILED': {
        "es": 'Error al analizar detalles de la orden: {error}',
        "zh": '解析采购明细失败: {error}',
        "en": 'Error parsing PO details: {error}',
    },
    'PO_MISSING_CODE': {
        "es": 'La orden {po_no} tiene líneas sin Código',
        "zh": '采购单 {po_no} 有缺少编码的行',
        "en": 'PO {po_no} has lines without Code',
    },
    'PO_INVALID_NUMBER': {
        "es": 'Valor no válido en línea de orden (Código={code})',
        "zh": '采购行数值无效（编码={code}）',
        "en": 'Invalid value in PO line (Code={code})',
    },
    'PO_QTY_POSITIVE_INT': {
        "es": 'La cantidad debe ser un entero positivo (Código={code})',
        "zh": '数量必须为正整数（编码={code}）',
        "en": 'Quantity must be a positive integer (Code={code})',
    },
    'PO_PRICE_POSITIVE': {
        "es": 'El precio unitario debe ser mayor que 0 (Código={code})',
        "zh": '单价必须大于 0（编码={code}）',
        "en": 'Unit price must be greater than 0 (Code={code})',
    },
    'PO_PART_STOCK_ABNORMAL': {
        "es": 'Estado de stock anormal para {code}, reintente',
        "zh": '{code} 库存状态异常，请重试',
        "en": 'Abnormal stock state for {code}, please retry',
    },
    'PO_PART_CONFLICT': {
        "es": 'Conflicto de archivo de producto (Código + marca ya existe), actualice e intente de nuevo',
        "zh": '商品档案冲突（编码 + 品牌已存在），请刷新后重试',
        "en": 'Product file conflict (Code + brand already exists), refresh and retry',
    },
    'PO_RECEIVE_FAILED': {
        "es": 'Recepción fallida, revertido de forma segura: {error}',
        "zh": '收货失败，已安全回滚: {error}',
        "en": 'Receive failed, safely rolled back: {error}',
    },
    'QUOTE_NOT_FOUND': {
        "es": 'Cotización no encontrada',
        "zh": '报价单不存在',
        "en": 'Quotation not found',
    },
    'QUOTE_QTY_POSITIVE': {
        "es": 'Operación inválida: la cantidad de {code} debe ser mayor que 0',
        "zh": '操作无效：{code} 的数量必须大于 0',
        "en": 'Invalid operation: quantity of {code} must be greater than 0',
    },
    'QUOTE_CREDIT_CONFLICT': {
        "es": 'Límite de crédito excedido, conflicto de concurrencia',
        "zh": '信用额度超限，并发冲突',
        "en": 'Credit limit exceeded, concurrency conflict',
    },
    'QUOTE_INVALID_NO': {
        "es": 'Formato de número inválido',
        "zh": '单号格式无效',
        "en": 'Invalid number format',
    },
    'QUOTE_PDF_NOT_FOUND': {
        "es": 'Archivo PDF no encontrado',
        "zh": 'PDF 文件不存在',
        "en": 'PDF file not found',
    },
    'QUOTE_MISSING_ORDER_ID': {
        "es": 'Falta el número del pedido',
        "zh": '缺少 order_id',
        "en": 'Missing order_id',
    },
    'QUOTE_ONLY_MAYOR': {
        "es": 'La cotización solo puede convertirse en un pedido al mayor',
        "zh": '报价单只能转为 Mayor 订单',
        "en": 'Quotation can only be converted to a wholesale order',
    },
    'QUOTE_CLIENT_MISMATCH': {
        "es": 'El cliente del pedido no coincide con el de la cotización',
        "zh": '订单客户与报价单客户不一致',
        "en": 'Order client does not match quotation client',
    },
    'QUOTE_TOTAL_MISMATCH': {
        "es": 'El total del pedido (${order}) no coincide con la cotización (${quote})',
        "zh": '订单金额（${order}）与报价单（${quote}）不一致',
        "en": 'Order total (${order}) does not match quotation (${quote})',
    },
    'EXPORT_NO_DATA': {
        "es": 'No se leyeron datos, verifique que el archivo tenga contenido',
        "zh": '未读取到数据，请确认文件有内容',
        "en": 'No data read, verify the file has content',
    },
    'EXPORT_EXCEL_HEADER': {
        "es": "Encabezado Excel incorrecto: no se encuentra 'Código'. Descargue la plantilla estándar",
        "zh": "Excel 表头错误: 未找到 'Código'。请下载标准模板",
        "en": "Invalid Excel header: 'Código' not found. Download the standard template",
    },
    'EXPORT_CSV_HEADER': {
        "es": "Encabezado CSV incorrecto: no se encuentra 'Código'. Descargue la plantilla estándar",
        "zh": "CSV 表头错误: 未找到 'Código'。请下载标准模板",
        "en": "Invalid CSV header: 'Código' not found. Download the standard template",
    },
    'EXPORT_NAME_HEADER': {
        "es": "Encabezado incorrecto: falta la columna 'Nombre'. Descargue la plantilla estándar",
        "zh": "表头错误: 缺少 'Nombre' 列。请下载标准模板",
        "en": "Invalid header: 'Nombre' column missing. Download the standard template",
    },
    'EXPORT_XLS_UNSUPPORTED': {
        "es": "El formato .xls antiguo no es compatible; guarde el archivo como .xlsx o CSV",
        "zh": "不支持旧版 .xls 格式；请另存为 .xlsx 或 CSV",
        "en": "Legacy .xls format is not supported; save the file as .xlsx or CSV",
    },
    'EXPORT_PARSE_FAILED': {
        "es": 'Error al analizar archivo: {error}',
        "zh": '解析文件失败: {error}',
        "en": 'Error parsing file: {error}',
    },
    'EXPORT_NO_ROWS': {
        "es": 'No hay filas de datos en el archivo; guarde el archivo o verifique que estén en la primera hoja',
        "zh": '文件中没有数据行；请保存文件或确认在第一张工作表',
        "en": 'No data rows in file; save the file or verify on the first sheet',
    },
    'EXPORT_DUPLICATE_PAIR': {
        "es": 'Hay pares duplicados (Código, marca) en el archivo, elimine duplicados primero',
        "zh": '文件中存在重复的 (编码, 品牌) 对，请先删除重复',
        "en": 'Duplicate (Code, brand) pairs in file, remove duplicates first',
    },
    'EXPORT_MASS_DEACTIVATION': {
        "es": 'Importación rechazada: intenta desactivar {count} de {total} productos activos (más del 50%). Revise la columna Activo.',
        "zh": '导入被拒绝：本次将停用 {count} / {total} 个在售商品，超过 50%。请检查 Activo 列。',
        "en": 'Import rejected: {count} of {total} active products would be deactivated (over 50%). Check the Activo column.',
    },
    'PART_STOCK_RANGE_INVALID': {
        "es": 'El stock máximo no puede ser menor que el punto de reposición',
        "zh": '最大库存不能小于补货线',
        "en": 'Max stock cannot be lower than the reorder point',
    },
    'EXPORT_DB_NOT_FOUND': {
        "es": 'Archivo de base de datos no encontrado',
        "zh": '数据库文件不存在',
        "en": 'Database file not found',
    },
    'BACKUP_FAILED': {
        "es": 'Respaldo fallido, verifique que el archivo de base de datos exista',
        "zh": '备份失败，请检查数据库文件是否存在',
        "en": 'Backup failed, verify the database file exists',
    },
    'BACKUP_LIST_FAILED': {
        "es": 'Error al leer lista de respaldos: {error}',
        "zh": '读取备份列表失败: {error}',
        "en": 'Error reading backup list: {error}',
    },
    'BACKUP_BAD_FILENAME': {
        "es": 'Nombre de archivo inválido',
        "zh": '文件名无效',
        "en": 'Invalid filename',
    },
    'BACKUP_NOT_FOUND': {
        "es": 'Archivo de respaldo no encontrado',
        "zh": '备份文件不存在',
        "en": 'Backup file not found',
    },
    'EXPENSE_NOT_FOUND': {
        "es": 'Registro de gasto no encontrado',
        "zh": '开支记录不存在',
        "en": 'Expense record not found',
    },
    'EXPENSE_ALREADY_VOIDED': {
        "es": 'Este gasto ya está anulado',
        "zh": '该开支已作废',
        "en": 'This expense is already voided',
    },
    'CLIENT_PHONE_FORMAT': {
        "es": 'Formato de teléfono inválido: solo dígitos, + y guiones, longitud 8-15',
        "zh": '电话格式无效：只能是数字、+ 和连字符，长度 8-15',
        "en": 'Invalid phone format: digits, + and hyphens only, length 8-15',
    },
    'CLIENT_RIF_FORMAT': {
        "es": 'Formato de RIF inválido: debe comenzar con V/E/J/G, seguido de 8-9 dígitos, guiones opcionales',
        "zh": 'RIF 格式无效：必须以 V/E/J/G 开头，后跟 8-9 位数字，连字符可选',
        "en": 'Invalid RIF format: must start with V/E/J/G, followed by 8-9 digits, hyphens optional',
    },
    'CLIENT_TAX_AGENT_INVALID': {
        "es": 'Condición fiscal inválida. Use NONE, SPE, STATE o PRECIOUS_METALS.',
        "zh": '客户税务身份无效：请使用 NONE、SPE、STATE 或 PRECIOUS_METALS。',
        "en": 'Invalid tax status. Use NONE, SPE, STATE or PRECIOUS_METALS.',
    },
    'CLIENT_REPAY_EXCEEDED': {
        "es": 'El monto (${amount}) no puede exceder la deuda actual (${debt})',
        "zh": '金额 (${amount}) 不能超过当前欠款 (${debt})',
        "en": 'Amount (${amount}) cannot exceed current debt (${debt})',
    },
    'CLIENT_REPAY_FAILED': {
        "es": 'Reembolso fallido: cliente no existe o la deuda cambió, actualice e intente',
        "zh": '还款失败：客户不存在或欠款已变更，请刷新后重试',
        "en": 'Repayment failed: client does not exist or debt changed, refresh and retry',
    },
    'PRODUCT_CODE_BRAND_EXISTS': {
        "es": 'Ya existe un producto con código {code} + marca {brand}, edítelo directamente',
        "zh": '编码 {code} + 品牌 {brand} 的商品已存在，请直接编辑',
        "en": 'Product code {code} + brand {brand} already exists, edit it directly',
    },
    'PO_CODE_BRAND_CONFLICT': {
        "es": 'El Código {code} ya existe con otra marca ({existing}), la marca de esta orden es {brand}; confirme la marca antes de recibir o cree el producto manualmente',
        "zh": '编码 {code} 已存在其他品牌 ({existing})，本单品牌为 {brand}；请确认品牌后再收货，或先手工建商品',
        "en": "Code {code} already exists with another brand ({existing}), this order's brand is {brand}; confirm the brand before receiving or create the product manually",
    },
    'PART_FILE_UNSUPPORTED': {
        "es": 'Formato de archivo no soportado: {filename}',
        "zh": '不支持的文件格式: {filename}',
        "en": 'Unsupported file format: {filename}',
    },
    'PART_SAVE_FAILED': {
        "es": 'Error al guardar: faltan datos o formato incorrecto. Verifique los campos obligatorios',
        "zh": '保存失败: 缺少数据或格式错误。请检查必填字段',
        "en": 'Save failed: missing data or invalid format. Check required fields',
    },
    'PART_UPDATE_FAILED': {
        "es": 'Error al actualizar: faltan datos o formato incorrecto',
        "zh": '更新失败: 缺少数据或格式错误',
        "en": 'Update failed: missing data or invalid format',
    },
    'PART_AUDIT_QTY_NEGATIVE': {
        "es": 'La cantidad física del producto ID {part_id} no puede ser negativa',
        "zh": '商品 ID {part_id} 的实物数量不能为负数',
        "en": 'Physical quantity of product ID {part_id} cannot be negative',
    },
    'PART_STOCKIN_EMPTY': {
        "es": 'La lista de ingreso no puede estar vacía',
        "zh": '入库列表不能为空',
        "en": 'Stock-in list cannot be empty',
    },
    'PART_STOCKIN_NOT_FOUND': {
        "es": 'Producto ID {part_id} no existe',
        "zh": '商品 ID {part_id} 不存在',
        "en": 'Product ID {part_id} does not exist',
    },
    'PART_UPDATE_CONFLICT': {
        "es": 'Conflicto al actualizar {name}, reintente',
        "zh": '更新 {name} 冲突，请重试',
        "en": 'Conflict updating {name}, please retry',
    },
    'PART_STOCKIN_FAILED': {
        "es": 'Ingreso fallido, revertido de forma segura',
        "zh": '入库失败，已安全回滚',
        "en": 'Stock-in failed, safely rolled back',
    },
    'SETTINGS_CLEANUP_FAILED': {
        "es": 'Limpieza de base de datos fallida: {error}',
        "zh": '清理数据库失败: {error}',
        "en": 'Database cleanup failed: {error}',
    },
    'FX_RATE_UNAVAILABLE': {
        "es": 'Tasa de cambio no disponible, no se puede liquidar en bolívares',
        "zh": '汇率不可用，无法结算为玻利瓦尔',
        "en": 'Exchange rate unavailable, cannot settle in bolivars',
    },
    'FX_UNSUPPORTED_CURRENCY': {
        "es": 'Moneda no soportada: {currency}',
        "zh": '不支持的货币: {currency}',
        "en": 'Unsupported currency: {currency}',
    },
    'POS_DEBT_CLIENT_MISSING': {
        "es": 'Cliente a crédito no existe: {client_name}, cree el perfil primero',
        "zh": '挂账客户不存在: {client_name}，请先在客户档案中建档',
        "en": 'Credit client does not exist: {client_name}, create the profile first',
    },
    'POS_DETAL_PAYMENT_REQUIRED': {
        "es": 'Detal solo acepta ventas pagadas: complete el cobro o registre esta venta en Mayor',
        "zh": 'Detal 只接受已结清销售：请完成收款，或改到 Mayor 开单',
        "en": 'Detal only accepts paid sales: complete the payment or register this sale in Mayor',
    },
    'POS_MAYOR_TERMS_REQUIRED': {
        "es": 'Mayor requiere un plazo de crédito para el cliente: {client_name}',
        "zh": 'Mayor 赊账必须为客户设置账期: {client_name}',
        "en": 'Mayor credit requires payment terms for the client: {client_name}',
    },
    'POS_CREDIT_LIMIT_EXCEEDED': {
        "es": 'Límite de crédito excedido\nDeuda actual ${debt:.2f} · Este pedido ${total_usd:.2f} · Límite ${credit_limit:.2f}',
        "zh": '超出客户信用额度\n当前欠款 ${debt:.2f} · 本次 ${total_usd:.2f} · 上限 ${credit_limit:.2f}',
        "en": 'Credit limit exceeded\nCurrent debt ${debt:.2f} · This order ${total_usd:.2f} · Limit ${credit_limit:.2f}',
    },
    'DEVICE_NOT_BOUND': {
        "es": 'Este equipo aún no tiene una caja asignada. Elija el número de caja para empezar.',
        "zh": '本机还没有分配收银台，请选择一个收银台编号后开始。',
        "en": 'This device has no register assigned yet. Choose a register number to start.',
    },
    'DEVICE_DISABLED': {
        "es": 'Este equipo está deshabilitado. Pida al administrador que lo reactive o lo vuelva a vincular.',
        "zh": '本机已被停用，请管理员重新启用或重新绑定。',
        "en": 'This device is disabled. Ask the administrator to enable or rebind it.',
    },
    'DEVICE_UNKNOWN': {
        "es": 'Equipo no registrado. Cierre y vuelva a abrir NOVA POS para registrarlo.',
        "zh": '本机尚未注册，请关闭并重新打开 NOVA POS 完成注册。',
        "en": 'Device not registered. Close and reopen NOVA POS to register it.',
    },
    'DEVICE_FINGERPRINT_MISMATCH': {
        "es": 'La identidad de este equipo no coincide con la registrada. Vuelva a registrarlo.',
        "zh": '本机身份与登记信息不一致，请重新注册。',
        "en": 'This device identity does not match the registered one. Register it again.',
    },
    'DEVICE_REGISTER_TAKEN': {
        "es": 'La caja {register_code} ya está en uso por {hostname} ({device_id}). Elija otro número.',
        "zh": '收银台 {register_code} 已被 {hostname}（{device_id}）占用，请换一个号。',
        "en": 'Register {register_code} is already used by {hostname} ({device_id}). Choose another number.',
    },
    'DEVICE_REGISTER_REQUIRED': {
        "es": 'Indique el número de caja (ej. caja1).',
        "zh": '请输入收银台编号（例如 caja1）。',
        "en": 'Enter the register number (e.g. caja1).',
    },
    'DEVICE_CLAIM_NOT_PENDING': {
        "es": 'Este equipo ya está vinculado o no se puede reclamar desde el POS.',
        "zh": '本机已绑定，或当前状态不能从收银台领取。',
        "en": 'This device is already bound or cannot be claimed from the POS.',
    },
    'DEVICE_CLAIM_WRONG_DEVICE': {
        "es": 'Solo puede configurar el equipo desde el que está operando.',
        "zh": '只能在当前操作的这台设备上完成配置。',
        "en": 'You can only configure the device you are currently using.',
    },
    'DEVICE_TRANSFER_SAME': {
        "es": 'El equipo de origen y el de destino no pueden ser el mismo.',
        "zh": '旧设备和新设备不能是同一台。',
        "en": 'The source and target device cannot be the same.',
    },
    'DEVICE_TRANSFER_SOURCE_NOT_BOUND': {
        "es": 'El equipo anterior ya no tiene una caja vinculada.',
        "zh": '旧设备当前没有绑定收银台。',
        "en": 'The previous device no longer has a register bound.',
    },
    'DEVICE_TRANSFER_TARGET_NOT_PENDING': {
        "es": 'El equipo nuevo ya está vinculado o no está pendiente.',
        "zh": '新设备已绑定，或当前不是待分配状态。',
        "en": 'The new device is already bound or is not pending.',
    },
    'DEVICE_TRANSFER_NOT_FOUND': {
        "es": 'No se encontró uno de los equipos. Actualice la lista e intente de nuevo.',
        "zh": '找不到其中一台设备，请刷新列表后重试。',
        "en": 'One of the devices was not found. Refresh the list and try again.',
    },
    'DEVICE_RECOVERY_NOT_PENDING': {
        "es": 'Este equipo ya está vinculado; no necesita recuperar una caja.',
        "zh": '本机已经绑定，不需要恢复收银台。',
        "en": 'This device is already bound; it does not need to recover a register.',
    },
    'DEVICE_RECOVERY_NOT_BOUND': {
        "es": 'La caja indicada ya no está vinculada a otro equipo. Elija una caja libre.',
        "zh": '该收银台当前没有绑定到其它设备，请直接选择一个空闲编号。',
        "en": 'The selected register is no longer bound to another device. Choose a free register.',
    },
    'DEVICE_RECOVERY_NOT_REQUESTED': {
        "es": 'Este equipo no tiene una solicitud de recuperación pendiente.',
        "zh": '这台设备没有待处理的恢复申请。',
        "en": 'This device has no pending recovery request.',
    },
    'BACKUP_PGDUMP_FAILED': {
        "es": 'Respaldo fallido, verifique que pg_dump esté disponible',
        "zh": '备份失败，请检查 pg_dump 是否可用',
        "en": 'Backup failed, verify pg_dump is available',
    },
    'BACKUP_FILE_NOT_CREATED': {
        "es": 'El archivo de respaldo no fue generado',
        "zh": '备份文件未生成',
        "en": 'Backup file was not generated',
    },
    'BACKUP_CREATE_FAILED': {
        "es": 'Fallo al crear el respaldo',
        "zh": '创建备份失败',
        "en": 'Failed to create backup',
    },
    'BACKUP_INVALID_FILENAME': {
        "es": 'Nombre de archivo inválido',
        "zh": '文件名无效',
        "en": 'Invalid file name',
    },
    'BACKUP_NOT_FOUND': {
        "es": 'Respaldo no encontrado',
        "zh": '未找到备份',
        "en": 'Backup not found',
    },
    'BACKUP_ONLY_SQL': {
        "es": 'Solo se permiten archivos .sql',
        "zh": '仅允许 .sql 文件',
        "en": 'Only .sql files are allowed',
    },
    'PAYMENT_INTERNAL_ERROR': {
        "es": 'Error interno al procesar el pago',
        "zh": '处理付款时发生内部错误',
        "en": 'Internal error processing payment',
    },
    'REFUND_INTERNAL_ERROR': {
        "es": 'Error interno al procesar el reembolso',
        "zh": '处理退款时发生内部错误',
        "en": 'Internal error processing refund',
    },
    'USER_NOT_FOUND': {
        "es": 'Usuario no encontrado',
        "zh": '用户不存在',
        "en": 'User not found',
    },
    'CURRENT_PASSWORD_WRONG': {
        "es": 'Contraseña actual incorrecta',
        "zh": '当前密码错误',
        "en": 'Current password is incorrect',
    },
    'PASSWORD_TOO_SHORT': {
        "es": 'La nueva contraseña debe tener al menos 8 caracteres',
        "zh": '新密码至少需要 8 个字符',
        "en": 'New password must be at least 8 characters',
    },
    'QUOTATION_NOT_FOUND': {
        "es": 'Cotización no encontrada',
        "zh": '报价不存在',
        "en": 'Quotation not found',
    },
    'PDF_NOT_READY': {
        "es": 'El PDF aún no se ha generado',
        "zh": 'PDF 尚未生成',
        "en": 'PDF not generated yet',
    },
    'PART_FIELD_INVALID': {
        "es": "Valor inválido en '{field}': {value}",
        "zh": "字段 '{field}' 的值无效：{value}",
        "en": "Invalid value for '{field}': {value}",
    },
    'IMAGE_FILES_REQUIRED': {
        "es": 'No se proporcionaron archivos de imagen válidos',
        "zh": '未提供有效的图片文件',
        "en": 'No valid image files provided',
    },
    'PRINT_FAILED': {
        "es": 'Error de impresión: {error}',
        "zh": '打印失败：{error}',
        "en": 'Print failed: {error}',
    },
    'MAINTENANCE_MODE': {
        "es": 'Sistema en mantenimiento. Por favor espere.',
        "zh": '系统维护中，请稍候。',
        "en": 'System under maintenance. Please wait.',
    },
    'REPAYMENT_AMOUNT_POSITIVE': {
        "es": 'El monto a pagar debe ser mayor que 0',
        "zh": '还款金额必须大于 0',
        "en": 'Payment amount must be greater than 0',
    },
    'PAYMENT_MISMATCH': {
        "es": 'Error de cuadre: el total de los pagos (${paid:.2f}) no coincide con el total de la factura (${total:.2f})',
        "zh": '对账错误：付款总额 (${paid:.2f}) 与发票总额 (${total:.2f}) 不一致',
        "en": 'Reconciliation error: total payments (${paid:.2f}) do not match invoice total (${total:.2f})',
    },
    'PAGO_MOVIL_REFERENCE_REQUIRED': {
        "es": 'Indique el número de referencia de Pago Móvil.',
        "zh": '请填写 Pago Móvil 参考号。',
        "en": 'Enter the Pago Móvil reference number.',
    },
    'PAGO_MOVIL_REFERENCE_INVALID': {
        "es": 'La referencia de Pago Móvil debe tener entre 4 y 24 caracteres alfanuméricos.',
        "zh": 'Pago Móvil 参考号应为 4–24 位字母或数字。',
        "en": 'Pago Móvil reference must be 4 to 24 alphanumeric characters.',
    },
    'PAGO_MOVIL_REFERENCE_DUPLICATE': {
        "es": 'Referencia de Pago Móvil ya usada en el pedido {order_no}.',
        "zh": '该 Pago Móvil 参考号已用于订单 {order_no}。',
        "en": 'Pago Móvil reference already used in order {order_no}.',
    },
    'PAGO_MOVIL_VERIFICATION_REQUIRED': {
        "es": 'Confirme la verificación manual de Pago Móvil antes de cobrar.',
        "zh": '收款前请先确认已人工核验 Pago Móvil。',
        "en": 'Confirm manual Pago Móvil verification before charging.',
    },
    'PAYMENT_CHANNEL_NAME_REQUIRED': {
        "es": 'Indique el nombre del método de pago.',
        "zh": '请填写支付渠道名称。',
        "en": 'Enter the payment method name.',
    },
    'PAYMENT_CHANNEL_NAME_TOO_LONG': {
        "es": 'El nombre del método de pago no puede superar 40 caracteres.',
        "zh": '支付渠道名称不能超过 40 个字符。',
        "en": 'Payment method name cannot exceed 40 characters.',
    },
    'PAYMENT_CHANNEL_NAME_EXISTS': {
        "es": 'Ya existe un método de pago con el nombre {name}.',
        "zh": '已存在名为 {name} 的支付渠道。',
        "en": 'A payment method named {name} already exists.',
    },
    'PAYMENT_CHANNEL_CURRENCY_UNSUPPORTED': {
        "es": 'Por ahora los canales personalizados solo operan en bolívares (Bs).',
        "zh": '自定义渠道目前仅支持玻利瓦尔（Bs）。',
        "en": 'Custom channels currently support bolívares (Bs) only.',
    },
    'PAYMENT_CHANNEL_NOT_FOUND': {
        "es": 'El método de pago seleccionado no existe. Actualice la lista e intente de nuevo.',
        "zh": '所选支付渠道不存在，请刷新列表后重试。',
        "en": 'The selected payment method does not exist. Refresh the list and try again.',
    },
    'PAYMENT_CHANNEL_REFERENCE_REQUIRED': {
        "es": 'Indique la referencia para el canal seleccionado.',
        "zh": '请填写所选渠道的参考号。',
        "en": 'Enter the reference for the selected channel.',
    },
    'PURCHASE_PRICE_ANOMALY': {
        "es": 'Hay precios de compra fuera del rango normal ({count}). Confirme para continuar.',
        "zh": '检测到 {count} 条采购价异常，请确认后继续。',
        "en": 'Purchase prices outside the normal range ({count}). Confirm to continue.',
    },
    'PURCHASE_PRICE_REQUIRES_ADMIN': {
        "es": 'Precio de compra fuera del límite permitido. Se requiere contraseña de administrador.',
        "zh": '采购价超出允许范围，需要管理员密码授权。',
        "en": 'Purchase price exceeds the allowed range. Administrator password required.',
    },
    'POS_REFUND_REQUIRES_ADMIN': {
        "es": 'Toda devolución requiere la contraseña de un administrador o gerente.',
        "zh": '所有退单都需要管理员或店长密码授权。',
        "en": 'Every refund requires an administrator or manager password.',
    },
    'POS_BELOW_COST_REQUIRES_APPROVAL': {
        "es": 'Hay productos vendidos por debajo del costo. Se requiere autorización de un gerente o administrador.',
        "zh": '存在低于成本价的商品，需要店长或管理员授权。',
        "en": 'Some items are below cost. Manager or administrator approval is required.',
    },
    'POS_APPROVAL_INVALID': {
        "es": 'Contraseña de autorización inválida o el usuario no puede autorizar esta operación.',
        "zh": '授权密码错误，或该用户无权批准此操作。',
        "en": 'Invalid approval password, or this user cannot approve the operation.',
    },
    # ── 打印格式模板：组合 / 版本 / 草稿不存在 ──
    'PT_COMBO_NOT_FOUND': {
        "es": 'La combinación de plantilla no existe: {doc_type} / {paper} / {renderer}',
        "zh": '模板组合不存在：{doc_type} / {paper} / {renderer}',
        "en": 'Template combination does not exist: {doc_type} / {paper} / {renderer}',
    },
    'PT_VERSION_NOT_FOUND': {
        "es": 'La versión de plantilla no existe: {doc_type} / {paper} / {renderer} v{version}',
        "zh": '模板版本不存在：{doc_type} / {paper} / {renderer} v{version}',
        "en": 'Template version does not exist: {doc_type} / {paper} / {renderer} v{version}',
    },
    'PT_DRAFT_NOT_FOUND': {
        "es": 'El borrador no existe: {doc_type} / {paper} / {renderer} v{version}',
        "zh": '草稿版本不存在：{doc_type} / {paper} / {renderer} v{version}',
        "en": 'Draft version does not exist: {doc_type} / {paper} / {renderer} v{version}',
    },
    'PT_SAMPLE_UNSUPPORTED': {
        "es": 'Documento sin muestra PDF',
        "zh": '该单据没有 PDF 样张',
        "en": 'No PDF sample available for this document',
    },
    # ── 打印格式模板：明细列校验 ──
    'PT_COLUMNS_INVALID': {
        "es": 'columns debe ser una lista',
        "zh": 'columns 必须是数组',
        "en": 'columns must be an array',
    },
    'PT_COLUMNS_ENTRY_INVALID': {
        "es": 'La columna {index} debe ser un objeto',
        "zh": '第 {index} 列必须是对象',
        "en": 'Column {index} must be an object',
    },
    'PT_COLUMNS_UNKNOWN': {
        "es": 'Clave de columna no válida en la columna {index}: {field}',
        "zh": '第 {index} 列 key 无效：{field}',
        "en": 'Invalid column key in column {index}: {field}',
    },
    'PT_COLUMNS_DUPLICATE': {
        "es": 'Columna duplicada: {field}',
        "zh": '列重复：{field}',
        "en": 'Duplicate column: {field}',
    },
    'PT_COLUMNS_FIELD_UNKNOWN': {
        "es": 'La columna {field} contiene campos desconocidos: {fields}',
        "zh": '列 {field} 含未知字段：{fields}',
        "en": 'Column {field} has unknown fields: {fields}',
    },
    'PT_COLUMNS_VISIBLE_BOOL': {
        "es": 'El campo visible de la columna {field} debe ser booleano',
        "zh": '列 {field} 的 visible 必须是布尔值',
        "en": 'The visible field for column {field} must be a boolean',
    },
    'PT_COLUMNS_WIDTH_INT': {
        "es": 'El ancho de la columna {field} debe ser un número entero',
        "zh": '列 {field} 的 width 必须是整数',
        "en": 'The width for column {field} must be an integer',
    },
    'PT_COLUMNS_WIDTH_RANGE': {
        "es": 'El ancho de la columna {field} debe estar entre 0 y 60',
        "zh": '列 {field} 的 width 须在 0–60 之间',
        "en": 'The width for column {field} must be between 0 and 60',
    },
    'PT_COLUMNS_ALIGN_ENUM': {
        "es": 'La alineación de la columna {field} debe ser una de: {choices}',
        "zh": '列 {field} 的 align 只能是 {choices}',
        "en": 'The alignment for column {field} must be one of: {choices}',
    },
    'PT_COLUMNS_LABEL_TEXT': {
        "es": 'La etiqueta de la columna {field} debe ser texto',
        "zh": '列 {field} 的 label 必须是文本',
        "en": 'The label for column {field} must be text',
    },
    'PT_COLUMNS_LABEL_MAX': {
        "es": 'La etiqueta de la columna {field} debe tener como máximo {max} caracteres',
        "zh": '列 {field} 的 label 最长 {max} 个字符',
        "en": 'The label for column {field} must be at most {max} characters',
    },
    # ── 打印格式模板：区块选项校验 ──
    'PT_OPTION_BOOL': {
        "es": '{label} debe ser booleano',
        "zh": '{label} 必须是布尔值',
        "en": '{label} must be a boolean',
    },
    'PT_OPTION_INT': {
        "es": '{label} debe ser un número entero',
        "zh": '{label} 必须是整数',
        "en": '{label} must be an integer',
    },
    'PT_OPTION_RANGE': {
        "es": '{label} debe estar entre {min} y {max}',
        "zh": '{label} 须在 {min}–{max} 之间',
        "en": '{label} must be between {min} and {max}',
    },
    'PT_OPTION_NUMBER': {
        "es": '{label} debe ser un número',
        "zh": '{label} 必须是数字',
        "en": '{label} must be a number',
    },
    'PT_OPTION_TEXT': {
        "es": '{label} debe ser texto',
        "zh": '{label} 必须是文本',
        "en": '{label} must be text',
    },
    'PT_OPTION_TOO_LONG': {
        "es": '{label} debe tener como máximo {max} caracteres',
        "zh": '{label} 最长 {max} 个字符',
        "en": '{label} must be at most {max} characters',
    },
    'PT_OPTION_COLOR_TYPE': {
        "es": '{label} debe ser un color',
        "zh": '{label} 必须是颜色值',
        "en": '{label} must be a color value',
    },
    'PT_OPTION_COLOR_FORMAT': {
        "es": '{label} debe ser #RRGGBB o quedar vacío',
        "zh": '{label} 须为 #RRGGBB 或留空',
        "en": '{label} must be #RRGGBB or empty',
    },
    'PT_OPTION_ENUM': {
        "es": '{label} debe ser una de: {choices}',
        "zh": '{label} 只能是 {choices}',
        "en": '{label} must be one of: {choices}',
    },
    'PT_OPTION_SPEC': {
        "es": 'Definición de opción no válida para {label}',
        "zh": '{label} 的选项定义无效',
        "en": 'Invalid option definition for {label}',
    },
    'PT_BLOCK_OPTIONS_NOT_OBJECT': {
        "es": 'Las opciones del bloque {block} deben ser un objeto',
        "zh": '区块 {block} 的 options 必须是对象',
        "en": 'Options for block {block} must be an object',
    },
    'PT_OPTION_UNKNOWN': {
        "es": 'El bloque {block} contiene opciones desconocidas: {options}',
        "zh": '区块 {block} 含未知选项：{options}',
        "en": 'Block {block} has unknown options: {options}',
    },
    # ── 打印格式模板：标签尺寸 / 版式 / 位置 / 全局设置 ──
    'PT_PAPER_SIZE_INVALID_OBJECT': {
        "es": 'paper_size debe ser {{width_mm, height_mm}}',
        "zh": 'paper_size 必须是 {{width_mm, height_mm}}',
        "en": 'paper_size must be {{width_mm, height_mm}}',
    },
    'PT_PAPER_SIZE_NUMBER': {
        "es": 'paper_size.{field} debe ser un número (mm)',
        "zh": 'paper_size.{field} 必须是数字（毫米）',
        "en": 'paper_size.{field} must be a number (mm)',
    },
    'PT_PAPER_SIZE_RANGE': {
        "es": 'El campo {field} de la etiqueta debe estar entre {min} y {max} mm',
        "zh": '标签 {field} 须在 {min}–{max} mm 之间',
        "en": 'Label {field} must be between {min} and {max} mm',
    },
    'PT_LAYOUT_INVALID': {
        "es": 'layout debe ser un objeto',
        "zh": 'layout 必须是对象',
        "en": 'layout must be an object',
    },
    'PT_LAYOUT_UNKNOWN': {
        "es": 'layout contiene opciones desconocidas: {options}',
        "zh": 'layout 含未知选项：{options}',
        "en": 'layout has unknown options: {options}',
    },
    'PT_POSITIONS_INVALID': {
        "es": 'positions debe ser un objeto',
        "zh": 'positions 必须是对象',
        "en": 'positions must be an object',
    },
    'PT_POSITION_UNKNOWN_BLOCK': {
        "es": 'positions contiene un bloque no admitido: {block}',
        "zh": 'positions 含不支持的区块：{block}',
        "en": 'positions contains an unsupported block: {block}',
    },
    'PT_POSITION_INVALID': {
        "es": 'La posición del bloque {block} debe ser un objeto',
        "zh": '区块 {block} 的位置必须是对象',
        "en": 'Position for block {block} must be an object',
    },
    'PT_POSITION_FIELD_UNKNOWN': {
        "es": 'La posición del bloque {block} contiene campos no admitidos: {fields}',
        "zh": '区块 {block} 的位置不支持：{fields}',
        "en": 'Position for block {block} has unsupported fields: {fields}',
    },
    'PT_SETTINGS_INVALID': {
        "es": 'settings debe ser un objeto',
        "zh": 'settings 必须是对象',
        "en": 'settings must be an object',
    },
    'PT_SETTINGS_UNKNOWN': {
        "es": 'settings contiene opciones desconocidas: {options}',
        "zh": 'settings 含未知选项：{options}',
        "en": 'settings has unknown options: {options}',
    },
    # ── 打印格式模板：整体 body 校验 ──
    'PT_BODY_NOT_OBJECT': {
        "es": 'El body de la plantilla debe ser un objeto JSON',
        "zh": '模板 body 必须是 JSON 对象',
        "en": 'Template body must be a JSON object',
    },
    'PT_SCHEMA_UNSUPPORTED': {
        "es": 'Esquema de plantilla no admitido: {schema} (actual {current})',
        "zh": '不支持的模板 schema：{schema}（当前 {current}）',
        "en": 'Unsupported template schema: {schema} (current {current})',
    },
    'PT_BLOCKS_NOT_LIST': {
        "es": 'blocks debe ser una lista',
        "zh": 'blocks 必须是数组',
        "en": 'blocks must be an array',
    },
    'PT_BLOCK_NOT_OBJECT': {
        "es": 'El bloque {index} debe ser un objeto',
        "zh": '第 {index} 个区块必须是对象',
        "en": 'Block {index} must be an object',
    },
    'PT_BLOCK_UNKNOWN': {
        "es": 'Tipo de bloque no válido en el bloque {index}: {block}',
        "zh": '第 {index} 个区块类型无效：{block}',
        "en": 'Invalid block type in block {index}: {block}',
    },
    'PT_BLOCK_DUPLICATE': {
        "es": 'Bloque duplicado: {block}',
        "zh": '区块重复：{block}',
        "en": 'Duplicate block: {block}',
    },
    'PT_BLOCK_ENABLED_BOOL': {
        "es": 'El campo enabled del bloque {block} debe ser booleano',
        "zh": '区块 {block} 的 enabled 必须是布尔值',
        "en": 'The enabled field for block {block} must be a boolean',
    },
    'PT_PACKAGE_FORMAT_INVALID': {
        "es": 'Formato de paquete de plantillas no reconocido',
        "zh": '无法识别的打印格式模板包',
        "en": 'Unrecognized print template package format',
    },
    'PT_PACKAGE_VERSION_UNSUPPORTED': {
        "es": 'Versión de paquete no compatible: {version}',
        "zh": '模板包版本不受支持：{version}',
        "en": 'Unsupported package version: {version}',
    },
    'PT_PACKAGE_TEMPLATES_INVALID': {
        "es": 'El paquete debe incluir una lista de plantillas (templates)',
        "zh": '模板包缺少模板列表（templates）',
        "en": 'The package must include a templates list',
    },
    'PT_PACKAGE_TOO_LARGE': {
        "es": 'El paquete supera el límite de {limit} plantillas',
        "zh": '模板包超过上限（最多 {limit} 个模板）',
        "en": 'The package exceeds the limit of {limit} templates',
    },
    'PT_PACKAGE_ITEM_INVALID': {
        "es": 'Plantilla {index} ({doc_type}/{paper}/{renderer}) no válida: {reason}',
        "zh": '第 {index} 个模板（{doc_type}/{paper}/{renderer}）无效：{reason}',
        "en": 'Template {index} ({doc_type}/{paper}/{renderer}) is invalid: {reason}',
    },
    'PT_PACKAGE_ITEM_INVALID_OBJECT': {
        "es": 'la entrada debe ser un objeto',
        "zh": '条目必须是对象',
        "en": 'the entry must be an object',
    },
    'PT_PACKAGE_COMBO_INVALID': {
        "es": 'combinación de documento, papel y motor no válida',
        "zh": '单据、纸张或打印方式组合无效',
        "en": 'invalid document, paper or print engine combination',
    },
    'PT_PACKAGE_STATUS_INVALID': {
        "es": 'estado no válido: {status}',
        "zh": '状态无效：{status}',
        "en": 'invalid status: {status}',
    },
    'PT_PACKAGE_BODY_INVALID': {
        "es": 'falta el cuerpo de la plantilla (body)',
        "zh": '缺少模板内容（body）',
        "en": 'missing template body',
    },
    'PT_PACKAGE_ITEM_DUPLICATE': {
        "es": 'Plantilla duplicada en el paquete: {doc_type}/{paper}/{renderer} ({status})',
        "zh": '模板包中存在重复模板：{doc_type}/{paper}/{renderer}（{status}）',
        "en": 'Duplicate template in package: {doc_type}/{paper}/{renderer} ({status})',
    },
    'PT_ORIENTATION_INVALID': {
        "es": 'Orientación de página no válida: {value}',
        "zh": '页面方向无效：{value}',
        "en": 'Invalid page orientation: {value}',
    },
    'PT_ORIENTATION_NOT_ALLOWED': {
        "es": 'Este tipo de papel no admite cambio de orientación',
        "zh": '该纸张类型不支持切换方向',
        "en": 'This paper type does not support changing orientation',
    },
    'PT_PAPER_SIZE_NOT_ALLOWED': {
        "es": 'Solo las plantillas de etiqueta pueden definir paper_size',
        "zh": '只有标签（label）模板可以设置 paper_size',
        "en": 'Only label templates can set paper_size',
    },
    'PT_LAYOUT_NOT_ALLOWED': {
        "es": 'Solo las plantillas de etiqueta pueden definir layout',
        "zh": '只有标签（label）模板可以设置 layout',
        "en": 'Only label templates can set layout',
    },
    'PT_POSITIONS_NOT_ALLOWED': {
        "es": 'Solo las plantillas A4 y de etiqueta pueden definir positions',
        "zh": '只有 A4 与标签模板可以设置 positions',
        "en": 'Only A4 and label templates can set positions',
    },
    'PT_ELEMENTS_NOT_ALLOWED': {
        "es": 'Los elementos libres solo están disponibles en plantillas de pedidos A4/A5/Carta',
        "zh": '自由元素仅支持订单、报价单、采购单的 A4/A5/Carta PDF 模板',
        "en": 'Free elements are only supported on A4/A5/Letter order PDF templates',
    },
    'PT_ELEMENTS_INVALID': {
        "es": 'elements debe ser una lista',
        "zh": 'elements 必须是数组',
        "en": 'elements must be an array',
    },
    'PT_ELEMENT_LIMIT': {
        "es": 'La plantilla admite como máximo {max} elementos',
        "zh": '模板最多允许 {max} 个自由元素',
        "en": 'A template can contain at most {max} free elements',
    },
    'PT_ELEMENT_NOT_OBJECT': {
        "es": 'El elemento {index} debe ser un objeto',
        "zh": '第 {index} 个元素必须是对象',
        "en": 'Element {index} must be an object',
    },
    'PT_ELEMENT_FIELD_UNKNOWN': {
        "es": 'El elemento {index} contiene campos no admitidos: {fields}',
        "zh": '第 {index} 个元素包含不支持的字段：{fields}',
        "en": 'Element {index} has unsupported fields: {fields}',
    },
    'PT_ELEMENT_ID_INVALID': {
        "es": 'El elemento {index} necesita un id válido (letras, números, - o _, máx. 40)',
        "zh": '第 {index} 个元素需要有效的 id（字母、数字、- 或 _，最多 40 位）',
        "en": 'Element {index} needs a valid id (letters, numbers, - or _, max 40)',
    },
    'PT_ELEMENT_ID_DUPLICATE': {
        "es": 'Id de elemento duplicado: {id}',
        "zh": '元素 id 重复：{id}',
        "en": 'Duplicate element id: {id}',
    },
    'PT_ELEMENT_TYPE_INVALID': {
        "es": 'Tipo de elemento no válido en el elemento {index}: {type}',
        "zh": '第 {index} 个元素类型无效：{type}',
        "en": 'Invalid element type in element {index}: {type}',
    },
    'PT_ELEMENT_FIELD_INVALID': {
        "es": 'Campo de datos no válido en el elemento {index}: {field}',
        "zh": '第 {index} 个元素的数据字段无效：{field}',
        "en": 'Invalid data field in element {index}: {field}',
    },
    'PT_ELEMENT_PARENT_INVALID': {
        "es": 'El contenedor del elemento {id} no existe o no es un grupo',
        "zh": '元素 {id} 的父容器不存在或不是分组容器',
        "en": 'Parent container for element {id} does not exist or is not a group',
    },
    'PT_ELEMENT_NESTING': {
        "es": 'El elemento {id} no admite grupos anidados ni más de un nivel',
        "zh": '元素 {id} 不支持嵌套分组容器（最多一层）',
        "en": 'Element {id} does not support nested groups (one level max)',
    },
    'PT_QR_TEXT_TOO_LONG': {
        "es": 'El texto del código QR es demasiado largo para el nivel de corrección elegido (máximo {max} bytes UTF-8)',
        "zh": '二维码内容过长，超过所选纠错级别的容量（最多 {max} 字节 UTF-8）',
        "en": 'QR text is too long for the selected error correction level (max {max} UTF-8 bytes)',
    },
}


def normalize_lang(raw: str) -> str:
    """按 Accept-Language 解析支持的语言；无法识别或为空时回退西语。

    前端会把当前界面语言放进 Accept-Language，因此西语界面仍得到西语，
    中文/英文界面会拿到对应文案。按 q 值排序，避免浏览器默认语言盖过用户选择。
    """
    if not raw:
        return DEFAULT_LANG
    candidates = []
    for index, part in enumerate(str(raw).split(",")):
        bits = [bit.strip() for bit in part.split(";") if bit.strip()]
        if not bits:
            continue
        tag = bits[0]
        q = 1.0
        for param in bits[1:]:
            if param.lower().startswith("q="):
                try:
                    q = float(param[2:])
                except ValueError:
                    q = 0.0
        if q <= 0:
            continue
        base = tag.split("-")[0].lower()
        if base in SUPPORTED_LANGS:
            candidates.append((-q, index, base))
    return min(candidates)[2] if candidates else DEFAULT_LANG


def set_lang(lang: str) -> Any:
    return _current_lang.set(lang if lang in SUPPORTED_LANGS else DEFAULT_LANG)


def get_lang() -> str:
    return _current_lang.get()


def reset_lang(token: Any) -> None:
    _current_lang.reset(token)


def t(key: str, **params: Any) -> str:
    """按当前语言返回文本。回退链：当前语言 -> DEFAULT_LANG(es) -> key 本身。"""
    entry = MESSAGES.get(key)
    if entry is None:
        return key
    lang = _current_lang.get()
    text = entry.get(lang) or entry.get(DEFAULT_LANG) or key
    try:
        return text.format(**params)
    except (KeyError, IndexError):
        return text
