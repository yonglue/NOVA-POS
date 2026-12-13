import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import PayrollPaymentModal from "./PayrollPaymentModal.vue";

const stubs = {
  BaseModal: {
    template: "<div><slot /><slot name=\"footer\" /></div>",
  },
  AppButton: {
    template: "<button @click=\"$emit('click')\"><slot /></button>",
  },
  BaseInput: {
    props: ["modelValue"],
    template: "<input :value=\"modelValue\" @input=\"$emit('update:modelValue', $event.target.value)\" />",
  },
  BaseSelect: {
    props: ["modelValue", "options"],
    template: "<select :value=\"modelValue\" @change=\"$emit('update:modelValue', $event.target.value)\"><option v-for=\"option in options\" :key=\"option.value\" :value=\"option.value\">{{ option.label }}</option></select>",
  },
};

describe("PayrollPaymentModal", () => {
  it("shows employee payment totals and emits submit", async () => {
    const wrapper = mount(PayrollPaymentModal, {
      props: {
        visible: true,
        row: { employee_name: "Ana" },
        isLegalPeriod: true,
        currency: "VES",
        currencyOptions: [{ value: "VES", label: "VES" }],
        amount: 100,
        method: "CASH_BS",
        methodOptions: [{ value: "CASH_BS", label: "Efectivo" }],
        reference: "",
        net: 100,
        paid: 20,
        remaining: 80,
        methodIsCash: true,
      },
      global: { mocks: { $tv: (value) => value }, stubs },
    });

    expect(wrapper.text()).toContain("Ana");
    expect(wrapper.text()).toContain("Bs.");
    await wrapper.get('[data-testid="payroll-payment-confirm"]').trigger("click");
    expect(wrapper.emitted("submit")).toBeTruthy();
  });
});
