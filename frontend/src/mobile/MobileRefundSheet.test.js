import { nextTick } from "vue";
import { flushPromises, mount } from "@vue/test-utils";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  formatApiError: vi.fn(() => "error"),
  showToast: vi.fn(),
}));

vi.mock("./offline", async () => {
  const { ref } = await import("vue");
  return { isMobileOnline: ref(true) };
});
vi.mock("../utils/api", () => ({
  apiFetch: mocks.apiFetch,
  formatApiError: mocks.formatApiError,
}));
vi.mock("../composables/useI18n", () => ({
  localize: (value) => value,
  getLanguage: () => "es",
  useI18n: () => ({ currentLang: { value: "es" } }),
}));
vi.mock("../composables/useAuth", async () => {
  const { ref } = await import("vue");
  return { useAuth: () => ({ currentUserObj: ref({ role: "vendedor", username: "v" }) }) };
});
vi.mock("../composables/useNotifications", () => ({
  useNotifications: () => ({ showToast: mocks.showToast }),
}));
vi.mock("./ui/overlay", () => ({
  lockMobileScroll: vi.fn(() => () => {}),
  useDialogFocusTrap: vi.fn(),
  useMobileBack: vi.fn(),
  useVisualViewportFrame: () => ({ frame: {}, active: () => false }),
  whenMobileBackSettled: vi.fn(async () => {}),
  isIOSStandalonePwa: () => false,
}));

import { isMobileOnline } from "./offline";
import { useAuth } from "../composables/useAuth";
import MobileRefundSheet from "./MobileRefundSheet.vue";

const globalConfig = { config: { globalProperties: { $tv: (text) => text } } };

const order = {
  dbId: 99,
  orderId: "ORD-099",
  clientName: "Cliente Prueba",
  totalUsd: 20,
  paymentMethod: "Cash_USD",
  items: [
    {
      item_id: 1,
      name: "Producto A",
      refundable_quantity: 2,
      refundable_amount_usd: 20,
      unit_code: "base",
    },
  ],
};

beforeEach(() => {
  document.body.innerHTML = "";
  isMobileOnline.value = true;
  mocks.apiFetch.mockReset();
  mocks.showToast.mockReset();
  useAuth().currentUserObj.value.role = "vendedor";
});

afterEach(() => {
  document.body.innerHTML = "";
});

describe("MobileRefundSheet", () => {
  it("非管理员需要密码；提交时带幂等 request_id 和所选项目并通知退款完成", async () => {
    mocks.apiFetch.mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({ refund_status: "FULL", order_status: "REFUNDED" }),
    });
    const wrapper = mount(MobileRefundSheet, {
      props: { open: true, order },
      attachTo: document.body,
      global: globalConfig,
    });
    await flushPromises();

    expect(document.querySelector('[data-testid="mobile-refund-total"]').textContent).toContain("20");
    const confirm = document.querySelector('[data-testid="mobile-refund-confirm"]');
    expect(confirm.disabled).toBe(true);

    const pin = document.getElementById("mobile-refund-password");
    pin.value = "secreto";
    pin.dispatchEvent(new Event("input", { bubbles: true }));
    await nextTick();
    expect(confirm.disabled).toBe(false);

    confirm.click();
    await flushPromises();
    expect(mocks.apiFetch).toHaveBeenCalledTimes(1);
    const [url, options] = mocks.apiFetch.mock.calls[0];
    expect(url).toBe("/api/pos/orders/99/refund");
    expect(options.method).toBe("POST");
    const body = JSON.parse(options.body);
    expect(body.request_id).toMatch(/^[a-f0-9-]+$/);
    expect(body.approval_pin).toBe("secreto");
    expect(body.refund_method).toBe("Cash_USD");
    expect(body.items).toEqual([{ order_item_id: 1, quantity: 2 }]);
    expect(wrapper.emitted("refunded")).toHaveLength(1);
    expect(wrapper.emitted("close")).toHaveLength(1);
    wrapper.unmount();
  });

  it("离线时禁止提交并显示离线提示", async () => {
    useAuth().currentUserObj.value.role = "admin";
    isMobileOnline.value = false;
    const wrapper = mount(MobileRefundSheet, {
      props: { open: true, order },
      attachTo: document.body,
      global: globalConfig,
    });
    await flushPromises();
    expect(document.querySelector('[data-testid="mobile-refund-offline"]')).not.toBeNull();
    const confirm = document.querySelector('[data-testid="mobile-refund-confirm"]');
    expect(confirm.disabled).toBe(true);
    confirm.click();
    await flushPromises();
    expect(mocks.apiFetch).not.toHaveBeenCalled();
    wrapper.unmount();
  });
});
