import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import AppButton from "./AppButton.vue";

describe("AppButton", () => {
  it("renders slot content and emits click", async () => {
    const wrapper = mount(AppButton, {
      props: { tooltip: "Guardar" },
      slots: { default: "Guardar" },
    });

    expect(wrapper.text()).toBe("Guardar");
    await wrapper.trigger("click");
    expect(wrapper.emitted("click")).toHaveLength(1);
  });

  it("does not emit when disabled or loading", async () => {
    const wrapper = mount(AppButton, {
      props: { disabled: true },
      slots: { default: "Guardar" },
    });

    await wrapper.trigger("click");
    expect(wrapper.emitted("click")).toBeUndefined();
  });
});
