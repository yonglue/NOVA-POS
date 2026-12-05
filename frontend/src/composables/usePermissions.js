// 权限判定 + 默认落地页决策。
// 依赖 useAuth 单例暴露的 currentUserObj，与 App.vue 内部状态保持同源。
import { useAuth } from "./useAuth";
import {
  FULL_ACCESS_PERMISSION_KEYS,
  LEGACY_PERMISSION_EXPANSIONS,
} from "../utils/staffPermissions";

export function usePermissions() {
  const { currentUserObj } = useAuth();

  // 权限校验工具
  const hasPermission = (permKey) => {
    if (!currentUserObj.value) return false;
    const role = currentUserObj.value?.role || "staff";
    const perms = currentUserObj.value?.permissions || [];
    if (role === "super_admin" || role === "admin" || perms.includes("*"))
      return true;
    if (perms.includes(permKey)) return true;
    // 兼容旧账号：总括权限仍然放行其覆盖的动作权限。
    return Object.entries(LEGACY_PERMISSION_EXPANSIONS).some(
      ([umbrella, children]) => perms.includes(umbrella) && children.includes(permKey),
    );
  };

  const hasAnyPermission = (permKeys = []) =>
    permKeys.some((key) => hasPermission(key));

  // “全权限账号”：admin/super_admin、带 * 的账号，或权限矩阵全部勾满。
  // 这类账号默认进主页；不再先按 cashier/staff 等岗位特判到 Inventario/POS。
  const hasFullAccess = () => {
    const role = currentUserObj.value?.role || "staff";
    const perms = currentUserObj.value?.permissions || [];
    if (role === "super_admin" || role === "admin" || perms.includes("*")) {
      return true;
    }
    return FULL_ACCESS_PERMISSION_KEYS.every((key) => hasPermission(key));
  };

  // 获取用户默认应当进入的页面
  const getDefaultAllowedTab = () => {
    const role = currentUserObj.value?.role || "staff";
    if (hasFullAccess()) return "dashboard";

    // 岗位模板的默认落点，避免仓库/会计落到不相关的第一个页面。
    if (role === "warehouse" && hasPermission("parts:view")) return "parts";
    if (
      role === "accountant" &&
      hasPermission("financial:view") &&
      hasPermission("data:cost_view") &&
      hasPermission("data:profit_view")
    )
      return "financial";
    if (role === "cashier" && hasPermission("pos:access")) return "pos";

    if (hasPermission("parts:view")) return "parts";
    if (hasPermission("clients:view")) return "clients";
    if (hasPermission("transactions:history")) return "parts";
    if (
      hasPermission("financial:view") &&
      hasPermission("data:cost_view") &&
      hasPermission("data:profit_view")
    )
      return "financial";
    if (hasPermission("payroll:view")) return "payroll";
    if (hasPermission("users:manage")) return "backup";
    if (hasPermission("pos:access")) return "pos";

    return "dashboard";
  };

  return { hasPermission, hasAnyPermission, hasFullAccess, getDefaultAllowedTab };
}
