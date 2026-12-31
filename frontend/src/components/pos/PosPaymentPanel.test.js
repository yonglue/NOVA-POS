import { describe, expect, it } from "vitest";
import { mount } from "@vue/test-utils";
import PosPaymentPanel from "./PosPaymentPanel.vue";

function mountPanel() {
  const paymentSplit = { cardPos: 0, biopago: 0, pagoMovil: 0, cashBs: 0, cashUsd: 0 };
  const wrapper = mount(PosPaymentPanel, {
    props: {
      cartItems: [{ id: 1, price: 10, quantity: 1, name: "Producto" }],
      bcvRate: 100,
      paymentSplit,
      totalBaseUsd: 10,
      totalTaxUsd: 0,
      totalUsd: 10,
      totalPaidUsd: 0,
      balanceRemaining: 10,
      t: { pos: {} },
    },
    global: { mocks: { $tv: (text) => text } },
  });
  return { wrapper, paymentSplit };
}

describe("PosPaymentPanel", () => {
  it("emits update:paymentSplit instead of mutating paymentSplit prop", async () => {
    const { wrapper, paymentSplit } = mountPanel();
    const input = wrapper.get('[data-testid="pay-cash-usd"]');
    await input.setValue("5");
    const emitted = wrapper.emitted("update:paymentSplit");
    expect(emitted).toBeTruthy();
    expect(emitted.at(-1)[0]).toMatchObject({ cashUsd: 5 });
    expect(paymentSplit.cashUsd).toBe(0);
  });

  it("requires a valid Pago Móvil reference before enabling checkout", async () => {
    const wrapper = mount(PosPaymentPanel, {
      props: {
        cartItems: [{ id: 1, price: 10, quantity: 1, name: "Producto" }],
        bcvRate: 100,
        rateReady: true,
        paymentSplit: { cardPos: 0, biopago: 0, pagoMovil: 1000, cashBs: 0, cashUsd: 0 },
        paymentReference: "",
        totalBaseUsd: 10,
        totalTaxUsd: 0,
        totalUsd: 10,
        totalPaidUsd: 10,
        balanceRemaining: 0,
        t: { pos: {} },
      },
      global: { mocks: { $tv: (text) => text } },
    });

    expect(wrapper.find('[data-testid="pago-movil-ref-error"]').text()).toContain(
      "Indique el número de referencia de Pago Móvil.",
    );
    expect(
      wrapper.get('[data-testid="pos-checkout-btn"]').attributes("disabled"),
    ).toBeDefined();

    await wrapper.setProps({ paymentReference: "12" });
    expect(wrapper.find('[data-testid="pago-movil-ref-error"]').text()).toContain(
      "4 y 24",
    );

    await wrapper.setProps({ paymentReference: "PM-1234 5678" });
    expect(wrapper.find('[data-testid="pago-movil-ref-error"]').exists()).toBe(false);
    expect(
      wrapper.get('[data-testid="pos-checkout-btn"]').attributes("disabled"),
    ).toBeUndefined();
    await wrapper.get('[data-testid="pos-checkout-btn"]').trigger("click");
    expect(wrapper.emitted("checkout")).toBeTruthy();
  });

  it("renders active custom channels and requires a reference when configured", async () => {
    const customChannels = [
      { id: 7, name: "Cashea", split_key: "custom_7", requires_reference: true, is_active: true },
    ];
    const wrapper = mount(PosPaymentPanel, {
      props: {
        cartItems: [{ id: 1, price: 10, quantity: 1, name: "Producto" }],
        bcvRate: 40,
        rateReady: true,
        paymentSplit: { cardPos: 0, custom_7: 400 },
        paymentReference: "",
        customChannels,
        totalBaseUsd: 10,
        totalTaxUsd: 0,
        totalUsd: 10,
        totalPaidUsd: 10,
        balanceRemaining: 0,
        t: { pos: {} },
      },
      global: { mocks: { $tv: (text) => text } },
    });

    expect(wrapper.find('[data-testid="pay-custom-channel-7"]').text()).toContain("Cashea");
    expect(wrapper.find('[data-testid="custom-channel-ref-error"]').text()).toContain(
      "Indique la referencia para el canal seleccionado.",
    );
    expect(
      wrapper.get('[data-testid="pos-checkout-btn"]').attributes("disabled"),
    ).toBeDefined();

    await wrapper.setProps({ paymentReference: "CAS-001" });
    expect(wrapper.find('[data-testid="custom-channel-ref-error"]').exists()).toBe(false);
    expect(
      wrapper.get('[data-testid="pos-checkout-btn"]').attributes("disabled"),
    ).toBeUndefined();

    await wrapper.get('[data-testid="pay-custom-input-7"]').setValue("250");
    expect(wrapper.emitted("update:paymentSplit").at(-1)[0]).toMatchObject({ custom_7: 250 });
  });
});
