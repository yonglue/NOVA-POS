/**
 * 商品包装口径：
 * - 有 FMCG ProductUnit 时，非 base 单位（按 qty_per_base 从小到大）是 POS 实际使用的包装；
 * - 没有 FMCG 单位时，回退到 Product.packaging_unit / packaging_qty（老数据）。
 * 这里只做展示口径，不修改任何保存字段。
 */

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
