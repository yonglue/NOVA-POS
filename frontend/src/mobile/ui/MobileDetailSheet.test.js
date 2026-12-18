import { mount } from "@vue/test-utils";
import { nextTick } from "vue";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("./overlay", () => ({
  lockMobileScroll: vi.fn(() => () => {}),
  useMobileBack: vi.fn(),
}));

import MobileDetailSheet from "./MobileDetailSheet.vue";

function touchEvent(type, x, y) {
  const event = new Event(type, { bubbles: true, cancelable: true });
  Object.defineProperty(event, "touches", {
    value: type === "touchend" || type === "touchcancel" ? [] : [{ clientX: x, clientY: y }],
  });
  return event;
}

async function mountSheet() {
  const wrapper = mount(MobileDetailSheet, {
    props: { open: true, title: "Detalle" },
    attachTo: document.body,
    global: { config: { globalProperties: { $tv: (text) => text } } },
  });
  await nextTick();
  const dialog = document.body.querySelector('[role="dialog"]');
  return { wrapper, dialog };
}

describe("MobileDetailSheet 右滑关闭", () => {
  beforeEach(() => {
    vi.useFakeTimers();
  });

  afterEach(() => {
    vi.useRealTimers();
    document.body.innerHTML = "";
  });

  it("左边缘系统返回区域不启动自定义右滑", async () => {
    const { wrapper, dialog } = await mountSheet();
    dialog.dispatchEvent(touchEvent("touchstart", 12, 200));
    dialog.dispatchEvent(touchEvent("touchmove", 240, 205));
    await nextTick();
    expect(dialog.style.transform).toBe("translateX(0px)");
    dialog.dispatchEvent(touchEvent("touchend", 240, 205));
    await nextTick();
    vi.advanceTimersByTime(400);
    expect(wrapper.emitted("close")).toBeUndefined();
    wrapper.unmount();
  });

  it("边缘之外的右滑仍可关闭详情", async () => {
    const { wrapper, dialog } = await mountSheet();
    dialog.dispatchEvent(touchEvent("touchstart", 80, 200));
    dialog.dispatchEvent(touchEvent("touchmove", 260, 205));
    await nextTick();
    expect(dialog.style.transform).not.toBe("translateX(0px)");
    dialog.dispatchEvent(touchEvent("touchend", 260, 205));
    await nextTick();
    vi.advanceTimersByTime(219);
    expect(wrapper.emitted("close")).toBeUndefined();
    vi.advanceTimersByTime(2);
    expect(wrapper.emitted("close")).toHaveLength(1);
    wrapper.unmount();
  });

  it("输入控件上的滑动不会误触发关闭", async () => {
    const wrapper = mount(MobileDetailSheet, {
      props: { open: true, title: "Detalle" },
      slots: { default: '<input id="test-input" />' },
      attachTo: document.body,
      global: { config: { globalProperties: { $tv: (text) => text } } },
    });
    await nextTick();
    const input = document.body.querySelector("#test-input");
    input.dispatchEvent(touchEvent("touchstart", 120, 200));
    input.dispatchEvent(touchEvent("touchmove", 300, 205));
    input.dispatchEvent(touchEvent("touchend", 300, 205));
    vi.advanceTimersByTime(400);
    expect(wrapper.emitted("close")).toBeUndefined();
    wrapper.unmount();
  });
});
