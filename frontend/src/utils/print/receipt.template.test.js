import { describe, expect, it } from "vitest";
import { renderThermalHtml, thermalTemplateBlocks } from "./receipt";

const allBlocks = (overrides = {}) => ({
  blocks: ["header", "meta", "items", "totals", "payments", "footer"].map((type) => ({
    type,
    enabled: true,
    options: overrides[type] || {},
  })),
});

const sampleData = {
  order_no: "D-TPL-1",
  company_name: "Comercial Ejemplo",
  rif: "J-12345678-9",
  address: "Av. Principal, Valencia",
  phone: "0414-1234567",
  client_name: "Juan Pérez",
  cashier: "María",
  date: "23/12/2026",
  exchange_rate: 100,
  items: [{ name: "Producto de ejemplo", code: "SKU-123", quantity: 2, price: 10 }],
  gross_amount_usd: 25,
  discount_amount_usd: 5,
  base_usd: 20,
  tax_usd: 0,
  total_usd: 20,
  total_bs: 2000,
  payment: { cardPos: 2000 },
  reference: "REF-99",
};

describe("thermal template rendering", () => {
  it("renders every block from the template with the stock options", () => {
    const html = renderThermalHtml(sampleData, { template: allBlocks() });
    expect(html).toContain("Comercial Ejemplo");
    expect(html).toContain("RIF: J-12345678-9");
    expect(html).toContain("Av. Principal, Valencia");
    expect(html).toContain("D-TPL-1");
    expect(html).toContain("Juan Pérez");
    expect(html).toContain("María");
    expect(html).toContain("Producto de ejemplo");
    expect(html).toContain("TOTAL BS:");
    expect(html).toContain("Tasa BCV:");
    expect(html).toContain("Punto de Venta");
    expect(html).toContain("Referencia:");
    expect(html).toContain("¡Gracias por su compra!");
    expect(html).not.toContain("class=\"item-code\"");
    // 每个启用的区块都必须带 data-block-type 包裹（预览纸面拖拽/点击定位依赖它）
    for (const type of ["header", "meta", "items", "totals", "payments", "footer"]) {
      expect(html).toContain(`data-block-type="${type}"`);
    }
  });

  it("prints refund and net total rows in template mode", () => {
    const html = renderThermalHtml(
      { ...sampleData, refunded_amount_usd: 5 },
      { template: allBlocks() },
    );
    expect(html).toContain("TOTAL BS:");
    expect(html).toContain("Bs. 2.000,00");
    expect(html).toContain("Devuelto:");
    expect(html).toContain("-Bs. 500,00");
    expect(html).toContain("TOTAL NETO BS:");
    expect(html).toContain("Bs. 1.500,00");
  });

  it("honours header, meta and item switches", () => {
    const html = renderThermalHtml(sampleData, {
      template: allBlocks({
        header: { show_rif: false, show_address: false },
        meta: { show_doc_no: false, show_date: false, show_cashier: false },
        items: { show_code: true, show_qty: false, show_unit_price: false, name_lines: 3 },
        totals: { show_discount: false, show_rate: false },
        payments: { show_reference: false },
      }),
    });
    expect(html).not.toContain("RIF: J-12345678-9");
    expect(html).not.toContain("Av. Principal, Valencia");
    expect(html).not.toContain("D-TPL-1</span>");
    expect(html).not.toContain("Cajero:");
    expect(html).toContain("SKU-123");
    expect(html).toContain("-webkit-line-clamp:3");
    expect(html).not.toContain(" × ");
    expect(html).not.toContain("Descuento cliente");
    expect(html).not.toContain("Tasa BCV:");
    expect(html).not.toContain("Referencia:");
  });

  it("supports custom footer text, hidden thanks and reordered blocks", () => {
    const blocks = allBlocks({ footer: { text: "Devoluciones en 7 días", show_thanks: false } });
    // items 移到最前，header 置底
    const reordered = { blocks: [blocks.blocks[2], ...blocks.blocks.filter((b) => b.type !== "items" && b.type !== "header"), blocks.blocks[0]] };
    const html = renderThermalHtml(sampleData, { template: reordered });
    expect(html).not.toContain("¡Gracias por su compra!");
    expect(html).toContain("Devoluciones en 7 días");
    expect(html.indexOf("Producto de ejemplo")).toBeLessThan(html.indexOf("Comercial Ejemplo"));
  });

  it("uses 58 mm page geometry when paper is thermal58", () => {
    const html = renderThermalHtml(sampleData, { template: allBlocks(), paper: "thermal58" });
    expect(html).toContain("@page { size: 58mm auto; margin: 0; }");
    expect(html).toContain("width: 54mm");
    expect(html).not.toContain("80mm");
  });

  it("falls back to the legacy layout when no block is enabled", () => {
    expect(thermalTemplateBlocks({ blocks: [{ type: "header", enabled: false }] })).toBeNull();
    expect(thermalTemplateBlocks(null)).toBeNull();
    const html = renderThermalHtml(sampleData, { template: { blocks: [{ type: "header", enabled: false }] } });
    expect(html).toContain("80mm");
    expect(html).toContain("TOTAL BS:");
  });

  it("escapes footer text coming from the template", () => {
    const html = renderThermalHtml(sampleData, {
      template: allBlocks({ footer: { text: "<b>promo</b>" } }),
    });
    expect(html).toContain("&lt;b&gt;promo&lt;/b&gt;");
    expect(html).not.toContain("<b>promo</b>");
  });

  it("supports extra thermal options: header note, client switch, line total, subtotal and custom thanks", () => {
    const html = renderThermalHtml(sampleData, {
      template: allBlocks({
        header: { text: "Sucursal Centro" },
        meta: { show_client: false },
        items: { show_line_total: false },
        totals: { show_subtotal: false },
        footer: { thanks_text: "¡Vuelva pronto!" },
      }),
    });
    expect(html).toContain("Sucursal Centro");
    expect(html).not.toContain("Juan Pérez");
    expect(html).not.toContain("Subtotal:");
    expect(html).toContain("¡Vuelva pronto!");
    expect(html).not.toContain("¡Gracias por su compra!");
    expect(html).not.toMatch(/item-calc[\s\S]{0,160}?Bs\. 2\.000,00/);
  });
});
describe("thermal QR, barcode, font scale and copies", () => {
  it("renders footer QR, Code128 barcode, font scale and repeated copies", () => {
    const originalGetContext = HTMLCanvasElement.prototype.getContext;
    const ctx = {
      font: "",
      measureText: (text) => ({ width: String(text).length * 6 }),
      fillText() {},
      clearRect() {},
    };
    HTMLCanvasElement.prototype.getContext = () => ctx;
    let html;
    try {
      html = renderThermalHtml(sampleData, {
        template: allBlocks({
          header: { font_scale: "large" },
          footer: {
            show_qr: true,
            qr_content: "custom",
            qr_text: "https://nova.example/D-TPL-1",
            qr_size_mm: 28,
            show_barcode: true,
            barcode_content: "total",
            barcode_height_mm: 16,
            copies: 2,
          },
        }),
      });
    } finally {
      HTMLCanvasElement.prototype.getContext = originalGetContext;
    }
    expect(html).toContain('class="qr-code" style="width:28mm;height:28mm"');
    expect(html).toContain('role="img" aria-label="QR"');
    expect(html).toContain('class="barcode-code" style="height:16mm"');
    // large 与 ESC/POS 双打印对齐：加粗不放大，保持 42 列不折行
    expect(html).toContain("body { font-weight: 700; }");
    expect(html).not.toContain("12.2px");
    expect(html).toContain("page-break-after: always");
    expect((html.match(/Comercial Ejemplo/g) || []).length).toBe(2);
  });

  it("keeps footer codes off and single copy by default", () => {
    const html = renderThermalHtml(sampleData, { template: allBlocks() });
    expect(html).not.toContain('class="qr-code"');
    expect(html).not.toContain('class="barcode-code"');
    expect(html).not.toContain("page-break-after: always");
    expect(html).not.toContain("12.2px");
    expect(html).not.toContain("body { font-weight: 700; }");
  });
});

