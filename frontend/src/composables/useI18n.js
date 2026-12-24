// src/composables/useI18n.js
import { ref, computed, watch, shallowRef } from 'vue'

const SUPPORTED_LANGS = ["es", "zh", "en"]
const DEFAULT_LANG = "es"
const LANG_STORAGE_KEY = "tostiyk_lang"

const _normalizeLang = (lang) => {
  if (!lang) return DEFAULT_LANG
  const primary = String(lang).toLowerCase().split("-")[0]
  return SUPPORTED_LANGS.includes(primary) ? primary : DEFAULT_LANG
}

const _readSavedLang = () => {
  try {
    return _normalizeLang(localStorage.getItem(LANG_STORAGE_KEY))
  } catch {
    return DEFAULT_LANG
  }
}

const currentLang = ref(_readSavedLang())

watch(currentLang, (newLang) => {
  try {
    localStorage.setItem(LANG_STORAGE_KEY, newLang)
  } catch {
    /* 隐私模式下 localStorage 不可用，忽略 */
  }
  if (typeof document !== "undefined") {
    document.documentElement.lang = newLang
  }
})

// 启动时同步 <html lang>
if (typeof document !== "undefined") {
  document.documentElement.lang = currentLang.value
}

/**
 * 🌟 企业级翻译字典 (最终精修工业级极简版)
 */
