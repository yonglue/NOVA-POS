import { describe, expect, it } from "vitest";
import { mount } from "@vue/test-utils";
import PagoMovilVerifyModal from "./PagoMovilVerifyModal.vue";

function mountModal(props = {}) {
  return mount(PagoMovilVerifyModal, {
    props: {
      visible: true,
      reference: "pm-1234 5678",
      amountBs: 400,
      amountUsd: 10,
      ...props,
    },
    global: {
      mocks: { $tv: (text) => text },
      stubs: {
        BaseModal: {
          props: ["visible", "title"],
          template: "<div v-if='visible'><h2>{{ title }}</h2><slot /><slot name='footer' /></div>",
        },
      },
    },
  });
}

describe("PagoMovilVerifyModal", () => {
  it("shows normalized reference and requires checking confirmation", async () => {
    const wrapper = mountModal();
    expect(wrapper.text()).toContain("PM12345678");
    expect(wrapper.text()).toContain("400");
    expect(wrapper.text()).toContain("Verificar Pago Móvil");

    const confirmBtn = wrapper.find('[data-testid="pago-movil-verify-confirm"]');
    expect(confirmBtn.attributes("disabled")).toBeDefined();

    await wrapper.find('[data-testid="pago-movil-verify-check"]').setValue(true);
    expect(wrapper.find('[data-testid="pago-movil-verify-confirm"]').attributes("disabled")).toBeUndefined();
    await wrapper.find('[data-testid="pago-movil-verify-confirm"]').trigger("click");
    expect(wrapper.emitted("confirm")).toBeTruthy();
  });
});
