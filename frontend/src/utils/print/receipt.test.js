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
});
