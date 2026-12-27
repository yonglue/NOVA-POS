// @ts-check
// 岗位模板：新建员工时自动带出，管理员仍可逐项微调。
// 不把 procurement:manage 这类历史总括权限放进模板；parts:manage 是商品编辑的正式动作权限，保留给店长。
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
    "clients:edit",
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
    "clients:edit",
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
    "accounting:view",
    "accounting:manage",
    "accounting:reissue",
    "accounting:export",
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
    "accounting:view",
    "accounting:manage",
    "accounting:reissue",
    "accounting:export",
  ],
});

// 与 Usuarios 权限矩阵一一对应。用于识别“所有权限都勾满”的账号，
// 让这类账号和 admin/super_admin 一样默认落到主页。
// 后端 ALL_PERMISSIONS 还保留旧总括权限与 audit:view 保留码；这里只算可授予动作权限。
export const FULL_ACCESS_PERMISSION_KEYS = Object.freeze([
  "pos:access",
  "pos:checkout",
  "pos:refund",
  "pos:hold",
  "pos:discount",
  "pos:price_override",
  "sales:history_all",
  "parts:view",
  "parts:manage",
  "parts:stock_adjust",
  "parts:import",
  "clients:view",
  "clients:manage",
  "clients:edit",
  "fiado:pay",
  "clients:pii",
  "procurement:view",
  "procurement:create",
  "procurement:receive",
  "procurement:cancel",
  "procurement:pay",
  "procurement:suppliers",
  "quotations:export",
  "financial:view",
  "financial:manage",
  "shift:report",
  "shift:manage",
  "transactions:history",
  "payroll:view",
  "payroll:manage",
  "payroll:approve",
  "payroll:pay",
  "data:cost_view",
  "data:profit_view",
  "fiscal:manage",
  "fiscal:manual",
  "fiscal:internal_sale",
  "accounting:view",
  "accounting:manage",
  "accounting:reissue",
  "accounting:export",
  "settings:manage",
  "settings:rate_manage",
  "db:maintenance",
  "users:manage",
]);

// 审计只由 super_admin 角色控制；audit:view 是历史保留码，不再出现在权限矩阵。
// 旧账号保存时后端会清除它，前端展示/编辑也先过滤，避免出现“勾了但没用”。
export const RESERVED_PERMISSION_KEYS = Object.freeze(["audit:view"]);

export function filterReservedPermissions(permissions = []) {
  const reserved = new Set(RESERVED_PERMISSION_KEYS);
  return [...new Set(permissions)].filter((permission) => !reserved.has(permission));
}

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
  "transactions:history": ["parts:view"],
  "settings:manage": ["settings:rate_manage"],
  "clients:manage": ["clients:pii", "clients:edit"],
});

export function expandLegacyPermissions(permissions = []) {
  const result = new Set(permissions);
  for (const [umbrella, children] of Object.entries(LEGACY_PERMISSION_EXPANSIONS)) {
    if (result.has(umbrella)) children.forEach((child) => result.add(child));
  }
  return [...result];
}
