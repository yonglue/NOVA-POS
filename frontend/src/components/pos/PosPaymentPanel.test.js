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
});
