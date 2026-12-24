import { describe, expect, it } from "vitest";
import { PDF_PREVIEW_DOC_TYPES, renderPdfPreviewHtml } from "./pdfPreview";

const blocks = (types) =>
  types.map((type) => ({ type, enabled: true, options: {} }));

const allOptions = (overrides = {}) => ({
  blocks: Object.entries(overrides).map(([type, options]) => ({
    type,
    enabled: options.__enabled !== false,
    options: { ...options, __enabled: undefined },
  })),
});

const docTypes = {
  sales_order: ["header", "parties", "meta", "items", "totals", "payments", "notes", "footer"],
  quotation: ["header", "parties", "meta", "items", "totals", "payments", "notes", "footer"],
  purchase_order: ["header", "parties", "meta", "items", "totals", "payments", "notes", "signatures", "footer"],
  client_statement: ["header", "parties", "totals", "items", "footer"],
  shift_close: ["header", "parties", "meta", "items", "totals", "notes", "signatures", "footer"],
  daily_close: ["header", "parties", "meta", "items", "totals", "notes", "signatures", "footer"],
  payroll_slip: ["header", "items", "totals", "signatures", "footer"],
  control_interno: ["header", "client_block", "meta", "items", "totals", "notes", "signature"],
};

describe("pdf preview html", () => {
  it("renders every supported doc type with draggable data-block-type sections", () => {
    for (const docType of PDF_PREVIEW_DOC_TYPES) {
      const html = renderPdfPreviewHtml(docType, "a4", { blocks: blocks(docTypes[docType]) });
      expect(html).toContain("<!DOCTYPE html>");
      for (const type of docTypes[docType]) {
        expect(html).toContain(`data-block-type="${type}"`);
      }
    }
  });

  it("follows template block order", () => {
    const html = renderPdfPreviewHtml("sales_order", "a4", {
      blocks: blocks(["footer", "items", "header"]),
    });
    expect(html.indexOf('data-block-type="footer"')).toBeLessThan(html.indexOf('data-block-type="items"'));
    expect(html.indexOf('data-block-type="items"')).toBeLessThan(html.indexOf('data-block-type="header"'));
  });

  it("applies pdf family column and header switches", () => {
    const html = renderPdfPreviewHtml("sales_order", "a4", {
      blocks: [
        { type: "header", enabled: true, options: { show_title: false, title_color: "#0f766e" } },
        { type: "items", enabled: true, options: { show_item_no: false, show_code: false, show_qty: false } },
        { type: "totals", enabled: true, options: { dual_currency: false, show_tax: false, show_bcv_rate: false } },
        { type: "payments", enabled: true, options: { show_reference: false, show_change: false } },
      ],
    });
    expect(html).not.toContain("FORMA LIBRE");
    expect(html).not.toContain(">Código<");
    expect(html).not.toContain(">Item<");
    expect(html).not.toContain(">Cant.<");
    expect(html).toContain("Descripción");
    expect(html).not.toContain("TOTAL BS:");
    expect(html).not.toContain("IVA USD");
    expect(html).not.toContain("Tasa BCV");
    expect(html).not.toContain("Referencia");
    expect(html).not.toContain("Vuelto");
  });

  it("applies statement switches", () => {
    const html = renderPdfPreviewHtml("client_statement", "a4", {
      blocks: [
        { type: "header", enabled: true, options: { show_title: true, show_date: false } },
        { type: "totals", enabled: true, options: { show_overdue: false } },
        { type: "items", enabled: true, options: { show_paid: false, show_days_overdue: false } },
        { type: "footer", enabled: true, options: { show_page_numbers: false, text: "Pie propio" } },
      ],
    });
    expect(html).toContain("Estado de Cuenta de Cobro");
    expect(html).not.toContain("Fecha de Emisión");
    expect(html).toContain("Deuda Total:");
    expect(html).not.toContain("Monto Vencido");
    expect(html).not.toContain("Pagado");
    expect(html).not.toContain("Vencidos");
    expect(html).not.toContain("Página 1 de 1");
    expect(html).toContain("Pie propio");
  });

  it("applies report, payslip and control interno switches", () => {
    const report = renderPdfPreviewHtml("shift_close", "a4", {
      blocks: [
        { type: "items", enabled: true, options: { show_system: false, show_real: false } },
        { type: "notes", enabled: true, options: { text: "Nota extra Z" } },
        { type: "signatures", enabled: true, options: { first_label: "Cajero" } },
      ],
    });
    expect(report).not.toContain(">Sistema<");
    expect(report).not.toContain(">Real<");
    expect(report).toContain(">Diferencia<");
    expect(report).toContain("Fondo inicial");
    expect(report).toContain("Nota extra Z");
    expect(report).toContain("Cajero");
    expect(report).not.toContain("Contado por");

    const daily = renderPdfPreviewHtml("daily_close", "a4", {
      blocks: [{ type: "items", enabled: true, options: { show_cashier: false, show_closed_at: false } }],
    });
    expect(daily).not.toContain("Cajero");
    expect(daily).not.toContain("2026-12-23 18:00");

    const slip = renderPdfPreviewHtml("payroll_slip", "a4", {
      blocks: [
        { type: "header", enabled: true, options: { show_company: false, show_doc_no: false } },
        { type: "items", enabled: true, options: { show_employer_contributions: false } },
        { type: "totals", enabled: true, options: { show_payment_status: false } },
        { type: "signatures", enabled: true, options: { left_label: "Firma trabajador", right_label: "Por la empresa" } },
      ],
    });
    expect(slip).not.toContain("VALERY C.A.");
    expect(slip).not.toContain("REC-3-9");
    expect(slip).toContain("NETO A PAGAR");
    expect(slip).not.toContain("Aportes patronales");
    expect(slip).not.toContain("Estado del pago");
    expect(slip).toContain("Firma trabajador");
    expect(slip).toContain("Por la empresa");

    const ci = renderPdfPreviewHtml("control_interno", "preprint", {
      blocks: [
        { type: "header", enabled: true, options: { show_company: false } },
        { type: "client_block", enabled: true, options: { show_client: false } },
        { type: "meta", enabled: true, options: { show_doc_no: false } },
        { type: "items", enabled: true, options: { show_code: false, show_unit_price: false, rows_per_page: 2 } },
        { type: "totals", enabled: true, options: { dual_currency: false, show_rate: false } },
      ],
    });
    expect(ci).not.toContain("VALERY C.A.");
    expect(ci).not.toContain("Cliente Prueba");
    expect(ci).toContain("V-12345678");
    expect(ci).not.toContain("Nro:");
    expect(ci).not.toContain("CÓDIGO");
    expect(ci).not.toContain(">REF.<");
    expect(ci).toContain("TOTAL REF.");
    expect(ci).toContain("fila(s) más");
    expect(ci).not.toContain("Total Bs");
    expect(ci).not.toContain("Tasa de cambio BCV");
  });

  it("ignores unsafe title colors and disabled blocks", () => {
    const html = renderPdfPreviewHtml("sales_order", "a4", {
      blocks: [
        { type: "header", enabled: true, options: { title_color: "red;background:url(x)" } },
        { type: "items", enabled: false, options: {} },
      ],
    });
    expect(html).not.toContain("red;background");
    expect(html).toContain("FORMA LIBRE");
    expect(html).not.toContain('data-block-type="items"');
  });

  it("sizes pages for a5 and letter", () => {
    const a5 = renderPdfPreviewHtml("sales_order", "a5", allOptions({
      header: { __enabled: true },
    }));
    expect(a5).toContain("width: 560px");
    const letter = renderPdfPreviewHtml("sales_order", "letter", { blocks: blocks(["header"]) });
    expect(letter).toContain("width: 817px");
  });
});
