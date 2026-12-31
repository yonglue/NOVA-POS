import { nextTick } from "vue";
import { flushPromises, mount } from "@vue/test-utils";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  fetchMobileCached: vi.fn(),
  apiFetch: vi.fn(),
  readApiError: vi.fn(async () => "detalle"),
  showToast: vi.fn(),
}));

vi.mock("@tanstack/vue-query", async () => {
  const { ref } = await import("vue");
  return {
    useQuery: () => ({
      data: ref({
        initial_quantity: 10,
        current_stock: 10,
        can_correct: true,
        orders: [],
        rate: 0,
        hasError: false,
      }),
      isFetching: ref(false),
      error: ref(null),
      isError: ref(false),
      isPending: ref(false),
      refetch: vi.fn(async () => {}),
    }),
    useQueryClient: () => ({ invalidateQueries: vi.fn(async () => {}) }),
  };
});
vi.mock("./offline", async () => {
  const { ref } = await import("vue");
  return {
    isMobileOnline: ref(true),
    fetchMobileCached: mocks.fetchMobileCached,
    queueMobilePayment: vi.fn(async () => ({ request_id: "req" })),
    markMobileNetworkDown: vi.fn(),
    markMobileNetworkUp: vi.fn(),
  };
});
vi.mock("../offline/db", () => ({
  getOfflineScope: () => "scope",
  getAllParts: vi.fn(async () => []),
  putParts: vi.fn(async () => {}),
}));
vi.mock("./scanLookup", () => ({ searchByBarcode: vi.fn(async () => ({ results: [] })) }));
vi.mock("../utils/api", () => ({ apiFetch: mocks.apiFetch, readApiError: mocks.readApiError }));
vi.mock("./ui/overlay", () => ({
  lockMobileScroll: vi.fn(() => () => {}),
  useDialogFocusTrap: vi.fn(),
  useMobileBack: vi.fn(),
  useVisualViewportFrame: () => ({ frame: {}, active: () => false }),
  whenMobileBackSettled: vi.fn(async () => {}),
  isIOSStandalonePwa: () => false,
}));
vi.mock("../composables/useI18n", () => ({
  localize: (value) => value,
  localizeReactive: (source) => source,
  localizeTemplate: (text, params = {}) =>
    String(text).replace(/\{(\w+)\}/g, (_, key) => String(params[key] ?? "")),
  getLanguage: () => "es",
  useI18n: () => ({ currentLang: { value: "es" }, setLanguage: vi.fn() }),
}));
vi.mock("../composables/useNotifications", () => ({
  useNotifications: () => ({ showToast: mocks.showToast }),
}));
vi.mock("../composables/usePermissions", () => ({
  usePermissions: () => ({ hasPermission: () => true }),
}));
vi.mock("../composables/useAuth", async () => {
  const { ref } = await import("vue");
  return {
    useAuth: () => ({ currentUserObj: ref({ role: "manager", username: "tester" }) }),
  };
});
vi.mock("../composables/useClientsSync", () => ({
  notifyClientsChanged: vi.fn(),
}));

import MobilePaymentSheet from "./MobilePaymentSheet.vue";
import MobileInitialStockCorrectionSheet from "./MobileInitialStockCorrectionSheet.vue";
import MobileInventoryOps from "./MobileInventoryOps.vue";

const globalConfig = {
  config: { globalProperties: { $tv: (text) => text } },
};

function findDialogButton(label) {
  return [...document.querySelectorAll('[role="alertdialog"] button')].find((button) =>
    button.textContent.includes(label),
  );
}

beforeEach(() => {
  localStorage.clear();
  document.body.innerHTML = "";
  mocks.fetchMobileCached.mockResolvedValue({ ok: true, data: {} });
});

afterEach(() => {
  document.body.innerHTML = "";
  localStorage.clear();
});

