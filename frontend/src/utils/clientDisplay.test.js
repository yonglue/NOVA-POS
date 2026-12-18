import { describe, expect, it } from "vitest";
import {
  cleanClientName,
  clientDisplayName,
  clientSecondaryName,
  formatDiscountPercent,
} from "./clientDisplay";

describe("clientDisplay", () => {
  it("removes duplicated parenthetical legal names from legacy data", () => {
    expect(cleanClientName("COMERCIAL YIMY 2015, C.A (COMERCIAL YIMY 2015, C.A)")).toBe(
      "COMERCIAL YIMY 2015, C.A",
    );
    expect(cleanClientName("HIPER BERMUDEZ, C.A., (HIPER BERMUDEZ, C.A., C.A)")).toBe(
      "HIPER BERMUDEZ, C.A.,",
    );
    expect(cleanClientName("SUPERMERCADO X (Sucursal Centro)")).toBe(
      "SUPERMERCADO X (Sucursal Centro)",
    );
  });

  it("prefers store name and only shows a distinct legal name as secondary", () => {
    expect(clientDisplayName({ name: "LEGAL NAME, C.A", store_name: "Tienda Centro" })).toBe(
      "Tienda Centro",
    );
    expect(clientSecondaryName({ name: "LEGAL NAME, C.A", store_name: "Tienda Centro" })).toBe(
      "LEGAL NAME, C.A",
    );
    expect(clientSecondaryName({ name: "Tienda Centro", store_name: "Tienda Centro" })).toBe("");
  });

  it("formats discounts without unnecessary four trailing decimals", () => {
    expect(formatDiscountPercent(0)).toBe("0%");
    expect(formatDiscountPercent(5)).toBe("5%");
    expect(formatDiscountPercent(12.5)).toBe("12,50%");
  });
});
