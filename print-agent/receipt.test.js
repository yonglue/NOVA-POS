// 运行：node --test print-agent/receipt.test.js
const test = require("node:test");
const assert = require("node:assert/strict");
const { renderReceipt } = require("./agent.js");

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
