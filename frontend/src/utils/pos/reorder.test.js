import { describe, expect, it } from "vitest";
import { buildReorderRow } from "./reorder";

const part = {
  id: 1,
  code: "318",
  name: "TIRRAJE 450MM",
  brand: "GENERAL",
  stock: 100,
  price: 10,
  cost_price: 4,
  tax_rate: 0.16,
  base_unit: "Unidad",
  packaging_unit: "Caja",
  packaging_qty: 12,
  units: [],
};

describe("buildReorderRow", () => {
  it("keeps base quantity and uses current price", () => {
    const row = buildReorderRow(part, { quantity: 3, unit_code: "base" });
    expect(row.quantity).toBe(3);
    expect(row.unit_code).toBe("base");
    expect(row.price).toBe(10);
    expect(row.base_quantity).toBe(3);
  });

  it("keeps packaging quantity and calculates base units", () => {
    const row = buildReorderRow(part, { quantity: 2, unit_code: "box" });
    expect(row.quantity).toBe(2);
    expect(row.unit_code).toBe("box");
    expect(row.price).toBe(120);
    expect(row.base_quantity).toBe(24);
    expect(row.packaging_qty).toBe(12);
  });

  it("keeps the historical second-level packaging unit with decimal factor", () => {
    const multi = {
      ...part,
      units: [
        { code: "unit", name: "Unidad", is_base: true, qty_per_base: 1 },
        { code: "pack", name: "Bulto", is_base: false, qty_per_base: 1.5 },
        { code: "box", name: "Caja", is_base: false, qty_per_base: 24 },
      ],
    };
    const row = buildReorderRow(multi, { quantity: 2, unit_code: "box" });
    expect(row.unit_code).toBe("box");
    expect(row.packaging_qty).toBe(24);
    expect(row.price).toBe(240);
    expect(row.base_quantity).toBe(48);
    const packRow = buildReorderRow(multi, { quantity: 3, unit_code: "pack" });
    expect(packRow.unit_code).toBe("pack");
    expect(packRow.packaging_qty).toBe(1.5);
    expect(packRow.price).toBe(15);
    expect(packRow.base_quantity).toBe(4.5);
  });

  it("skips missing products", () => {
    expect(buildReorderRow(null, { quantity: 1 })).toBeNull();
  });
});