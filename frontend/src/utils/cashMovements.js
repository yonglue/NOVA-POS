// @ts-check
// 班中现金动作分类：与后端 app/services/shifts.py 的 MOVEMENT_CATEGORY_LABELS 保持一致。
// 词条源文为西语，中文/英文翻译在 locales/phrasebook.js。

const CATEGORIES = [
  { value: "OPENING_FLOAT", label: "Reposición de fondo" },
  { value: "WITHDRAWAL", label: "Retiro de efectivo" },
  { value: "DEPOSIT", label: "Depósito en caja fuerte" },
  { value: "CHANGE", label: "Vuelto" },
  { value: "ADJUSTMENT", label: "Ajuste" },
  { value: "EXPENSE", label: "Gasto" },
  { value: "OTHER", label: "Otro" },
];

export const CASH_MOVEMENT_CATEGORIES = CATEGORIES;

/**
 * @param {string | null | undefined} code
 * @returns {string} 西语词条 key（可直接交给 $tv/localize）
 */
export function cashMovementCategoryKey(code) {
  const raw = String(code || "").trim().toUpperCase();
  const found = CATEGORIES.find((item) => item.value === raw);
  return found ? found.label : "Otro";
}
