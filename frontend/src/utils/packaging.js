/**
 * 商品包装口径：
 * - 有 FMCG ProductUnit 时，非 base 单位（按 qty_per_base 从小到大）是 POS 实际使用的包装；
 * - 没有 FMCG 单位时，回退到 Product.packaging_unit / packaging_qty（老数据）。
 * 这里只做展示口径，不修改任何保存字段。
 */

import { formatQty } from "./quantity";
import { getLanguage } from "../composables/useI18n";

export function getFmcgPackUnit(part) {
  const units = Array.isArray(part?.units) ? part.units : [];
  return (
    units
      .filter((unit) => unit && !unit.is_base && Number(unit.qty_per_base) > 0)
      .sort((a, b) => Number(a.qty_per_base) - Number(b.qty_per_base))[0] || null
  );
}

/** 所有可选的包装单位（非基础单位），按换算系数升序。 */
export function getPackUnits(part) {
  const units = Array.isArray(part?.units) ? part.units : [];
  return units
    .filter((unit) => unit && !unit.is_base && Number(unit.qty_per_base) > 0)
    .sort((a, b) => Number(a.qty_per_base) - Number(b.qty_per_base));
}

/**
 * 指定销售单位 → 基础单位的换算系数（保留小数，不截断）。
 * "base" / 空 → 1；优先匹配 FMCG 单位 code，其次兼容旧 box/packaging 口径。
 */
export function resolveUnitQtyPerBase(part, unitCode) {
  const code = String(unitCode || "base").trim();
  if (!code || code.toLowerCase() === "base") return 1;
  const units = Array.isArray(part?.units) ? part.units : [];
  const match = units.find((unit) => String(unit?.code || "") === code);
  if (match && Number(match.qty_per_base) > 0) return Number(match.qty_per_base);
  const folded = code.toLowerCase();
  const packName = String(part?.packaging_unit || "").trim().toLowerCase();
  if (folded === "box" || folded === "packaging" || (packName && folded === packName)) {
    return getEffectivePackQty(part);
  }
  return 1;
}

/** 指定销售单位的展示名；找不到时回退到基础/包装口径。 */
export function resolveUnitLabel(part, unitCode) {
  const code = String(unitCode || "base").trim();
  if (!code || code.toLowerCase() === "base") return getEffectiveBaseUnit(part);
  const units = Array.isArray(part?.units) ? part.units : [];
  const match = units.find((unit) => String(unit?.code || "") === code);
  if (match) return match.name || match.code || code;
  const folded = code.toLowerCase();
  if (folded === "box" || folded === "packaging") return getEffectivePackUnit(part);
  return code;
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

const UNIT_LABELS = {
  zh: {
    UNIDAD: "个", UNIDADES: "个", UNIT: "个", UNITS: "个",
    CAJA: "箱", CAJAS: "箱", BOX: "箱", BOXES: "箱",
    BULTO: "包", BULTOS: "包", PACK: "包", PACKS: "包",
    PAQUETE: "包", PAQUETES: "包", BUNDLE: "包", BUNDLES: "包",
    DOCENA: "打", DOCENAS: "打", DOZEN: "打",
    PAR: "双", PARES: "双", PAIR: "双", PAIRS: "双",
    KILO: "公斤", KILOGRAMO: "公斤", KG: "公斤",
    LITRO: "升", LITROS: "升", L: "升",
    GRAMO: "克", GRAMOS: "克", G: "克",
  },
  en: {
    UNIDAD: "Unit", UNIDADES: "Units",
    CAJA: "Box", CAJAS: "Boxes",
    BULTO: "Pack", BULTOS: "Packs",
    PAQUETE: "Pack", PAQUETES: "Packs",
    DOCENA: "Dozen", DOCENAS: "Dozen",
    PAR: "Pair", PARES: "Pairs",
    KILO: "kg", KILOGRAMO: "kg", KG: "kg",
    LITRO: "L", LITROS: "L", L: "L",
    GRAMO: "g", GRAMOS: "g", G: "g",
  },
};

/** 库存单位展示名；只映射通用单位，商品自定义单位保持原文。 */
export function formatStockUnit(unitName) {
  const text = String(unitName || "").trim();
  if (!text) return "";
  const lang = getLanguage();
  const map = UNIT_LABELS[lang];
  if (!map) return text;
  const key = text
    .toUpperCase()
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "");
  return map[key] || text;
}

/**
 * 库存展示口径：按包装拆成「N Caja + M Unidad」。
 * 没有包装（packaging_qty <= 1）时只显示基础单位，避免出现「1 Unidad · 5 Unidad」。
 * 单位展示名按当前语言映射（Caja → 箱 / Caja，不套用词库里的“收银台”）。
 */
export function formatStockBreakdown(part) {
  const stock = Number(part?.stock);
  const baseUnit = getEffectiveBaseUnit(part);
  const baseUnitText = formatStockUnit(baseUnit) || baseUnit;
  if (!Number.isFinite(stock)) return `0 ${baseUnitText}`;

  const packQty = getEffectivePackQty(part);
  const packUnit = getEffectivePackUnit(part);
  const packUnitText = formatStockUnit(packUnit) || packUnit;
  if (packQty <= 1 || !packUnit || packUnit === baseUnit) {
    return `${formatQty(stock)} ${baseUnitText}`;
  }

  const sign = stock < 0 ? "-" : "";
  const abs = Math.abs(stock);
  const packs = Math.floor(abs / packQty);
  const remainder = Number((abs - packs * packQty).toFixed(3));
  const parts = [];
  if (packs > 0) parts.push(`${formatQty(packs)} ${packUnitText}`);
  if (remainder > 0 || packs === 0) parts.push(`${formatQty(remainder)} ${baseUnitText}`);
  return `${sign}${parts.join(" + ")}`;
}