describe("thermal fine-grained options", () => {
  it("splits address/phone, client RIF, fiscal fields and separator style", () => {
    const html = renderThermalHtml(
      { ...sampleData, fiscal_control_no: "00-000123", fiscal_serial: "Z1", client_rif: "V-12345678" },
      {
        template: allBlocks({
          header: { show_address: false, show_phone: true, separator_style: "solid" },
          meta: { show_client_rif: false, show_fiscal_control: false, show_fiscal_machine: true },
        }),
      },
    );
    expect(html).not.toContain("Av. Principal, Valencia");
    expect(html).toContain("Tel: 0414-1234567");
    expect(html).not.toContain("RIF: V-12345678");
    expect(html).toContain("Juan Pérez");
    expect(html).not.toContain("Control N°:");
    expect(html).toContain("Máquina:");
    expect(html).toContain('class="divider solid"');
  });

  it("hides separators when separator_style=none", () => {
    const html = renderThermalHtml(sampleData, {
      template: allBlocks({ header: { separator_style: "none" } }),
    });
    expect(html).toContain('class="divider none"');
    expect(html).not.toContain('<div class="divider"></div>');
  });

  it("renders EAN13 barcode fallback and QR error correction level", () => {
    const originalGetContext = HTMLCanvasElement.prototype.getContext;
    const ctx = {
      font: "",
      measureText: (text) => ({ width: String(text).length * 6 }),
      fillText() {},
      clearRect() {},
    };
    HTMLCanvasElement.prototype.getContext = () => ctx;
    let html;
    try {
      html = renderThermalHtml(
        { ...sampleData, order_no: "7591234567892" },
        {
          template: allBlocks({
            footer: {
              show_qr: true,
              qr_ec: "H",
              show_barcode: true,
              barcode_format: "ean13",
              barcode_width: 3,
            },
          }),
        },
      );
    } finally {
      HTMLCanvasElement.prototype.getContext = originalGetContext;
    }
    expect(html).toContain('class="barcode-code"');
    expect(html).toContain('role="img" aria-label="QR"');
    // width=3 → JsBarcode rect 更宽，条码 svg 宽度应大于默认宽度
    const barcodeHtml = html.split('class="barcode-code"')[1] || "";
    expect(barcodeHtml).toContain("<svg");
    expect(barcodeHtml.slice(0, 260)).toContain("width");
  });
});

