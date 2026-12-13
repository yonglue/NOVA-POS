import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import PayrollPaymentHistoryModal from "./PayrollPaymentHistoryModal.vue";

describe("PayrollPaymentHistoryModal", () => {
  it("renders payments and emits reversal", async () => {
    const wrapper = mount(PayrollPaymentHistoryModal, {
      props: {
        visible: true,
        row: {
          employee_name: "Ana",
          payments: [{
            id: 1,
            paid_at: "2026-12-11",
            amount: 50,
            currency: "USD",
            payment_method: "TRANSFER",
            reference: "REF-1",
            status: "ACTIVE",
          }],
        },
        canPay: true,
        net: 100,
        netCurrency: "USD",
      },
      global: {
        mocks: { $tv: (value) => value },
        stubs: {
          BaseModal: { template: "<div><slot /><slot name=\"footer\" /></div>" },
          AppButton: { template: "<button><slot /></button>" },
        },
      },
    });

    expect(wrapper.text()).toContain("Ana");
    expect(wrapper.text()).toContain("REF-1");
    await wrapper.get("button").trigger("click");
    expect(wrapper.emitted("reverse")?.length).toBeGreaterThanOrEqual(1);
  });
});
