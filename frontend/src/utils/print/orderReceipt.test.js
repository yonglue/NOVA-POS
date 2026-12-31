import { describe, expect, it } from "vitest";
import {
  buildOrderReceiptData,
  buildReceiptCaptureFragment,
  fiscalDocMeta,
  isFiscalOrder,
} from "./orderReceipt";
import { renderThermalHtml } from "./receipt";

describe("orderReceipt shared mapping", () => {
  it("recognizes fiscal orders from document kind or billing status", () => {
    expect(isFiscalOrder({ document_kind: "FISCAL_INVOICE" })).toBe(true);
    expect(isFiscalOrder({ document_kind: "FISCAL" })).toBe(true);
    expect(isFiscalOrder({ billing_status: "INVOICED" })).toBe(true);
    expect(isFiscalOrder({ billing_status: "INVOICED_LATER" })).toBe(true);
    expect(isFiscalOrder({ document_kind: "INTERNAL_SALE", billing_status: "PENDING" })).toBe(false);
  });

  it("maps mobile paginated order payload fields into receipt data", () => {
    const data = buildOrderReceiptData(
      {
        orderId: "D-77",
        clientName: "Cliente Móvil",
        grossAmountUsd: 12,
        discountAmountUsd: 2,
        clientDiscountPercent: 16.67,
        baseAmountUsd: 10,
        taxAmountUsd: 1.6,
        igtfAmountUsd: 0.48,
        totalUsd: 12.08,
        totalBs: 1208,
        bcvRate: 100,
        paid_amount_usd: 12.08,
        paymentSplits: { cashUsd: 12.08 },
        change_usd: 0,
        operator: "cajero",
        document_kind: "INTERNAL_SALE",
        items: [{ name: "Producto", quantity: 2, price: 6, amount: 12 }],
      },
      { defaultDate: "2026-12-29 10:00" },
      { company_name: "Tienda X", rif: "J-1", address: "Caracas", phone: "0212" },
    );
    expect(fiscalDocMeta({ document_kind: "FISCAL_INVOICE" }).document_title).toBe("FACTURA");
    expect(data.company_name).toBe("Tienda X");
    expect(data.client_name).toBe("Cliente Móvil");
    expect(data.total_usd).toBe(12.08);
    expect(data.total_bs).toBe(1208);
    expect(data.exchange_rate).toBe(100);
    expect(data.payment.cashUsd).toBe(12.08);
    expect(data.items).toHaveLength(1);
  });

  it("maps refunded amount from history payloads and falls back for full refunds", () => {
    const partial = buildOrderReceiptData({
      orderId: "D-R1",
      totalUsd: 100,
      totalBs: 10000,
      refundedAmountUsd: 35,
      status: "COMPLETED",
    });
    expect(partial.refunded_amount_usd).toBe(35);

    const snakeCase = buildOrderReceiptData({
      orderId: "D-R2",
      totalUsd: 100,
      refunded_amount_usd: 20,
    });
    expect(snakeCase.refunded_amount_usd).toBe(20);

    const legacyFull = buildOrderReceiptData({
      orderId: "D-R3",
      totalUsd: 80,
      status: "REFUNDED",
    });
    expect(legacyFull.refunded_amount_usd).toBe(80);

    const capped = buildOrderReceiptData({
      orderId: "D-R4",
      totalUsd: 50,
      refundedAmountUsd: 80,
    });
    expect(capped.refunded_amount_usd).toBe(50);
  });

  it("builds a scoped receipt fragment for PNG capture without iframe duplication", () => {
    const data = buildOrderReceiptData(
      {
        orderId: "D-88",
        clientName: "Cliente Captura",
        totalUsd: 12,
        totalBs: 1200,
        bcvRate: 100,
        paymentSplits: { cashUsd: 12 },
        document_kind: "INTERNAL_SALE",
        items: [{ name: "Producto", quantity: 2, price: 6, amount: 12 }],
      },
      { defaultDate: "2026-12-30 10:00" },
      { company_name: "Tienda Captura" },
    );
    const html = renderThermalHtml(data);
    const fragment = buildReceiptCaptureFragment(html, "nova-receipt-capture-body");

    expect(fragment.bodyHtml).toContain("Tienda Captura");
    expect(fragment.bodyHtml).toContain("TOTAL BS:");
    expect(fragment.bodyHtml).not.toContain("<body");
    expect(fragment.css).not.toMatch(/@page/);
    expect(fragment.css).toContain(".nova-receipt-capture-body {");
    expect(fragment.css).toContain(".nova-receipt-capture-body .center {");
    expect(fragment.css).not.toMatch(/(^|\n)\s*body\s*\{/);
  });
});