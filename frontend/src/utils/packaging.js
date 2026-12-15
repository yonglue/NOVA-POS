/**
 * 商品包装口径：
 * - 有 FMCG ProductUnit 时，非 base 单位（按 qty_per_base 从小到大）是 POS 实际使用的包装；
 * - 没有 FMCG 单位时，回退到 Product.packaging_unit / packaging_qty（老数据）。
 * 这里只做展示口径，不修改任何保存字段。
 */

import { formatQty } from "./quantity";

export function getFmcgPackUnit(part) {
  const units = Array.isArray(part?.units) ? part.units : [];
  return (
    units
      .filter((unit) => unit && !unit.is_base && Number(unit.qty_per_base) > 0)
      .sort((a, b) => Number(a.qty_per_base) - Number(b.qty_per_base))[0] || null
  );
}

export function getEffectivePackQty(part) {
  const fmcgUnit = getFmcgPackUnit(part);
  const raw = fmcgUnit ? fmcgUnit.qty_per_base : part?.packaging_qty;
  const qty = Number(raw ?? 1);
  return Number.isFinite(qty) && qty > 0 ? qty : 1;
}

export function getEffectivePackUnit(part) {
  const fmcgUnit = getFmcgPackUnit(part);
  return fmcgUnit?.name || fmcgUnit?.code || part?.packaging_unit || "Caja";
}

export function getEffectiveBaseUnit(part) {
  const units = Array.isArray(part?.units) ? part.units : [];
  const base = units.find((unit) => unit?.is_base);
  return base?.name || base?.code || part?.base_unit || "Unidad";
}

/**
 * 库存展示口径：按包装拆成「N Caja · M Unidad」。
 * 没有包装（packaging_qty <= 1）时只显示基础单位，避免出现「1 Unidad · 5 Unidad」。
 */
export function formatStockBreakdown(part) {
  const stock = Number(part?.stock);
  const baseUnit = getEffectiveBaseUnit(part);
  if (!Number.isFinite(stock)) return `0 ${baseUnit}`;

  const packQty = getEffectivePackQty(part);
  const packUnit = getEffectivePackUnit(part);
  if (packQty <= 1 || !packUnit || packUnit === baseUnit) {
    return `${formatQty(stock)} ${baseUnit}`;
  }

  const sign = stock < 0 ? "-" : "";
  const abs = Math.abs(stock);
  const packs = Math.floor(abs / packQty);
  const remainder = Number((abs - packs * packQty).toFixed(3));
  const parts = [];
  if (packs > 0) parts.push(`${formatQty(packs)} ${packUnit}`);
  if (remainder > 0 || packs === 0) parts.push(`${formatQty(remainder)} ${baseUnit}`);
  return `${sign}${parts.join(" · ")}`;
}
