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

describe("receipt refund rendering", () => {
  const refundBase = {
    order_no: "D-REF-1",
    exchange_rate: 100,
    items: [{ name: "Producto", quantity: 1, price: 100 }],
    total_usd: 100,
    total_bs: 10000,
    paid_amount_usd: 100,
  };

  it("prints original total, refunded amount and net total for partial refunds", () => {
    const html = renderThermalHtml({ ...refundBase, refunded_amount_usd: 30 });
    expect(html).toContain("TOTAL BS:");
    expect(html).toContain("Bs. 10.000,00");
    expect(html).toContain("Devuelto:");
    expect(html).toContain("-Bs. 3.000,00");
    expect(html).toContain("TOTAL NETO BS:");
    expect(html).toContain("Bs. 7.000,00");
    expect(html).not.toContain("Saldo:");
  });

  it("prints zero net total for full refunds without showing a fake debt", () => {
    const html = renderThermalHtml({
      ...refundBase,
      paid_amount_usd: 0,
      refunded_amount_usd: 100,
    });
    expect(html).toContain("Devuelto:");
    expect(html).toContain("-Bs. 10.000,00");
    expect(html).toContain("TOTAL NETO BS:");
    expect(html).toContain("Bs. 0,00");
    expect(html).not.toContain("Abonado:");
    expect(html).not.toContain("Saldo:");
  });

  it("computes pending balance after refund", () => {
    const html = renderThermalHtml({
      ...refundBase,
      paid_amount_usd: 40,
      refunded_amount_usd: 30,
    });
    expect(html).toContain("Abonado:");
    expect(html).toContain("Bs. 4.000,00");
    expect(html).toContain("Saldo:");
    expect(html).toContain("Bs. 3.000,00");
  });

  it("keeps normal receipts free of refund rows", () => {
    const html = renderThermalHtml(refundBase);
    expect(html).not.toContain("Devuelto:");
    expect(html).not.toContain("TOTAL NETO BS:");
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

  it("prints Pago Móvil verification marker only when reference is verified", () => {
    const base = {
      order_no: "PM-TEST",
      exchange_rate: 40,
      items: [{ name: "Producto", quantity: 1, price: 10 }],
      total_usd: 10,
      total_bs: 400,
      reference: "PM-1234 5678",
      payment: { pagoMovil: 400 },
    };
    const verified = renderThermalHtml({
      ...base,
      reference_verified: true,
      reference_verified_by: "admin",
    });
    expect(verified).toContain("Verificación:");
    expect(verified).toContain("Verificado por caja · admin");

    const legacy = renderThermalHtml(base);
    expect(legacy).toContain("Referencia:");
    expect(legacy).not.toContain("Verificación:");
  });
});
