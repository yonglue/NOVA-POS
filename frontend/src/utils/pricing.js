// 四档定价唯一真相：按价格档取价，档位价 <= 0 时回退 Normal（防 0 元售出事故）
// 档位：Normal / Mayor 1 / Mayor 2 / Mayor 3
// 兼容历史客户类型与旧数据：Regular→Normal，Mayorista→Mayor 1，Especial/Taller→Mayor 2。

export const PRICE_TIERS = ["Normal", "Mayor 1", "Mayor 2", "Mayor 3"];

const TIER_ALIASES = {
  normal: "Normal",
  regular: "Normal",
  "mayor 1": "Mayor 1",
  mayorista: "Mayor 1",
  "mayorista 1": "Mayor 1",
  mayor1: "Mayor 1",
  "mayor 2": "Mayor 2",
  mayor2: "Mayor 2",
  "mayorista 2": "Mayor 2",
  especial: "Mayor 2",
  taller: "Mayor 2",
  "mayor 3": "Mayor 3",
  mayor3: "Mayor 3",
  "mayorista 3": "Mayor 3",
};

export function normalizeTier(tier) {
  const key = String(tier || "").trim().toLowerCase();
  return TIER_ALIASES[key] || "Normal";
}

export function pickPrice(part, tier) {
  if (!part) return 0;
  const retail = Number(part.price) || 0;
  const normalized = normalizeTier(tier);
  const tierPrice = {
    "Normal": retail,
    "Mayor 1": Number(part.mayorista_price) || 0,
    "Mayor 2": Number(part.taller_price) || 0,
    "Mayor 3": Number(part.mayor3_price) || 0,
  }[normalized];
  return tierPrice > 0 ? tierPrice : retail;
}
