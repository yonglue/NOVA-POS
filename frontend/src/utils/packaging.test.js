import { describe, expect, it } from "vitest";
import { setLanguage } from "../composables/useI18n";
import { formatStockBreakdown, formatStockUnit } from "./packaging";

describe("stock unit display localization", () => {
  it("translates common stock units instead of showing Spanish in Chinese mode", () => {
    setLanguage("zh");
    expect(formatStockUnit("Unidad")).toBe("件");
    expect(formatStockUnit("Bulto")).toBe("包");
    expect(formatStockUnit("Caja")).toBe("箱");
    expect(
      formatStockBreakdown({
        stock: 14,
        base_unit: "Unidad",
        packaging_unit: "Bulto",
        packaging_qty: 12,
      }),
    ).toBe("1 包 · 2 件");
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