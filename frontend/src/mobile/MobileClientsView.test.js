import { nextTick } from "vue";
import { flushPromises, mount } from "@vue/test-utils";
import { QueryClient, VueQueryPlugin } from "@tanstack/vue-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  fetchMobileCached: vi.fn(),
  showToast: vi.fn(),
  permissions: new Set(),
}));

vi.mock("./offline", async () => {
  const { ref: vueRef } = await import("vue");
  return {
    fetchMobileCached: mocks.fetchMobileCached,
    getPendingMobilePaymentsForClient: vi.fn(async () => []),
    isMobileOnline: vueRef(true),
    MOBILE_QUEUE_CHANGED_EVENT: "nova-mobile-queue-changed",
  };
});

vi.mock("./ui/overlay", () => ({
  lockMobileScroll: vi.fn(() => () => {}),
  useDialogFocusTrap: vi.fn(),
  useMobileBack: vi.fn(),
  useVisualViewportFrame: () => ({ frame: {}, active: () => false }),
}));

vi.mock("../utils/api", () => ({
  apiFetch: vi.fn(),
  readApiError: vi.fn(async () => "detalle"),
}));

vi.mock("../composables/useI18n", async () => {
  const { ref: vueRef } = await import("vue");
  return {
    localize: (value) => value,
    localizeReactive: (source) => source,
    localizeTemplate: (text, params) => {
      let out = text;
      for (const [key, value] of Object.entries(params || {})) {
        out = out.replaceAll(`{${key}}`, String(value));
      }
      return out;
    },
    getLanguage: () => "es",
    setLanguage: vi.fn(),
    useI18n: () => ({ currentLang: vueRef("es"), setLanguage: vi.fn() }),
  };
});

vi.mock("../composables/useNotifications", () => ({
  useNotifications: () => ({ showToast: mocks.showToast }),
}));

vi.mock("../composables/usePermissions", () => ({
  usePermissions: () => ({ hasPermission: (key) => mocks.permissions.has(key) }),
}));

vi.mock("../composables/useExports", () => ({
  useExports: () => ({ exportClientsExcel: vi.fn(async () => true) }),
}));

vi.mock("../composables/useClientCreditControl", async () => {
  const { ref: vueRef } = await import("vue");
  return {
    useClientCreditControl: () => ({
      clientCreditControlEnabled: vueRef(true),
      loadClientCreditControl: vi.fn(),
    }),
  };
});

vi.mock("../composables/useClientsSync", () => ({
  notifyClientsChanged: vi.fn(),
  useClientsChanged: vi.fn(),
}));

vi.mock("./ui/asyncSheet", async () => {
  const { h } = await import("vue");
  return {
    defineMobileAsyncSheet: () => ({
      name: "MobileAsyncSheetStub",
      props: ["order", "clientId", "open"],
      emits: ["close", "saved"],
      setup(props, { emit }) {
        return () =>
          h(
            "div",
            {
              "data-testid": "mobile-async-sheet-stub",
              "data-order-id": props.order?.orderId || "",
              "data-client-id": props.clientId == null ? "" : String(props.clientId),
            },
            [
              h("button", {
                "data-testid": "mobile-async-sheet-close",
                onClick: () => emit("close"),
              }),
              h("button", {
                "data-testid": "mobile-async-sheet-save",
                onClick: () => emit("saved", { id: 7, name: "Cliente Prueba" }),
              }),
            ],
          );
      },
    }),
  };
});

import MobileClientsView from "./MobileClientsView.vue";

class IntersectionObserverStub {
  observe() {}
  unobserve() {}
  disconnect() {}
}

const client = {
  id: 7,
  name: "Cliente Prueba",
  client_code: "CLI-007",
  client_type: "Mayor 1",
  debt: 150,
  phone: "04141234567",
  tax_agent_type: "SPE",
  spe_valid_until: "2026-12-31",
};

const orders = Array.from({ length: 100 }, (_, index) => {
  const n = String(index + 1).padStart(3, "0");
  return {
    id: 7000 + index,
    orderId: `ORD-${n}`,
    client_id: client.id,
    clientName: client.name,
    status: "PAID",
    payment_status: "PAID",
    paymentMethod: "cash_usd",
    time: `2026-12-${String(30 - (index % 28)).padStart(2, "0")}T10:00:00`,
    totalUsd: 10 + index,
    paid_amount_usd: 10 + index,
    unpaid_usd: 0,
    items: [],
  };
});

function json(url, data) {
  return Promise.resolve({ ok: true, data, fromCache: false, url });
}

