import { mount } from "@vue/test-utils";
import { nextTick } from "vue";
import { afterEach, describe, expect, it, vi } from "vitest";

vi.mock("./overlay", () => ({
  lockMobileScroll: vi.fn(() => vi.fn()),
  useMobileBack: vi.fn(),
  useVisualViewportFrame: () => ({ frame: {}, active: () => false }),
  useDialogFocusTrap: vi.fn(),
}));

import MobileConfirmDialog from "./MobileConfirmDialog.vue";

function mountDialog(props = {}) {
  return mount(MobileConfirmDialog, {
    props: {
      visible: false,
      title: "¿Cerrar sesión?",
      message: "Se cerrará la sesión en este dispositivo.",
      cancelText: "Cancelar",
      confirmText: "Cerrar Sesión",
      danger: true,
      ...props,
    },
    attachTo: document.body,
    global: { config: { globalProperties: { $tv: (text) => text } } },
  });
}

afterEach(() => {
  document.body.innerHTML = "";
});

describe("MobileConfirmDialog", () => {
  it("显示移动端确认框，取消与确认分别触发事件", async () => {
    const wrapper = mountDialog();
    await wrapper.setProps({ visible: true });
    await nextTick();
    const dialog = document.body.querySelector('[role="alertdialog"]');
    expect(dialog).not.toBeNull();
    expect(dialog.textContent).toContain("¿Cerrar sesión?");
    const buttons = dialog.querySelectorAll("button");
    expect(buttons).toHaveLength(2);

    buttons[0].click();
    buttons[1].click();
    expect(wrapper.emitted("cancel")).toHaveLength(1);
    expect(wrapper.emitted("confirm")).toHaveLength(1);
    wrapper.unmount();
  });

  it("Esc 与点击遮罩都触发取消", async () => {
    const wrapper = mountDialog();
    await wrapper.setProps({ visible: true });
    await nextTick();
    const dialog = document.body.querySelector('[role="alertdialog"]');
    dialog.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    dialog.parentElement.click();
    expect(wrapper.emitted("cancel")).toHaveLength(2);
    wrapper.unmount();
  });
});
