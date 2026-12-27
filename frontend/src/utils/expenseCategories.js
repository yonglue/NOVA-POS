// @ts-check
// 支出分类：PC 端 Gastos 与移动端快速登记共用同一套选项。
// value 落库保持稳定的西班牙语；展示文案走 $tv/localize。
export const EXPENSE_CUSTOM_CATEGORY = "__custom__";

export const EXPENSE_CATEGORY_VALUES = [
  "Alquiler",
  "Servicios",
  "Flete",
  "Impuestos",
  "Compra de mercancía",
  "Mantenimiento",
  "Publicidad",
  "Comisiones bancarias",
  "Empaques",
  "Oficina",
  "Limpieza",
  "Seguridad",
  "Seguros",
  "Capacitación",
  "Viáticos",
  "Varios",
];

export const EXPENSE_CATEGORY_OPTIONS = [
  ...EXPENSE_CATEGORY_VALUES.map((value) => ({ value, labelKey: value })),
  { value: EXPENSE_CUSTOM_CATEGORY, labelKey: "Otros (personalizado)" },
];

export const isKnownExpenseCategory = (value) =>
  EXPENSE_CATEGORY_VALUES.includes(String(value || "").trim());

/** 把下拉值 + 自定义输入解析成真正落库的 category。 */
export const resolveExpenseCategory = (category, customCategory) => {
  const raw = String(category || "").trim();
  if (raw === EXPENSE_CUSTOM_CATEGORY) return String(customCategory || "").trim();
  return raw;
};
