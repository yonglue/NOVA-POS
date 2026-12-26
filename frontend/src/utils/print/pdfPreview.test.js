import { describe, expect, it } from "vitest";
import { PDF_PREVIEW_DOC_TYPES, paginateItemRows, renderPdfPreviewHtml } from "./pdfPreview";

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
  sales_order: ["header", "parties", "items", "totals", "payments"],
  quotation: ["header", "parties", "items", "totals", "payments", "signatures"],
  purchase_order: ["header", "parties", "items", "totals", "signatures", "footer"],
  client_statement: ["header", "parties", "totals", "items", "footer"],
  shift_close: ["header", "parties", "items", "totals", "notes", "signatures", "footer"],
  daily_close: ["header", "parties", "items", "totals", "notes", "signatures", "footer"],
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

  it("mirrors quotation real PDF blocks and defaults", () => {
    const defaults = renderPdfPreviewHtml("quotation", "a4", {
      blocks: blocks(["header", "parties", "meta", "items", "totals", "payments", "notes", "signatures", "footer"]),
    });
    expect(defaults).toContain('data-block-type="header"');
    expect(defaults).toContain("Fecha:");
    expect(defaults).not.toContain('data-block-type="meta"');
    expect(defaults).not.toContain("Estado");
    expect(defaults).not.toContain("Condición");
    expect(defaults).not.toContain("Vencimiento");
    expect(defaults).not.toContain("Entrega estimada");
    expect(defaults).toContain("CONDICIONES");
    expect(defaults).toContain("Precios sujetos a disponibilidad");
    expect(defaults).not.toContain("PAGOS");
    expect(defaults).not.toContain("Sin pagos registrados");
    expect(defaults).not.toContain("OBSERVACIONES");
    expect(defaults).toContain("Recibido por");
    expect(defaults).toContain("Entregado por");
    expect(defaults).not.toContain("Firmado por");
    expect(defaults).not.toContain("Documento de control interno");
    expect(defaults).not.toContain("Descuento");
    expect(defaults).not.toContain("IVA USD");
    expect(defaults).not.toContain('<div class="company-meta">');
    expect(defaults).not.toContain('<div class="head-rule"');
    expect(defaults.indexOf("Subtotal USD")).toBeLessThan(defaults.indexOf("Subtotal Bs"));
    expect(defaults.indexOf("Subtotal Bs")).toBeLessThan(defaults.indexOf("Tasa BCV"));
    expect(defaults.indexOf("Tasa BCV")).toBeLessThan(defaults.indexOf("TOTAL USD:"));
    expect(defaults.indexOf("TOTAL USD:")).toBeLessThan(defaults.indexOf("TOTAL BS:"));
    expect(defaults).toContain('class="currency-totals"');

    const noDual = renderPdfPreviewHtml("quotation", "a4", {
      blocks: [{ type: "totals", enabled: true, options: { dual_currency: false } }],
    });
    expect(noDual).not.toContain("TOTAL USD:");
    expect(noDual).not.toContain("TOTAL BS:");

    const custom = renderPdfPreviewHtml("quotation", "a4", {
      blocks: [
        { type: "header", enabled: true, options: {} },
        { type: "meta", enabled: false, options: {} },
        { type: "notes", enabled: true, options: { text: "Validez 15 dias" } },
        { type: "footer", enabled: true, options: { show_page_numbers: true } },
      ],
    });
    expect(custom).toContain("OBSERVACIONES");
    expect(custom).toContain("Validez 15 dias");
    expect(custom).toContain("Página 1 de 1");
    expect(custom).not.toContain("Fecha:");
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
    expect(html).not.toContain("TOTAL USD:");
    expect(html).not.toContain("IVA USD");
    expect(html).not.toContain("Tasa BCV");
    expect(html).not.toContain("Referencia");
    expect(html).not.toContain("Vuelto");
  });

  it("applies pdf family meta switches on purchase order", () => {
    const html = renderPdfPreviewHtml("purchase_order", "a4", {
      blocks: [
        {
          type: "meta",
          enabled: true,
          options: {
            show_status: false,
            show_terms: false,
            show_due_date: false,
            show_delivery: false,
          },
        },
      ],
    });
    expect(html).not.toContain('data-block-type="meta"');
    expect(html).not.toContain("Estado");
    expect(html).not.toContain("Condición");
    expect(html).not.toContain("Vencimiento");
    expect(html).not.toContain("Entrega estimada");

    const partial = renderPdfPreviewHtml("purchase_order", "a4", {
      blocks: [
        { type: "header", enabled: true, options: {} },
        {
          type: "meta",
          enabled: true,
          options: { show_status: true, show_terms: false, show_due_date: false, show_delivery: false },
        },
      ],
    });
    expect(partial).not.toContain('data-block-type="meta"');
    expect(partial).toContain("Estado: Pendiente");
    expect(partial).not.toContain("Condición");
    expect(partial).not.toContain("Vencimiento");
    expect(partial).not.toContain("Entrega estimada");
  });

  it("mirrors sales_order real PDF defaults and meta-controlled header date", () => {
    const defaults = renderPdfPreviewHtml("sales_order", "a4", {
      blocks: blocks(["header", "parties", "meta", "items", "totals", "payments", "notes"]),
    });
    expect(defaults).toContain("Fecha:");
    expect(defaults).toContain("IVA Bs");
    expect(defaults).not.toContain("Descuento");
    expect(defaults).not.toContain("Vuelto");
    expect(defaults).not.toContain("OBSERVACIONES");
    expect(defaults).not.toContain("Sin observaciones");
    expect(defaults).not.toContain('data-block-type="meta"');

    const withoutMeta = renderPdfPreviewHtml("sales_order", "a4", {
      blocks: [
        { type: "header", enabled: true, options: {} },
        { type: "meta", enabled: false, options: {} },
      ],
    });
    expect(withoutMeta).not.toContain("Fecha:");
  });

  it("mirrors purchase_order real PDF defaults", () => {
    const html = renderPdfPreviewHtml("purchase_order", "a4", {
      blocks: blocks(["header", "parties", "meta", "items", "totals", "payments", "notes", "signatures", "footer"]),
    });
    expect(html).toContain("Estado");
    expect(html).toContain("Entrega estimada");
    expect(html).toContain("TOTAL USD");
    expect(html).not.toContain("$210.00");
    expect(html).toContain("Condición");
    expect(html).toContain("Contado");
    expect(html).not.toContain("PAGOS");
    expect(html).not.toContain("Sin pagos registrados");
    expect(html).not.toContain("OBSERVACIONES");
    expect(html).toContain("Documento de control interno");
  });

  it("mirrors statement, report, payroll and control interno sample formats", () => {
    const statement = renderPdfPreviewHtml("client_statement", "a4", {
      blocks: blocks(["header", "parties", "totals", "items", "footer"]),
    });
    expect(statement).toContain(">25<");

    const shift = renderPdfPreviewHtml("shift_close", "a4", {
      blocks: blocks(["header", "parties", "meta", "items", "totals", "notes", "signatures", "footer"]),
    });
    expect(shift).toContain("Bs 1,000.00");
    expect(shift).toContain("-5.00");
    expect(shift).toContain("Fondo inicial: 50.00 + Bs 0.00");
    expect(shift).not.toContain("Bs. 1,000.00");
    expect(shift).not.toContain("-5,00");

    const daily = renderPdfPreviewHtml("daily_close", "a4", {
      blocks: blocks(["header", "parties", "meta", "items", "totals", "notes", "signatures", "footer"]),
    });
    expect(daily).toContain("-5.00");
    expect(daily).not.toContain("-5,00");

    const slip = renderPdfPreviewHtml("payroll_slip", "a4", {
      blocks: blocks(["header", "items", "totals", "signatures", "footer"]),
    });
    expect(slip).toContain("Bs 0.00 · no se descuentan del neto");
    expect(slip).toContain("Total asignaciones USD: 100.00");
    expect(slip).toContain("Tasa BCV: 36.5000");
    expect(slip).not.toContain("0,00");
    expect(slip).not.toContain("36,5000");
    expect(slip).toContain("COPIA — EMPRESA");
    expect(slip).toContain("LÍNEA DE CORTE");
    expect(slip).toContain("ORIGINAL — TRABAJADOR");
    expect(slip.match(/data-block-type="header"/g)).toHaveLength(1);

    const ci = renderPdfPreviewHtml("control_interno", "preprint", {
      blocks: blocks(["header", "client_block", "meta", "items", "totals", "notes", "signature"]),
    });
    expect(ci).toContain("OBSERVACIONES:");
    expect(ci).not.toContain("Sin observaciones");
    expect(ci).toContain("Unidad");
    expect(ci).toContain("0%");
    expect(ci).toContain("USD 210.00");
    expect(ci).toContain("36.5000 Bs/USD");
    expect(ci).toContain("Bs 7,665.00");
    expect(ci).not.toContain("$210.00");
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

  it("applies statement title text, date format, client fields and overdue highlight", () => {
    const defaults = renderPdfPreviewHtml("client_statement", "a4", {
      blocks: blocks(["header", "parties", "totals", "items", "footer"]),
    });
    expect(defaults).toContain("Estado de Cuenta de Cobro");
    expect(defaults).toContain("2026-11-20");
    expect(defaults).toContain("2026-12-01");
    expect(defaults).toContain('<span class="overdue-red">25</span>');
    expect(defaults).toContain("Av. Bolivar, Valera");
    expect(defaults).toContain("+58 414-1234567");

    const custom = renderPdfPreviewHtml("client_statement", "a4", {
      blocks: [
        {
          type: "header",
          enabled: true,
          options: { title_text: "Estado Personalizado", date_format: "DD/MM/YYYY" },
        },
        {
          type: "parties",
          enabled: true,
          options: { show_client_address: false, show_client_phone: false },
        },
        { type: "items", enabled: true, options: { highlight_overdue: false } },
      ],
    });
    expect(custom).toContain("Estado Personalizado");
    expect(custom).not.toContain("Estado de Cuenta de Cobro");
    expect(custom).toContain("20/11/2026");
    expect(custom).toContain("01/12/2026");
    expect(custom).not.toContain("2026-11-20");
    expect(custom).not.toContain("Av. Bolivar, Valera");
    expect(custom).not.toContain("+58 414-1234567");
    expect(custom).toContain("C001");
    expect(custom).toContain("V-12345678");
    expect(custom).not.toContain('<span class="overdue-red">');
    expect(custom).toContain(">25<");

    const dashed = renderPdfPreviewHtml("client_statement", "a4", {
      blocks: [
        { type: "header", enabled: true, options: { date_format: "DD-MM-YYYY" } },
        { type: "items", enabled: true, options: {} },
      ],
    });
    expect(dashed).toContain("20-11-2026");
    expect(dashed).toContain("01-12-2026");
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
    expect(ci).not.toContain('data-col-key="code"');
    expect(ci).toContain("TOTAL<br>REF.");
    expect(ci).toContain("TOTAL<br>BS");
    expect(ci).toContain("fila(s) más");
    expect(ci).not.toContain("Total Bs");
    expect(ci).not.toContain("Tasa de cambio BCV");
  });

  it("applies payslip column, company field and net emphasis switches", () => {
    const baseTypes = ["header", "items", "totals", "signatures", "footer"];
    const defaults = renderPdfPreviewHtml("payroll_slip", "a4", {
      blocks: blocks(baseTypes),
    });
    for (const label of ["Asig. Bs", "Asig. USD", "Ded. Bs", "Ded. USD"]) {
      expect(defaults).toContain(label);
    }
    expect(defaults).toContain("Valera, Trujillo");
    expect(defaults).toContain("Tel: +58 271-0000000");
    expect(defaults).toContain('<div class="net-row">');
    expect(defaults).toContain("Total asignaciones Bs");
    expect(defaults).toContain("Total deducciones USD");

    const custom = renderPdfPreviewHtml("payroll_slip", "a4", {
      blocks: [
        { type: "header", enabled: true, options: { show_address: false, show_phone: false } },
        {
          type: "items",
          enabled: true,
          options: { show_asig_bs: false, show_ded_bs: false },
        },
        { type: "totals", enabled: true, options: { emphasize_net: false } },
        { type: "signatures", enabled: true, options: {} },
      ],
    });
    expect(custom).not.toContain(">Asig. Bs<");
    expect(custom).not.toContain(">Ded. Bs<");
    expect(custom).toContain(">Asig. USD<");
    expect(custom).toContain(">Ded. USD<");
    expect(custom).not.toContain("Valera, Trujillo");
    expect(custom).not.toContain("+58 271-0000000");
    expect(custom).not.toContain("Total asignaciones Bs");
    expect(custom).not.toContain("Total deducciones Bs");
    expect(custom).toContain("Total asignaciones USD");
    expect(custom).toContain("Total deducciones USD");
    expect(custom).toContain('<div class="net-row plain">');
    expect(custom).toContain("NETO A PAGAR");
  });

  it("applies control interno client fields, extra columns and print offsets", () => {
    const baseTypes = ["header", "client_block", "meta", "items", "totals", "notes", "signature"];
    const defaults = renderPdfPreviewHtml("control_interno", "preprint", {
      blocks: blocks(baseTypes),
    });
    for (const label of ["TELÉFONO:", "DIRECCIÓN:", ">IVA %<", ">TOTAL<br>REF.<", ">TOTAL<br>BS<"]) {
      expect(defaults).toContain(label);
    }
    expect(defaults).not.toContain("transform:translate");

    const custom = renderPdfPreviewHtml("control_interno", "preprint", {
      blocks: [
        { type: "header", enabled: true, options: {} },
        {
          type: "client_block",
          enabled: true,
          options: { show_client_phone: false, show_client_address: false },
        },
        { type: "meta", enabled: true, options: { offset_x_mm: 4, offset_y_mm: 3 } },
        {
          type: "items",
          enabled: true,
          options: { show_iva: false, show_total_ref: false, show_total_bs: false },
        },
        { type: "totals", enabled: true, options: {} },
        { type: "notes", enabled: true, options: {} },
      ],
    });
    expect(custom).not.toContain("TELÉFONO:");
    expect(custom).not.toContain("DIRECCIÓN:");
    expect(custom).not.toContain(">IVA %<");
    expect(custom).not.toContain("TOTAL<br>REF.");
    expect(custom).not.toContain("TOTAL<br>BS");
    expect(custom).toContain("DESCRIPCIÓN");
    expect(custom).toContain("Total USD");
    expect(custom).toContain('class="print-layer" style="transform:translate(15.12px, 11.34px)"');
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

  it("applies pdf family logo, watermark, company fields, zebra, subtotal and signature labels", () => {
    const html = renderPdfPreviewHtml("sales_order", "a4", {
      blocks: [
        {
          type: "header",
          enabled: true,
          options: { show_logo: true, watermark_text: "CONFIDENCIAL", watermark_color: "#ef4444" },
        },
        {
          type: "parties",
          enabled: true,
          options: { show_rif: false, show_address: false, show_phone: false, show_email: false },
        },
        { type: "items", enabled: true, options: { striped: false } },
        { type: "totals", enabled: true, options: { show_subtotal: false } },
        {
          type: "signatures",
          enabled: true,
          options: { first_label: "Entrega", second_label: "Recibe" },
        },
      ],
    });
    expect(html).toContain('<span class="logo-box">LOGO</span>');
    expect(html).toContain('<div class="watermark" style="color:#ef4444">CONFIDENCIAL</div>');
    const partiesStart = html.indexOf('data-block-type="parties"');
    const partiesEnd = html.indexOf('data-block-type="items"');
    const partiesHtml = html.slice(partiesStart, partiesEnd);
    expect(partiesHtml).not.toContain("RIF: J-12345678-9");
    expect(partiesHtml).not.toContain("Valera, Trujillo");
    expect(partiesHtml).not.toContain("Tel. empresa");
    expect(partiesHtml).not.toContain("Tel. vendedor");
    expect(partiesHtml).toContain("Av. Bolivar, Valera");
    expect(html).toContain("no-stripe");
    expect(html).not.toContain("Subtotal USD");
    expect(html).not.toContain("Subtotal Bs");
    expect(html).toContain("TOTAL USD:");
    expect(html).toContain("Entrega");
    expect(html).toContain("Recibe");
    expect(html).not.toContain("Firmado por");
  });

  it("hides purchase order email and base row and shows generic signature labels", () => {
    const html = renderPdfPreviewHtml("purchase_order", "a4", {
      blocks: [
        { type: "header", enabled: true, options: {} },
        { type: "parties", enabled: true, options: { show_email: false } },
        { type: "totals", enabled: true, options: { show_subtotal: false } },
        {
          type: "signatures",
          enabled: true,
          options: { first_label: "Firma entrega", second_label: "Firma recibe" },
        },
      ],
    });
    expect(html).not.toContain("a@b.com");
    expect(html).not.toContain("Base USD");
    expect(html).toContain("Firma entrega");
    expect(html).toContain("Firma recibe");
    expect(html).not.toContain("Firma quien entrega");
  });

  it("sizes pages for a5 and letter", () => {
    const a5 = renderPdfPreviewHtml("sales_order", "a5", allOptions({
      header: { __enabled: true },
    }));
    expect(a5).toContain("width: 560px");
    const letter = renderPdfPreviewHtml("sales_order", "letter", { blocks: blocks(["header"]) });
    expect(letter).toContain("width: 817px");
  });

  it("applies report meta, fiscal summary and totals row switches", () => {
    const shift = renderPdfPreviewHtml("shift_close", "a4", {
      blocks: [
        { type: "header", enabled: true, options: {} },
        {
          type: "parties",
          enabled: true,
          options: { show_fiscal_base: false, show_fiscal_iva: false },
        },
        {
          type: "meta",
          enabled: true,
          options: { show_closing: false, show_internal_note: false },
        },
        { type: "items", enabled: true, options: {} },
        {
          type: "totals",
          enabled: true,
          options: { show_bcv_rate: false, show_opening_float: false },
        },
        { type: "notes", enabled: true, options: {} },
        { type: "signatures", enabled: true, options: {} },
        { type: "footer", enabled: true, options: {} },
      ],
    });
    expect(shift).toContain("Apertura:");
    expect(shift).not.toContain("Cierre:");
    expect(shift).toContain("Cerró:");
    expect(shift).not.toContain("arqueo de caja");
    expect(shift).not.toContain("Tasa BCV");
    expect(shift).toContain("Ventas del día (USD)");
    expect(shift).toContain("Diferencia total (USD equiv.)");
    expect(shift).not.toContain("Base imponible");
    expect(shift).not.toContain(">IVA<");
    expect(shift).toContain("IGTF");

    const daily = renderPdfPreviewHtml("daily_close", "a4", {
      blocks: [
        { type: "header", enabled: true, options: {} },
        {
          type: "parties",
          enabled: true,
          options: { show_daily_sales: false, show_fiscal_igtf: false },
        },
        {
          type: "meta",
          enabled: true,
          options: {
            show_operation_date: false,
            show_issued_at: false,
            show_closed_shifts: false,
          },
        },
        { type: "items", enabled: true, options: {} },
        {
          type: "totals",
          enabled: true,
          options: { show_shifts: false, show_system_total: false, show_real_total: false },
        },
        { type: "notes", enabled: true, options: {} },
        { type: "signatures", enabled: true, options: {} },
        { type: "footer", enabled: true, options: {} },
      ],
    });
    expect(daily).not.toContain("Fecha de operación:");
    expect(daily).not.toContain("Emitido:");
    expect(daily).not.toContain("Turnos cerrados:");
    expect(daily).not.toContain("Ventas del día:");
    expect(daily).toContain("Base imponible");
    expect(daily).toContain(">IVA<");
    expect(daily).not.toContain("IGTF");
    expect(daily).not.toContain("Turnos consolidados");
    expect(daily).not.toContain("Sistema total");
    expect(daily).not.toContain("Real total");
    expect(daily).toContain("Diferencia total (USD equiv.)");
  });
});

describe("pdf preview custom item headers", () => {
  it("replaces item column headers with label_* when provided", () => {
    const html = renderPdfPreviewHtml("sales_order", "a4", {
      blocks: [
        { type: "header", enabled: true, options: {} },
        { type: "parties", enabled: true, options: {} },
        {
          type: "items",
          enabled: true,
          options: { label_qty: "Cantidad", label_total: "Importe total" },
        },
        { type: "totals", enabled: true, options: {} },
        { type: "footer", enabled: true, options: {} },
      ],
    });
    expect(html).toContain("Cantidad");
    expect(html).toContain("Importe total");
  });
});

describe("pdf preview empty order notes", () => {
  it("does not invent an OBSERVACIONES placeholder for orders without notes", () => {
    const orderBlocks = [
      { type: "header", enabled: true, options: {} },
      { type: "items", enabled: true, options: {} },
      { type: "notes", enabled: true, options: {} },
    ];
    for (const hide of [false, true]) {
      const html = renderPdfPreviewHtml("sales_order", "a4", {
        settings: { hide_empty_blocks: hide },
        blocks: orderBlocks,
      });
      expect(html).not.toContain("OBSERVACIONES");
      expect(html).not.toContain("Sin observaciones");
    }
  });
});

describe("pdf preview table columns config", () => {
  it("reorders, hides, resizes, aligns and renames columns", () => {
    const columns = [
      { key: "item_no", visible: false, width: 0, align: "auto", label: "" },
      { key: "code", visible: true, width: 20, align: "left", label: "SKU" },
      { key: "desc", visible: true, width: 40, align: "left", label: "" },
      { key: "unit_price", visible: true, width: 10, align: "auto", label: "" },
      { key: "qty", visible: true, width: 10, align: "center", label: "" },
      { key: "total", visible: true, width: 20, align: "right", label: "Importe" },
    ];
    const html = renderPdfPreviewHtml("sales_order", "a4", {
      settings: { hide_empty_blocks: false },
      blocks: [
        { type: "header", enabled: false, options: {} },
        { type: "items", enabled: true, options: { columns } },
        { type: "totals", enabled: false, options: {} },
      ],
    });
    expect(html).toContain('<col style="width:20.00%">');
    expect(html).toContain('<col style="width:40.00%">');
    expect(html).not.toContain(">Item</th>");
    expect(html).toContain(">SKU</th>");
    expect(html).toContain(">Importe</th>");
    expect(html).toContain('<th data-col-key="total" style="text-align:right">Importe</th>');
    expect(html).toContain('<th data-col-key="qty" style="text-align:center">Cant.</th>');
    expect(html.indexOf(">SKU</th>")).toBeLessThan(html.indexOf(">Descripción</th>"));
  });
});

describe("pdf preview payroll and preprint columns plus fine layout params", () => {
  it("applies payroll column order/labels and syncs totals visibility", () => {
    const columns = [
      { key: "asig_usd", visible: true, width: 40, align: "auto", label: "USD ganado" },
      { key: "concept", visible: true, width: 0, align: "left", label: "Rubro" },
      { key: "ded_bs", visible: true, width: 0, align: "auto", label: "" },
      { key: "ded_usd", visible: true, width: 0, align: "auto", label: "" },
      { key: "asig_bs", visible: false, width: 0, align: "auto", label: "" },
    ];
    const html = renderPdfPreviewHtml("payroll_slip", "a4", {
      blocks: [
        { type: "header", enabled: true, options: { title_text: "RECIBO PERSONALIZADO" } },
        { type: "items", enabled: true, options: { columns } },
        { type: "totals", enabled: true, options: {} },
      ],
    });
    expect(html).toContain("RECIBO PERSONALIZADO");
    expect(html).not.toContain("RECIBO DE PAGO");
    expect(html).toContain("Rubro");
    expect(html).toContain("USD ganado");
    expect(html).not.toContain("Asig. Bs");
    expect(html).toContain("Total asignaciones USD");
    expect(html).not.toContain("Total asignaciones Bs");
    expect(html.indexOf("USD ganado")).toBeLessThan(html.indexOf("Rubro"));
  });

  it("applies control interno columns and custom two-line header label", () => {
    const columns = [
      { key: "qty", visible: true, width: 20, align: "left", label: "CANTIDAD" },
      { key: "desc", visible: true, width: 40, align: "auto", label: "" },
      { key: "code", visible: true, width: 0, align: "auto", label: "" },
      { key: "unit", visible: true, width: 0, align: "auto", label: "" },
      { key: "total_ref", visible: true, width: 0, align: "auto", label: "" },
      { key: "total_bs", visible: true, width: 0, align: "auto", label: "TOTAL BOLIVARES" },
      { key: "unit_price", visible: false, width: 0, align: "auto", label: "" },
      { key: "iva", visible: false, width: 0, align: "auto", label: "" },
    ];
    const html = renderPdfPreviewHtml("control_interno", "preprint", {
      blocks: [
        { type: "header", enabled: true, options: {} },
        { type: "client_block", enabled: true, options: {} },
        { type: "meta", enabled: true, options: {} },
        { type: "items", enabled: true, options: { columns } },
        { type: "totals", enabled: true, options: {} },
      ],
    });
    expect(html).toContain("CANTIDAD");
    expect(html).toContain(">TOTAL BOLIVARES</th>");
    expect(html).not.toContain("TOTAL<br>BS");
    expect(html).not.toContain(">IVA %</th>");
    expect(html.indexOf("CANTIDAD")).toBeLessThan(html.indexOf(">DESCRIPCIÓN</th>"));
  });

  it("applies custom title, page margin and row/header height vars", () => {
    const html = renderPdfPreviewHtml("sales_order", "a4", {
      blocks: [
        { type: "header", enabled: true, options: { title_text: "PEDIDO PERSONALIZADO", page_margin_mm: 20 } },
        { type: "items", enabled: true, options: { row_height_mm: 10, header_height_mm: 8 } },
      ],
    });
    expect(html).toContain("PEDIDO PERSONALIZADO");
    expect(html).not.toContain("FORMA LIBRE");
    expect(html).toContain("padding: 20mm 20mm 20mm");  // 页边距与真实 PDF 对齐（20mm）
    expect(html).toContain("--row-pad-y:3.60mm");
    expect(html).toContain("--head-pad-y:2.60mm");
  });
});

describe("control interno preview table font size options", () => {
  it("applies independent header/body classes on preprint preview", () => {
    const html = renderPdfPreviewHtml("control_interno", "preprint", {
      blocks: [
        {
          type: "items",
          enabled: true,
          options: { header_font_size: "large", body_font_size: "small" },
        },
      ],
    });
    expect(html).toContain('class="data tight head-large body-small"');
  });
});

describe("pdf preview table font size options", () => {
  it("uses header/body font classes with legacy font_size as fallback", () => {
    const fallback = renderPdfPreviewHtml("sales_order", "a4", {
      blocks: [{ type: "items", enabled: true, options: { font_size: "large" } }],
    });
    expect(fallback).toContain("head-large");
    expect(fallback).toContain("compact");
    expect(fallback).toContain("body-large");

    const separate = renderPdfPreviewHtml("sales_order", "a4", {
      blocks: [
        {
          type: "items",
          enabled: true,
          options: { font_size: "large", header_font_size: "small", body_font_size: "normal" },
        },
      ],
    });
    expect(separate).toContain('class="data compact head-small body-normal"');
    expect(separate).not.toContain('class="data compact head-large body-normal"');
  });
});

describe("pdf preview template positions", () => {
  it("applies x/width styles to pdf-family blocks only when positions exist", () => {
    const html = renderPdfPreviewHtml("sales_order", "a4", {
      blocks: blocks(["header", "parties", "items", "totals"]),
      positions: {
        header: { x_mm: 12.5, w_mm: 120 },
        items: { x_mm: 6 },
      },
    });
    expect(html).toContain('data-block-type="header" style="margin-left:12.5mm;width:120mm"');
    expect(html).toContain('data-block-type="items" style="margin-left:6mm"');
    expect(html).toContain('data-block-type="parties">');

    const plain = renderPdfPreviewHtml("sales_order", "a4", {
      blocks: blocks(["header", "items"]),
    });
    expect(plain).not.toContain('data-block-type="header" style=');
    expect(plain).not.toContain('data-block-type="items" style=');
  });

  it("wraps positioned non-item blocks in shrink-fit container", () => {
    const html = renderPdfPreviewHtml("quotation", "a4", {
      blocks: blocks(["header", "parties", "items", "totals", "payments"]),
      positions: {
        header: { x_mm: 0, y_mm: 0, w_mm: 178, h_mm: 20 },
        parties: { x_mm: 0, y_mm: 23, w_mm: 178, h_mm: 30 },
        items: { x_mm: 0, y_mm: 57, w_mm: 178, h_mm: 150 },
        totals: { x_mm: 0, y_mm: 215, w_mm: 178, h_mm: 32 },
        payments: { x_mm: 0, y_mm: 248, w_mm: 80, h_mm: 20 },
      },
    });
    expect(html).toContain('<div class="pdf-fit"><div class="doc-head">');
    const itemsStart = html.indexOf('data-block-type="items"');
    const itemsEnd = html.indexOf("</section>", itemsStart);
    expect(html.slice(itemsStart, itemsEnd)).not.toContain("pdf-fit");
    expect(html).toContain('class="currency-totals"');
  });

  it("renders A4 two-dimensional boxes with x/y/width/height and payments", () => {
    const html = renderPdfPreviewHtml("sales_order", "a4", {
      blocks: blocks(["header", "parties", "meta", "items", "totals", "payments", "notes", "footer"]),
      positions: {
        header: { x_mm: 24, y_mm: 22, w_mm: 120, h_mm: 28 },
        parties: { x_mm: 10, y_mm: 58, w_mm: 168, h_mm: 34 },
        items: { x_mm: 8, y_mm: 98, w_mm: 160, h_mm: 66 },
        totals: { x_mm: 100, y_mm: 176, w_mm: 60, h_mm: 42 },
        payments: { x_mm: 10, y_mm: 176, w_mm: 70, h_mm: 32 },
        notes: { x_mm: 10, y_mm: 222, w_mm: 170, h_mm: 18 },
      },
    });
    expect(html).toContain('class="pdf-canvas positioned"');
    expect(html).toContain('class="page-wrap" data-page-wrap="1"');
    expect(html).toContain("Página 1");
    expect(html).toContain('data-content-w-mm="178" data-content-h-mm="247"');
    expect(html).toContain('data-block-type="header" style="left:24mm;top:22mm;width:120mm;height:28mm"');
    expect(html).toContain('data-block-type="items" style="left:8mm;top:98mm;width:160mm;height:66mm"');
    expect(html).toContain('data-block-type="payments" style="left:10mm;top:176mm;width:70mm;height:32mm"');
    expect(html).not.toContain('data-block-type="meta"');
    expect(html).not.toContain('data-block-type="footer"');
  });

  it("uses the logical A4 canvas scaled to A5 and Letter for 2D positions", () => {
    const positions = {
      header: { x_mm: 24, y_mm: 22, w_mm: 120, h_mm: 28 },
      items: { x_mm: 8, y_mm: 98, w_mm: 160, h_mm: 66 },
      payments: { x_mm: 10, y_mm: 176, w_mm: 70, h_mm: 32 },
    };
    const a5 = renderPdfPreviewHtml("sales_order", "a5", {
      blocks: blocks(["header", "items", "payments"]),
      positions,
    });
    expect(a5).toContain("width: 560px");
    expect(a5).toContain('class="paper-stage"');
    expect(a5).toContain('class="paper-page"');
    expect(a5).toContain("transform: scale(");
    expect(a5).toContain('data-content-w-mm="178" data-content-h-mm="247"');
    expect(a5).toContain('data-block-type="header" style="left:24mm;top:22mm;width:120mm;height:28mm"');
    expect(a5).toContain('data-block-type="payments" style="left:10mm;top:176mm;width:70mm;height:32mm"');

    const letter = renderPdfPreviewHtml("quotation", "letter", {
      blocks: blocks(["header", "items"]),
      positions,
    });
    expect(letter).toContain("width: 817px");
    expect(letter).toContain('class="paper-stage"');
    expect(letter).toContain('data-content-w-mm="178" data-content-h-mm="247"');
  });

  it("lays out blocks without 2D coordinates sequentially in A4 absolute mode", () => {
    const html = renderPdfPreviewHtml("sales_order", "a4", {
      blocks: blocks(["header", "items"]),
      positions: {
        header: { x_mm: 0, y_mm: 0, w_mm: 178, h_mm: 24 },
      },
    });
    expect(html).toContain('data-block-type="items" style="left:0mm;top:0mm;width:178mm;height:30mm"');
  });
});


describe("pdf preview item pagination", () => {
  it("splits rows by first-block height and later full-page height", () => {
    expect(paginateItemRows([20, 20, 20, 20, 20], 10, 60, 50)).toEqual({
      firstCount: 2,
      laterCounts: [2, 1],
    });
  });

  it("keeps all rows on the first page when they fit", () => {
    expect(paginateItemRows([20, 20], 10, 120, 200)).toEqual({
      firstCount: 2,
      laterCounts: [],
    });
  });

  it("forces progress when a row alone exceeds the page capacity", () => {
    expect(paginateItemRows([300, 20], 10, 40, 100)).toEqual({
      firstCount: 1,
      laterCounts: [1],
    });
  });

  it("caps rows per page below the height capacity", () => {
    expect(paginateItemRows([20, 20, 20, 20, 20], 10, 200, 200, 2)).toEqual({
      firstCount: 2,
      laterCounts: [2, 1],
    });
  });

  it("marks positioned A4 items with rows_per_page for the paginator", () => {
    const html = renderPdfPreviewHtml("sales_order", "a4", {
      blocks: [
        { type: "header", enabled: true, options: {} },
        { type: "items", enabled: true, options: { rows_per_page: 18 } },
      ],
      positions: { items: { x_mm: 0, y_mm: 60, w_mm: 150, h_mm: 120 } },
    });
    expect(html).toContain('data-rows-per-page="18"');
  });
});

describe("pdf preview block style fields", () => {
  it("applies font scale, alignment, padding, border and background to positioned blocks", () => {
    const html = renderPdfPreviewHtml("sales_order", "a4", {
      blocks: blocks(["header", "items"]),
      positions: {
        header: {
          x_mm: 10, y_mm: 12, w_mm: 150, h_mm: 30,
          font_scale: 125, align: "center", padding_mm: 2.5,
          border: true, border_width_mm: 0.8,
          border_color: "#cc0000", background_color: "#fff2cc",
        },
        items: { x_mm: 0, y_mm: 60, w_mm: 178, h_mm: 90 },
      },
    });
    expect(html).toContain(
      'data-block-type="header" data-block-align="center" style="left:10mm;top:12mm;width:150mm;height:30mm;font-size:125%;text-align:center;padding:2.5mm;border:0.8mm solid #cc0000;background:#fff2cc"',
    );
    expect(html).toContain('.pdf-block[data-block-align="center"], .pdf-block[data-block-align="center"] * { text-align: center !important; }');
    expect(html).toContain('data-block-type="items" style="left:0mm;top:60mm;width:178mm;height:90mm"');
  });

  it("keeps default block markup unchanged when no style fields are set", () => {
    const html = renderPdfPreviewHtml("sales_order", "a4", {
      blocks: blocks(["header"]),
      positions: { header: { x_mm: 24, y_mm: 22, w_mm: 120, h_mm: 28 } },
    });
    expect(html).toContain('data-block-type="header" style="left:24mm;top:22mm;width:120mm;height:28mm"');
    expect(html).not.toContain('data-block-type="header" data-block-align');
  });
});

describe("pdf preview page chrome and landscape", () => {
  it("renders client statement preview in landscape A4 with centered document heading", () => {
    const html = renderPdfPreviewHtml("client_statement", "a4", {
      blocks: blocks(["header", "parties", "totals", "items"]),
    });
    expect(html).toContain("width: 1123px");
    expect(html).toContain("height: 794px");
    expect(html).toContain('class="statement-title"');
    expect(html).not.toContain('class="page-frame"');
  });

  it("draws the outer page frame for orders and reports but not statement or payroll", () => {
    for (const family of ["sales_order", "quotation", "purchase_order", "shift_close", "daily_close"]) {
      const html = renderPdfPreviewHtml(family, "a4");
      expect(html, family).toContain('class="page-frame"');
      expect(html, family).toContain("left:14mm;right:14mm;top:14mm;bottom:30mm");
    }
    for (const family of ["client_statement", "payroll_slip", "control_interno"]) {
      const html = renderPdfPreviewHtml(family, "a4");
      expect(html, family).not.toContain('class="page-frame"');
    }
  });
});

describe("pdf preview A4 free elements", () => {
  it("renders text, data fields, lines, rectangles and row/free containers", () => {
    const html = renderPdfPreviewHtml("quotation", "a4", {
      blocks: blocks(["header", "parties", "items", "totals"]),
      elements: [
        { id: "titulo", type: "text", text: "Pedido especial", x_mm: 10, y_mm: 8, w_mm: 70, h_mm: 8, font_weight: "bold", font_size: 12, align: "center", valign: "middle", border: true, border_width_mm: 0.5, border_color: "#cc0000", padding_mm: 1 },
        { id: "num", type: "field", field: "doc_no", x_mm: 90, y_mm: 8, w_mm: 60, h_mm: 8, color: "#1155cc" },
        { id: "empresa", type: "field", field: "company_name", x_mm: 10, y_mm: 20, w_mm: 80, h_mm: 8, uppercase: true },
        { id: "linea", type: "line", line_style: "dashed", x_mm: 10, y_mm: 30, w_mm: 90, h_mm: 3, color: "#334155", border_width_mm: 0.4 },
        { id: "fondo", type: "rect", x_mm: 10, y_mm: 38, w_mm: 50, h_mm: 14, background_color: "#fef3c7", border: true },
        { id: "fila", type: "group", group_layout: "row", gap_mm: 2, padding_mm: 1, border: true, x_mm: 10, y_mm: 58, w_mm: 150, h_mm: 16 },
        { id: "fila_empresa", type: "field", field: "company_name", parent_id: "fila", w_mm: 0, h_mm: 0 },
        { id: "fila_texto", type: "text", text: "GRUPO-HIJO", parent_id: "fila", w_mm: 0, h_mm: 0 },
        { id: "libre", type: "group", group_layout: "free", x_mm: 100, y_mm: 80, w_mm: 60, h_mm: 24 },
        { id: "libre_hijo", type: "text", text: "DENTRO-LIBRE", parent_id: "libre", x_mm: 4, y_mm: 5, w_mm: 40, h_mm: 7 },
        { id: "oculto", type: "text", text: "NO-DEBE-SALIR", enabled: false, x_mm: 10, y_mm: 90, w_mm: 40, h_mm: 7 },
      ],
    });
    expect(html).toContain('class="custom-el-layer"');
    expect(html).toContain('data-element-id="titulo"');
    expect(html).toContain("Pedido especial");
    expect(html).toContain("font-size:16px");
    expect(html).toContain("font-weight:700");
    expect(html).toContain("border:0.5mm solid #cc0000");
    expect(html).toContain("COT-000456");
    expect(html).toContain("VALERY C.A.");
    expect(html).toContain("border-top:0.4mm dashed #334155");
    expect(html).toContain("background:#fef3c7");
    expect(html).toContain("display:flex;flex-direction:row;gap:2mm");
    expect(html).toContain("GRUPO-HIJO");
    expect(html).toContain("left:4mm;top:5mm;width:40mm;height:7mm");
    expect(html).toContain("DENTRO-LIBRE");
    expect(html).not.toContain("NO-DEBE-SALIR");
    expect(html).not.toContain("data-element-id=\"oculto\"");
  });

  it("marks locked and cross-page elements so the preview can rebuild and paginate them", () => {
    const html = renderPdfPreviewHtml("quotation", "a4", {
      blocks: blocks(["header", "parties", "items", "totals"]),
      elements: [
        { id: "bloqueado", type: "text", text: "FIJO", locked: true, page_scope: "all", x_mm: 10, y_mm: 8, w_mm: 70, h_mm: 8 },
        { id: "ultima", type: "text", text: "ULTIMA", page_scope: "last", x_mm: 10, y_mm: 20, w_mm: 70, h_mm: 8 },
      ],
    });
    expect(html).toContain('data-element-id="bloqueado"');
    expect(html).toContain('data-element-locked="1"');
    expect(html).toContain('data-element-scope="all"');
    expect(html).toContain('data-element-id="ultima"');
    expect(html).toContain('data-element-scope="last"');
  });

  it("ignores elements on documents that do not support A4 free layout", () => {
    const html = renderPdfPreviewHtml("client_statement", "a4", {
      blocks: blocks(["header", "parties", "totals", "items"]),
      elements: [{ id: "a", type: "text", text: "NO-APLICA", x_mm: 0, y_mm: 0, w_mm: 50, h_mm: 8 }],
    });
    expect(html).not.toContain('<div class="custom-el-layer">');
    expect(html).not.toContain("NO-APLICA");
  });

  it("renders QR code data fields with selectable payload and alignment", () => {
    const html = renderPdfPreviewHtml("quotation", "a4", {
      blocks: blocks(["header", "parties", "items", "totals"]),
      elements: [
        { id: "qr_sum", type: "field", field: "qr_code", qr_content: "summary", qr_ec: "M", x_mm: 10, y_mm: 10, w_mm: 30, h_mm: 24, align: "center", valign: "middle" },
        { id: "qr_custom", type: "field", field: "qr_code", qr_content: "custom", qr_text: "https://example.com/q/1", x_mm: 50, y_mm: 10, w_mm: 24, h_mm: 24, align: "right", valign: "bottom", border: true, border_width_mm: 0.4 },
        { id: "qr_items", type: "field", field: "qr_code", qr_content: "items", qr_ec: "M", x_mm: 10, y_mm: 40, w_mm: 24, h_mm: 24 },
        { id: "qr_payment", type: "field", field: "qr_code", qr_content: "payment", qr_ec: "M", x_mm: 40, y_mm: 40, w_mm: 24, h_mm: 24 },
      ],
    });
    expect(html).toContain('data-element-id="qr_sum"');
    expect(html).toContain('data-element-id="qr_custom"');
    expect(html).toContain('data-element-id="qr_items"');
    expect(html).toContain('data-element-id="qr_payment"');
    expect(html).toContain('data-element-type="field"');
    expect(html).toContain('xmlns="http://www.w3.org/2000/svg"');
    expect(html).toContain("shape-rendering=\"crispEdges\"");
    expect(html).toContain("justify-content:center;align-items:center");
    expect(html).toContain("justify-content:flex-end;align-items:flex-end");
    expect(html).toContain("width:24mm;height:24mm");
    const qrSvgs = html.match(/xmlns="http:\/\/www\.w3\.org\/2000\/svg"/g) || [];
    expect(qrSvgs.length).toBeGreaterThanOrEqual(4);
    const paymentMarkup = html.slice(html.indexOf('data-element-id="qr_payment"'));
    const summaryMarkup = html.slice(html.indexOf('data-element-id="qr_sum"'));
    const paymentRects = (paymentMarkup.match(/<g fill="#000">([\s\S]*?)<\/g>/) || [])[1];
    const summaryRects = (summaryMarkup.match(/<g fill="#000">([\s\S]*?)<\/g>/) || [])[1];
    expect(paymentRects).toBeTruthy();
    expect(summaryRects).toBeTruthy();
    expect(paymentRects).not.toBe(summaryRects);
  });

  it("shows a QR placeholder when custom content exceeds capacity", () => {
    const html = renderPdfPreviewHtml("quotation", "a4", {
      blocks: blocks(["header", "parties", "items", "totals"]),
      elements: [
        { id: "qr_big", type: "field", field: "qr_code", qr_content: "custom", qr_text: "中".repeat(500), qr_ec: "H", x_mm: 10, y_mm: 10, w_mm: 24, h_mm: 24 },
      ],
    });
    expect(html).toContain("background:#fee2e2");
    expect(html).toContain(">QR<");
  });

  it("renders shape elements, symbols, corner radius and flips", () => {
    const html = renderPdfPreviewHtml("quotation", "a4", {
      blocks: blocks(["header", "parties", "items", "totals"]),
      elements: [
        { id: "sh_round", type: "shape", shape: "rounded_rect", x_mm: 10, y_mm: 10, w_mm: 30, h_mm: 20, corner_radius_mm: 4, background_color: "#fef3c7", border: true, border_width_mm: 0.4, border_color: "#334155" },
        { id: "sh_circle", type: "shape", shape: "circle", x_mm: 10, y_mm: 35, w_mm: 20, h_mm: 10, background_color: "#dcfce7", border: true },
        { id: "sh_tri", type: "shape", shape: "triangle", x_mm: 35, y_mm: 35, w_mm: 20, h_mm: 14, background_color: "#e0e7ff", border: true },
        { id: "sh_check", type: "shape", shape: "check", x_mm: 60, y_mm: 10, w_mm: 14, h_mm: 14, color: "#16a34a", border_width_mm: 0.8, flip_h: true },
        { id: "sh_arrow", type: "shape", shape: "arrow_right", x_mm: 60, y_mm: 35, w_mm: 24, h_mm: 12, color: "#2563eb", border_width_mm: 0.8, flip_v: true },
      ],
    });
    expect(html).toContain('data-element-type="shape"');
    expect(html).toContain('viewBox="0 0 30 20"');
    expect(html).toContain('<rect x="0" y="0" width="30" height="20" rx="4" ry="4" fill="#fef3c7" stroke="#334155" stroke-width="0.4"');
    expect(html).not.toContain("border:0.4mm solid #334155");
    expect(html).toContain('viewBox="0 0 20 10"');
    expect(html).toContain('<circle cx="10" cy="5" r="5"');
    expect(html).toContain('<polygon points="10,0 20,14 0,14"');
    expect(html).toContain('stroke="#16a34a" stroke-width="0.8"');
    expect(html).toContain("transform:scaleX(-1)");
    expect(html).toContain("transform:scaleY(-1)");
    expect(html).toContain('d="M 1.96 7.28 L 5.6 10.92 L 12.04 3.08"');
  });
});

describe("pdf preview page orientation", () => {
  it("defaults client statement to landscape and honors explicit orientation for PDF templates", () => {
    const statement = renderPdfPreviewHtml("client_statement", "a4", { blocks: blocks(docTypes.client_statement) });
    expect(statement).toContain("width: 1123px");
    expect(statement).toContain("min-height: 794px");

    const portrait = renderPdfPreviewHtml("sales_order", "a4", {
      orientation: "portrait",
      blocks: blocks(docTypes.sales_order),
    });
    expect(portrait).toContain("width: 794px");
    expect(portrait).toContain("min-height: 1123px");

    const landscape = renderPdfPreviewHtml("sales_order", "a4", {
      orientation: "landscape",
      blocks: blocks(docTypes.sales_order),
    });
    expect(landscape).toContain("width: 1123px");
    expect(landscape).toContain("min-height: 794px");

    const statementPortrait = renderPdfPreviewHtml("client_statement", "a4", {
      orientation: "portrait",
      blocks: blocks(docTypes.client_statement),
    });
    expect(statementPortrait).toContain("width: 794px");
  });
});
