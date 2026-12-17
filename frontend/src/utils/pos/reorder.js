// 历史订单重新加入购物车：数量/单位沿用原单，价格按当前价目表重算。
// 不复用历史单价，避免把过期价格带进新单；sku 已下架或找不到时跳过。
import { getEffectivePackQty, getFmcgPackUnit } from "../packaging";
import { pickPrice } from "../pricing";
import { toMoney } from "../money";

export function buildReorderRow(part, item, priceTier = "Normal") {
  if (!part) return null;
  const rawQty = Number(item?.quantity);
  if (!Number.isFinite(rawQty) || rawQty <= 0) return null;

  const historicalUnit = String(item?.unit_code || "base").trim().toLowerCase();
  const packagingQty = getEffectivePackQty(part);
  const packUnit = getFmcgPackUnit(part);
  const hasPackaging =
    packagingQty > 1 && Boolean(packUnit || part?.packaging_unit);
  const isBase =
    !historicalUnit ||
    historicalUnit === "base" ||
    !hasPackaging;
  const qty = isBase
    ? rawQty
    : Math.max(1, Math.trunc(rawQty));
  const unitCode = isBase ? "base" : (packUnit?.code || "box");
  const basePrice = Number(pickPrice(part, priceTier) || 0);
  const packagingPrice = toMoney(basePrice * packagingQty);

  return {
    id: part.id,
    oem: part.oem,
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
    base_quantity: qty * (isBase ? 1 : packagingQty),
    base_unit: part.base_unit || "Unidad",
    packaging_unit: part.packaging_unit || packUnit?.name || "Caja",
    packaging_qty: packagingQty,
    units: Array.isArray(part.units) ? part.units : [],
    has_any_units:
      (Array.isArray(part.units) && part.units.length > 0) ||
      Boolean(part.has_any_units),
  };
}