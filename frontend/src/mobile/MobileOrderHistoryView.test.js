import { flushPromises, mount } from "@vue/test-utils";
import { QueryClient, VueQueryPlugin } from "@tanstack/vue-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  fetchMobileCached: vi.fn(),
  showToast: vi.fn(),
  useClientsChanged: vi.fn(),
}));

vi.mock("./offline", async () => {
  const { ref } = await import("vue");
  return {
    fetchMobileCached: mocks.fetchMobileCached,
    isMobileOnline: ref(true),
  };
});
vi.mock("../composables/useI18n", async () => {
  const { ref } = await import("vue");
  return {
    localize: (value) => value,
    localizeReactive: (source) => source,
    localizeTemplate: (text, params = {}) =>
      String(text).replace(/\{(\w+)\}/g, (_, key) => String(params[key] ?? "")),
    getLanguage: () => "es",
    useI18n: () => ({ currentLang: ref("es"), setLanguage: vi.fn() }),
  };
});
vi.mock("../composables/useNotifications", () => ({
  useNotifications: () => ({ showToast: mocks.showToast }),
}));
vi.mock("../composables/useClientsSync", () => ({
  useClientsChanged: mocks.useClientsChanged,
}));
vi.mock("./ui/asyncSheet", async () => {
  const { h } = await import("vue");
  return {
    defineMobileAsyncSheet: () => ({
      name: "MobileOrderDetailStub",
      props: ["order", "detailTitle", "processingLabel"],
      emits: ["close", "refunded"],
      setup(props, { emit }) {
        return () =>
          h(
            "div",
            { "data-testid": "mobile-order-detail-stub", "data-order-id": props.order?.orderId || "" },
            [
              h("button", {
                "data-testid": "mobile-order-detail-close",
                onClick: () => emit("close"),
              }),
            ],
          );
      },
    }),
  };
});

import MobileOrderHistoryView from "./MobileOrderHistoryView.vue";

class IntersectionObserverStub {
  observe() {}
  unobserve() {}
  disconnect() {}
}

const order = (id, status, clientName) => ({
  id,
  dbId: id,
  orderId: `ORD-${id}`,
  client_id: 1,
  clientName,
  status,
  payment_status: status === "REFUNDED" ? "PAID" : "PAID",
  paymentMethod: "Cash_USD",
  time: "2026-12-30T10:00:00",
  totalUsd: 20,
  paid_amount_usd: 20,
  unpaid_usd: 0,
  items: [{ name: "Producto A", quantity: 1 }],
});

const payload = (items) => ({
  ok: true,
  fromCache: false,
  data: {
    items,
    total: items.length,
    today_stats: { sales: 20, count: items.length, pending: 0, receivable: 0 },
    status_counts: {
      ALL: items.length,
      UNPAID: 0,
      PARTIAL: 0,
      PAID: items.filter((item) => item.status === "PAID").length,
      REFUNDED: items.filter((item) => item.status === "REFUNDED").length,
    },
  },
});

function mountView() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return mount(MobileOrderHistoryView, {
    attachTo: document.body,
    global: {
      plugins: [[VueQueryPlugin, { queryClient }]],
      stubs: { Teleport: true },
      config: { globalProperties: { $tv: (text) => text } },
    },
  });
}

beforeEach(() => {
  document.body.innerHTML = "";
  globalThis.IntersectionObserver = IntersectionObserverStub;
  mocks.fetchMobileCached.mockReset();
  mocks.fetchMobileCached.mockImplementation(async (url) => {
    if (url.includes("status=REFUNDED")) {
      return payload([order(2, "REFUNDED", "Cliente Devuelto")]);
    }
    return payload([order(1, "PAID", "Cliente Normal")]);
  });
});

afterEach(() => {
  document.body.innerHTML = "";
});

describe("MobileOrderHistoryView", () => {
  it("加载订单列表，点击 REFUNDED 筛选会请求对应状态；打开/关闭详情保持列表", async () => {
    const wrapper = mountView();
    await flushPromises();
    await flushPromises();

    expect(mocks.fetchMobileCached.mock.calls[0][0]).toContain("/api/pos/orders/paginated?");
    expect(document.body.textContent).toContain("Cliente Normal");

    document.querySelector('[data-testid="orders-status-REFUNDED"]').click();
    await flushPromises();
    await flushPromises();

    expect(mocks.fetchMobileCached.mock.calls.some(([url]) => url.includes("status=REFUNDED"))).toBe(true);
    expect(document.body.textContent).toContain("Cliente Devuelto");

    document.querySelector('[role="button"][tabindex="0"].cursor-pointer').click();
    await flushPromises();
    expect(document.querySelector('[data-testid="mobile-order-detail-stub"]').dataset.orderId).toBe("ORD-2");

    document.querySelector('[data-testid="mobile-order-detail-close"]').click();
    await flushPromises();
    expect(document.querySelector('[data-testid="mobile-order-detail-stub"]')).toBeNull();
    expect(document.body.textContent).toContain("Cliente Devuelto");
    wrapper.unmount();
  });
});
