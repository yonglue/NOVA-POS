import { flushPromises, mount } from "@vue/test-utils";
import { describe, expect, it, vi } from "vitest";

const offlineMock = vi.hoisted(() => ({}));

vi.mock("./offline", async () => {
  const { reactive, computed } = await import("vue");
  const state = reactive({
    browserOnline: true,
    networkDown: false,
    syncing: false,
    pendingCount: 0,
    failedCount: 0,
    lastSyncAt: "",
  });
  offlineMock.state = state;
  return {
    mobileOfflineState: state,
    isMobileOnline: computed(() => state.browserOnline),
    isMobileDataStale: computed(() => !state.browserOnline || state.networkDown),
    initMobileOffline: vi.fn(),
    stopMobileOffline: vi.fn(),
    listPendingMobilePayments: vi.fn(async () => []),
    refreshPendingMobileState: vi.fn(),
    flushMobilePayments: vi.fn(async () => {}),
    retryFailedMobilePayments: vi.fn(async () => {}),
    discardQueuedMobilePayment: vi.fn(async () => {}),
    MOBILE_QUEUE_CHANGED_EVENT: "mobile-queue-changed",
    MOBILE_PAYMENT_SYNCED_EVENT: "mobile-offline-payment-synced",
  };
});

vi.mock("../composables/useNotifications", async () => {
  const { ref } = await import("vue");
  const toastMessage = ref("");
  const toastType = ref("info");
  return {
    useNotifications: () => ({ toastMessage, toastType, showToast: vi.fn() }),
  };
});

vi.mock("../composables/useTheme", () => ({ useTheme: vi.fn() }));
vi.mock("../composables/useAuth", async () => {
  const { ref } = await import("vue");
  return {
    useAuth: () => ({ currentUserObj: ref({ role: "admin", username: "admin" }) }),
  };
});
vi.mock("../composables/usePermissions", () => ({
  usePermissions: () => ({
    hasPermission: () => true,
    hasAnyPermission: () => true,
  }),
}));
vi.mock("../composables/useI18n", async () => {
  const { ref } = await import("vue");
  return {
    useI18n: () => ({ currentLang: ref("es") }),
    localize: (value) => value,
    localizeReactive: (value) => value,
    localizeTemplate: (value, params = {}) =>
      String(value).replace(/\{(\w+)\}/g, (_, key) => String(params[key] ?? `{${key}}`)),
  };
});
vi.mock("../composables/usePlugins", () => ({
  usePlugins: () => ({
    getMobileTabs: () => [
      { key: "home", labelKey: "home", iconName: "Home", componentKey: "MobileDashboardView" },
      { key: "products", labelKey: "products", iconName: "Package", componentKey: "MobileProductsView" },
      { key: "orders", labelKey: "orders", iconName: "FileText", componentKey: "MobileOrderHistoryView" },
      { key: "clients", labelKey: "clients", iconName: "Users", componentKey: "MobileClientsView" },
      { key: "mine", labelKey: "mine", iconName: "Settings", componentKey: "MobileSettingsView" },
    ],
  }),
}));

vi.mock("./MobileDashboardView.vue", async () => {
  const { defineComponent, h } = await import("vue");
  return { __esModule: true, name: "MobileDashboardView", default: defineComponent({ name: "MobileDashboardView", render: () => h("div", { "data-testid": "view-home" }, "home") }) };
});
vi.mock("./MobileProductsView.vue", async () => {
  const { defineComponent, h } = await import("vue");
  return { __esModule: true, name: "MobileProductsView", default: defineComponent({ name: "MobileProductsView", render: () => h("div", { "data-testid": "view-products" }, "products") }) };
});
vi.mock("./MobileOrderHistoryView.vue", async () => {
  const { defineComponent, h } = await import("vue");
  return { __esModule: true, name: "MobileOrderHistoryView", default: defineComponent({ name: "MobileOrderHistoryView", render: () => h("div", { "data-testid": "view-orders" }, "orders") }) };
});
vi.mock("./MobileClientsView.vue", async () => {
  const { defineComponent, h } = await import("vue");
  return { __esModule: true, name: "MobileClientsView", default: defineComponent({ name: "MobileClientsView", render: () => h("div", { "data-testid": "view-clients" }, "clients") }) };
});
vi.mock("./MobileSettingsView.vue", async () => {
  const { defineComponent, h } = await import("vue");
  return { __esModule: true, name: "MobileSettingsView", default: defineComponent({ name: "MobileSettingsView", render: () => h("div", { "data-testid": "view-mine" }, "mine") }) };
});
vi.mock("../components/ui/GlobalToast.vue", () => ({
  default: { name: "GlobalToast", render: () => null },
}));
vi.mock("../components/LicenseStatusBar.vue", () => ({
  default: { name: "LicenseStatusBar", render: () => null },
}));

