import { describe, expect, it } from "vitest";
import { renderThermalHtml, restoreTenderedPayment } from "./receipt";

describe("receipt Bs change rendering", () => {
  it("restores tendered Bs cash from net split plus 6-decimal change", () => {
    const payment = restoreTenderedPayment(
      { cashUsd: 0, cashBs: 17146.94, cardPos: 0, biopago: 0, pagoMovil: 0 },
      3.036603,
      939.5581,
    );
    expect(payment.cashBs).toBe(20000);
    expect(payment.cashUsd).toBe(0);
  });

  it("prints Vuelto as Bs 2.853,06 rather than the old 2.856,26", () => {
    const html = renderThermalHtml({
      order_no: "D-TEST",
      exchange_rate: 939.5581,
      items: [{ name: "Prueba", quantity: 1, price: 18.25 }],
      total_usd: 18.25,
      total_bs: 17146.94,
      change_usd: 3.036603,
      payment: restoreTenderedPayment({ cashBs: 17146.94 }, 3.036603, 939.5581),
    });
    expect(html).toContain("20.000,00");
    expect(html).toContain("2.853,06");
    expect(html).not.toContain("2.856,26");
  });

  it("renders discount, IGTF, credit and every payment channel from the shared payload", () => {
    const html = renderThermalHtml({
      order_no: "FL-TEST",
      exchange_rate: 100,
      items: [{ name: "Producto", quantity: 2, unit_label: "Unidad", price: 50 }],
      gross_amount_usd: 120,
      discount_amount_usd: 20,
      client_discount_percent: 10,
      base_usd: 86.21,
      tax_usd: 13.79,
      igtf_amount_usd: 3,
      total_usd: 103,
      total_bs: 10300,
      paid_amount_usd: 60,
      client_debt_after: 300,
      payment_terms: 30,
      due_date: "2027-01-16",
      change_usd: 2,
      reference: "PM-884421 / ZL-99120",
      payment_splits: {
        cardPos: 1000,
        biopago: 200,
        pagoMovil: 300,
        cashBs: 500,
        cashUsd: 20,
        transferBs: 100,
        zelle: 10,
        usdt: 5,
      },
    });
    for (const text of [
      "Importe bruto:",
      "Descuento cliente (10,00%):",
      "IGTF:",
      "Abonado:",
      "Saldo:",
      "Plazo:",
      "Vence:",
      "Deuda total:",
      "Biopago",
      "Pago Móvil",
      "Transferencia Bs",
      "Zelle",
      "USDT",
      "Referencia:",
      "Vuelto:",
    ]) {
      expect(html).toContain(text);
    }
  });
});

describe("receipt parity with ESC/POS agent", () => {
  it("prints a prominent offline pending banner", () => {
    const html = renderThermalHtml({
      order_no: "D-OFF-1",
      offline_pending: true,
      offline_note: "PENDIENTE DE SINCRONIZAR · D-OFF-1",
      total_usd: 1,
      total_bs: 100,
      exchange_rate: 100,
      items: [{ name: "Prueba", quantity: 1, price: 1 }],
    });
    expect(html).toContain("PENDIENTE DE SINCRONIZAR · D-OFF-1");
    expect(html).toContain('class="offline');
  });

  it("falls back to payment_method when no payment split is present", () => {
    const html = renderThermalHtml({
      order_no: "D-PM-1",
      payment_method: "Zelle",
      total_usd: 10,
      total_bs: 1000,
      exchange_rate: 100,
      items: [{ name: "Prueba", quantity: 1, price: 10 }],
    });
    expect(html).toContain("Métodos de Pago:");
    expect(html).toContain("Zelle");
  });

  it("keeps unknown payment channel keys and prefers fiscal invoice number", () => {
    const html = renderThermalHtml({
      order_no: "INT-1",
      fiscal_invoice_no: "00001234",
      total_usd: 10,
      total_bs: 1000,
      exchange_rate: 100,
      payment: { cashUsd: 5, extraChannel: 5 },
      items: [{ name: "Prueba", quantity: 1, price: 10 }],
    });
    expect(html).toContain("extraChannel");
    expect(html).toContain("00001234");
  });

  it("uses NOVA POS company fallback and hides negligible change", () => {
    const html = renderThermalHtml({
      order_no: "D-CHG-1",
      total_usd: 10,
      total_bs: 1000,
      exchange_rate: 100,
      change_usd: 0.005,
      payment: { cashUsd: 10.005 },
      items: [{ name: "Prueba", quantity: 1, price: 10 }],
    });
    expect(html).toContain("NOVA POS");
    expect(html).not.toContain("Vuelto:");
  });

  it("uses 58mm geometry in non-template fallback when paper is thermal58", () => {
    const html = renderThermalHtml(
      {
        order_no: "D-58-1",
        total_usd: 10,
        total_bs: 1000,
        exchange_rate: 100,
        items: [{ name: "Prueba", quantity: 1, price: 10 }],
      },
      { paper: "thermal58" },
    );
    expect(html).toContain("@page { size: 58mm auto; margin: 0; }");
    expect(html).toContain("width: 54mm;");
  });
});