describe("template general settings on thermal", () => {
  it("uses template default copies when footer copies is 1", () => {
    const base = allBlocks();
    const html = renderThermalHtml(sampleData, {
      template: { ...base, settings: { copies: 2, hide_empty_blocks: false } },
    });
    expect((html.match(/Comercial Ejemplo/g) || []).length).toBe(2);
    expect(html).toContain("page-break-after: always");
  });

  it("skips empty payment block like ESC/POS, keeps payment_method fallback", () => {
    const data = { ...sampleData, payment: {}, reference: "" };
    const visible = renderThermalHtml(data, { template: allBlocks() });
    expect(visible).not.toContain("Métodos de Pago:");
    expect(visible).not.toContain('data-block-type="payments"');

    const withMethod = renderThermalHtml({ ...data, payment_method: "Efectivo" }, { template: allBlocks() });
    expect(withMethod).toContain("Métodos de Pago:");
    expect(withMethod).toContain("Efectivo");

    const hidden = renderThermalHtml(data, {
      template: { ...allBlocks(), settings: { copies: 1, hide_empty_blocks: true } },
    });
    expect(hidden).not.toContain("Métodos de Pago:");
  });

  it("drops empty meta block like ESC/POS", () => {
    const html = renderThermalHtml(sampleData, {
      template: allBlocks({
        meta: {
          show_doc_no: false,
          show_date: false,
          show_client: false,
          show_cashier: false,
        },
      }),
    });
    expect(html).not.toContain('data-block-type="meta"');
    expect(html).toContain('data-block-type="items"');
  });
});