function mockApi(options = {}) {
  const {
    agingEntities = [{ client_id: 7, total_overdue: 45, max_overdue_days: 12 }],
    statementData = { balance_difference_usd: 0 },
    bcvRate = 36.5,
  } = options;
  mocks.fetchMobileCached.mockImplementation((url) => {
    const text = String(url);
    if (text.includes("/api/clients/paginated")) {
      return json(text, {
        items: [client],
        total: 1,
        total_debt: 150,
        client_count: 1,
        debt_client_count: 1,
        clean_client_count: 0,
      });
    }
    if (text.includes("/api/finance/aging-summary")) {
      return json(text, { entities: agingEntities });
    }
    if (text.includes("/api/mobile/payments/access")) {
      return json(text, { can_write: false });
    }
    if (text.includes("/api/settings/bcv-rate")) {
      return json(text, { rate: bcvRate });
    }
    if (text.includes("/api/clients/7/aging")) {
      return json(text, {
        current: 0,
        overdue_1_30: 45,
        overdue_31_60: 0,
        overdue_60_plus: 0,
        unpaid_order_count: 1,
        max_overdue_days: 12,
        nearest_due_date: null,
      });
    }
    if (text.includes("/api/clients/7/statement-data")) {
      return json(text, statementData);
    }
    if (text.includes("/api/pos/orders/paginated")) {
      return json(text, { items: orders, total: orders.length });
    }
    if (text.includes("/api/clients/7/payments")) {
      return json(text, []);
    }
    return json(text, {});
  });
}

async function mountView({ props = {}, queryClient } = {}) {
  const clientQuery = queryClient || new QueryClient({
    defaultOptions: { queries: { retry: false, gcTime: Infinity } },
  });
  const wrapper = mount(MobileClientsView, {
    props,
    attachTo: document.body,
    global: {
      plugins: [[VueQueryPlugin, { queryClient: clientQuery }]],
      mocks: { $tv: (text) => text },
      stubs: {
        ListEndHint: true,
        MobileBottomSheet: true,
        MobileClientStatementSheet: true,
        MobilePaymentSheet: true,
        MobileExportSheet: true,
        MobileConfirmDialog: true,
      },
    },
  });
  await flushPromises();
  return { wrapper, queryClient: clientQuery };
}

async function openClient(wrapper) {
  await wrapper.find('[data-testid="client-card"]').trigger("click");
  await flushPromises();
}

beforeEach(() => {
  document.body.innerHTML = '<div id="mobile-header-slot"></div>';
  vi.stubGlobal("IntersectionObserver", IntersectionObserverStub);
  vi.stubGlobal("requestAnimationFrame", (callback) => {
    callback(0);
    return 1;
  });
  mocks.fetchMobileCached.mockReset();
  mocks.showToast.mockClear();
  mocks.permissions = new Set([
    "clients:view",
    "clients:pii",
    "clients:manage",
    "sales:history_all",
    "financial:view",
    "pos:access",
  ]);
  mockApi();
});

afterEach(() => {
  document.body.innerHTML = "";
  vi.unstubAllGlobals();
});

const orderCards = () => document.querySelectorAll('[data-testid="client-order-card"]');
const loadMoreButton = () => document.querySelector('[data-testid="client-orders-load-more"]');
const detailBody = () => document.querySelector(".mobile-detail-sheet .overflow-y-auto");

describe("MobileClientsView 发票历史", () => {
  it("默认只渲染 20 张发票，点 Ver más 分批展开", async () => {
    const { wrapper } = await mountView();
    await openClient(wrapper);

    expect(orderCards()).toHaveLength(20);
    const loadMore = loadMoreButton();
    expect(loadMore).not.toBeNull();
    expect(loadMore.textContent).toContain("(80)");

    loadMore.click();
    await nextTick();
    expect(orderCards()).toHaveLength(40);
    expect(loadMoreButton().textContent).toContain("(60)");

    wrapper.unmount();
  });

  it("从发票详情返回后原地回到客户详情，不切换 Tab 也不重新拉取", async () => {
    const queryClient = new QueryClient({
      defaultOptions: { queries: { retry: false, gcTime: Infinity } },
    });
    const { wrapper } = await mountView({ queryClient });
    await openClient(wrapper);

    loadMoreButton().click();
    await nextTick();
    loadMoreButton().click();
    await nextTick();
    expect(orderCards()).toHaveLength(60);

    detailBody().scrollTop = 480;

    const navigateListener = vi.fn();
    window.addEventListener("navigate-to-order", navigateListener);

    const requestsBefore = mocks.fetchMobileCached.mock.calls.length;
    orderCards()[0].click();
    await nextTick();
    await flushPromises();

    expect(navigateListener).not.toHaveBeenCalled();
    const orderDetail = document.querySelector('[data-testid="mobile-async-sheet-stub"]');
    expect(orderDetail).not.toBeNull();
    expect(orderDetail.dataset.orderId).toBe(orders[0].orderId);
    expect(orderCards()).toHaveLength(60);
    expect(detailBody().scrollTop).toBe(480);

    orderDetail.querySelector('[data-testid="mobile-async-sheet-close"]').click();
    await nextTick();
    await flushPromises();

    expect(document.querySelector('[data-testid="mobile-async-sheet-stub"]')).toBeNull();
    expect(orderCards()).toHaveLength(60);
    expect(detailBody().scrollTop).toBe(480);
    expect(mocks.fetchMobileCached.mock.calls.length).toBe(requestsBefore);

    window.removeEventListener("navigate-to-order", navigateListener);
    wrapper.unmount();
    queryClient.clear();
  });
});

