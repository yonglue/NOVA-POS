import { flushPromises, mount } from "@vue/test-utils";
import { QueryClient, VueQueryPlugin } from "@tanstack/vue-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  fetchMobileCached: vi.fn(),
  apiFetch: vi.fn(),
  readApiError: vi.fn(async () => "detalle"),
}));

vi.mock("./offline", async () => {
  const { ref } = await import("vue");
  return { fetchMobileCached: mocks.fetchMobileCached, isMobileOnline: ref(true) };
});
vi.mock("../utils/api", () => ({
  apiFetch: mocks.apiFetch,
  readApiError: mocks.readApiError,
}));
vi.mock("../composables/useI18n", async () => {
  const { ref } = await import("vue");
  return {
    localize: (value) => value,
    localizeTemplate: (text, params = {}) =>
      String(text).replace(/\{(\w+)\}/g, (_, key) => String(params[key] ?? "")),
    getLanguage: () => "es",
    useI18n: () => ({ currentLang: ref("es"), setLanguage: vi.fn() }),
  };
});
vi.mock("../composables/usePermissions", () => ({
  usePermissions: () => ({ hasPermission: () => true }),
}));
vi.mock("./ui/overlay", () => ({
  lockMobileScroll: vi.fn(() => () => {}),
  useDialogFocusTrap: vi.fn(),
  useMobileBack: vi.fn(),
  useVisualViewportFrame: () => ({ frame: {}, active: () => false }),
  whenMobileBackSettled: vi.fn(async () => {}),
  isIOSStandalonePwa: () => false,
}));

import MobileSupplierUnpaidDocsSheet from "./MobileSupplierUnpaidDocsSheet.vue";
import MobilePurchaseOrderSheet from "./MobilePurchaseOrderSheet.vue";

const globalConfig = {
  plugins: [],
  config: { globalProperties: { $tv: (text) => text } },
};

function mountWithQuery(component, props) {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return mount(component, {
    props,
    attachTo: document.body,
    global: {
      plugins: [[VueQueryPlugin, { queryClient }]],
      config: globalConfig.config,
    },
  });
}

beforeEach(() => {
  document.body.innerHTML = "";
  mocks.fetchMobileCached.mockReset();
  mocks.apiFetch.mockReset();
});

afterEach(() => {
  document.body.innerHTML = "";
});

describe("MobileSupplierUnpaidDocsSheet / MobilePurchaseOrderSheet", () => {
  it("供应商未付单据按 supplier_id 匹配并展示账龄与明细", async () => {
    mocks.fetchMobileCached.mockResolvedValue({
      ok: true,
      fromCache: false,
      data: [
        {
          supplier_id: 5,
          as_of: "2026-12-30",
          current_due: 10,
          overdue_1_30: 2,
          overdue_31_40: 0,
          overdue_31_plus: 3,
          details: [
            { po_no: "PO-1", due_date: "2026-12-01", overdue_days: 5, total: 20, paid: 10, unpaid: 10 },
          ],
        },
      ],
    });
    const wrapper = mountWithQuery(MobileSupplierUnpaidDocsSheet, {
      open: true,
      supplier: { id: 5, name: "Proveedor X", payment_terms: 30 },
      asOf: "2026-12-30",
    });
    await flushPromises();
    await flushPromises();

    expect(mocks.fetchMobileCached.mock.calls[0][0]).toContain("/api/suppliers/aging-report?as_of=2026-12-30");
    expect(document.body.textContent).toContain("Proveedor X");
    expect(document.body.textContent).toContain("PO-1");
    expect(document.body.textContent).toContain("10,00");
    wrapper.unmount();
  });

  it("采购订单详情请求 /api/purchase-orders/{id} 并渲染明细与金额", async () => {
    mocks.apiFetch.mockResolvedValue({
      ok: true,
      json: async () => ({
        po_no: "PO-88",
        status: "PARTIALLY_RECEIVED",
        supplier_name: "Proveedor Y",
        created_at: "2026-12-29",
        total_amount_usd: 100,
        received_amount_usd: 40,
        paid_amount_usd: 20,
        payable_amount_usd: 60,
        items_json: JSON.stringify([{ code: "SKU-1", name: "Producto Uno", quantity: 4, unit_price: 25 }]),
        received_items_json: JSON.stringify([{ code: "SKU-1", quantity: 2 }]),
      }),
    });
    const wrapper = mountWithQuery(MobilePurchaseOrderSheet, { open: true, orderId: 77 });
    await flushPromises();
    await flushPromises();

    expect(mocks.apiFetch).toHaveBeenCalledWith("/api/purchase-orders/77", { silent: true });
    expect(document.body.textContent).toContain("PO-88");
    expect(document.body.textContent).toContain("Recibida parcial");
    expect(document.body.textContent).toContain("SKU-1");
    expect(document.body.textContent).toContain("Cantidad: 4");
    expect(document.body.textContent).toContain("Recibido: 2");
    wrapper.unmount();
  });
});