import MobileLayout from "./MobileLayout.vue";
import { MOBILE_SCROLL_TO_TOP_EVENT } from "./ui/mobileScroll";

function waitForPopState() {
  return new Promise((resolve) => window.addEventListener("popstate", resolve, { once: true }));
}

describe("MobileLayout 底部 Tab 返回键", () => {
  it("非首页 Tab 共用一条返回标记，系统返回先回首页", async () => {
    const wrapper = mount(MobileLayout, {
      attachTo: document.body,
      global: {
        mocks: { $tv: (text) => text },
      },
    });
    await flushPromises();

    const homeTab = wrapper.get('[data-testid="mobile-tab-home"]');
    const productsTab = wrapper.get('[data-testid="mobile-tab-products"]');
    expect(homeTab.attributes("aria-current")).toBe("page");
    expect(window.history.state?.__novaMobileLayer).not.toBe(true);

    await productsTab.trigger("click");
    await flushPromises();
    expect(productsTab.attributes("aria-current")).toBe("page");
    expect(window.history.state?.__novaMobileLayer).toBe(true);

    let popped = waitForPopState();
    window.history.back();
    await popped;
    await flushPromises();
    expect(homeTab.attributes("aria-current")).toBe("page");
    expect(window.history.state?.__novaMobileLayer).not.toBe(true);

    // 从客户 Tab 直接切到“我的”页：仍只保留一条标记，返回一次即可回首页
    await wrapper.get('[data-testid="mobile-tab-clients"]').trigger("click");
    await flushPromises();
    expect(window.history.state?.__novaMobileLayer).toBe(true);
    window.dispatchEvent(new CustomEvent("switch-mobile-tab", { detail: "mine" }));
    await flushPromises();
    expect(window.history.state?.__novaMobileLayer).toBe(true);

    popped = waitForPopState();
    window.history.back();
    await popped;
    await flushPromises();
    expect(homeTab.attributes("aria-current")).toBe("page");
    expect(window.history.state?.__novaMobileLayer).not.toBe(true);

    wrapper.unmount();
  });

  it("切换 Tab 保持各自滚动位置，筛选变化与再次点击当前 Tab 会回到顶部", async () => {
    const wrapper = mount(MobileLayout, {
      attachTo: document.body,
      global: {
        mocks: { $tv: (text) => text },
      },
    });
    await flushPromises();
    const scroller = wrapper.get("[data-mobile-scroll]").element;
    scroller.scrollTo = vi.fn(({ top = 0 } = {}) => {
      scroller.scrollTop = top;
    });

    const productsTab = wrapper.get('[data-testid="mobile-tab-products"]');
    const clientsTab = wrapper.get('[data-testid="mobile-tab-clients"]');
    await productsTab.trigger("click");
    await flushPromises();

    scroller.scrollTop = 260;
    await clientsTab.trigger("click");
    await flushPromises();
    expect(scroller.scrollTop).toBe(0);

    await productsTab.trigger("click");
    await flushPromises();
    await new Promise((resolve) => setTimeout(resolve, 20));
    expect(scroller.scrollTop).toBe(260);

    window.dispatchEvent(new CustomEvent(MOBILE_SCROLL_TO_TOP_EVENT));
    expect(scroller.scrollTop).toBe(0);

    scroller.scrollTop = 180;
    await productsTab.trigger("click");
    await flushPromises();
    expect(scroller.scrollTo).toHaveBeenCalledWith({ top: 0, behavior: "smooth" });
    expect(scroller.scrollTop).toBe(0);

    wrapper.unmount();
  });

  it("缓存快照过期只显示数据提示条，不代表设备离线", async () => {
    const wrapper = mount(MobileLayout, {
      attachTo: document.body,
      global: {
        mocks: { $tv: (text) => text },
      },
    });
    await flushPromises();
    expect(wrapper.find('[data-testid="mobile-offline-bar"]').exists()).toBe(false);

    offlineMock.state.networkDown = true;
    await flushPromises();
    const bar = wrapper.find('[data-testid="mobile-offline-bar"]');
    expect(bar.exists()).toBe(true);
    expect(bar.text()).toContain("Mostrando datos guardados");

    offlineMock.state.browserOnline = false;
    await flushPromises();
    expect(wrapper.find('[data-testid="mobile-offline-bar"]').text()).toContain("Sin conexión · datos guardados");

    offlineMock.state.browserOnline = true;
    offlineMock.state.networkDown = false;
    await flushPromises();
    expect(wrapper.find('[data-testid="mobile-offline-bar"]').exists()).toBe(false);
    wrapper.unmount();
  });
});