describe("移动端表单未保存返回确认", () => {
  it("回款表单未改动可直接关闭，有改动时关闭先确认并可取消或丢弃", async () => {
    const wrapper = mount(MobilePaymentSheet, {
      props: { open: true, client: { id: 7, name: "Cliente Prueba", debt: 100 } },
      attachTo: document.body,
      global: globalConfig,
    });
    await flushPromises();

    document.querySelector('button[aria-label="Cerrar"]').click();
    await nextTick();
    expect(wrapper.emitted("close")).toHaveLength(1);

    await wrapper.setProps({ open: false });
    await nextTick();
    await wrapper.setProps({ open: true });
    await flushPromises();

    const amount = document.getElementById("mobile-payment-amount");
    amount.value = "25";
    amount.dispatchEvent(new Event("input", { bubbles: true }));
    await nextTick();

    document.querySelector('button[aria-label="Cerrar"]').click();
    await nextTick();
    expect(wrapper.emitted("close")).toHaveLength(1);
    expect(document.querySelector('[role="alertdialog"]')?.textContent).toContain(
      "Hay cambios sin guardar",
    );

    findDialogButton("Cancelar").click();
    await nextTick();
    expect(document.querySelector('[role="alertdialog"]')).toBeNull();
    expect(document.getElementById("mobile-payment-amount")?.value).toBe("25");

    document.querySelector('button[aria-label="Cerrar"]').click();
    await nextTick();
    findDialogButton("Descartar").click();
    await nextTick();
    expect(wrapper.emitted("close")).toHaveLength(2);
    wrapper.unmount();
  });

  it("初始库存修正修改数量或原因后返回先确认", async () => {
    const wrapper = mount(MobileInitialStockCorrectionSheet, {
      props: {
        open: true,
        part: { id: 1, name: "Producto Prueba", code: "P-001", base_unit_allows_decimal: true },
      },
      attachTo: document.body,
      global: globalConfig,
    });
    await flushPromises();
    expect(document.getElementById("mobile-initial-qty")?.value).toBe("10");

    const qty = document.getElementById("mobile-initial-qty");
    qty.value = "8";
    qty.dispatchEvent(new Event("input", { bubbles: true }));
    await nextTick();

    document.querySelector('[data-testid="initial-stock-cancel"]').click();
    await nextTick();
    expect(wrapper.emitted("close")).toBeUndefined();
    expect(document.querySelector('[role="alertdialog"]')?.textContent).toContain(
      "Hay cambios sin guardar",
    );

    findDialogButton("Descartar").click();
    await nextTick();
    expect(wrapper.emitted("close")).toHaveLength(1);
    wrapper.unmount();
  });

  it("库存作业有待提交明细时返回先确认，空作业直接关闭", async () => {
    const emptyWrapper = mount(MobileInventoryOps, {
      props: { open: true, mode: "lookup", initialPart: null },
      attachTo: document.body,
      global: {
        ...globalConfig,
        stubs: { MobileInventoryOpLines: true, MobileInventoryReviewSheet: true },
      },
    });
    await flushPromises();
    document.querySelector('button[aria-label="Volver"]').click();
    await nextTick();
    expect(emptyWrapper.emitted("close")).toHaveLength(1);
    expect(document.querySelector('[role="alertdialog"]')).toBeNull();
    emptyWrapper.unmount();

    const wrapper = mount(MobileInventoryOps, {
      props: {
        open: true,
        mode: "in",
        initialPart: {
          id: 1,
          code: "P-001",
          name: "Producto Prueba",
          stock: 5,
          base_unit_allows_decimal: true,
        },
      },
      attachTo: document.body,
      global: {
        ...globalConfig,
        stubs: { MobileInventoryOpLines: true, MobileInventoryReviewSheet: true },
      },
    });
    await flushPromises();

    document.querySelector('button[aria-label="Volver"]').click();
    await nextTick();
    expect(wrapper.emitted("close")).toBeUndefined();
    expect(document.querySelector('[role="alertdialog"]')?.textContent).toContain(
      "Hay cambios sin guardar",
    );

    findDialogButton("Cancelar").click();
    await nextTick();
    expect(document.querySelector('[role="alertdialog"]')).toBeNull();
    expect(wrapper.emitted("close")).toBeUndefined();

    document.querySelector('button[aria-label="Volver"]').click();
    await nextTick();
    findDialogButton("Descartar").click();
    await nextTick();
    expect(wrapper.emitted("close")).toHaveLength(1);
    wrapper.unmount();
  });
});
