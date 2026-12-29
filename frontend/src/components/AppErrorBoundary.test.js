import { defineComponent, h, nextTick } from "vue";
import { mount } from "@vue/test-utils";
import { describe, expect, it, vi } from "vitest";
import AppErrorBoundary from "./AppErrorBoundary.vue";

describe("AppErrorBoundary", () => {
  it("renders its slot when there is no error", () => {
    const wrapper = mount(AppErrorBoundary, {
      slots: { default: "<p data-testid=\"ok-child\">content</p>" },
    });
    expect(wrapper.find("[data-testid=\"ok-child\"]").exists()).toBe(true);
    wrapper.unmount();
  });

  it("catches a descendant render error and offers a recovery screen", async () => {
    const spy = vi.spyOn(console, "error").mockImplementation(() => {});
    const Boom = defineComponent({
      setup() {
        return () => { throw new Error("boom-from-child"); };
      },
    });
    const wrapper = mount(AppErrorBoundary, {
      slots: { default: () => h(Boom) },
    });
    await nextTick();
    await nextTick();
    expect(wrapper.find("[data-testid=\"app-error-boundary\"]").exists()).toBe(true);
    expect(wrapper.text()).toContain("Algo salió mal");
    expect(wrapper.text()).toContain("boom-from-child");
    expect(wrapper.findAll("button").length).toBeGreaterThanOrEqual(2);
    wrapper.unmount();
    spy.mockRestore();
  });
});