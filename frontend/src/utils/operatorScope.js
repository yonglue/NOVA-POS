// 「只做收银的账号」判定：桌面侧栏和移动端 tabs 必须共用同一套规则，
// 否则同一个账号会在窄窗里看到桌面看不到的后台入口。
import { expandLegacyPermissions } from "./staffPermissions";

const BACK_OFFICE_PERMS = [
  "financial:view",
  "settings:manage",
  "users:manage",
  "procurement:view",
  "parts:manage",
  "payroll:view",
  "audit:view",
];

export function isPosOnlyOperator(user) {
  const role = user?.role || "staff";
  if (role === "super_admin" || role === "admin") return false;
  const perms = expandLegacyPermissions(user?.permissions || []);
  if (perms.includes("*")) return false;
  if (!perms.includes("pos:access")) return false;
  return !BACK_OFFICE_PERMS.some((permission) => perms.includes(permission));
}