const translations = {
  zh: {
    common: {
      save: "保存", cancel: "取消", delete: "删除", edit: "编辑",
      search: "搜索", refresh: "刷新", confirm: "确认", logout: "退出登录",
      loading: "加载中...", success: "操作成功", error: "发生错误",
      exportCsv: "导出 CSV", exportExcel: "导出 Excel", actions: "操作",
      status: "状态", all: "全部", selectAll: "全选", clearAll: "清空",
      date: "日期", time: "时间",
      themeLight: "白天", themeDark: "黑夜", themeSystem: "系统",
      backToHome: "返回主页", expand: "展开", collapse: "折叠",
      operationError: "操作拦截", operationSuccess: "操作成功",
      operationErrorTitle: "操作拦截 / 提示",
      noRif: "无 RIF",
      stockLabel: "库存",
      debtLabel: "欠款",
      initSuccess: "🎉 系统初始化成功，请使用新账号登录！",
      initFailed: "初始化失败",
      noSearchResults: '没有找到与 "{query}" 相关的商品或客户',
      mobileNoStoreName: "未设置店铺名",
      mobileNetworkError: "网络请求失败",
      mobileUnknownError: "未知错误",
      mobileCollectionSuccess: "收款成功！剩余欠款: {amount}",
      mobileCollectionFailed: "收款失败: {reason}",
      mobileQtyXPrice: "数量 × 单价",
      mobileTabAll: "全部",
      mobileTabOut: "出库",
      mobileTabIn: "入库",
      mobileStockInSuccess: "成功入库 {count} 件商品",
      mobileUncategorized: "未分类",
      mobileTxIn: "采购入库",
      mobileTxOut: "销售出库",
      mobileFiado: "挂账",
      mobilePaymentSale: "还款/销售",
    },
    scanner: {
      continuousMode: "连续扫码入库",
      scanBarcode: "扫描商品条码",
      cameraErrorTitle: "无法开启摄像头",
      cameraErrorDesc: "当前环境不支持（如非 HTTPS 或权限被拒），请使用下方的手动输入。",
      takePhotoScan: "拍照扫码",
      placeBarcodeInFrame: "将条码放入框内",
      gallery: "相册",
      torch: "手电筒",
      foundItem: "已找到：{name}",
      noMatch: "未找到匹配商品",
      multipleMatches: "匹配到多个商品，请选择",
      continueScan: "继续扫码",
      stockInSuccess: "入库成功",
      dataSynced: "数据已安全同步",
      cartTitle: "入库清单（{items} 项 / {qty} 件）",
      cartEmpty: "还没有商品，继续扫码添加",
      clearCart: "清空",
      submitting: "提交中...",
      submitCart: "提交入库（{qty} 件）",
      scanNotFound: "未找到: {code}",
      stockInFailed: "入库失败: {reason}",
      networkError: "网络异常，请重试",
      imageUnrecognized: "未能识别图片中的条码，请确保图片清晰且包含完整条码",
    },
    menu: {
      groupCore: "核心", groupWarehouse: "仓储", groupSales: "销售",
      groupSystem: "系统", groupFmcg: "零售",
      
      fmcgWallet: "找零钱包",
      dashboard: "总览",
      financial: "财务分析",
      expenses: "费用管理",
      payroll: "薪资台账",
      parts: "库存管理",
      inventoryAudit: "库存盘点",
      clients: "客户管理",
      receivables: "应收流水",
      procurement: "采购管理",
      reports: "报表中心",
      accounting: "税务账本",
      pos: "销售",
      pos_mayor: "批发",
      presupuestos: "报价单",
      fiscal: "开票",
      quotations: "报价历史",
      cashRegister: "收银结算",
      staff: "用户与权限",
      auditLogs: "操作日志",
      backup: "系统设置",
      suppliers: "供应商"
    },
    dashboard: {
      title: "NOVA POS 经营总览",
      subtitle: "多行业商品与多币种库存智能管理系统",
      bcvLabel: "当前汇率 BCV",
      assetTitle: "库存资产 (USD)",
      salesTitle: "累计销售额 (USD)",
      skuTitle: "SKU 总数",
      skuSub: "当前商品种类",
      warningTitle: "低库存预警",
      warningSub: "建议及时补货",
      navTitle: "快捷导航",
      navDesk: "开单台",
      navParts: "库存管理",
      navClients: "客户管理",
    },
    expenses: { 
      title: "费用管理",
      subtitle: "记录租金、工资、水电等日常支出。",
      addBtn: "记一笔支出",
      colDate: "日期",
      colCategory: "分类",
      colDesc: "摘要",
      colAmount: "金额",
      colAmountUsd: "折合 USD",
      colMethod: "支付方式",
      colUser: "经办人",
      empty: "暂无支出记录",
    },
    staff: {
      title: "用户账号",
      subtitle: "账号详情、角色与操作权限",
      addTitle: "新增用户",
      usernameLabel: "用户名",
      passwordLabel: "密码",
      roleLabel: "角色",
      listTitle: "已注册账号",
      colId: "ID",
      colUser: "用户名",
      colRole: "角色",
      colPermissions: "权限",
      colTime: "创建时间",
      permissionCount: "项权限",
      empty: "暂无用户账号",
      createBtn: "保存",
      permGroupPos: "开单与收银",
      permGroupInventory: "库存",
      permGroupClients: "客户与挂账",
      permGroupQuotations: "报价",
      permGroupFinancial: "财务",
      permGroupSettings: "系统配置",
    },
    inventory: {
      title: "库存管理",
      addBtn: "新增商品",
      colImage: "多图",
      colCode: "编码",
      colName: "商品名称",
      colCategory: "分类",
      colBrand: "品牌",
      colStock: "库存",
      colPriceUsd: "零售价 ($)",
      colPriceBs: "零售价 (Bs)",
      colBin: "库位",
      searchPlaceholder: "搜索编码或名称...",
      taxRate: "税率",
      tax16: "16% 标准",
      tax8: "8% 减免",
      tax0: "0% 免税",
      costPrice: "进价 ($)",
      profit: "毛利 ($)",
      profitMargin: "利润率 (%)",
      noImage: "无图片",
      detailTitle: "商品详情",
      binPlaceholder: "例如 A-1"
    },
    clients: {
      title: "客户管理",
      addBtn: "新增客户",
      colName: "客户名称",
      colType: "类型",
      colPhone: "电话",
      colAddress: "地址",
      colRif: "RIF / 证件",
      colDebt: "欠款",
      searchPlaceholder: "搜索名称或 RIF...",
      repayBtn: "还款",
      empty: "暂无客户",
    },
    pos: {
      title: "开单",
      holdPool: "待处理",
      salesHistory: "交易记录",
      overdue: "逾期应收",
      quote: "报价单",
      shiftReport: "交班结算",
      shortcutGuide: "快捷键",
      exit: "退开单",
      searchPlaceholder: "扫描条码或按名称搜索…",
      selectClient: "选择客户…",
      noPartsFound: "未找到商品",
      emptyCart: "购物车为空",
      addBtn: "加入",
      clearCart: "清空",
      delLast: "删末项",
      payPanelTitle: "收款",
      mainCurrency: "显示币种",
      payCardPos: "Tarjeta (Bs)",
      payPagoMovil: "手机支付",
      payCashBs: "现金 (Bs)",
      payCashUsd: "现金 (USD)",
      refLabel: "回执号",
      refPlaceholder: "选填...",
      baseImponible: "不含税",
      ivaTax: "增值税 IVA",
      igtfTax: "大额税 IGTF",
      totalPayable: "应收总计",
      totalPaid: "已付金额",
      balanceDue: "待收",
      changeDue: "找零",
      checkoutBtn: "收款",
      ticketPreviewTitle: "小票预览",
      operator: "收银员",
      backToEdit: "返回修改",
      confirmAndPrint: "确认打印",
      keyFocus: "搜索",
      keyClient: "客户",
      keyHold: "暂存",
      keyClear: "清空",
      keyDeleteLast: "删末项",
      keyBack: "返回",
      keyExit: "退出",
      processingBtn: "处理中...",
      cartBelowCost: "注意：当前售价低于成本价 {price}",
      printerConnected: "打印机已就绪",
      printerNotReady: "打印代理已连接，但打印机不可用",
      printerNotReadyAlert: "打印代理已连接，但没有可用的打印机。请检查电源、连接和队列状态。",
      printerOffline: "打印服务离线，点击查看修复方法",
      printerOfflineAlert: "打印服务已离线！请检查后台代理程序。",
    },
    messages: {
      errorRequired: "请填写必填项",
      staffSuccessMsg: "员工创建成功！",
      confirmDeleteStaff: "确定永久删除该账号？",
      exportEmptyError: "没有可导出的数据",
    },
    common_ext: {
      networkError: "网络连接异常，请检查网络或服务端",
      permissionDenied: "权限不足，无法执行此操作",
      downloadFailed: "下载失败",
      printFailed: "打印失败",
      printTimeout: "打印超时",
      printAgentOffline: "代理未运行",
      productFallback: "商品",
      partFillRequired: "请填写商品编号和名称",
      partCreateSuccess: "✨ 商品创建成功！",
      partSaveFailed: "保存失败: ",
      partNetworkError: "网络异常或服务器连接失败",
      genQuoteFailed: "生成报价单失败",
      fetchImageFailed: "获取图片失败",
      licenseReadOnly: "许可证已到期，当前为只读模式。",
    },
    auth_ext: {
      expired: "登录已过期，请重新登录",
      networkError: "网络异常",
      enterCredentials: "请输入账号和密码",
      missingToken: "登录响应缺少访问令牌，请重试",
      serverFailed: "服务器连接失败",
      masterKeyWrong: "安全密钥验证失败",
      serverFailedRetry: "服务器连接失败，请重试"
    },
    expense_ext: {
      rent: "房租 (Alquiler)",
      salary: "薪资台账",
      utilities: "水电费 (Servicios)",
      logistics: "运输/物流 (Flete)",
      misc: "办公/杂费 (Varios)",
      taxes: "税费 (Impuestos)"
    },

    app_extra: { changePasswordTitle: "修改密码" },
    pos_footer: { delete: "删除" },
    mobile_tx: { totalAmount: "总计金额" },
    backup: {
      restoreStarted: "恢复已开始，请勿关闭或刷新页面", restoreSuccess: "恢复完成",
      printerConnectError: "无法连接打印服务", printAgentNotFound: "未找到打印代理",
      testTicketSent: "测试小票已发送", printError: "打印失败", alreadyLatest: "已是最新版本",
    },
    changePassword: {
      enterCurrent: "请输入当前密码", tooShort: "新密码至少需要 8 个字符",
      mismatch: "两次输入的密码不一致", success: "密码修改成功",
    },
    common_extra: { networkError: "网络连接失败", connectionError: "连接失败", pdfError: "PDF 生成失败", updateError: "更新失败", nameRequired: "名称不能为空", imageError: "图片加载失败", invalidAmount: "请输入有效金额" },
    clients_extra: { confirmDelete: "确定删除该客户吗？此操作不可撤销。", deleted: "客户已删除", enterName: "请输入客户名称", noPhone: "该客户未登记电话", statement: "账户对账单" },
    expenses_extra: { fillValid: "请完整填写所有字段", success: "支出保存成功" },
    parts_extra: { confirmDelete: "确定删除该商品吗？此操作不可撤销。", deleted: "商品已删除", codeNameRequired: "请输入编码和名称", requiredFields: "请填写必填项" },
    staff_extra: { usernameRequired: "请输入用户名", passwordRequired: "请输入密码" },
    suppliers_extra: { nameRequired: "请输入供应商名称" },
    resetSuccess: "管理员密码已重置，现在可以登录。",
    restock: { totalEstimated: "预估总计", product: "商品" },
  },
  
  es: {
    common: {
      save: "Guardar", cancel: "Cancelar", delete: "Eliminar", edit: "Editar",
      search: "Buscar", refresh: "Actualizar", confirm: "Confirmar", logout: "Cerrar sesión",
      loading: "Cargando...", success: "Éxito", error: "Error",
      exportCsv: "Exportar CSV", exportExcel: "Exportar Excel", actions: "Acciones",
      status: "Estado", all: "Todos", selectAll: "Todos", clearAll: "Limpiar",
      date: "Fecha", time: "Hora",
      themeLight: "Claro", themeDark: "Oscuro", themeSystem: "Sistema",
      backToHome: "Volver al inicio", expand: "Expandir", collapse: "Colapsar",
      operationError: "Operación bloqueada", operationSuccess: "Operación exitosa",
      operationErrorTitle: "Operación bloqueada / Aviso",
      noRif: "Sin RIF",
      stockLabel: "Stock",
      debtLabel: "Deuda",
      initSuccess: "🎉 ¡Sistema inicializado! Inicie sesión con su nueva cuenta.",
      initFailed: "Error de inicialización",
      noSearchResults: 'No encontramos productos ni clientes para "{query}"',
      mobileNoStoreName: "Sin tienda",
      mobileNetworkError: "Error de red",
      mobileUnknownError: "Error desconocido",
      mobileCollectionSuccess: "¡Cobro exitoso! Deuda restante: {amount}",
      mobileCollectionFailed: "Cobro fallido: {reason}",
      mobileQtyXPrice: "Cantidad × Precio",
      mobileTabAll: "Todos",
      mobileTabOut: "Salida",
      mobileTabIn: "Entrada de mercancía",
      mobileStockInSuccess: "Ingreso exitoso de {count} artículos",
      mobileUncategorized: "Sin categoría",
      mobileTxIn: "Entrada de mercancía",
      mobileTxOut: "Salida",
      mobileFiado: "Fiado",
      mobilePaymentSale: "Pago/Venta",
    },
    scanner: {
      continuousMode: "Escaneo continuo",
      scanBarcode: "Escanear código de barras",
      cameraErrorTitle: "No se puede abrir la cámara",
      cameraErrorDesc: "Entorno no compatible (sin HTTPS o permiso denegado). Use la entrada manual.",
      takePhotoScan: "Tomar foto",
      placeBarcodeInFrame: "Coloca el código dentro del marco",
      gallery: "Galería",
      torch: "Linterna",
      foundItem: "Encontrado: {name}",
      noMatch: "No se encontró producto",
      multipleMatches: "Hay varias coincidencias. Seleccione la correcta.",
      continueScan: "Continuar escaneo",
      stockInSuccess: "Ingreso exitoso",
      dataSynced: "Datos sincronizados",
      cartTitle: "Lista de entrada ({items} art. / {qty} uds.)",
      cartEmpty: "Sin artículos. Continúe escaneando.",
      clearCart: "Limpiar",
      submitting: "Enviando...",
      submitCart: "Ingresar ({qty} uds.)",
      scanNotFound: "No encontrado: {code}",
      stockInFailed: "Ingreso fallido: {reason}",
      networkError: "Error de red. Intente de nuevo.",
      imageUnrecognized: "No se pudo reconocer el código. Verifique que la imagen sea clara.",
    },
    menu: {
      groupCore: "Principal", groupWarehouse: "Almacén", groupSales: "Ventas",
      groupSystem: "Sistema", groupFmcg: "Detal",
      
      fmcgWallet: "Saldo del cliente",
      dashboard: "Resumen",
      financial: "Finanzas",
      expenses: "Gastos",
      payroll: "Nómina",
      parts: "Inventario",
      inventoryAudit: "Toma de inventario",
      clients: "Clientes",
      receivables: "Cobros",
      procurement: "Compras",
      reports: "Reportes",
      accounting: "Contabilidad",
      pos: "Ventas",
      pos_mayor: "Mayor",
      presupuestos: "Presupuestos",
      fiscal: "Facturación",
      quotations: "Historial",
      cashRegister: "Cierre de caja",
      staff: "Usuarios",
      auditLogs: "Auditoría",
      backup: "Sistema",
      suppliers: "Proveedores"
    },
    dashboard: {
      title: "NOVA POS - Resumen",
      subtitle: "Sistema de gestión de inventario y ventas",
      bcvLabel: "Tasa BCV",
      assetTitle: "Valor de Inventario (USD)",
      salesTitle: "Ventas totales (USD)",
      skuTitle: "Productos totales",
      skuSub: "Categorías activas",
      warningTitle: "Alerta de Stock",
      warningSub: "Reabastecer pronto",
      navTitle: "Navegación Rápida",
      navDesk: "Facturación",
      navParts: "Inventario",
      navClients: "Clientes",
    },
    expenses: { 
      title: "Gastos",
      subtitle: "Registre gastos operativos para calcular la ganancia.",
      addBtn: "Registrar gasto",
      colDate: "Fecha",
      colCategory: "Categoría",
      colDesc: "Descripción",
      colAmount: "Monto",
      colAmountUsd: "Equiv. USD",
      colMethod: "Método de pago",
      colUser: "Registrado por",
      empty: "Sin gastos",
    },
    staff: {
      title: "Usuarios",
      subtitle: "Detalle de cuentas, roles y permisos",
      addTitle: "Nuevo usuario",
      usernameLabel: "Usuario",
      passwordLabel: "Contraseña",
      roleLabel: "Rol",
      listTitle: "Cuentas registradas",
      colId: "ID",
      colUser: "Usuario",
      colRole: "Rol",
      colPermissions: "Permisos",
      colTime: "Creado",
      permissionCount: "permisos",
      empty: "Sin usuarios registrados",
      createBtn: "Guardar",
      permGroupPos: "Detal y Caja",
      permGroupInventory: "Inventario",
      permGroupClients: "Clientes",
      permGroupQuotations: "Presupuestos",
      permGroupFinancial: "Finanzas",
      permGroupSettings: "Configuración",
    },
    inventory: {
      title: "Inventario",
      addBtn: "Nuevo producto",
      colImage: "Fotos",
      colCode: "Código",
      colName: "Producto",
      colCategory: "Categoría",
      colBrand: "Marca",
      colStock: "Stock",
      colPriceUsd: "Precio ($)",
      colPriceBs: "Precio (Bs)",
      colBin: "Ubicación",
      searchPlaceholder: "Buscar código o nombre...",
      taxRate: "IVA",
      tax16: "16% General",
      tax8: "8% Reducido",
      tax0: "0% Exento",
      costPrice: "Costo",
      profit: "Ganancia ($)",
      profitMargin: "Margen (%)",
      noImage: "Sin foto",
      detailTitle: "Detalle",
      binPlaceholder: "Ej. A-1"
    },
    clients: {
      title: "Clientes",
      addBtn: "Nuevo cliente",
      colName: "Cliente",
      colType: "Tipo",
      colPhone: "Teléfono",
      colAddress: "Dirección",
      colRif: "RIF / Cédula",
      colDebt: "Deuda",
      searchPlaceholder: "Buscar nombre o RIF...",
      repayBtn: "Abonar",
      empty: "Sin clientes",
    },
    pos: {
      title: "Detal",
      holdPool: "Pendientes",
      salesHistory: "Historial",
      overdue: "Vencidas",
      quote: "Presupuestos",
      shiftReport: "Cierre de caja",
      shortcutGuide: "Atajos",
      exit: "Salir de Detal",
      searchPlaceholder: "Escanear código o buscar por nombre…",
      selectClient: "Seleccionar cliente…",
      noPartsFound: "No encontrado",
      emptyCart: "Carrito vacío",
      addBtn: "Agregar",
      clearCart: "Limpiar",
      delLast: "Quitar último",
      payPanelTitle: "Cobro",
      mainCurrency: "Ver en",
      payCardPos: "Punto de venta",
      payPagoMovil: "Pago Móvil",
      payCashBs: "Efectivo Bs",
      payCashUsd: "Efectivo USD",
      refLabel: "Nro. Referencia",
      refPlaceholder: "Opcional...",
      baseImponible: "Base",
      ivaTax: "IVA",
      igtfTax: "IGTF",
      totalPayable: "Total",
      totalPaid: "Pagado",
      balanceDue: "Falta por cobrar",
      changeDue: "Vuelto",
      checkoutBtn: "Cobrar",
      ticketPreviewTitle: "Vista previa del recibo",
      operator: "Cajero",
      backToEdit: "Modificar",
      confirmAndPrint: "Confirmar",
      keyFocus: "Buscar",
      keyClient: "Cliente",
      keyHold: "Pausar",
      keyClear: "Limpiar",
      keyDeleteLast: "Eliminar",
      keyBack: "Volver",
      keyExit: "Salir",
      processingBtn: "Procesando...",
      cartBelowCost: "Ojo: este producto se está vendiendo por debajo del costo ({price})",
      printerConnected: "Impresora lista",
      printerNotReady: "Agente conectado, impresora no disponible",
      printerNotReadyAlert: "El agente está conectado, pero no hay una impresora lista. Revise encendido, cable y estado de la cola.",
      printerOffline: "Servicio de impresión offline, clic para reparar",
      printerOfflineAlert: "¡Servicio de impresión offline! Verifique el agente en segundo plano.",
    },
    messages: {
      errorRequired: "Complete los campos",
      staffSuccessMsg: "¡Empleado creado!",
      confirmDeleteStaff: "¿Eliminar cuenta permanentemente?",
      exportEmptyError: "No hay datos",
    },
    common_ext: {
      networkError: "Error de conexión de red, verifique la red o el servidor",
      permissionDenied: "Permiso denegado, no se puede ejecutar esta operación",
      downloadFailed: "Descarga fallida",
      printFailed: "Error de impresión",
      printTimeout: "Tiempo de impresión agotado",
      printAgentOffline: "El agente no se está ejecutando",
      productFallback: "Producto",
      partFillRequired: "Complete el código y el nombre del producto",
      partCreateSuccess: "✨ ¡Producto creado con éxito!",
      partSaveFailed: "Error al guardar: ",
      partNetworkError: "Error de red o conexión al servidor fallida",
      genQuoteFailed: "Error al generar presupuesto",
      fetchImageFailed: "Error al obtener la imagen",
      licenseReadOnly: "La licencia venció. El sistema está en modo de solo lectura.",
    },
    auth_ext: {
      expired: "La sesión ha expirado, inicie sesión de nuevo",
      networkError: "Error de red",
      enterCredentials: "Ingrese usuario y contraseña",
      missingToken: "Falta el token de acceso en la respuesta, reintente",
      serverFailed: "Error de conexión al servidor",
      masterKeyWrong: "Fallo en la validación de la clave de seguridad",
      serverFailedRetry: "Error de conexión al servidor, reintente"
    },
    expense_ext: {
      rent: "Alquiler",
      salary: "Nómina",
      utilities: "Servicios",
      logistics: "Flete",
      misc: "Varios",
      taxes: "Impuestos"
    },

    app_extra: { changePasswordTitle: "Modificar contraseña" },
    pos_footer: { delete: "Eliminar" },
    mobile_tx: { totalAmount: "Monto total" },
    backup: {
      restoreStarted: "Restauración iniciada, no cierre ni actualice la página", restoreSuccess: "Restauración completada",
      printerConnectError: "No se pudo conectar con el servicio de impresión", printAgentNotFound: "Agente de impresión no encontrado",
      testTicketSent: "Prueba de impresión enviada", printError: "Error de impresión", alreadyLatest: "Ya está en la última versión",
    },
    changePassword: {
      enterCurrent: "Ingrese la contraseña actual", tooShort: "La nueva contraseña debe tener al menos 8 caracteres",
      mismatch: "Las contraseñas no coinciden", success: "Contraseña modificada con éxito",
    },
    common_extra: { networkError: "Error de conexión de red", connectionError: "Error de conexión", pdfError: "Error al generar el PDF", updateError: "Error al actualizar", nameRequired: "El nombre no puede estar vacío", imageError: "No se pudo cargar la imagen", invalidAmount: "Ingrese un monto válido" },
    clients_extra: { confirmDelete: "¿Eliminar este cliente? No se puede deshacer.", deleted: "Cliente eliminado", enterName: "Ingrese el nombre del cliente", noPhone: "El cliente no tiene teléfono registrado", statement: "Estado de cuenta" },
    expenses_extra: { fillValid: "Complete todos los campos correctamente", success: "Gasto guardado con éxito" },
    parts_extra: { confirmDelete: "¿Eliminar este producto? No se puede deshacer.", deleted: "Producto eliminado", codeNameRequired: "Ingrese código y nombre", requiredFields: "Complete los campos obligatorios" },
    staff_extra: { usernameRequired: "Ingrese el nombre de usuario", passwordRequired: "Ingrese la contraseña" },
    suppliers_extra: { nameRequired: "Ingrese el nombre del proveedor" },
    resetSuccess: "Contraseña de admin restablecida correctamente. Ya puede iniciar sesión.",
    restock: { totalEstimated: "Total Estimado", product: "Producto" },
  },

  en: {
    common: {
      save: "Save", cancel: "Cancel", delete: "Delete", edit: "Edit",
      search: "Search", refresh: "Refresh", confirm: "Confirm", logout: "Logout",
      loading: "Loading...", success: "Success", error: "Error",
      exportCsv: "Export CSV", exportExcel: "Export Excel", actions: "Actions",
      status: "Status", all: "All", selectAll: "Select All", clearAll: "Clear",
      date: "Date", time: "Time",
      themeLight: "Light", themeDark: "Dark", themeSystem: "System",
      backToHome: "Back to home", expand: "Expand", collapse: "Collapse",
      operationError: "Operation blocked", operationSuccess: "Operation succeeded",
      operationErrorTitle: "Operation blocked / Notice",
      noRif: "No RIF",
      stockLabel: "Stock",
      debtLabel: "Debt",
      initSuccess: "🎉 System initialized! Please log in with your new account.",
      initFailed: "Initialization failed",
      noSearchResults: 'No products or clients found for "{query}"',
      mobileNoStoreName: "No store name",
      mobileNetworkError: "Network error",
      mobileUnknownError: "Unknown error",
      mobileCollectionSuccess: "Collection successful! Remaining debt: {amount}",
      mobileCollectionFailed: "Collection failed: {reason}",
      mobileQtyXPrice: "Qty × Price",
      mobileTabAll: "All",
      mobileTabOut: "Out",
      mobileTabIn: "In",
      mobileStockInSuccess: "Successfully stocked {count} items",
      mobileUncategorized: "Uncategorized",
      mobileTxIn: "Stock In",
      mobileTxOut: "Stock Out",
      mobileFiado: "On credit",
      mobilePaymentSale: "Payment/Sale",
    },
    scanner: {
      continuousMode: "Continuous scanning",
      scanBarcode: "Scan barcode",
      cameraErrorTitle: "Cannot open camera",
      cameraErrorDesc: "Environment not supported (no HTTPS or permission denied). Use manual input.",
      takePhotoScan: "Take photo",
      placeBarcodeInFrame: "Place barcode in frame",
      gallery: "Gallery",
      torch: "Torch",
      foundItem: "Found: {name}",
      noMatch: "No matching product",
      multipleMatches: "Multiple matches, please select",
      continueScan: "Continue scanning",
      stockInSuccess: "Stock-in successful",
      dataSynced: "Data synced",
      cartTitle: "Cart ({items} items / {qty} pcs)",
      cartEmpty: "No items, keep scanning",
      clearCart: "Clear",
      submitting: "Submitting...",
      submitCart: "Submit stock-in ({qty} pcs)",
      scanNotFound: "Not found: {code}",
      stockInFailed: "Stock-in failed: {reason}",
      networkError: "Network error, please retry",
      imageUnrecognized: "Could not recognize barcode. Ensure image is clear.",
    },
    menu: {
      groupCore: "Overview", groupWarehouse: "Warehouse", groupSales: "Sales",
      groupSystem: "System", groupFmcg: "Retail",
      
      fmcgWallet: "Wallet",
      dashboard: "Dashboard",
      financial: "Financials",
      expenses: "Expenses",
      payroll: "Payroll",
      parts: "Products & Inventory",
      inventoryAudit: "Audit",
      clients: "Clients",
      receivables: "Receivables",
      procurement: "Purchases",
      reports: "Reports",
      accounting: "Accounting",
      pos: "Sales",
      pos_mayor: "Wholesale",
      presupuestos: "Quotes",
      fiscal: "Invoicing",
      quotations: "Quote History",
      cashRegister: "Z-Report",
      staff: "Users",
      auditLogs: "Audit Logs",
      backup: "System",
      suppliers: "Suppliers"
    },
    dashboard: {
      title: "NOVA POS - Dashboard",
      subtitle: "Multi-currency Inventory & Sales",
      bcvLabel: "BCV Rate",
      assetTitle: "Inventory Value (USD)",
      salesTitle: "Total Sales (USD)",
      skuTitle: "Total SKUs",
      skuSub: "Active categories",
      warningTitle: "Low Stock Alert",
      warningSub: "Reorder recommended",
      navTitle: "Quick Navigation",
      navDesk: "Billing",
      navParts: "Inventory",
      navClients: "Clients",
    },
    expenses: { 
      title: "Expenses",
      subtitle: "Record operational expenses for net profit.",
      addBtn: "Add Expense",
      colDate: "Date",
      colCategory: "Category",
      colDesc: "Description",
      colAmount: "Amount",
      colAmountUsd: "USD Equiv.",
      colMethod: "Method",
      colUser: "Recorded By",
      empty: "No expenses found",
    },
    staff: {
      title: "Users",
      subtitle: "Account details, roles and permissions",
      addTitle: "New user",
      usernameLabel: "Username",
      passwordLabel: "Password",
      roleLabel: "Role",
      listTitle: "Registered accounts",
      colId: "ID",
      colUser: "Username",
      colRole: "Role",
      colPermissions: "Permissions",
      colTime: "Created",
      permissionCount: "permissions",
      empty: "No users found",
      createBtn: "Save",
      permGroupPos: "Billing",
      permGroupInventory: "Inventory",
      permGroupClients: "Clients",
      permGroupQuotations: "Quotations",
      permGroupFinancial: "Financials",
      permGroupSettings: "Settings",
    },
    inventory: {
      title: "Inventory",
      addBtn: "Add Product",
      colImage: "Photos",
      colCode: "Code",
      colName: "Product Name",
      colCategory: "Category",
      colBrand: "Brand",
      colStock: "Stock",
      colPriceUsd: "Price ($)",
      colPriceBs: "Price (Bs)",
      colBin: "Bin",
      searchPlaceholder: "Search code or name...",
      taxRate: "Tax",
      tax16: "16% General",
      tax8: "8% Reduced",
      tax0: "0% Exempt",
      costPrice: "Cost ($)",
      profit: "Profit ($)",
      profitMargin: "Margin (%)",
      noImage: "No photo",
      detailTitle: "Details",
      binPlaceholder: "E.g. A-1"
    },
    clients: {
      title: "Clients",
      addBtn: "Add Client",
      colName: "Client Name",
      colType: "Type",
      colPhone: "Phone",
      colAddress: "Address",
      colRif: "RIF / ID",
      colDebt: "Debt",
      searchPlaceholder: "Search name or RIF...",
      repayBtn: "Repay",
      empty: "No clients found",
    },
    pos: {
      title: "Billing",
      holdPool: "Pending",
      salesHistory: "History",
      overdue: "Overdue",
      quote: "Quotations",
      shiftReport: "Cash close",
      shortcutGuide: "Shortcuts",
      exit: "Exit Billing",
      searchPlaceholder: "Scan barcode or search by name…",
      selectClient: "Select client…",
      noPartsFound: "No products found",
      emptyCart: "Cart is empty",
      addBtn: "Add",
      clearCart: "Clear",
      delLast: "Del Last",
      payPanelTitle: "Payment",
      mainCurrency: "Show in",
      payCardPos: "Card terminal (Bs)",
      payPagoMovil: "Mobile Payment",
      payCashBs: "Cash Bs.",
      payCashUsd: "Cash USD",
      refLabel: "Ref",
      refPlaceholder: "Optional...",
      baseImponible: "Base",
      ivaTax: "VAT",
      igtfTax: "IGTF",
      totalPayable: "Total",
      totalPaid: "Paid",
      balanceDue: "Still due",
      changeDue: "Change",
      checkoutBtn: "Charge",
      ticketPreviewTitle: "Receipt preview",
      operator: "Operator",
      backToEdit: "Edit",
      confirmAndPrint: "Confirm",
      keyFocus: "Focus",
      keyClient: "Client",
      keyHold: "Hold",
      keyClear: "Clear",
      keyDeleteLast: "Del Last",
      keyBack: "Back",
      keyExit: "Exit",
      processingBtn: "Processing...",
      cartBelowCost: "Warning: selling price below cost {price}",
      printerConnected: "Printer ready",
      printerNotReady: "Agent connected, printer not ready",
      printerNotReadyAlert: "The agent is connected, but no printer is ready. Check power, cable and queue status.",
      printerOffline: "Print service offline, click for fix",
      printerOfflineAlert: "Print service offline! Check the background agent.",
    },
    messages: {
      errorRequired: "Fill required fields",
      staffSuccessMsg: "Staff created!",
      confirmDeleteStaff: "Delete permanently?",
      exportEmptyError: "No data",
    },
    common_ext: {
      networkError: "Network connection error, check network or server",
      permissionDenied: "Permission denied, cannot execute this operation",
      downloadFailed: "Download failed",
      printFailed: "Print failed",
      printTimeout: "Print timeout",
      printAgentOffline: "Print agent is not running",
      productFallback: "Product",
      partFillRequired: "Please fill in the product code and name",
      partCreateSuccess: "✨ Product created successfully!",
      partSaveFailed: "Save failed: ",
      partNetworkError: "Network error or server connection failed",
      genQuoteFailed: "Failed to generate quotation",
      fetchImageFailed: "Failed to fetch image",
      licenseReadOnly: "The license expired. The system is in read-only mode.",
    },
    auth_ext: {
      expired: "Login expired, please log in again",
      networkError: "Network error",
      enterCredentials: "Please enter username and password",
      missingToken: "Login response missing access token, please retry",
      serverFailed: "Server connection failed",
      masterKeyWrong: "Security key validation failed",
      serverFailedRetry: "Server connection failed, please retry"
    },
    expense_ext: {
      rent: "Rent",
      salary: "Payroll",
      utilities: "Utilities",
      logistics: "Logistics",
      misc: "Misc",
      taxes: "Taxes"
    },

    app_extra: { changePasswordTitle: "Change Password" },
    pos_footer: { delete: "Delete" },
    mobile_tx: { totalAmount: "Total Amount" },
    backup: {
      restoreStarted: "Restore started, do not close or refresh the page", restoreSuccess: "Restore completed",
      printerConnectError: "Could not connect to the print service", printAgentNotFound: "Print agent not found",
      testTicketSent: "Test ticket sent", printError: "Print failed", alreadyLatest: "Already up to date",
    },
    changePassword: {
      enterCurrent: "Enter your current password", tooShort: "New password must be at least 8 characters",
      mismatch: "Passwords do not match", success: "Password changed successfully",
    },
    common_extra: { networkError: "Network connection failed", connectionError: "Connection failed", pdfError: "Failed to generate PDF", updateError: "Update failed", nameRequired: "Name cannot be empty", imageError: "Failed to load image", invalidAmount: "Enter a valid amount" },
    clients_extra: { confirmDelete: "Delete this client? This cannot be undone.", deleted: "Client deleted", enterName: "Enter the client name", noPhone: "This client has no phone number", statement: "Account statement" },
    expenses_extra: { fillValid: "Please fill in all fields correctly", success: "Expense saved successfully" },
    parts_extra: { confirmDelete: "Delete this product? This cannot be undone.", deleted: "Product deleted", codeNameRequired: "Enter code and name", requiredFields: "Please fill in the required fields" },
    staff_extra: { usernameRequired: "Enter a username", passwordRequired: "Enter a password" },
    suppliers_extra: { nameRequired: "Enter the supplier name" },
    resetSuccess: "Admin password reset successfully. You can now log in.",
    restock: { totalEstimated: "Total Estimated", product: "Product" },
  }
}

