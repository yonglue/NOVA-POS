import { mount } from "@vue/test-utils";
import { nextTick } from "vue";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const mockState = vi.hoisted(() => ({ iosStandalone: false }));

vi.mock("./overlay", () => ({
  isIOSStandalonePwa: vi.fn(() => mockState.iosStandalone),
  lockMobileScroll: vi.fn(() => () => {}),
  useMobileBack: vi.fn(),
  useVisualViewportFrame: () => ({ frame: {}, active: () => false }),
  useDialogFocusTrap: vi.fn(),
}));

import MobileBottomSheet from "./MobileBottomSheet.vue";
import { lockMobileScroll, useMobileBack } from "./overlay";

function touchEvent(type, x, y) {
  const event = new Event(type, { bubbles: true, cancelable: true });
  Object.defineProperty(event, "touches", {
    value: type === "touchend" || type === "touchcancel" ? [] : [{ clientX: x, clientY: y, identifier: 1 }],
  });
  return event;
}

async function mountSheet(props = {}) {
  const wrapper = mount(MobileBottomSheet, {
    props: { open: true, title: "Herramientas", ...props },
    slots: { default: "<p>Contenido</p>" },
    attachTo: document.body,
    global: { config: { globalProperties: { $tv: (text) => text } } },
  });
  await nextTick();
  await nextTick();
  const dialog = document.body.querySelector('[role="dialog"]');
  return { wrapper, dialog };
}

describe("MobileBottomSheet iOS 独立 PWA", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockState.iosStandalone = true;
  });

  afterEach(() => {
    mockState.iosStandalone = false;
    document.body.innerHTML = "";
  });

  it("不向浏览器 history 压入返回标记，避免系统侧滑分屏", async () => {
    const { wrapper } = await mountSheet();
    const isOpen = useMobileBack.mock.calls.at(-1)[0];
    expect(isOpen()).toBe(false);
    wrapper.unmount();
  });

  it("左边缘触摸被接管并阻止系统返回手势，右滑超过阈值正常关闭", async () => {
    const { wrapper, dialog } = await mountSheet();
    const start = touchEvent("touchstart", 10, 500);
    dialog.dispatchEvent(start);
    expect(start.defaultPrevented).toBe(true);

    const move = touchEvent("touchmove", 80, 502);
    dialog.dispatchEvent(move);
    expect(move.defaultPrevented).toBe(true);
    expect(wrapper.emitted("close")).toHaveLength(1);
    wrapper.unmount();
  });

  it("左边缘轻滑未过阈值不关闭，非边缘触摸不拦截", async () => {
    const { wrapper, dialog } = await mountSheet();
    const start = touchEvent("touchstart", 10, 500);
    dialog.dispatchEvent(start);
    dialog.dispatchEvent(touchEvent("touchmove", 35, 502));
    dialog.dispatchEvent(touchEvent("touchend", 35, 502));
    expect(wrapper.emitted("close")).toBeUndefined();

    const outside = touchEvent("touchstart", 120, 500);
    dialog.dispatchEvent(outside);
    expect(outside.defaultPrevented).toBe(false);
    dialog.dispatchEvent(touchEvent("touchmove", 240, 502));
    expect(wrapper.emitted("close")).toBeUndefined();
    wrapper.unmount();
  });

  it("closeDisabled 时滑动不关闭弹层，但仍阻断原生侧滑", async () => {
    const { wrapper, dialog } = await mountSheet({ closeDisabled: true });
    const start = touchEvent("touchstart", 8, 500);
    dialog.dispatchEvent(start);
    expect(start.defaultPrevented).toBe(true);
    dialog.dispatchEvent(touchEvent("touchmove", 120, 500));
    expect(wrapper.emitted("close")).toBeUndefined();
    wrapper.unmount();
  });
});

describe("MobileBottomSheet 其他环境", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockState.iosStandalone = false;
  });

  afterEach(() => {
    document.body.innerHTML = "";
  });

  it("普通环境仍使用 history 返回标记，系统返回关闭弹层", async () => {
    const { wrapper } = await mountSheet();
    const isOpen = useMobileBack.mock.calls.at(-1)[0];
    expect(isOpen()).toBe(true);
    const onBack = useMobileBack.mock.calls.at(-1)[1];
    expect(onBack()).toBe(true);
    expect(wrapper.emitted("close")).toHaveLength(1);
    expect(lockMobileScroll).toHaveBeenCalled();
    wrapper.unmount();
  });

  it("点击遮罩自身关闭弹层", async () => {
    const { wrapper, dialog } = await mountSheet();
    dialog.click();
    expect(wrapper.emitted("close")).toHaveLength(1);
    wrapper.unmount();
  });
});
