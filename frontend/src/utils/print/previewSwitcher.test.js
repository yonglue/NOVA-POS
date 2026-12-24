import { describe, expect, it } from "vitest";
import {
  buildPreviewSwitcher,
  previewGroupOf,
  previewPaperShort,
  rendererKindLabel,
} from "./previewSwitcher";

const combos = [
  { doc_type: "sales_order", paper: "a4", renderer: "pdf", doc_label: "FORMA LIBRE" },
  { doc_type: "sales_order", paper: "a5", renderer: "pdf", doc_label: "FORMA LIBRE" },
  { doc_type: "quotation", paper: "a4", renderer: "pdf", doc_label: "Cotización" },
  { doc_type: "control_interno", paper: "preprint", renderer: "pdf", doc_label: "Control Interno (preimpreso)" },
  { doc_type: "sales_receipt", paper: "thermal80", renderer: "html", doc_label: "Recibo de caja" },
  { doc_type: "sales_receipt", paper: "thermal80", renderer: "escpos", doc_label: "Recibo de caja" },
  { doc_type: "sales_receipt", paper: "thermal58", renderer: "html", doc_label: "Recibo de caja" },
  { doc_type: "sales_receipt", paper: "thermal58", renderer: "escpos", doc_label: "Recibo de caja" },
  { doc_type: "label", paper: "label", renderer: "html", doc_label: "Etiqueta de precio" },
];

describe("unified preview switcher", () => {
  it("groups sales variants but keeps unrelated documents separate", () => {
    expect(previewGroupOf("sales_order")).toBe("ventas");
    expect(previewGroupOf("control_interno")).toBe("ventas");
    expect(previewGroupOf("sales_receipt")).toBe("ventas");
    expect(previewGroupOf("quotation")).toBe("quotation");
    const quotation = buildPreviewSwitcher(combos, combos[2]);
    expect(quotation.papers.map((p) => p.paper)).toEqual(["a4"]);
    const label = buildPreviewSwitcher(combos, combos[8]);
    expect(label.papers.map((p) => p.paper)).toEqual(["label"]);
  });

  it("offers A4 / preprint / 80 / 58 mm in one paper row and prefers previewable HTML for thermal", () => {
    const switcher = buildPreviewSwitcher(combos, combos[0]);
    expect(switcher.papers.map((p) => p.combo.doc_type)).toEqual([
      "sales_order",
      "sales_order",
      "control_interno",
      "sales_receipt",
      "sales_receipt",
    ]);
    expect(switcher.papers.map((p) => p.label)).toEqual(["A4", "A5", "Preimpreso", "80 mm", "58 mm"]);
    const thermal80 = switcher.papers.find((p) => p.paper === "thermal80");
    expect(thermal80.combo.renderer).toBe("html");
    expect(buildPreviewSwitcher(combos, combos[4]).papers.find((p) => p.paper === "thermal80").combo.renderer).toBe("html");
  });

  it("keeps the chosen renderer on other papers and lists render engines for the current paper", () => {
    const escpos = buildPreviewSwitcher(combos, combos[5]);
    expect(escpos.papers.find((p) => p.paper === "thermal58").combo.renderer).toBe("escpos");
    expect(escpos.renderers.map((c) => c.renderer)).toEqual(["html", "escpos"]);
    const html = buildPreviewSwitcher(combos, combos[4]);
    expect(html.renderers.map((c) => c.renderer)).toEqual(["html", "escpos"]);
    expect(buildPreviewSwitcher(combos, combos[0]).renderers.map((c) => c.renderer)).toEqual(["pdf"]);
  });

  it("formats friendly paper and renderer labels", () => {
    expect(previewPaperShort("thermal80")).toBe("80 mm");
    expect(previewPaperShort("preprint")).toBe("Preimpreso");
    expect(rendererKindLabel("html")).toBe("Navegador");
    expect(rendererKindLabel("escpos")).toBe("ESC/POS");
  });
});
