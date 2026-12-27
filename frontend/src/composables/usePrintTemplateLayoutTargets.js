import { computed } from "vue";

export const A4_LAYOUT_BLOCKS = ["header", "parties", "items", "totals", "payments", "notes", "signatures"];
export const A4_POSITION_DOCS = ["sales_order", "quotation", "purchase_order"];
export const PDF_FREE_LAYOUT_PAPERS = ["a4", "a5", "letter"];
export const LABEL_LAYOUT_BLOCKS = ["name", "barcode", "price", "product_code", "type"];
export const LAYOUT_STYLE_DEFAULTS = {
  font_scale: 100,
  align: "auto",
  padding_mm: 0,
  border: false,
  border_width_mm: 0.3,
  border_color: "#94a3b8",
  background_color: "",
};
export const LAYOUT_STYLE_KEYS = Object.keys(LAYOUT_STYLE_DEFAULTS);

/**
 * 判断当前模板是否支持自由排版，以及排版模式是否处于激活态。
 */
export function usePrintTemplateLayoutTargets({ current, draft, family, previewHtml, layoutMode }) {
  const isLabelLayoutTarget = computed(
    () => Boolean(draft.value && current.value && current.value.doc_type === "label" && family.value === "label" && previewHtml.value),
  );
  const isA4LayoutTarget = computed(
    () => Boolean(
      draft.value &&
        current.value &&
        PDF_FREE_LAYOUT_PAPERS.includes(current.value.paper) &&
        current.value.renderer === "pdf" &&
        family.value === "pdf" &&
        A4_POSITION_DOCS.includes(current.value.doc_type) &&
        previewHtml.value,
    ),
  );
  const isLayoutTarget = computed(() => isLabelLayoutTarget.value || isA4LayoutTarget.value);
  const isLayoutActive = computed(() => layoutMode.value && isLayoutTarget.value);

  return { isLabelLayoutTarget, isA4LayoutTarget, isLayoutTarget, isLayoutActive };
}