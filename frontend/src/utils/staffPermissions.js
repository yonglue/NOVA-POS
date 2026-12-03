// 岗位模板：新建员工时自动带出，管理员仍可逐项微调。
// 不把 procurement:manage / parts:manage 放进模板，避免新账号重新拿到“总括权限”。
export const ROLE_TEMPLATES = Object.freeze({
  staff: [
    "pos:access",
    "pos:checkout",
    "parts:view",
    "clients:view",
  ],
  cashier: [
    "pos:access",
    "pos:checkout",
    "pos:hold",
    "parts:view",
    "clients:view",
    "fiado:pay",
    // 税控收银员默认就允许开内部单，现场不必手工再勾。
    "fiscal:internal_sale",
  ],
  warehouse: [
    "parts:view",
    "parts:stock_adjust",
    "procurement:view",
    "procurement:receive",
    "transactions:history",
  ],
  manager: [
    "pos:access",
    "pos:checkout",
    "pos:refund",
    "pos:hold",
    "pos:discount",
    "pos:price_override",
    "parts:view",
    "parts:manage",
    "parts:stock_adjust",
    "parts:import",
    "clients:view",
    "clients:manage",
    "fiado:pay",
    "quotations:export",
    "procurement:view",
    "procurement:create",
    "procurement:receive",
    "procurement:cancel",
    "procurement:pay",
    "procurement:suppliers",
    "financial:view",
    "financial:manage",
    "data:cost_view",
    "data:profit_view",
    "sales:history_all",
    "clients:pii",
    "shift:report",
    "shift:manage",
    "transactions:history",
    "settings:manage",
    "settings:rate_manage",
    "users:manage",
    "fiscal:manage",
    "fiscal:manual",
    "fiscal:internal_sale",
    "payroll:view",
    "payroll:manage",
    "payroll:approve",
    "payroll:pay",
  ],
  accountant: [
    "parts:view",
    "clients:view",
    "quotations:export",
    "procurement:view",
    "procurement:pay",
    "financial:view",
    "financial:manage",
    "data:cost_view",
    "data:profit_view",
    "sales:history_all",
    "clients:pii",
    "shift:report",
    "transactions:history",
    "payroll:view",
    "payroll:approve",
  ],
});

// 旧账号可能仍带总括权限，编辑时展开成动作权限，避免界面看起来“没授权”。
export const LEGACY_PERMISSION_EXPANSIONS = Object.freeze({
  "procurement:manage": [
    "procurement:create",
    "procurement:receive",
    "procurement:cancel",
    "procurement:pay",
    "procurement:suppliers",
  ],
  "parts:manage": ["parts:stock_adjust"],
  "settings:manage": ["settings:rate_manage"],
  "clients:manage": ["clients:pii"],
});

export function expandLegacyPermissions(permissions = []) {
  const result = new Set(permissions);
  for (const [umbrella, children] of Object.entries(LEGACY_PERMISSION_EXPANSIONS)) {
    if (result.has(umbrella)) children.forEach((child) => result.add(child));
  }
  return [...result];
}
