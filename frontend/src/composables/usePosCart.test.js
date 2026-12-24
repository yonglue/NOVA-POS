import { beforeEach, describe, expect, it } from "vitest";
import { usePosCart } from "./usePosCart";

describe("usePosCart", () => {
  const cart = usePosCart();

  beforeEach(() => {
    cart.clearCart();
    cart.consumeMayorQuoteDraft();
  });

  it("merges same SKU and unit, but keeps base and packaging units separate", () => {
    const basePart = {
      id: 1,
      code: "SKU-01",
      name: "Producto",
      price: 10,
      quantity: 2,
      unit_code: "base",
      packaging_qty: 6,
    };
    cart.addToCart(basePart);
    cart.addToCart({ ...basePart, quantity: 1 });
    cart.addToCart({ ...basePart, unit_code: "box", price: 55, quantity: 1 });

    expect(cart.cartItems.value).toHaveLength(2);
    expect(cart.cartItems.value[0].quantity).toBe(3);
    expect(cart.cartItems.value[0].base_quantity).toBe(3);
    expect(cart.cartItems.value[1].unit_code).toBe("box");
    expect(cart.cartItems.value[1].base_quantity).toBe(6);
    expect(cart.cartTotalUsd.value).toBe(85);
  });

  it("allows decimal quantity only when base_unit_allows_decimal is true", () => {
    cart.addToCart({
      id: 2,
      code: "SKU-1L",
      name: "Artículo",
      price: 8,
      quantity: 1.5,
      unit_code: "base",
      base_unit_allows_decimal: true,
    });
    expect(cart.cartItems.value[0].quantity).toBe(1.5);
    expect(cart.cartTotalUsd.value).toBe(12);
  });

  it("tracks payment records, converts BS to USD, and calculates 3% IGTF on Cash_USD only", () => {
    expect(cart.addPaymentRecord("Cash_USD", 0, "USD", 50)).toBe(false);
    expect(cart.addPaymentRecord("Cash_USD", 100, "USD", 50)).toBe(true);
    expect(cart.addPaymentRecord("Pago_Movil", 2500, "BS", 50)).toBe(true);

    expect(cart.totalPaidUsd.value).toBe(150);
    expect(cart.totalIgtfUsd.value).toBe(3);

    const firstId = cart.paymentRecords.value[0].id;
    cart.removePaymentRecord(firstId);
    expect(cart.totalPaidUsd.value).toBe(50);
    expect(cart.totalIgtfUsd.value).toBe(0);
  });

  it("hands off and clears mayor quote draft once", () => {
    cart.setMayorQuoteDraft({ quotation_no: "Q-001", items: [{ code: "X" }] });
    expect(cart.consumeMayorQuoteDraft()).toEqual({
      quotation_no: "Q-001",
      items: [{ code: "X" }],
    });
    expect(cart.consumeMayorQuoteDraft()).toBeNull();
  });
});
