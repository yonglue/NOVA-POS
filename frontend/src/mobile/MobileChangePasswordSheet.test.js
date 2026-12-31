import { mount } from "@vue/test-utils";
import { nextTick } from "vue";
import { afterEach, describe, expect, it, vi } from "vitest";

const { showToast } = vi.hoisted(() => ({ showToast: vi.fn() }));

vi.mock("./offline", async () => {
  const { ref } = await import("vue");
  return { isMobileOnline: ref(true) };
});
vi.mock("./ui/overlay", () => ({
  lockMobileScroll: vi.fn(() => vi.fn()),
  useMobileBack: vi.fn(),
  useVisualViewportFrame: () => ({ frame: {}, active: () => false }),
  useDialogFocusTrap: vi.fn(),
}));
vi.mock("../composables/useNotifications", () => ({
  useNotifications: () => ({ showToast }),
}));

import MobileChangePasswordSheet from "./MobileChangePasswordSheet.vue";
import { isMobileOnline } from "./offline";

afterEach(() => {
  document.body.innerHTML = "";
  showToast.mockClear();
  isMobileOnline.value = true;
});

function setInput(id, value) {
  const input = document.getElementById(id);
  input.value = value;
  input.dispatchEvent(new Event("input", { bubbles: true }));
}

describe("MobileChangePasswordSheet", () => {
  it("按顺序校验当前密码、长度和两次输入一致", async () => {
    const wrapper = mount(MobileChangePasswordSheet, {
      props: { open: true },
      attachTo: document.body,
      global: { config: { globalProperties: { $tv: (text) => text } } },
    });
    await nextTick();

    const form = document.getElementById("mobile-change-password-form");
    form.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
    await nextTick();
    expect(showToast).toHaveBeenCalledTimes(1);
    expect(showToast.mock.calls[0][1]).toBe("error");

    setInput("mobile-old-password", "old-pass");
    setInput("mobile-new-password", "12345678");
    setInput("mobile-confirm-password", "87654321");
    form.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
    await nextTick();
    expect(showToast).toHaveBeenCalledTimes(2);
    expect(showToast.mock.calls[1][1]).toBe("error");
    wrapper.unmount();
  });

  it("已输入内容时关闭先确认丢弃，取消后仍保留输入", async () => {
    const wrapper = mount(MobileChangePasswordSheet, {
      props: { open: true },
      attachTo: document.body,
      global: { config: { globalProperties: { $tv: (text) => text } } },
    });
    await nextTick();
    setInput("mobile-old-password", "old-pass");
    const cancelButton = [...document.querySelectorAll("button")].find((btn) => btn.textContent.includes("Cancelar"));
    cancelButton.click();
    await nextTick();

    expect(wrapper.emitted("close")).toBeUndefined();
    expect(document.querySelector('[role="alertdialog"]')?.textContent).toContain("Hay cambios sin guardar");
    expect(document.getElementById("mobile-old-password").value).toBe("old-pass");

    const discardButton = [...document.querySelectorAll('[role="alertdialog"] button')].find((btn) => btn.textContent.includes("Descartar"));
    discardButton.click();
    await nextTick();
    expect(wrapper.emitted("close")).toHaveLength(1);
    wrapper.unmount();
  });

  it("离线时阻止提交并显示离线提示", async () => {
    isMobileOnline.value = false;
    const wrapper = mount(MobileChangePasswordSheet, {
      props: { open: true },
      attachTo: document.body,
      global: { config: { globalProperties: { $tv: (text) => text } } },
    });
    await nextTick();
    expect(document.querySelector('[data-testid="change-password-offline"]')?.textContent).toContain(
      "Sin conexión: cambiar la contraseña requiere conexión.",
    );
    setInput("mobile-old-password", "old-pass");
    setInput("mobile-new-password", "12345678");
    setInput("mobile-confirm-password", "12345678");
    const form = document.getElementById("mobile-change-password-form");
    form.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
    await nextTick();
    expect(showToast).toHaveBeenCalledWith(
      "Sin conexión: cambiar la contraseña requiere conexión.",
      "error",
    );
    wrapper.unmount();
  });
});
