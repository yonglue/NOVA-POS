// 三档定价唯一真相：按客户类型取价，分级价 <= 0 时回退零售价（防 0 元售出事故）
export function pickPrice(part, clientType) {
  if (!part) return 0;
  const retail = Number(part.price) || 0;
  const tier = (clientType || "Regular").trim();
  if (tier === "Taller") {
    const v = Number(part.taller_price) || 0;
    return v > 0 ? v : retail;
  }
  if (tier === "Mayorista") {
    const v = Number(part.mayorista_price) || 0;
    return v > 0 ? v : retail;
  }
  return retail;
}