/** 切换语言：更新 currentLang + 持久化 + <html lang>，返回新语言 */
/* ==========================================================================
   品牌重命名兼容层：TOS ERP → NOVA POS
   --------------------------------------------------------------------------
   词库 2829 条 key 全以旧品牌西语原文命名，直接改 key 会全部失配。
   规则：查表前把新品牌字样归一化回旧 key；译文出表后再换回新品牌。
   ========================================================================== */
const BRAND_NEW = "NOVA POS";
const BRAND_OLD = "TOS ERP";
const BRAND_OLD_TIGHT = "TOS-ERP";

function toLegacyKey(text) {
  return String(text).split(BRAND_NEW).join(BRAND_OLD);
}

function toBrand(text) {
  return String(text).split(BRAND_OLD).join(BRAND_NEW).split(BRAND_OLD_TIGHT).join(BRAND_NEW);
}

// 词库按语言拆成 public/locales/phrasebook-*.json，运行时只加载当前语言。
// 西语基础文案就是 key，只额外加载少量大小写/措辞修正；中/英文按需 fetch 后响应式触发界面重绘。
const phrasebooks = shallowRef({})
const phrasebookRequests = new Map()

function getPhrasebook(lang) {
  return phrasebooks.value[lang] || null
}

/** 直接注入词典（单元测试用，避免依赖网络/静态文件服务） */
export function primePhrasebook(lang, data) {
  const target = _normalizeLang(lang)
  phrasebooks.value = { ...phrasebooks.value, [target]: data || {} }
}

