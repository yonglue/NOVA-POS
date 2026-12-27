// @ts-check
/** 统一预览器的纸张 / 引擎快速切换：把同一业务单据的 A4、预印、80/58 mm 归到一组。 */
export const PREVIEW_GROUPS = {
  sales_order: "ventas",
  control_interno: "ventas",
  sales_receipt: "ventas",
};

export const PREVIEW_PAPER_ORDER = ["a4", "a5", "letter", "preprint", "thermal80", "thermal58", "label"];

export const PREVIEW_PAPER_SHORT = {
  a4: "A4",
  a5: "A5",
  letter: "Carta",
  preprint: "Preimpreso",
  thermal80: "80 mm",
  thermal58: "58 mm",
  label: "Etiqueta",
};

export const previewPaperShort = (paper) => PREVIEW_PAPER_SHORT[paper] || paper;

export const previewGroupOf = (docType) => PREVIEW_GROUPS[docType] || docType;

export const printComboKey = (combo) => `${combo?.doc_type}:${combo?.paper}:${combo?.renderer}`;

export function rendererKindLabel(renderer) {
  if (renderer === "html") return "Navegador";
  if (renderer === "escpos") return "ESC/POS";
  if (renderer === "pdf") return "PDF";
  return renderer || "";
}

function rendererRank(combo, current) {
  if (current && combo.renderer === current.renderer) return 0;
  if (combo.renderer === "html") return 1;
  if (combo.renderer === "pdf") return 2;
  if (combo.renderer === "escpos") return 4;
  return 3;
}

/**
 * 返回统一预览器需要的两组切换项：
 * - papers：同一业务单据下每种纸张一个入口；跨单据切换时优先当前引擎，否则选有浏览器预览的 HTML。
 * - renderers：当前「单据 + 纸张」可用的渲染引擎（如 HTML / ESC/POS）。
 */
export function buildPreviewSwitcher(combos, current) {
  const all = Array.isArray(combos) ? combos.filter(Boolean) : [];
  if (!current) return { group: "", siblings: [], papers: [], renderers: [] };
  const group = previewGroupOf(current.doc_type);
  const siblings = all.filter((combo) => previewGroupOf(combo.doc_type) === group);
  const byPaper = new Map();
  for (const combo of siblings) {
    const existing = byPaper.get(combo.paper);
    if (!existing) {
      byPaper.set(combo.paper, combo);
      continue;
    }
    const comboRank = rendererRank(combo, current);
    const existingRank = rendererRank(existing, current);
    if (comboRank < existingRank) byPaper.set(combo.paper, combo);
    else if (comboRank === existingRank && combo.renderer === "html" && existing.renderer !== "html") {
      byPaper.set(combo.paper, combo);
    }
  }
  const paperOrder = (paper) => {
    const index = PREVIEW_PAPER_ORDER.indexOf(paper);
    return index < 0 ? 99 : index;
  };
  const papers = [...byPaper.values()]
    .sort((a, b) => paperOrder(a.paper) - paperOrder(b.paper))
    .map((combo) => ({ paper: combo.paper, label: previewPaperShort(combo.paper), combo }));
  const renderers = siblings.filter(
    (combo) => combo.doc_type === current.doc_type && combo.paper === current.paper,
  );
  return { group, siblings, papers, renderers };
}
