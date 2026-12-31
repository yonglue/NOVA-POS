import { defineComponent, h, ref } from "vue";
import { flushPromises, mount } from "@vue/test-utils";
import { QueryClient, VueQueryPlugin } from "@tanstack/vue-query";
import { beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("./offline", () => ({
  fetchMobileCached: vi.fn(),
  isMobileOnline: { value: true },
}));
vi.mock("./ui/overlay", () => ({
  isIOSStandalonePwa: () => false,
  lockMobileScroll: () => () => {},
  useDialogFocusTrap: () => {},
  useMobileBack: () => {},
  useVisualViewportFrame: () => ({ frame: {}, active: () => false }),
}));
vi.mock("../composables/useI18n", () => ({
  localize: (value) => value,
  localizeReactive: (source) => ({ ...source }),
  localizeTemplate: (text, params = {}) =>
    String(text).replace(/\{(\w+)\}/g, (_, key) => String(params[key] ?? "")),
  getLanguage: () => "es",
  useI18n: () => ({ currentLang: ref("es") }),
}));
vi.mock("../composables/useNotifications", () => ({
  useNotifications: () => ({ showToast: vi.fn() }),
}));

import { fetchMobileCached } from "./offline";
import MobileCollectionsSheet from "./MobileCollectionsSheet.vue";

const payload = {
  as_of: "2026-12-22",
  total_debt: 1710.4,
  total_overdue: 1210.4,
  client_count: 3,
  items: [
    {
      client_id: 1,
      client_name: "COMERCIAL YIMY",
      store_name: "",
      phone: "04141234567",
      debt: 1210.4,
      overdue_amount: 1210.4,
      max_overdue_days: 63,
      next_due_date: null,
      unpaid_order_count: 2,
      last_payment_date: "2026-11-02",
      status: "overdue",
    },
    {
      client_id: 2,
      client_name: "KOANLI C.A",
      store_name: "",
      phone: "",
      debt: 500,
      overdue_amount: 0,
      max_overdue_days: 0,
      next_due_date: "2027-01-17",
      unpaid_order_count: 1,
      last_payment_date: null,
      status: "upcoming",
    },
    {
      client_id: 3,
      client_name: "SIN FECHA",
      store_name: "",
      phone: "",
      debt: 300,
      overdue_amount: 0,
      max_overdue_days: 0,
      next_due_date: null,
      unpaid_order_count: 1,
      last_payment_date: null,
      status: "current",
    },
  ],
};

// 详情壳本身会 Teleport 到 body；测试里换成只渲染插槽的替身，方便在 wrapper 内断言
const DetailSheetStub = defineComponent({
  name: "MobileDetailSheet",
  props: { open: { type: Boolean, default: false }, title: { type: String, default: "" } },
  setup(props, { slots }) {
    return () => (props.open ? h("div", { class: "sheet" }, [slots.default?.()]) : null);
  },
});

const createQueryPlugin = () => [
  VueQueryPlugin,
  { queryClient: new QueryClient({ defaultOptions: { queries: { retry: false } } }) },
];

const mountSheet = async () => {
  const wrapper = mount(MobileCollectionsSheet, {
    props: { open: true },
    global: {
      plugins: [createQueryPlugin()],
      mocks: { $tv: (key) => key },
      stubs: {
        MobileDetailSheet: DetailSheetStub,
        MobilePaymentSheet: true,
        MobileClientStatementSheet: true,
      },
    },
  });
  await flushPromises();
  return wrapper;
};

describe("MobileCollectionsSheet", () => {
  beforeEach(() => {
    fetchMobileCached.mockReset();
    fetchMobileCached.mockImplementation((url) => {
      if (String(url).includes("/api/mobile/payments/access")) {
        return Promise.resolve({ ok: true, data: { can_write: true } });
      }
      return Promise.resolve({ ok: true, data: payload });
    });
  });

  it("按逾期优先渲染，并统计筛选数量", async () => {
    const wrapper = await mountSheet();
    const cards = wrapper.findAll('[data-testid="collection-card"]');
    expect(cards).toHaveLength(3);
    expect(cards[0].text()).toContain("COMERCIAL YIMY");
    expect(cards[0].text()).toContain("Vencido 63 días");
    expect(cards[0].text()).toContain("02/11/2026");
    expect(cards[0].text()).not.toContain("2026-11-02");
    const segmentText = wrapper.text();
    expect(segmentText).toContain("Todas");
    expect(segmentText).toContain("Vencidas");
    expect(segmentText).toContain("Por vencer");
    wrapper.unmount();
  });

  it("切到已逾期筛选只留下逾期客户", async () => {
    const wrapper = await mountSheet();
    const overdueOption = wrapper.findAll("button").find((btn) => btn.text().includes("Vencidas"));
    expect(overdueOption).toBeTruthy();
    await overdueOption.trigger("click");
    const cards = wrapper.findAll('[data-testid="collection-card"]');
    expect(cards).toHaveLength(1);
    expect(cards[0].text()).toContain("COMERCIAL YIMY");
    wrapper.unmount();
  });

  it("没有电话的客户禁用 WhatsApp 并给出提示", async () => {
    const wrapper = await mountSheet();
    const cards = wrapper.findAll('[data-testid="collection-card"]');
    const noPhone = cards[1];
    const waButton = noPhone.findAll("button").find((btn) => btn.text().includes("WhatsApp"));
    expect(waButton.attributes("disabled")).toBeDefined();
    expect(noPhone.text()).toContain("Cliente sin teléfono registrado");
    wrapper.unmount();
  });

  it("没有移动端回款写权限时隐藏 Cobrar 按钮", async () => {
    fetchMobileCached.mockImplementation((url) => {
      if (String(url).includes("/api/mobile/payments/access")) {
        return Promise.resolve({ ok: true, data: { can_write: false } });
      }
      return Promise.resolve({ ok: true, data: payload });
    });
    const wrapper = await mountSheet();
    const cards = wrapper.findAll('[data-testid="collection-card"]');
    expect(cards).toHaveLength(3);
    expect(wrapper.find('[data-testid="btn-mobile-collection-collect"]').exists()).toBe(false);
    expect(wrapper.text()).not.toContain("Cobrar");
    wrapper.unmount();
  });

  it("微信按钮把催收文案复制到剪贴板（无电话客户也可用）", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    vi.stubGlobal("navigator", { ...navigator, clipboard: { writeText } });
    const wrapper = await mountSheet();
    const cards = wrapper.findAll('[data-testid="collection-card"]');
    const wechatButton = cards[1].findAll("button").find((btn) => btn.text().includes("WeChat"));
    expect(wechatButton).toBeTruthy();
    expect(wechatButton.attributes("disabled")).toBeUndefined();
    await wechatButton.trigger("click");
    await flushPromises();
    expect(writeText).toHaveBeenCalledTimes(1);
    expect(writeText.mock.calls[0][0]).toContain("KOANLI C.A");
    expect(writeText.mock.calls[0][0]).toContain("$500");
    vi.unstubAllGlobals();
    wrapper.unmount();
  });

  it("已有数据时静默刷新失败，保留旧数据并显示更新失败提示", async () => {
    const wrapper = mount(MobileCollectionsSheet, {
      props: { open: false },
      global: {
        plugins: [createQueryPlugin()],
        mocks: { $tv: (key) => key },
        stubs: {
          MobileDetailSheet: DetailSheetStub,
          MobilePaymentSheet: true,
          MobileClientStatementSheet: true,
        },
      },
    });
    await wrapper.setProps({ open: true });
    await flushPromises();
    expect(wrapper.findAll('[data-testid="collection-card"]')).toHaveLength(3);

    fetchMobileCached.mockRejectedValueOnce(new Error("network"));
    await wrapper.setProps({ open: false });
    await wrapper.setProps({ open: true });
    await flushPromises();

    expect(wrapper.findAll('[data-testid="collection-card"]')).toHaveLength(3);
    expect(wrapper.find('[data-testid="collections-stale"]').exists()).toBe(true);
    expect(wrapper.find('[data-testid="collections-stale"]').text()).toContain(
      "No se pudo actualizar. Mostrando datos anteriores.",
    );
    wrapper.unmount();
  });
});
