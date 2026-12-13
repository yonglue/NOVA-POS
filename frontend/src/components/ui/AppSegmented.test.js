import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import AppSegmented from "./AppSegmented.vue";

describe("AppSegmented", () => {
  it("selects another item and emits both events", async () => {
    const wrapper = mount(AppSegmented, {
      props: {
        modelValue: "ALL",
        items: [
          { value: "ALL", label: "Todo", testId: "all" },
          { value: "OPEN", label: "Abierto", testId: "open" },
        ],
      },
    });

    await wrapper.get('[data-testid="open"]').trigger("click");
    expect(wrapper.emitted("update:modelValue")).toEqual([["OPEN"]]);
    expect(wrapper.emitted("change")).toEqual([["OPEN"]]);
  });

  it("does not emit when the active item is clicked", async () => {
    const wrapper = mount(AppSegmented, {
      props: {
        modelValue: "ALL",
        items: [{ value: "ALL", label: "Todo", testId: "all" }],
      },
    });

    await wrapper.get('[data-testid="all"]').trigger("click");
    expect(wrapper.emitted("update:modelValue")).toBeUndefined();
  });
});