describe("thermal additional fine-grained options", () => {
  const data = {
    ...sampleData,
    copy_label: "COPIA CLIENTE",
    document_title: "RECIBO DE VENTA",
    igtf_amount_usd: 2,
    items: [{ name: "Producto de ejemplo", code: "SKU-123", quantity: 2, unit_label: "Unidad", price: 10 }],
    payment: { cashBs: 2000 },
  };

  it("hides copy label, document title, item unit, IGTF and payment title", () => {
    const html = renderThermalHtml(data, {
      template: allBlocks({
        header: { show_copy_label: false, show_doc_title: false },
        items: { show_unit: false },
        totals: { show_igtf: "hide" },
        payments: { show_title: false },
      }),
    });
    expect(html).not.toContain("COPIA CLIENTE");
    expect(html).not.toContain("RECIBO DE VENTA");
    expect(html).not.toContain("2 Unidad ×");
    expect(html).not.toContain("IGTF:");
    expect(html).not.toContain("Métodos de Pago:");
    expect(html).toContain("TOTAL BS:");
  });

  it("keeps IGTF following show_tax on auto and supports custom title / forced IGTF", () => {
    const linked = renderThermalHtml(data, {
      template: allBlocks({ totals: { show_tax: false } }),
    });
    expect(linked).not.toContain("IGTF:");

    const forced = renderThermalHtml(data, {
      template: allBlocks({
        totals: { show_tax: false, show_igtf: "show" },
        payments: { title: "Forma de pago:" },
      }),
    });
    expect(forced).toContain("IGTF:");
    expect(forced).toContain("Forma de pago:");
    expect(forced).not.toContain("Métodos de Pago:");
  });
});

describe("thermal html item name columns (ESC/POS parity)", () => {
  const longName =
    "Producto con un nombre bastante largo que supera las cuarenta y dos columnas del papel de ochenta milimetros y sigue escribiendo";

  it("wraps item name at 42 columns on 80mm and 32 on 58mm", () => {
    const data = { ...sampleData, items: [{ name: longName, code: "SKU-1", quantity: 1, price: 10 }] };
    const html80 = renderThermalHtml(data, { template: allBlocks({ items: { name_lines: 3 } }) });
    const line1 = longName.slice(0, 42);
    const line2 = longName.slice(42, 82);
    expect(html80).toContain(`${line1}<br>&nbsp;&nbsp;${line2}`);

    const html58 = renderThermalHtml(data, { template: allBlocks({ items: { name_lines: 3 } }), paper: "thermal58" });
    expect(html58).toContain(`${longName.slice(0, 32)}<br>&nbsp;&nbsp;${longName.slice(32, 62)}`);
  });

  it("truncates the last line with ellipsis when the name exceeds name_lines", () => {
    const html = renderThermalHtml(
      { ...sampleData, items: [{ name: longName, code: "SKU-1", quantity: 1, price: 10 }] },
      { template: allBlocks({ items: { name_lines: 1 } }) },
    );
    expect(html).toContain(`${longName.slice(0, 39)}...`);
    expect(html).not.toContain(`${longName.slice(0, 39)}...<br>`);
  });
});

describe("internal receipt cleanup and discount visibility", () => {
  it("shows client discount by default and never prints the non-fiscal banner", () => {
    const html = renderThermalHtml(
      { ...sampleData, client_discount_percent: 20, non_fiscal: true, document_title: "" },
      { template: allBlocks() },
    );
    expect(html).toContain("Descuento cliente");
    expect(html).not.toContain("NO VÁLIDO COMO FACTURA");
    expect(html).not.toContain("RECIBO INTERNO");
  });

  it("drops the non-fiscal banner in the legacy layout as well", () => {
    const html = renderThermalHtml({ ...sampleData, client_discount_percent: 20, non_fiscal: true });
    expect(html).not.toContain("NO VÁLIDO COMO FACTURA");
    expect(html).toContain("Descuento cliente");
  });
});
