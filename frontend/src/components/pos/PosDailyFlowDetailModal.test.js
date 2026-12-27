import { describe, expect, it, beforeEach } from "vitest";
import { mount } from "@vue/test-utils";
import PosDailyFlowDetailModal from "./PosDailyFlowDetailModal.vue";
import { setLanguage } from "../../composables/useI18n";

function mountModal(detail) {
  return mount(PosDailyFlowDetailModal, {
    props: { visible: true, detail },
    global: {
      mocks: { $tv: (text) => text },
      stubs: {
        BaseModal: {
          props: ["visible", "title"],
          template: '<div v-if="visible"><slot /><slot name="footer" /></div>',
        },
      },
    },
  });
}

describe("PosDailyFlowDetailModal discount rows", () => {
  beforeEach(() => {
    setLanguage("es");
  });

  it("lists gross and client discount next to the totals for discounted orders", () => {
    const wrapper = mountModal({
      type: "order",
      data: {
        order_no: "D-55",
        client_name: "Cliente",
        gross_amount_usd: 25,
        discount_amount_usd: 5,
        client_discount_percent: 20,
        base_amount_usd: 20,
        tax_amount_usd: 0,
        igtf_amount_usd: 0,
        total_usd: 20,
        paid_at_sale_usd: 20,
        items: [],
      },
    });
    const text = wrapper.text();
    expect(text).toContain("Bruto");
    expect(text).toContain("Descuento (20,00%)");
    expect(text).toContain("-$5,00");
    wrapper.unmount();
  });

  it("keeps discount rows hidden when the order had no discount", () => {
    const wrapper = mountModal({
      type: "order",
      data: {
        order_no: "D-56",
        gross_amount_usd: 20,
        discount_amount_usd: 0,
        base_amount_usd: 20,
        total_usd: 20,
        paid_at_sale_usd: 20,
        items: [],
      },
    });
    const text = wrapper.text();
    expect(text).not.toContain("Bruto");
    expect(text).not.toContain("Descuento");
    wrapper.unmount();
  });
});
