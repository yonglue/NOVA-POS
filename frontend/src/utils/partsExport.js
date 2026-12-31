/** 商品导出范围与参数（PC / 移动端共用，避免一端忽略搜索或展示无权限的范围）。 */
export function partsExportScopeKeys(canViewCost) {
  return canViewCost ? ["all", "low"] : ["low"];
}

export function defaultPartsExportScope(canViewCost) {
  return canViewCost ? "all" : "low";
}

export function buildPartsExportParams(scope, { lang, format, q = "" } = {}) {
  const params = { lang, format };
  const query = String(q || "").trim();
  if (scope === "low" && query) params.q = query;
  return params;
}