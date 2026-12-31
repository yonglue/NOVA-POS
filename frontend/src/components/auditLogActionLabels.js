/** 审计日志动作代码 → 中文/西语/英语标签映射。 */
export const ACTION_LABELS = {
    DEVICE_ENROLLED: {
      zh: "设备注册",
      es: "Equipo registrado",
      en: "Device enrolled",
    },
    DEVICE_CLAIMED: {
      zh: "设备绑定收银台",
      es: "Equipo vinculado a caja",
      en: "Device claimed",
    },
    DEVICE_RELEASED: {
      zh: "设备解除绑定",
      es: "Equipo liberado",
      en: "Device released",
    },
    ACTIVATE_PAYROLL_PARAMETER: {
      zh: "启用薪资参数",
      es: "Activar parámetro de nómina",
      en: "Activate payroll parameter",
    },
    ARCHIVE_PART: {
      zh: "归档商品",
      es: "Archivar producto",
      en: "Archive product",
    },
    BACKUP_CREATE: {
      zh: "创建备份",
      es: "Crear respaldo",
      en: "Create backup",
    },
    BACKUP_RESTORE: {
      zh: "恢复备份",
      es: "Restaurar respaldo",
      en: "Restore backup",
    },
    BACKUP_RESTORE_UPLOAD: {
      zh: "上传恢复包并还原",
      es: "Restaurar desde archivo subido",
      en: "Restore from uploaded file",
    },
    BATCH_PRICE_UPDATE: {
      zh: "批量调价",
      es: "Actualización masiva de precios",
      en: "Bulk price update",
    },
    CANCEL_PURCHASE_ORDER: {
      zh: "取消采购单",
      es: "Anular orden de compra",
      en: "Cancel PO",
    },
    CLIENT_REPAYMENT: {
      zh: "客户还款销账",
      es: "Cobro de deuda",
      en: "Client Repayment",
    },
    CREATE_CLIENT: {
      zh: "新增客户档案",
      es: "Nuevo cliente",
      en: "Create Client",
    },
    CREATE_EMPLOYEE: {
      zh: "新增员工",
      es: "Crear empleado",
      en: "Create employee",
    },
    CREATE_EXPENSE: {
      zh: "新增费用",
      es: "Nuevo gasto",
      en: "Create Expense",
    },
    CREATE_PAYROLL_ADVANCE: {
      zh: "新增预支",
      es: "Crear anticipo",
      en: "Create payroll advance",
    },
    CREATE_PAYROLL_CONCEPT: {
      zh: "新增薪资概念",
      es: "Crear concepto de nómina",
      en: "Create payroll concept",
    },
    CREATE_PAYROLL_PARAMETER: {
      zh: "新增薪资参数",
      es: "Crear parámetro de nómina",
      en: "Create payroll parameter",
    },
    CREATE_PAYROLL_PERIOD: {
      zh: "新建薪资期间",
      es: "Crear período de nómina",
      en: "Create payroll period",
    },
    CREATE_PAYROLL_SETTLEMENT: {
      zh: "新建结算",
      es: "Crear liquidación",
      en: "Create settlement",
    },
    CREATE_PURCHASE_ORDER: {
      zh: "创建采购单",
      es: "Nueva orden de compra",
      en: "Create PO",
    },
    CREATE_QUOTATION: {
      zh: "创建报价单",
      es: "Crear cotización",
      en: "Create Quotation",
    },
    CREATE_STAFF: {
      zh: "👨‍💼 新增员工账号",
      es: "Nuevo empleado",
      en: "Create Staff",
    },
    DB_CLEANUP: {
      zh: "数据库清理",
      es: "Limpieza de base de datos",
      en: "Database Cleanup",
    },
    DEBT_COLLECTION: {
      zh: "客户还款销账",
      es: "Cobro de deuda",
      en: "Debt Collection",
    },
    DELETE_CLIENT: {
      zh: "删除客户档案",
      es: "Eliminar cliente",
      en: "Delete Client",
    },
    DELETE_EMPLOYEE: {
      zh: "删除员工",
      es: "Eliminar empleado",
      en: "Delete employee",
    },
    DELETE_EXPENSE: {
      zh: "删除费用",
      es: "Eliminar gasto",
      en: "Delete Expense",
    },
    DELETE_PART: {
      zh: "删除商品",
      es: "Eliminar producto",
      en: "Delete Product",
    },
    DELETE_PAYROLL_CONCEPT: {
      zh: "删除薪资概念",
      es: "Eliminar concepto de nómina",
      en: "Delete payroll concept",
    },
    DELETE_QUOTATION: {
      zh: "删除报价单",
      es: "Eliminar cotización",
      en: "Delete Quotation",
    },
    DELETE_STAFF: {
      zh: "🚫 删除员工账号",
      es: "Eliminar empleado",
      en: "Delete Staff",
    },
    EXPORT_AUDIT_LOGS: {
      zh: "导出审计日志",
      es: "Exportar registros de auditoría",
      en: "Export Audit Logs",
    },
    EXPORT_INTEGRITY_CHECK: {
      zh: "导出账实核对",
      es: "Exportar verificación de integridad",
      en: "Export Integrity Check",
    },
    EXPORT_CLIENTS: {
      zh: "导出客户",
      es: "Exportar clientes",
      en: "Export clients",
    },
    EXPORT_FINANCIAL: {
      zh: "导出财务报表",
      es: "Exportar informe financiero",
      en: "Export Financial Report",
    },
    EXPORT_LOW_STOCK: {
      zh: "导出低库存",
      es: "Exportar stock bajo",
      en: "Export low stock",
    },
    EXPORT_PARTS: {
      zh: "导出商品",
      es: "Exportar productos",
      en: "Export products",
    },
    EXPORT_REPORTS: {
      zh: "导出报表",
      es: "Exportar reportes",
      en: "Export reports",
    },
    EXPORT_TRANSACTIONS: {
      zh: "导出流水",
      es: "Exportar movimientos",
      en: "Export transactions",
    },
    FISCAL_DOCUMENT_REPRINTED: {
      zh: "补打税控票",
      es: "Reimpresión de factura fiscal",
      en: "Fiscal invoice reprinted",
    },
    FISCAL_INVOICE_FAILED: {
      zh: "税控开票失败",
      es: "Fallo al emitir factura fiscal",
      en: "Fiscal invoice failed",
    },
    FISCAL_INVOICE_ISSUED: {
      zh: "开具税控发票",
      es: "Factura fiscal emitida",
      en: "Fiscal invoice issued",
    },
    FISCAL_INVOICE_REQUESTED: {
      zh: "申请税控发票",
      es: "Solicitud de factura fiscal",
      en: "Fiscal invoice requested",
    },
    FISCAL_INVOICE_UNKNOWN: {
      zh: "税控结果未知",
      es: "Resultado fiscal desconocido",
      en: "Fiscal invoice unknown",
    },
    FISCAL_MANUAL_ENTERED: {
      zh: "人工回填税控号码",
      es: "Número fiscal registrado manualmente",
      en: "Fiscal number manually entered",
    },
    IMPORT_CLIENTS: {
      zh: "导入客户",
      es: "Importar clientes",
      en: "Import clients",
    },
    IMPORT_PARTS: {
      zh: "导入商品",
      es: "Importar productos",
      en: "Import products",
    },
    IMPORT_SUPPLIERS: {
      zh: "导入供应商",
      es: "Importar proveedores",
      en: "Import suppliers",
    },
    PAY_PAYROLL_ITEM: {
      zh: "发放薪资",
      es: "Pagar nómina del empleado",
      en: "Pay payroll item",
    },
    PAY_PAYROLL_SETTLEMENT: {
      zh: "发放结算",
      es: "Pagar liquidación",
      en: "Pay settlement",
    },
    POS_BELOW_COST_APPROVED: {
      zh: "批准低于成本销售",
      es: "Aprobar venta bajo costo",
      en: "Approve sale below cost",
    },
    POS_MANUAL_PRICE_APPROVED: {
      zh: "批准手工改价",
      es: "Aprobar precio manual",
      en: "Approve manual price",
    },
    POS_ORDER: {
      zh: "POS 销售",
      es: "Venta en POS",
      en: "POS Sale",
    },
    POS_REFUND: {
      zh: "POS 退款",
      es: "Devolución en POS",
      en: "POS Refund",
    },
    POS_REFUND_HIGH_VALUE_APPROVED: {
      zh: "批准大额退款",
      es: "Aprobar devolución de alto monto",
      en: "Approve high-value refund",
    },
    PURCHASE_PRICE_ANOMALY_APPROVED: {
      zh: "批准异常采购价",
      es: "Aprobar precio de compra atípico",
      en: "Approve abnormal purchase price",
    },
    PURCHASE_RECEIVE: {
      zh: "采购收货",
      es: "Recepción de compra",
      en: "Purchase receive",
    },
    RECEIVE_PURCHASE_ORDER: {
      zh: "采购收货入库",
      es: "Entrada de mercancía",
      en: "Receive PO",
    },
    REVERSE_PAYROLL_PAYMENT: {
      zh: "冲正薪资发放",
      es: "Reversar pago de nómina",
      en: "Reverse payroll payment",
    },
    REVERSE_PAYROLL_SETTLEMENT_PAYMENT: {
      zh: "冲正结算发放",
      es: "Reversar pago de liquidación",
      en: "Reverse settlement payment",
    },
    SHIFT_AUTO_DAILY: {
      zh: "自动开日班",
      es: "Apertura automática de caja diaria",
      en: "Automatic daily shift open",
    },
    SHIFT_AUTO_OPEN: {
      zh: "自动开班",
      es: "Apertura automática de turno",
      en: "Automatic shift open",
    },
    SHIFT_CASH_MOVEMENT: {
      zh: "现金收支",
      es: "Movimiento de efectivo",
      en: "Cash movement",
    },
    SHIFT_CLOSE: {
      zh: "交班/关账",
      es: "Cierre de turno",
      en: "Close shift",
    },
    SHIFT_HANDOVER: {
      zh: "交班结算",
      es: "Cierre de caja",
      en: "Shift Handover",
    },
    AUDIT_SPOT_CHECK: {
      zh: "审计随机抽查",
      es: "Revisión de muestra aleatoria",
      en: "Audit random spot check",
    },
    SHIFT_TAKEOVER: {
      zh: "坏机接管（分段续班）",
      es: "Traspaso de caja por cambio de equipo",
      en: "Shift takeover (new segment)",
    },
    SHIFT_FORCE_CLOSE: {
      zh: "后台强制关班（坏机截账）",
      es: "Cierre forzado de caja",
      en: "Force close shift",
    },
    SHIFT_OPEN: {
      zh: "开班",
      es: "Apertura de turno",
      en: "Open shift",
    },
    SHIFT_OPENING_FLOAT: {
      zh: "登记开班备用金",
      es: "Fondo inicial del turno",
      en: "Opening float",
    },
    STOCK_AUDIT: {
      zh: "库存盘点",
      es: "Conteo de inventario",
      en: "Stock count",
    },
    STOCK_IN: {
      zh: "商品入库",
      es: "Ingreso de inventario",
      en: "Stock In",
    },
    SUPPLIER_PAYMENT: {
      zh: "供应商付款",
      es: "Pago a proveedor",
      en: "Supplier Payment",
    },
    UPDATE_BCV: {
      zh: "更新汇率",
      es: "Actualizar tasa BCV",
      en: "Update BCV Rate",
    },
    UPDATE_CLIENT: {
      zh: "修改客户档案",
      es: "Editar cliente",
      en: "Update Client",
    },
    UPDATE_EMPLOYEE: {
      zh: "修改员工",
      es: "Actualizar empleado",
      en: "Update employee",
    },
    UPDATE_EXPENSE: {
      zh: "修改费用",
      es: "Actualizar gasto",
      en: "Update Expense",
    },
    VOID_EXPENSE: {
      zh: "作废开支",
      es: "Anular gasto",
      en: "Void expense",
    },
    VOID_CLIENT_PAYMENT: {
      zh: "作废客户回款",
      es: "Anular cobro de cliente",
      en: "Void client payment",
    },
    CREATE_SUPPLIER: {
      zh: "创建供应商",
      es: "Crear proveedor",
      en: "Create supplier",
    },
    UPDATE_SUPPLIER: {
      zh: "修改供应商",
      es: "Actualizar proveedor",
      en: "Update supplier",
    },
    DELETE_SUPPLIER: {
      zh: "删除供应商",
      es: "Eliminar proveedor",
      en: "Delete supplier",
    },
    UPDATE_PARALELO: {
      zh: "更新平行汇率",
      es: "Actualizar tasa paralela",
      en: "Update parallel rate",
    },
    UPDATE_PART: {
      zh: "修改商品",
      es: "Actualizar producto",
      en: "Update Product",
    },
    LOW_MARGIN_PRICE: {
      zh: "低毛利保存",
      es: "Guardado con margen bajo",
      en: "Low-margin save",
    },
    INITIAL_STOCK_CORRECTED: {
      zh: "修正期初库存",
      es: "Corrección de carga inicial",
      en: "Initial stock corrected",
    },
    UPDATE_PAYROLL_CONCEPT: {
      zh: "修改薪资概念",
      es: "Actualizar concepto de nómina",
      en: "Update payroll concept",
    },
    UPDATE_PAYROLL_ITEMS: {
      zh: "修改薪资明细",
      es: "Actualizar renglones de nómina",
      en: "Update payroll items",
    },
    UPDATE_QUOTATION: {
      zh: "更新报价单",
      es: "Actualizar cotización",
      en: "Update Quotation",
    },
    UPDATE_SETTINGS: {
      zh: "更新公司配置",
      es: "Actualizar configuración",
      en: "Update Settings",
    },
    UPDATE_STAFF: {
      zh: "修改员工账号",
      es: "Actualizar empleado",
      en: "Update Staff",
    },
    UPDATE_STOCK: {
      zh: "库存进出变动",
      es: "Movimiento de stock",
      en: "Stock Movement",
    },
    UPSERT_PAYROLL_PROFILE: {
      zh: "保存薪资档案",
      es: "Guardar perfil salarial",
      en: "Save payroll profile",
    },
    VOID_PAYROLL_ADVANCE: {
      zh: "作废预支",
      es: "Anular anticipo",
      en: "Void payroll advance",
    },
    VOID_PAYROLL_SETTLEMENT: {
      zh: "作废结算",
      es: "Anular liquidación",
      en: "Void settlement",
    },
    LOGIN_SUCCESS: {
      zh: "登录成功",
      es: "Inicio de sesión exitoso",
      en: "Login success",
    },
    LOGOUT: {
      zh: "退出登录",
      es: "Cierre de sesión",
      en: "Logout",
    },
    LOGIN_FAILED: {
      zh: "登录失败",
      es: "Inicio de sesión fallido",
      en: "Login failed",
    },
    LOGIN_LOCKED: {
      zh: "登录已锁定",
      es: "Inicio de sesión bloqueado",
      en: "Login locked",
    },
    LOGIN_SUPERADMIN_DENIED: {
      zh: "拒绝超级管理员非本机登录",
      es: "Inicio de sesión de superadmin rechazado",
      en: "Superadmin login denied",
    },
    RESET_ADMIN_PASSWORD: {
      zh: "重置管理员密码",
      es: "Restablecer contraseña de administrador",
      en: "Reset admin password",
    },
    CHANGE_PASSWORD: {
      zh: "修改密码",
      es: "Cambiar contraseña",
      en: "Change password",
    },
    SETUP_ADMIN: {
      zh: "初始化超级管理员",
      es: "Inicializar administrador",
      en: "Setup admin",
    },
    BACKFILL_TAX_DATA: {
      zh: "回填税务数据",
      es: "Rellenar datos fiscales",
      en: "Backfill tax data",
    },
    BIND_FISCAL_TERMINAL: {
      zh: "绑定税务终端",
      es: "Vincular terminal fiscal",
      en: "Bind fiscal terminal",
    },
    UNBIND_FISCAL_TERMINAL: {
      zh: "解绑税务终端",
      es: "Desvincular terminal fiscal",
      en: "Unbind fiscal terminal",
    },
    BULK_CREATE_PARTS: {
      zh: "批量创建商品",
      es: "Creación masiva de productos",
      en: "Bulk create products",
    },
    CREATE_PART: {
      zh: "创建商品",
      es: "Crear producto",
      en: "Create product",
    },
    DELETE_FISCAL_AGENT: {
      zh: "删除税务代理",
      es: "Eliminar agente fiscal",
      en: "Delete fiscal agent",
    },
    ROTATE_AGENT_KEY: {
      zh: "轮换代理密钥",
      es: "Rotar clave del agente",
      en: "Rotate agent key",
    },
    EXPORT_TAX_BOOK: {
      zh: "导出税务账簿",
      es: "Exportar libro fiscal",
      en: "Export tax book",
    },
    GENERATE_TAX_BOOK: {
      zh: "生成税务账簿",
      es: "Generar libro fiscal",
      en: "Generate tax book",
    },
    REISSUE_TAX_BOOK: {
      zh: "重新签发税务账簿",
      es: "Reemitir libro fiscal",
      en: "Reissue tax book",
    },
    LOCK_TAX_BOOK: {
      zh: "锁定税务账簿",
      es: "Bloquear libro fiscal",
      en: "Lock tax book",
    },
    IMPORT_WITHHOLDINGS: {
      zh: "导入预扣税",
      es: "Importar retenciones",
      en: "Import withholdings",
    },
    RECORD_WITHHOLDING: {
      zh: "登记预扣税",
      es: "Registrar retención",
      en: "Record withholding",
    },
    RECEIVE_WITHHOLDING_INTEGRATION: {
      zh: "接收预扣税集成",
      es: "Recibir integración de retenciones",
      en: "Receive withholding integration",
    },
    IMPORT_Z_REPORTS: {
      zh: "导入 Z 报表",
      es: "Importar reportes Z",
      en: "Import Z reports",
    },
    RECORD_Z_REPORT: {
      zh: "登记 Z 报表",
      es: "Registrar reporte Z",
      en: "Record Z report",
    },
    UPDATE_TAX_PROFILE: {
      zh: "更新税务资料",
      es: "Actualizar perfil fiscal",
      en: "Update tax profile",
    },
};
