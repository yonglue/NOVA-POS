import { describe, expect, it } from "vitest";
import { ref } from "vue";
import { usePosPrint } from "./usePosPrint";

describe("usePosPrint.buildOrderReceiptData", () => {
  it("preview and reprint share one mapping incl. client_debt_after", () => {
    const print = usePosPrint(
      () => {},
      ref({ company_name: "Tienda X", bcv_rate: 100, fiscal_mode_enabled: false }),
    );
    const order = {
      orderId: "D-100",
      time: "2026-12-18T10:00:00",
      clientName: "Cliente",
      totalUsd: 30,
      totalBs: 3000,
      changeUsd: 2,
      paymentSplits: { cashUsd: 30 },
      operator: "admin",
      client_debt_after: 120,
    };
    const preview = print.buildOrderReceiptData(order);
    const reprint = print.buildOrderReceiptData(order, { copyLabel: "COPIA / REIMPRESION" });

    expect(preview.client_debt_after).toBe(120);
    expect(reprint.client_debt_after).toBe(120);
    expect(reprint.copy_label).toBe("COPIA / REIMPRESION");
    expect(reprint.order_no).toBe("D-100");
    expect(reprint.total_bs).toBe(3000);
    expect(reprint.payment.cashUsd).toBe(32); // 含找零前的实收现金
  });

  it("falls back to total * rate when total_bs is absent", () => {
    const print = usePosPrint(
      () => {},
      ref({ company_name: "Tienda X", bcv_rate: 50, fiscal_mode_enabled: false }),
    );
    const data = print.buildOrderReceiptData({ orderId: "M-1", totalUsd: 10 });
    expect(data.total_bs).toBe(500);
    expect(data.payment.cashUsd).toBe(10);
  });
});
