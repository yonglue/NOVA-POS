import { describe, expect, it } from "vitest";
import {
  parsePurchaseItems,
  parsePurchaseReceivedMap,
  receivedPurchaseQty,
  pendingPurchaseQty,
  purchaseReceivedAmount,
  purchasePendingAmount,
  purchaseUnpaidAmount,
  purchaseProgressPercent,
  purchaseItemsCount,
  formatProcurementDate,
} from "./procurementFormat";

describe("procurement format utilities", () => {
  it("parses purchase items and count safely", () => {
    expect(parsePurchaseItems({ items_json: '[{"code":"A","quantity":2}]' })).toHaveLength(1);
    expect(parsePurchaseItems({ items_json: "not-json" })).toEqual([]);
    expect(purchaseItemsCount('[{"code":"A"}]')).toBe(1);
  });

  it("computes partial received quantities and progress", () => {
    const order = {
      status: "PARTIALLY_RECEIVED",
      items_json: '[{"code":"A","brand":"GENERAL","quantity":10}]',
      received_items_json: '[{"code":"A","brand":"GENERAL","received_quantity":4}]',
    };
    expect(parsePurchaseReceivedMap(order)).toHaveProperty("A::GENERAL", 4);
    expect(receivedPurchaseQty(order, { code: "A", brand: "GENERAL", quantity: 10 })).toBe(4);
    expect(pendingPurchaseQty(order, { code: "A", brand: "GENERAL", quantity: 10 })).toBe(6);
    expect(purchaseProgressPercent(order)).toBe(40);
  });

  it("computes received, pending and unpaid amounts", () => {
    const order = {
      status: "PARTIALLY_RECEIVED",
      total_amount_usd: 100,
      received_amount_usd: 60,
      paid_amount_usd: 20,
    };
    expect(purchaseReceivedAmount(order)).toBe(60);
    expect(purchasePendingAmount(order)).toBe(40);
    expect(purchaseUnpaidAmount(order)).toBe(40);
  });

  it("formats procurement timestamps", () => {
    expect(formatProcurementDate("2026-12-11T10:20:30Z")).toBe("2026-12-11 10:20");
  });
});
