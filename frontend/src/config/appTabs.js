/** 页面标题、只读可见页签与访问权限判断（供 App.vue 导航使用）。 */

export const PAGE_TITLES = {
  dashboard: { title: "Resumen" },
  financial: { title: "Finanzas" },
  expenses: { title: "Gastos" },
  reports: { title: "Reportes" },
  accounting: { title: "Contabilidad" },
  parts: { title: "Inventario" },
  procurement: { title: "Compras" },
  clients: { title: "Clientes" },
  receivables: { title: "Cobros" },
  pos: { title: "Ventas" },
  pos_mayor: { title: "Mayor" },
  fiscal: { title: "Facturación fiscal" },
  cash_register: { title: "Cierre de caja" },
  audit_logs: { title: "Auditoría" },
  backup: { title: "Sistema" },
  payroll: { title: "Nómina" },
  quotations: { title: "Historial" },
};

// 云端镜像只开放查看类页面；收银、采购、工资、备份等写入口直接不显示。
export const READONLY_ALLOWED_TABS = new Set([
  "dashboard",
  "financial",
  "reports",
  "parts",
  "clients",
  "transactions",
  "receivables",
]);

export const REPORT_PERMISSIONS = [
  "financial:view",
  "procurement:view",
  "parts:view",
  "clients:view",
  "shift:report",
];

export function getPageTitleMeta(tab, fiscalModeEnabled) {
  if (tab === "fiscal") {
    return { title: "Facturación fiscal" };
  }
  if ((tab === "pos" || tab === "pos_mayor") && fiscalModeEnabled) {
    return { title: "Presupuestos" };
  }
  return PAGE_TITLES[tab] || { title: "NOVA POS" };
}

export function createCanAccessTab({
  hasPermission,
  mirrorReadonly,
  canAccessReports,
  canAccessAudit,
  canAccessCashRegister,
  fiscalModeEnabled,
}) {
  return (tab) => {
    if (mirrorReadonly.value && !READONLY_ALLOWED_TABS.has(tab)) return false;
    switch (tab) {
      case "dashboard":
        return hasPermission("financial:view");
      case "financial":
        return (
          hasPermission("financial:view") &&
          hasPermission("data:cost_view") &&
          hasPermission("data:profit_view")
        );
      case "reports":
        return canAccessReports.value;
      case "accounting":
        return hasPermission("accounting:view");
      case "expenses":
        return hasPermission("financial:view");
      case "audit_logs":
        return canAccessAudit.value;
      case "cash_register":
        return canAccessCashRegister.value;
      case "parts":
        return (
          hasPermission("parts:view") || hasPermission("transactions:history")
        );
      case "clients":
        return hasPermission("clients:view");
      case "receivables":
        return hasPermission("clients:view");
      case "procurement":
        return hasPermission("procurement:view");
      case "pos":
      case "pos_mayor":
        return hasPermission("pos:access");
      case "fiscal":
        return fiscalModeEnabled.value && hasPermission("pos:access");
      case "quotations":
        return hasPermission("quotations:export");
      case "payroll":
        return hasPermission("payroll:view");
      case "backup":
        return (
          hasPermission("settings:manage") ||
          hasPermission("db:maintenance") ||
          hasPermission("users:manage")
        );
      default:
        return true;
    }
  };
}
