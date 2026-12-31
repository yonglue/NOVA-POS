import { mount } from "@vue/test-utils";
import { nextTick } from "vue";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("./overlay", () => ({
  lockMobileScroll: vi.fn(() => () => {}),
  useMobileBack: vi.fn(),
  useVisualViewportFrame: () => ({ frame: {}, active: () => false }),
  useDialogFocusTrap: vi.fn(),
}));

import MobileDetailSheet from "./MobileDetailSheet.vue";
import { useMobileBack } from "./overlay";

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
    vi.clearAllMocks();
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
    expect(wrapper.emitted("close")).toBeUndefined();
    wrapper.unmount();
  });

  it("边缘之外的右滑超过阈值立即关闭详情", async () => {
    const { wrapper, dialog } = await mountSheet();
    dialog.dispatchEvent(touchEvent("touchstart", 80, 200));
    dialog.dispatchEvent(touchEvent("touchmove", 260, 205));
    await nextTick();
    expect(dialog.style.transform).not.toBe("translateX(0px)");
    dialog.dispatchEvent(touchEvent("touchend", 260, 205));
    await nextTick();
    expect(wrapper.emitted("close")).toHaveLength(1);
    wrapper.unmount();
  });

  it("右滑未超过阈值时弹回原位，不关闭", async () => {
    const { wrapper, dialog } = await mountSheet();
    dialog.dispatchEvent(touchEvent("touchstart", 120, 200));
    dialog.dispatchEvent(touchEvent("touchmove", 200, 204));
    await nextTick();
    dialog.dispatchEvent(touchEvent("touchend", 200, 204));
    await nextTick();
    expect(dialog.style.transform).toBe("translateX(0px)");
    expect(wrapper.emitted("close")).toBeUndefined();
    wrapper.unmount();
  });

  it("点击顶部返回按钮立即关闭，不等待滑出定时器", async () => {
    const { wrapper, dialog } = await mountSheet();
    const backButton = dialog.querySelector('button[aria-label="Volver"]');
    backButton.click();
    await nextTick();
    expect(wrapper.emitted("close")).toHaveLength(1);
    wrapper.unmount();
  });

  it("系统返回键直接触发关闭，不保留待回收的动画标记", async () => {
    const { wrapper } = await mountSheet();
    const onBack = useMobileBack.mock.calls.at(-1)[1];
    expect(onBack()).toBeUndefined();
    await nextTick();
    expect(wrapper.emitted("close")).toHaveLength(1);
    wrapper.unmount();
  });

  it("父级未关闭弹层时保持打开并回到原位", async () => {
    const { wrapper, dialog } = await mountSheet();
    const backButton = dialog.querySelector('button[aria-label="Volver"]');
    backButton.click();
    await nextTick();
    expect(wrapper.emitted("close")).toHaveLength(1);
    await nextTick();
    expect(dialog.style.transform).toBe("translateX(0px)");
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
    await nextTick();
    expect(wrapper.emitted("close")).toBeUndefined();
    wrapper.unmount();
  });

  it("beforeClose 返回 false 时不关闭，返回键也保留弹层标记", async () => {
    const beforeClose = vi.fn(() => false);
    const wrapper = mount(MobileDetailSheet, {
      props: { open: true, title: "Detalle", beforeClose },
      attachTo: document.body,
      global: { config: { globalProperties: { $tv: (text) => text } } },
    });
    await nextTick();
    const dialog = document.body.querySelector('[role="dialog"]');
    dialog.querySelector('button[aria-label="Volver"]').click();
    await nextTick();
    expect(beforeClose).toHaveBeenCalledTimes(1);
    expect(wrapper.emitted("close")).toBeUndefined();

    const onBack = useMobileBack.mock.calls.at(-1)[1];
    expect(onBack()).toBe(false);
    expect(wrapper.emitted("close")).toBeUndefined();
    wrapper.unmount();
  });

  it("可读取并恢复内容区滚动位置，用于详情返回定位", async () => {
    const { wrapper, dialog } = await mountSheet();
    const body = dialog.querySelector(".overflow-y-auto");
    body.scrollTop = 320;
    expect(wrapper.vm.getScrollTop()).toBe(320);

    wrapper.vm.setScrollTop(120);
    expect(body.scrollTop).toBe(120);

    wrapper.vm.setScrollTop(-20);
    expect(body.scrollTop).toBe(0);
    wrapper.unmount();
  });
});
