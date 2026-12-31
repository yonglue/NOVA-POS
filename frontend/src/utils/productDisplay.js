// 商品默认值展示：后端把无品牌/默认分类统一存为 GENERAL / General，
// 只读界面按当前语言显示，编辑表单仍以原始值提交，避免改坏业务数据。
export function displayProductBrand(brand, fallback = "") {
  const text = String(brand ?? "").trim();
  if (!text || text.toUpperCase() === "GENERAL") return fallback || "GENERAL";
  return text;
}

export function displayProductCategory(category, fallback = "") {
  const text = String(category ?? "").trim();
  if (!text || text.toLowerCase() === "general") return fallback || "General";
  return text;
}