export function loadPhrasebook(lang) {
  const target = _normalizeLang(lang)
  const cached = getPhrasebook(target)
  if (cached) return Promise.resolve(cached)
  if (phrasebookRequests.has(target)) return phrasebookRequests.get(target)

  const request = (async () => {
    try {
      const base = typeof document !== 'undefined' && document.baseURI
        ? document.baseURI
        : (typeof location !== 'undefined' ? location.href : 'http://localhost/')
      const url = new URL(`locales/phrasebook-${target}.json`, base).href
      const response = await fetch(url)
      if (!response.ok) throw new Error(`HTTP ${response.status}`)
      const data = await response.json()
      primePhrasebook(target, data)
      return data
    } catch (err) {
      console.warn(`[i18n] phrasebook-${target} 加载失败，回退原文`, err)
      return {}
    } finally {
      phrasebookRequests.delete(target)
    }
  })()
  phrasebookRequests.set(target, request)
  return request
}

export function setLanguage(lang) {
  const next = _normalizeLang(lang)
  currentLang.value = next
  loadPhrasebook(next)
  return next
}

/** 读取当前语言（供 api.js 设置 Accept-Language 头） */
export function getLanguage() {
  return currentLang.value
}

/** 纯 JS 文件专用：按路径取字典，如 t("auth_ext.expired") */
export function t(key) {
  const parts = key.split(".")
  const lookup = (lang) => {
    let val = translations[lang]
    for (const p of parts) {
      if (val == null) return undefined
      val = val[p]
    }
    return val
  }
  const val = lookup(currentLang.value)
  if (val != null && val !== "") return val
  // 当前语言缺该 key 时回退到默认语言，避免界面直接显示原始 key
  const fallback = lookup(DEFAULT_LANG)
  return fallback != null && fallback !== "" ? fallback : key
}

