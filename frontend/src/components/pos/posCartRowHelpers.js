import { pickPrice, normalizeTier } from "../../utils/pricing";
import { lineAmountCents } from "../../utils/pos/calc";
import { normalizeQty } from "../../utils/quantity";
import {
  getEffectivePackQty,
  getFmcgPackUnit,
  getPackUnits,
  resolveUnitQtyPerBase,
} from "../../utils/packaging";

/** 收银购物车表格的纯行模型：空行/购物车行构造、单位换算、价格与库存计算。 */
export function createPosCartHelpers({ props }) {
const randomKey = () =>
  `line-${Date.now()}-${Math.random().toString(16).slice(2, 9)}`;

const blankRow = (key = randomKey()) => ({
  _key: key,
  _codeQuery: "",
  _descQuery: "",
  code: "",
  id: null,
  name: "",
  brand: "GENERAL",
  stock: 0,
  price: 0,
  base_price: 0,
  packaging_price: 0,
  cost_price: 0,
  image_url: "",
  tax_rate: 0.16,
  quantity: 1,
  base_unit_allows_decimal: false,
  unit_code: "base",
  base_quantity: 1,
  base_unit: "Unidad",
  packaging_unit: "",
  packaging_qty: 1,
  units: [],
  has_any_units: false,
  discount_percent: 0,
});

const rowFromItem = (item) => ({
  ...blankRow(),
  ...item,
  _key: randomKey(),
  _codeQuery: "",
  _descQuery: "",
  quantity: normalizeQty(item.quantity, {
    allowDecimal:
      (item.unit_code || "base") === "base" &&
      Boolean(item.base_unit_allows_decimal),
    min:
      (item.unit_code || "base") === "base" &&
      Boolean(item.base_unit_allows_decimal)
        ? 0.001
        : 1,
  }),
  price: Number(item.price) || 0,
  price_tier: normalizeTier(item.price_tier || props.clientType),
  discount_percent: Number(item.discount_percent) || 0,
});

const FMCG_BASE_FALLBACK = "Unidad";
const FMCG_BOX_FALLBACK = "Caja";

const fmcgUnit = (row, isBase) => {
  const units = Array.isArray(row?.units) ? row.units : [];
  return units.find((unit) => Boolean(unit.is_base) === isBase);
};

const baseUnitLabel = (row) => {
  const fmcgBase = fmcgUnit(row, true);
  const raw = String(fmcgBase?.name || row?.base_unit || "").trim();
  // 自定义基础单位名原样展示；只有空值/占位符才回退。
  if (!raw || raw === "↑") return FMCG_BASE_FALLBACK;
  return raw;
};

const packagingUnitLabel = (row) => {
  const fmcgBox = fmcgUnit(row, false);
  const raw = String(fmcgBox?.name || row?.packaging_unit || "").trim();
  if (!raw || raw === "↑") return FMCG_BOX_FALLBACK;
  return raw;
};

const hasPackagingUnit = (row) =>
  (Number(row?.packaging_qty) > 1 &&
    Boolean(row?.packaging_unit && row.packaging_unit !== "↑")) ||
  (Array.isArray(row?.units) &&
    row.units.some((unit) => !unit.is_base && Number(unit.qty_per_base) > 0));

/** 单位下拉的全部选项：基础单位 + 所有包装单位（按换算系数升序）。 */
const unitOptions = (row) => {
  const packs = getPackUnits(row);
  const options = [
    { value: "base", label: baseUnitLabel(row) },
    ...packs.map((unit) => ({
      value: unit.code,
      label: String(unit.name || unit.code || "").trim() || unit.code,
    })),
  ];
  // 老数据没有 FMCG units 表，只配了 Product.packaging_qty：仍需保留一个包装选项，
  // 否则历史草稿/挂单里的 unit_code="box" 在下拉框里会变成空白。
  if (packs.length === 0 && hasPackagingUnit(row)) {
    const legacyCode =
      row.unit_code && row.unit_code !== "base" ? row.unit_code : "box";
    options.push({ value: legacyCode, label: packagingUnitLabel(row) });
  }
  return options;
};

const partForRow = (row) =>
  (props.partsList || []).find(
    (candidate) =>
      candidate?.code === row?.code &&
      (candidate?.brand || "GENERAL") === (row?.brand || "GENERAL"),
  ) || null;

const unitsPerLineFor = (source, unitCode) => {
  if (!unitCode || unitCode === "base") return 1;
  const qty = resolveUnitQtyPerBase(source, unitCode);
  return Number.isFinite(qty) && qty > 0 ? qty : 1;
};

const defaultPackQtyFor = (source) => getEffectivePackQty(source);

// 搜索下拉：Mayor 默认按包装单位加购，价格/库存口径也跟着用默认包装单位；
// Detal 仍按基础单位。库存统一用「N Caja + M Unidad」拆解。
const suggestedUnit = (part) => {
  if (props.forceWholesale) {
    const packQty = getEffectivePackQty(part);
    const pack = getFmcgPackUnit(part);
    const packLabel = String(pack?.name || part?.packaging_unit || "").trim();
    if (packQty > 1 && packLabel && (pack || part?.packaging_unit)) {
      return {
        code: pack?.code || "box",
        qty: packQty,
        label: packLabel,
        isBase: false,
      };
    }
  }
  return { code: "base", qty: 1, label: baseUnitLabel(part), isBase: true };
};

const rowBaseQty = (row) =>
  Number(((Number(row?.quantity) || 0) * unitsPerLineFor(row, row?.unit_code)).toFixed(4));

const isLowStock = (row) => {
  const available = Number(row?.stock ?? 0);
  const needed = rowBaseQty(row);
  return needed > 0 && needed > available;
};

const lineTotal = (row) => lineAmountCents(row, props.discountPercent) / 100;
const listPrice = (part) => {
  const price = Number(pickPrice(part, props.clientType) || 0);
  return price * (1 - Math.min(100, Math.max(0, Number(props.discountPercent) || 0)) / 100);
};
const searchUnitPrice = (part) => listPrice(part) * suggestedUnit(part).qty;

  return {
    blankRow,
    rowFromItem,
    baseUnitLabel,
    packagingUnitLabel,
    hasPackagingUnit,
    unitOptions,
    partForRow,
    unitsPerLineFor,
    defaultPackQtyFor,
    suggestedUnit,
    rowBaseQty,
    isLowStock,
    lineTotal,
    listPrice,
    searchUnitPrice,
  };
}
