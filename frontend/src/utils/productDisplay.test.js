import { describe, expect, it } from "vitest";
import { displayProductBrand, displayProductCategory } from "./productDisplay";

describe("productDisplay", () => {
  it("GENERAL 品牌和 General 分类按兜底文案展示，真实名称保持原样", () => {
    expect(displayProductBrand("GENERAL", "通用")).toBe("通用");
    expect(displayProductBrand("", "通用")).toBe("通用");
    expect(displayProductBrand("ACME", "通用")).toBe("ACME");
    expect(displayProductCategory("General", "通用")).toBe("通用");
    expect(displayProductCategory("Bebidas", "通用")).toBe("Bebidas");
  });
});