/**
 * 视图级字典本地化：把组件内以西班牙语为源文案的 tExt 对象
 * 按当前语言映射为 zh/en；无对应词条时保留原文（安全回退）。
 * 用法：const tExt = computed(() => localize({ title: "...", ... }))
 */
function lookupPhrase(esText, lang) {
  const dict = getPhrasebook(lang)
  if (!dict) return undefined
  return dict[esText] ?? dict[toLegacyKey(esText)]
}

export function localize(value, lang = currentLang.value) {
  if (typeof value === "string") {
    const translated = lookupPhrase(value, lang)
    return toBrand(translated ?? value)
  }
  if (Array.isArray(value)) return value.map((v) => localize(v, lang))
  if (value && typeof value === "object") {
    const out = {}
    for (const [k, v] of Object.entries(value)) out[k] = localize(v, lang)
    return out
  }
  return value
}

/**
 * 响应式视图字典：保留 labels.xxx 的读取方式，但每次访问都按当前语言翻译。
 * 适合组件内以西班牙语为源文案的常量字典（如 mobile 的 labels）。
 */
export function localizeReactive(source) {
  return new Proxy(source, {
    get(target, prop) {
      const value = target[prop]
      return typeof value === "string" ? localize(value) : value
    },
  })
}

/** 带占位符的模板本地化，占位符用 {name} 形式，如 {n} */
export function localizeTemplate(esText, params = {}, lang = currentLang.value) {
  const translated = lookupPhrase(esText, lang) ?? esText
  return toBrand(String(translated)).replace(/\{(\w+)\}/g, (_, k) => (params[k] ?? ""))
}

export function useI18n() {
  const t = computed(() => translations[currentLang.value] || translations[DEFAULT_LANG])

  return {
    currentLang,
    t,
    setLanguage,
    getLanguage,
  }
}