describe("MobileClientsView 新增客户与逾期提示", () => {
  it("从账龄汇总接口合并逾期金额与天数后显示在客户卡", async () => {
    const { wrapper } = await mountView();
    const badges = document.querySelector('[data-testid="client-overdue-badges"]');
    expect(badges).not.toBeNull();
    expect(badges.textContent).toContain("Vencido");
    expect(badges.textContent).toContain("Días vencidos");
    expect(badges.textContent).toContain("12");
    expect(mocks.fetchMobileCached.mock.calls.some(([url]) => String(url).includes("/api/finance/aging-summary?side=ar&as_of="))).toBe(true);
    wrapper.unmount();
  });

  it("账龄汇总接口没有该客户时不显示逾期徽章（不依赖分页接口不存在的字段）", async () => {
    mockApi({ agingEntities: [] });
    const { wrapper } = await mountView();
    expect(document.querySelector('[data-testid="client-overdue-badges"]')).toBeNull();
    wrapper.unmount();
  });

  it("详情按归一化档位显示客户类型，并显示税务身份/SPE 有效期/BCV 汇率", async () => {
    const { wrapper } = await mountView();
    await openClient(wrapper);
    const tierBadge = document.querySelector('[data-testid="client-tier-badge"]');
    expect(tierBadge).not.toBeNull();
    expect(tierBadge.textContent).toContain("Mayor 1");
    expect(tierBadge.textContent).not.toContain("Normal");
    expect(document.querySelector('[data-testid="client-tax-badge"]').textContent).toContain("Contribuyente Especial");
    expect(document.querySelector('[data-testid="client-tax-condition"]').textContent).toContain("Condición fiscal");
    expect(document.querySelector('[data-testid="client-spe-validity"]').textContent).toContain("31/12/2026");
    expect(document.querySelector('[data-testid="client-bcv-rate"]').textContent).toContain("36,5000");
    wrapper.unmount();
  });

  it("对账流水余额差不为零时在详情显示差异警告", async () => {
    mockApi({ statementData: { balance_difference_usd: 12.5 } });
    const { wrapper } = await mountView();
    await openClient(wrapper);
    const drift = document.querySelector('[data-testid="client-debt-drift"]');
    expect(drift).not.toBeNull();
    expect(drift.textContent).toContain("Difiere del estado de cuenta");
    expect(drift.textContent).toContain("12,50");
    wrapper.unmount();
  });

  it("WhatsApp 提醒包含余额与逾期信息", async () => {
    const openSpy = vi.spyOn(window, "open").mockImplementation(() => null);
    const { wrapper } = await mountView();
    await openClient(wrapper);
    const whatsappButton = Array.from(document.querySelectorAll(".mobile-detail-sheet button"))
      .find((btn) => btn.textContent.includes("WhatsApp"));
    expect(whatsappButton).toBeTruthy();
    whatsappButton.click();
    expect(openSpy).toHaveBeenCalledTimes(1);
    const openedUrl = openSpy.mock.calls[0][0];
    expect(openedUrl).toContain("https://wa.me/584141234567?text=");
    const text = decodeURIComponent(openedUrl.split("text=")[1]);
    expect(text).toContain("Cliente Prueba");
    expect(text).toContain("Saldo Pendiente");
    expect(text).toContain("$150");
    expect(text).toContain("12 días vencido");
    openSpy.mockRestore();
    wrapper.unmount();
  });

  it("只有 clients:view 权限时不请求账龄/订单/对账，并隐藏对账单入口", async () => {
    mocks.permissions = new Set(["clients:view"]);
    const { wrapper } = await mountView();
    await openClient(wrapper);
    const requestedUrls = mocks.fetchMobileCached.mock.calls.map(([url]) => String(url));
    expect(requestedUrls.some((url) => url.includes("/api/clients/7/aging"))).toBe(false);
    expect(requestedUrls.some((url) => url.includes("/api/clients/7/statement-data"))).toBe(false);
    expect(requestedUrls.some((url) => url.includes("/api/pos/orders/paginated"))).toBe(false);
    expect(requestedUrls.some((url) => url.includes("/api/clients/7/payments"))).toBe(true);
    expect(document.querySelector('[data-testid="btn-mobile-client-statement"]')).toBeNull();
    expect(document.querySelector(".mobile-detail-sheet").textContent).not.toContain("No se pudieron cargar los datos.");
    wrapper.unmount();
  });

  it("顶栏新增按钮以创建模式打开客户弹层，保存后刷新并打开新客户", async () => {
    const { wrapper } = await mountView();
    const addButton = document.querySelector('[data-testid="btn-mobile-new-client"]');
    expect(addButton).not.toBeNull();
    addButton.click();
    await flushPromises();
    const sheetStub = document.querySelector('[data-testid="mobile-async-sheet-stub"]');
    expect(sheetStub).not.toBeNull();
    expect(sheetStub.getAttribute("data-client-id")).toBe("");

    document.querySelector('[data-testid="mobile-async-sheet-save"]').click();
    await flushPromises();
    expect(document.querySelector('[data-testid="mobile-async-sheet-stub"]')).toBeNull();
    expect(detailBody()).toBeTruthy();
    wrapper.unmount();
  });
});
