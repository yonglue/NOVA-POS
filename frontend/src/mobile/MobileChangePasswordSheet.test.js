import { mount } from "@vue/test-utils";
import { nextTick } from "vue";
import { afterEach, describe, expect, it, vi } from "vitest";

const { showToast } = vi.hoisted(() => ({ showToast: vi.fn() }));

vi.mock("./ui/overlay", () => ({
  lockMobileScroll: vi.fn(() => vi.fn()),
  useMobileBack: vi.fn(),
}));
vi.mock("../composables/useNotifications", () => ({
  useNotifications: () => ({ showToast }),
}));

import MobileChangePasswordSheet from "./MobileChangePasswordSheet.vue";

afterEach(() => {
  document.body.innerHTML = "";
  showToast.mockClear();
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
});
