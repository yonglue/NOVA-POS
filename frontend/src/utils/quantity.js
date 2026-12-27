// @ts-check
/**
 * 数量显示与输入口径：
 * - 后端/数据库保留 4 位小数；
 * - 界面最多显示/输入 3 位小数；
 * - 是否允许小数由商品所在基础单位的 Unit.allows_decimal 决定，
 *   不在前端硬编码 Litro / Metro。
 */
export const QTY_DB_DECIMALS = 4;
export const QTY_UI_DECIMALS = 3;

export function roundQty(value, decimals = QTY_UI_DECIMALS) {
  const n = Number(value);
  if (!Number.isFinite(n)) return 0;
  return Number(n.toFixed(decimals));
}

export function formatQty(value, maxDecimals = QTY_UI_DECIMALS) {
  const n = roundQty(value, maxDecimals);
  return n.toFixed(maxDecimals).replace(/\.?0+$/, "") || "0";
}

export function formatQtyWithUnit(value, unit, maxDecimals = QTY_UI_DECIMALS) {
  return `${formatQty(value, maxDecimals)} ${unit || ""}`.trim();
}

export function allowsDecimalQty(source) {
  if (source == null) return false;
  if (typeof source === "object") {
    if (source.base_unit_allows_decimal != null) {
      return Boolean(source.base_unit_allows_decimal);
    }
    return Boolean(source.allows_decimal);
  }
  return false;
}

export function qtyStep(allowDecimal) {
  return allowDecimal ? "0.001" : "1";
}

export function qtyMin(allowDecimal, allowZero = false) {
  if (allowZero) return "0";
  return allowDecimal ? "0.001" : "1";
}

export function qtyInputMode(allowDecimal) {
  return allowDecimal ? "decimal" : "numeric";
}

/**
 * 把输入值收敛到业务允许的精度。整数单位向下取整，避免 1.9 变 2 多卖。
 * 包装数量永远整数；基础单位才看 allowDecimal。
 */
export function normalizeQty(value, { allowDecimal = false, min = 1 } = {}) {
  const raw =
    typeof value === "string" ? value.trim().replace(",", ".") : value;
  const n = Number(raw);
  if (!Number.isFinite(n)) return min;
  const normalized = allowDecimal ? roundQty(n, QTY_UI_DECIMALS) : Math.trunc(n);
  return Math.max(min, normalized);
}
