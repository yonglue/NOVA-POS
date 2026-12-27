// @ts-check
// 历史订单重新加入购物车：数量/单位沿用原单，价格按当前价目表重算。
// 不复用历史单价，避免把过期价格带进新单；sku 已下架或找不到时跳过。
import { getEffectivePackQty, getFmcgPackUnit } from "../packaging";
import { pickPrice } from "../pricing";
import { toMoney } from "../money";

export function buildReorderRow(part, item, priceTier = "Normal") {
  if (!part) return null;
  const rawQty = Number(item?.quantity);
  if (!Number.isFinite(rawQty) || rawQty <= 0) return null;

  const units = Array.isArray(part?.units) ? part.units : [];
  const historicalCode = String(item?.unit_code || "base").trim();
  const folded = historicalCode.toLowerCase();
  const matchedUnit = units.find(
    (unit) => String(unit?.code || "").trim().toLowerCase() === folded,
  );
  const defaultPackQty = getEffectivePackQty(part);
  const defaultPackUnit = getFmcgPackUnit(part);
  const packName = String(part?.packaging_unit || "").trim();
  const hasPackaging =
    defaultPackQty > 1 &&
    Boolean(defaultPackUnit || (packName && packName !== "↑"));

  const isBase = !folded || folded === "base" || !hasPackaging;
  let unitCode = "base";
  let packagingQty = 1;
  let packagingUnit = packName || defaultPackUnit?.name || "Caja";

  if (!isBase) {
    if (matchedUnit && Number(matchedUnit.qty_per_base) > 0) {
      // 多级包装：历史单用了第二级包装（如 box）就按该单位保留，不退回默认包装。
      unitCode = matchedUnit.code;
      packagingQty = Number(matchedUnit.qty_per_base);
      packagingUnit = matchedUnit.name || matchedUnit.code || packagingUnit;
    } else if (
      folded === "box" ||
      folded === "packaging" ||
      (packName && folded === packName.toLowerCase())
    ) {
      unitCode = defaultPackUnit?.code || "box";
      packagingQty = defaultPackQty;
      packagingUnit = defaultPackUnit?.name || packagingUnit;
    } else {
      unitCode = defaultPackUnit?.code || "box";
      packagingQty = defaultPackQty;
      packagingUnit = defaultPackUnit?.name || packagingUnit;
    }
  }

  const qty = isBase ? rawQty : Math.max(1, rawQty);
  const basePrice = Number(pickPrice(part, priceTier) || 0);
  const packagingPrice = toMoney(basePrice * packagingQty);

  return {
    id: part.id,
    code: part.code,
    name: part.name,
    brand: part.brand || "GENERAL",
    price: isBase ? basePrice : packagingPrice,
    base_price: basePrice,
    price_tier: priceTier,
    tier_manual: false,
    packaging_price: packagingPrice,
    cost_price: part.cost_price || 0,
    image_url: part.image_url || "",
    stock: part.stock,
    tax_rate: part.tax_rate ?? 0.16,
    quantity: qty,
    base_unit_allows_decimal: Boolean(part.base_unit_allows_decimal),
    unit_code: unitCode,
    base_quantity: Number((qty * packagingQty).toFixed(4)),
    base_unit: part.base_unit || "Unidad",
    packaging_unit: packagingUnit,
    packaging_qty: packagingQty,
    units,
    has_any_units:
      units.length > 0 || Boolean(part.has_any_units),
  };
}
