// 运行：node --test print-agent/receipt.test.js
const test = require("node:test");
const assert = require("node:assert/strict");
const iconv = require("iconv-lite");
const { renderReceipt, renderLabelEscpos, toPrinterText, encodeEscPos } = require("./agent.js");

const base = {
  company_name: "",
  order_no: "D-1",
  exchange_rate: 100,
  items: [{ name: "Prueba", quantity: 1, price: 10 }],
  total_usd: 10,
  total_bs: 1000,
};

test("ESC/POS renders prominent offline pending banner", () => {
  const out = renderReceipt({
    ...base,
    offline_pending: true,
    offline_note: "PENDIENTE DE SINCRONIZAR · D-1",
  });
  assert.match(out, /PENDIENTE DE SINCRONIZAR/);
});

test("ESC/POS keeps unknown payment channels and payment_method fallback", () => {
  const unknown = renderReceipt({ ...base, payment: { cashUsd: 5, extraChannel: 5 } });
  assert.match(unknown, /extraChannel/);
  const fallback = renderReceipt({ ...base, payment_method: "Zelle" });
  assert.match(fallback, /Métodos de Pago:/);
  assert.match(fallback, /Zelle/);
});

test("ESC/POS uses company fallback and fiscal invoice number priority", () => {
  const out = renderReceipt({ ...base, fiscal_invoice_no: "00001234" });
  assert.match(out, /NOVA POS/);
  assert.match(out, /00001234/);
});

test("ESC/POS hides negligible change below 0.01", () => {
  const out = renderReceipt({ ...base, change_usd: 0.005, payment: { cashUsd: 10.005 } });
  assert.doesNotMatch(out, /Vuelto:/);
});

test("ESC/POS refunds print Devuelto and TOTAL NETO BS with post-refund debt", () => {
  const out = renderReceipt({
    ...base,
    total_usd: 100,
    total_bs: 10000,
    paid_amount_usd: 20,
    refunded_amount_usd: 30,
  });
  assert.match(out, /Devuelto:\s+-Bs\. 3\.000,00/);
  assert.match(out, /TOTAL NETO BS:\s+Bs\. 7\.000,00/);
  assert.match(out, /Saldo:\s+Bs\. 5\.000,00/);
});

test("ESC/POS full refund falls back to total when only status is REFUNDED", () => {
  const out = renderReceipt({
    ...base,
    status: "REFUNDED",
  });
  assert.match(out, /Devuelto:\s+-Bs\. 1\.000,00/);
  assert.match(out, /TOTAL NETO BS:\s+Bs\. 0,00/);
  assert.doesNotMatch(out, /Saldo:/);
});

test("ESC/POS normal receipts stay free of refund rows", () => {
  const out = renderReceipt(base);
  assert.doesNotMatch(out, /Devuelto:/);
  assert.doesNotMatch(out, /TOTAL NETO BS:/);
});

function tpl(overrides = {}) {
  return {
    blocks: ["header", "meta", "items", "totals", "payments", "footer"].map((type) => ({
      type,
      enabled: true,
      options: overrides[type] || {},
    })),
  };
}

