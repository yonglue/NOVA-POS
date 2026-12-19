import { describe, expect, it } from "vitest";
import { setLanguage } from "../composables/useI18n";
import { formatStockBreakdown, formatStockUnit } from "./packaging";

describe("stock unit display localization", () => {
  it("translates common stock units instead of showing Spanish in Chinese mode", () => {
    setLanguage("zh");
    expect(formatStockUnit("Unidad")).toBe("个");
    expect(formatStockUnit("Bulto")).toBe("包");
    expect(formatStockUnit("Caja")).toBe("箱");
    expect(
      formatStockBreakdown({
        stock: 14,
        base_unit: "Unidad",
        packaging_unit: "Bulto",
        packaging_qty: 12,
      }),
    ).toBe("1 包 + 2 个");
    expect(
      formatStockBreakdown({ stock: 3, base_unit: "Caja" }),
    ).toBe("3 箱");
    expect(formatStockUnit("MiCajaEspecial")).toBe("MiCajaEspecial");
  });

  it("keeps Spanish source names for Spanish mode", () => {
    setLanguage("es");
    expect(formatStockUnit("Unidad")).toBe("Unidad");
    expect(
      formatStockBreakdown({
        stock: 5,
        base_unit: "Unidad",
        packaging_unit: "Bulto",
        packaging_qty: 12,
      }),
    ).toBe("5 Unidad");
    setLanguage("zh");
  });
});
describe("multi-level packaging helpers", () => {
  const part = {
    base_unit: "Unidad",
    packaging_unit: "Bulto",
    packaging_qty: 12,
    units: [
      { code: "unit", name: "Unidad", is_base: true, qty_per_base: 1 },
      { code: "box", name: "Caja", is_base: false, qty_per_base: 24 },
      { code: "pack", name: "Bulto", is_base: false, qty_per_base: 1.5 },
    ],
  };

  it("lists all packaging units sorted without truncating decimals", async () => {
    const { getPackUnits, resolveUnitQtyPerBase, resolveUnitLabel } =
      await import("./packaging");
    expect(getPackUnits(part).map((u) => u.code)).toEqual(["pack", "box"]);
    expect(resolveUnitQtyPerBase(part, "pack")).toBe(1.5);
    expect(resolveUnitQtyPerBase(part, "box")).toBe(24);
    expect(resolveUnitQtyPerBase(part, "base")).toBe(1);
    expect(resolveUnitLabel(part, "pack")).toBe("Bulto");
    expect(resolveUnitLabel(part, "box")).toBe("Caja");
  });
});
