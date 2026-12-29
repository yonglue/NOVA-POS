import { QueryClient, VueQueryPlugin } from "@tanstack/vue-query";
import { flushPromises, mount } from "@vue/test-utils";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { setLanguage } from "../../composables/useI18n";

vi.mock("../../utils/api", () => ({
  apiFetch: vi.fn(),
}));

import { apiFetch } from "../../utils/api";
import PosDailyFlowModal from "./PosDailyFlowModal.vue";

function deferred() {
  let resolve;
  let reject;
  const promise = new Promise((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

function makeFlow(overrides = {}) {
  return {
    date: "2026-12-21",
    scope: "all",
    operator: "",
    bcv_rate: 10,
    can_view_all: true,
    search_all_dates: false,
    operators: ["admin"],
    scope_subtotals: [],
    summary: {
      gross_total_usd: 0,
      gross_base_usd: 0,
      iva_usd: 0,
      igtf_usd: 0,
      refunds_total_usd: 0,
      refunds_base_usd: 0,
      net_total_usd: 0,
      net_base_usd: 0,
      collected_usd: 0,
      paid_at_sale_usd: 0,
      repaid_usd: 0,
      wholesale_credit_usd: 0,
      quotes_count: 0,
      tickets: 0,
      avg_ticket_total_usd: 0,
      avg_ticket_base_usd: 0,
    },
    channels: [],
    timeline: [],
    orders: [],
    refunds: [],
    repayments: [],
    quotes: [],
    ...overrides,
  };
}

const orderRow = (no) => ({
  id: no,
  order_no: no,
  created_at: "2026-12-21 10:00:00",
  client_name: "Cliente",
  operator: "admin",
  source_scope: "detal",
  payment_method: "Cash_USD",
  status: "COMPLETED",
  payment_status: "PAID",
  bcv_rate: 10,
  base_amount_usd: 1,
  tax_amount_usd: 0,
  igtf_amount_usd: 0,
  total_usd: 1,
  paid_at_sale_usd: 1,
  items_count: 0,
  items: [],
});

const quoteRow = (no) => ({
  id: no,
  quotation_no: no,
  created_at: "2026-12-21 10:00:00",
  client_name: "Cliente",
  operator: "admin",
  total_usd: 1,
  total_bs: 10,
  bcv_rate: 10,
  items_count: 0,
  items: [],
  status: "QUOTE",
});

const okResponse = (flow) => ({
  ok: true,
  status: 200,
  json: async () => flow,
});

function mountModal() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return mount(PosDailyFlowModal, {
    props: { visible: true },
    global: {
      plugins: [[VueQueryPlugin, { queryClient }]],
      stubs: {
        BaseModal: {
          props: ["visible", "title"],
          template: '<div v-if="visible"><slot /><slot name="footer" /></div>',
        },
        PosDailyFlowDetailModal: true,
      },
    },
  });
}

describe("PosDailyFlowModal", () => {
  beforeEach(() => {
    setLanguage("es");
    apiFetch.mockReset();
  });

  it("ignores stale responses when switching dates quickly", async () => {
    const first = deferred();
    const second = deferred();
    apiFetch.mockReturnValueOnce(first.promise).mockReturnValueOnce(second.promise);

    const wrapper = mountModal();
    await flushPromises();
    await wrapper.get('button[title="Día anterior"]').trigger("click");

    const timelineRow = (no) => ({
      id: `sale-${no}`,
      type: "SALE",
      source_scope: "detal",
      created_at: "2026-12-21 10:00:00",
      ref: no,
      party: "Cliente",
      method: "Cash_USD",
      amount_usd: 1,
      base_usd: 1,
      order_id: no,
      note: "",
    });
    second.resolve(
      okResponse(
        makeFlow({
          orders: [orderRow("D-20")],
          timeline: [timelineRow("D-20")],
        })
      )
    );
    await flushPromises();
    expect(wrapper.text()).toContain("D-20");

    // 旧请求晚到，不能覆盖当前日期的结果
    first.resolve(
      okResponse(
        makeFlow({
          orders: [orderRow("D-21")],
          timeline: [timelineRow("D-21")],
        })
      )
    );
    await flushPromises();
    expect(wrapper.text()).toContain("D-20");
    expect(wrapper.text()).not.toContain("D-21");
    wrapper.unmount();
  });

  it("returns from auto-selected Cotizaciones tab when new results have no quotes", async () => {
    apiFetch
      .mockResolvedValueOnce(
        okResponse(makeFlow({ quotes: [quoteRow("QT-1")], quotes_count: 1 }))
      )
      .mockResolvedValueOnce(
        okResponse(makeFlow({ orders: [orderRow("D-1")], timeline: [{ id: "sale-1", type: "SALE", source_scope: "detal", created_at: "2026-12-21 10:00:00", ref: "D-1", party: "Cliente", method: "Cash_USD", amount_usd: 1, base_usd: 1, order_id: 1, note: "" }] }))
      );

    const wrapper = mountModal();
    await flushPromises();
    expect(wrapper.text()).toContain("QT-1");

    // 切到 Detal：只命中销售单，没有报价单，应自动回 Todo 时间线
    const detalBtn = wrapper.findAll("button").find((b) => b.text() === "Detal");
    await detalBtn.trigger("click");
    await flushPromises();
    expect(wrapper.text()).toContain("D-1");
    expect(wrapper.text()).not.toContain("Sin cotizaciones");
    wrapper.unmount();
  });
});