test("ESC/POS template renders blocks/options and stays 32 columns on 58 mm", () => {
  const data = {
    company_name: "Comercial Ejemplo",
    rif: "J-12345678-9",
    order_no: "D-TPL-1",
    exchange_rate: 100,
    items: [{ name: "Producto de ejemplo premium", code: "SKU-123", quantity: 2, price: 10 }],
    total_usd: 20,
    total_bs: 2000,
    payment: { cardPos: 2000 },
    reference: "REF-99",
    paper: "thermal58",
    template: tpl({
      items: { show_code: true },
      footer: { text: "Devoluciones en 7 dias", show_thanks: false },
    }),
  };
  const out = renderReceipt(data);
  assert.match(out, /Comercial Ejemplo/);
  assert.match(out, /SKU-123/);
  assert.match(out, /TOTAL BS:/);
  assert.match(out, /Devoluciones en 7 dias/);
  assert.doesNotMatch(out, /Gracias/);
  const lines = out.replace(/\x1B\[[0-9;]*[A-Za-z]/g, "").split("\n").filter(Boolean);
  const textLines = lines.filter((l) => !/[\x00-\x1F]/.test(l));
  assert.ok(textLines.every((l) => l.length <= 34), "58mm 文本行不应超过 2 + 32 列");
});

test("ESC/POS template prints refund and net total rows in totals block", () => {
  const out = renderReceipt({
    ...base,
    total_usd: 100,
    total_bs: 10000,
    paid_amount_usd: 20,
    refunded_amount_usd: 30,
    paper: "thermal58",
    template: tpl(),
  });
  assert.match(out, /Devuelto:\s+-Bs\. 3\.000,00/);
  assert.match(out, /TOTAL NETO BS:\s+Bs\. 7\.000,00/);
  assert.match(out, /Saldo:\s+Bs\. 5\.000,00/);
  assert.ok(out.indexOf("TOTAL BS:") < out.indexOf("Devuelto:"));
  assert.ok(out.indexOf("Devuelto:") < out.indexOf("TOTAL NETO BS:"));
});

test("ESC/POS template honours item/totals switches", () => {
  const data = {
    ...base,
    reference: "REF-1",
    payment: { cashUsd: 10 },
    template: tpl({
      items: { show_unit_price: false, show_qty: false },
      totals: { show_rate: false },
      payments: { show_reference: false },
      header: { show_company: false },
    }),
  };
  const out = renderReceipt(data);
  assert.ok(!out.includes(" x Bs."));
  assert.doesNotMatch(out, /Tasa BCV:/);
  assert.doesNotMatch(out, /Referencia:/);
  assert.doesNotMatch(out, /NOVA POS/);
});

test("ESC/POS template respects block order", () => {
  const data = {
    ...base,
    client_name: "Juan Perez",
    template: {
      blocks: [
        { type: "meta", enabled: true, options: {} },
        { type: "header", enabled: true, options: {} },
        { type: "items", enabled: true, options: {} },
      ],
    },
  };
  const out = renderReceipt(data);
  assert.ok(out.indexOf("Cliente:") < out.indexOf("NOVA POS"));
});

test("ESC/POS template supports QR, barcode, font scale and copies", () => {
  const data = {
    ...base,
    company_name: "Comercial Ejemplo",
    order_no: "D-QR-9",
    total_usd: 10,
    total_bs: 1000,
    template: tpl({
      header: { font_scale: "large" },
      footer: {
        show_thanks: false,
        show_qr: true,
        qr_content: "custom",
        qr_text: "NOVA-D-QR-9",
        qr_size_mm: 28,
        show_barcode: true,
        barcode_content: "doc_no",
        barcode_height_mm: 16,
        copies: 2,
      },
    }),
  };
  const out = renderReceipt(data);
  assert.ok(out.includes("\x1D\x28\x6B"), "应输出 ESC/POS QR 命令");
  assert.match(out, /NOVA-D-QR-9/);
  assert.ok(out.includes("\x1D\x6B\x49"), "应输出 CODE128 命令");
  assert.ok(out.includes("\x1B\x47\x01"), "large 应启用等行高双打印强调字体");
  assert.equal((out.match(/\x1D\x56\x41\x00/g) || []).length, 2, "copies=2 应切纸两次");
  assert.equal((out.match(/Comercial Ejemplo/g) || []).length, 2);
});

test("ESC/POS supports split header fields, EAN13, QR EC level and barcode width", () => {
  const out = renderReceipt({
    ...base,
    company_name: "Comercial Ejemplo",
    address: "Av. Principal",
    phone: "0414-1234567",
    client_name: "Juan",
    client_rif: "V-12345678",
    order_no: "7591234567892",
    template: tpl({
      header: { show_address: false, show_phone: true },
      meta: { show_client_rif: false },
      footer: {
        show_thanks: false,
        show_qr: true,
        qr_ec: "H",
        show_barcode: true,
        barcode_format: "ean13",
        barcode_width: 3,
      },
    }),
  });
  assert.doesNotMatch(out, /Av\. Principal/);
  assert.match(out, /0414-1234567/);
  assert.doesNotMatch(out, /V-12345678/);
  assert.ok(out.includes("\x1D\x28\x6B\x03\x00\x31\x45\x33"), "QR 应使用 H 纠错级别");
  assert.ok(out.includes("\x1D\x6B\x43"), "应输出 EAN13 命令");
  assert.ok(out.includes("\x1D\x77\x04"), "barcode_width=3 应输出模块宽 4");
});

test("ESC/POS honours template copies and hide_empty_blocks", () => {
  const out = renderReceipt({
    ...base,
    payment_method: "Efectivo",
    template: {
      ...tpl({ footer: { show_thanks: false } }),
      settings: { copies: 2, hide_empty_blocks: true },
    },
  });
  assert.doesNotMatch(out, /Métodos de Pago:/);
  assert.equal((out.match(/\x1D\x56\x41\x00/g) || []).length, 2);
});

test("ESC/POS template supports copy/title/unit/IGTF/payment title switches", () => {
  const data = {
    ...base,
    company_name: "Comercial Ejemplo",
    copy_label: "COPIA CLIENTE",
    document_title: "RECIBO DE VENTA",
    igtf_amount_usd: 2,
    items: [{ name: "Producto de ejemplo", quantity: 2, unit_label: "Unidad", price: 10 }],
    total_usd: 20,
    total_bs: 2000,
    payment: { cashBs: 2000 },
  };
  const hidden = renderReceipt({
    ...data,
    template: tpl({
      header: { show_copy_label: false, show_doc_title: false },
      items: { show_unit: false },
      totals: { show_igtf: "hide" },
      payments: { show_title: false },
      footer: { show_thanks: false },
    }),
  });
  assert.doesNotMatch(hidden, /COPIA CLIENTE/);
  assert.doesNotMatch(hidden, /RECIBO DE VENTA/);
  assert.doesNotMatch(hidden, /2 Unidad/);
  assert.doesNotMatch(hidden, /IGTF:/);
  assert.doesNotMatch(hidden, /Métodos de Pago:/);

  const auto = renderReceipt({
    ...data,
    template: tpl({ totals: { show_tax: false }, footer: { show_thanks: false } }),
  });
  assert.doesNotMatch(auto, /IGTF:/);

  const forced = renderReceipt({
    ...data,
    template: tpl({
      totals: { show_tax: false, show_igtf: "show" },
      payments: { title: "Forma de pago:" },
      footer: { show_thanks: false },
    }),
  });
  assert.match(forced, /IGTF:/);
  assert.match(forced, /Forma de pago:/);
  assert.doesNotMatch(forced, /Métodos de Pago:/);
});

test("renderLabelEscpos: 文本标签 + 原生二维码，不走位图", () => {
  const out = renderLabelEscpos({
    brand: "Marca Demo",
    name: "Harina de Maíz 1 kg",
    name_lines: 3,
    barcode: { kind: "qr", value: "HAR-001", height_mm: 12 },
    price: "Bs. 1.205,51",
    price_secondary: "$ 1,20",
    type_label: "DETAL",
    code_line: "HAR-001 · 1001",
  });
  assert.ok(out.startsWith("\x1B\x40"));
  assert.match(out, /MARCA DEMO/);
  assert.match(out, /Harina de Maíz 1 kg/);
  assert.ok(out.includes("\x1D\x28\x6B"), "应使用原生 GS ( k 二维码指令");
  assert.ok(!out.includes("\x1D\x76\x30"), "不应再生成 GS v 0 位图");
  assert.match(out, /Bs\. 1\.205,51/);
  assert.match(out, /DETAL/);
  assert.match(out, /HAR-001 · 1001/);
  assert.ok(out.endsWith("\x1D\x56\x41\x00"));
});

test("renderLabelEscpos: 条码可隐藏下方文字，份数按 copies 重复", () => {
  const job = {
    name: "Producto de prueba",
    name_lines: 2,
    barcode: { kind: "code128", value: "ETQ-0001", height_mm: 10, show_text: false },
    price: "$ 5,00",
    code_line: "ETQ-0001",
  };
  const one = renderLabelEscpos(job);
  assert.ok(one.includes("\x1D\x6B\x49"), "应使用原生 Code128 指令");
  assert.ok(one.includes("\x1D\x48\x00"), "show_text=false 时不打印条码下方文字");
  const two = renderLabelEscpos({ ...job, copies: 2 });
  assert.equal(two, one + one);
  const capped = renderLabelEscpos({ ...job, copies: 99 });
  assert.equal(capped.split("\x1B\x40").length - 1, 5, "copies 上限 5 份");
});


test("toPrinterText: CP850 不支持的标点/字符被替换，西语字符原样保留", () => {
  assert.equal(toPrinterText("A — B • €10 …"), "A - B * EUR10 ...");
  assert.equal(toPrinterText("“Hola” ‘x’"), '"Hola" \'x\'');
  assert.equal(toPrinterText("á é í ó ú ñ · × ¿ ¡"), "á é í ó ú ñ · × ¿ ¡");
  assert.equal(toPrinterText("Ąć"), "Ac");
  assert.equal(toPrinterText("中文"), "??");
});

test("toPrinterText: 小票/标签模板里的动态文本不会打出乱码", () => {
  const out = renderReceipt({
    ...base,
    client_name: "María José — Cliente",
    items: [{ name: "Harina • 1 kg — Maíz", quantity: 1, price: 10 }],
  });
  const clean = toPrinterText(out);
  assert.match(clean, /María José - Cliente/);
  assert.doesNotMatch(clean, /[—•]/);
});

test("encodeEscPos: 标签按 CP850 编码（不是 latin1），重音与间隔号字节正确", () => {
  const latin1 = Buffer.from("Maíz · 1", "latin1");
  const cp850 = encodeEscPos("Maíz · 1");
  assert.deepEqual(cp850, iconv.encode("Maíz · 1", "CP850"));
  assert.ok(!cp850.equals(latin1), "CP850 字节不能与 latin1 相同");
  // í: 0xA1、·: 0xFA、×: 0x9E（CP850 代码页）
  assert.deepEqual([...encodeEscPos("í·×")], [0xa1, 0xfa, 0x9e]);
});

test("renderReceipt: 内部单不再输出 NO VÁLIDO COMO FACTURA", () => {
  const out = renderReceipt({ ...base, non_fiscal: true });
  assert.doesNotMatch(out, /NO VÁLIDO COMO FACTURA/);
});
