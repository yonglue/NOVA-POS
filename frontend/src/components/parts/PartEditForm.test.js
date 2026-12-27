import { describe, expect, it } from "vitest";
import { mount } from "@vue/test-utils";
import PartEditForm from "./PartEditForm.vue";

function basePart(overrides = {}) {
  return {
    code: "A001",
    name: "Producto",
    brand: "",
    category: "General",
    cross_references: "",
    price: 10,
    cost_price: 5,
    mayorista_price: 9,
    mayor2_price: 0,
    mayor3_price: 0,
    base_unit: "Unidad",
    packaging_qty: 1,
    stock: 0,
    bin_location: "",
    min_stock: 0,
    tax_rate: 0.16,
    ...overrides,
  };
}

function mountForm(overrides = {}) {
  const part = basePart();
  const wrapper = mount(PartEditForm, {
    props: {
      part,
      fieldErrors: {},
      unitsList: [{ name: "Unidad", allows_decimal: false }],
      categoriesList: [{ name: "General" }],
      ...overrides,
    },
    global: { mocks: { $tv: (text) => text } },
  });
  return { wrapper, part };
}

describe("PartEditForm", () => {
  it("emits update-field instead of mutating the part prop", async () => {
    const { wrapper, part } = mountForm();
    await wrapper.get('[data-testid="part-input-code"]').setValue("B002");
    expect(wrapper.emitted("update-field").at(-1)).toEqual(["code", "B002"]);
    // 直接改 prop 的情况不应发生
    expect(part.code).toBe("A001");
  });
});
