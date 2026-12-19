import { defineComponent, h, KeepAlive, nextTick, shallowRef } from "vue";
import { flushPromises, mount } from "@vue/test-utils";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("../utils/api", () => ({
  apiFetch: vi.fn(),
}));
vi.mock("../composables/usePermissions", () => ({
  usePermissions: () => ({ hasPermission: () => true }),
}));
vi.mock("../composables/useI18n", () => ({
  localize: (value) => value,
  localizeReactive: (source) => source,
  getLanguage: () => "es",
  useI18n: () => ({ currentLang: { value: "es" } }),
}));

import { apiFetch } from "../utils/api";
import MobileReportsView from "./MobileReportsView.vue";

const OtherView = defineComponent({
  name: "OtherView",
  render() {
    return h("div", "other");
  },
});

const Host = defineComponent({
  components: { MobileReportsView, OtherView },
  setup() {
    const view = shallowRef(MobileReportsView);
    return { view, MobileReportsView };
  },
  template: `<KeepAlive><component :is="view" /></KeepAlive>`,
});

function mockApi() {
  apiFetch.mockImplementation((url) => {
    if (String(url).includes("/api/settings/bcv-rate")) {
      return Promise.resolve({
        ok: true,
        json: async () => ({ rate: 0, reference_rate: 0, stale: true, locked: false }),
      });
    }
    return Promise.resolve({
      ok: true,
      json: async () => ({
        summary: {
          revenue_net: 10,
          revenue_total: 12,
          low_stock: 0,
          cost_incomplete: true,
          cost_missing_count: 2,
        },
        top_products: [],
      }),
    });
  });
}

async function settle() {
  await flushPromises();
  await nextTick();
  await nextTick();
}

describe("MobileReportsView 成本缺失提醒", () => {
  beforeEach(() => {
    mockApi();
  });

  afterEach(() => {
    document.body.innerHTML = "";
    vi.clearAllMocks();
  });

  it("同一次停留不重复弹出，切走再回到首页后重新提示", async () => {
    const wrapper = mount(Host, {
      attachTo: document.body,
      global: { config: { globalProperties: { $tv: (text) => text } } },
    });
    await settle();
    expect(wrapper.find('[data-testid="cost-incomplete-banner"]').exists()).toBe(true);

    await wrapper.get('[aria-label="Cerrar"]').trigger("click");
    await settle();
    expect(wrapper.find('[data-testid="cost-incomplete-banner"]').exists()).toBe(false);

    // 同一次停留期间刷新报表不再重复打扰
    await wrapper.findComponent(MobileReportsView).vm.refreshReport();
    await settle();
    expect(wrapper.find('[data-testid="cost-incomplete-banner"]').exists()).toBe(false);

    // 离开首页触发 KeepAlive deactivated，再回来刷新后重新提示
    wrapper.vm.view = OtherView;
    await nextTick();
    wrapper.vm.view = MobileReportsView;
    await nextTick();
    await wrapper.findComponent(MobileReportsView).vm.refreshReport();
    await settle();
    expect(wrapper.find('[data-testid="cost-incomplete-banner"]').exists()).toBe(true);
    wrapper.unmount();
  });
});
