import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import PosReceiptPreviewModal from "./PosReceiptPreviewModal.vue";

describe("PosReceiptPreviewModal", () => {
  it("renders and emits close and print", async () => {
    const wrapper = mount(PosReceiptPreviewModal, {
      props: { visible: true },
      global: {
        mocks: { $tv: (value) => value },
        stubs: {
          BaseModal: {
            template: "<div><slot /><slot name=\"footer\" /></div>",
          },
          AppButton: {
            template: "<button @click=\"$emit('click')\"><slot /></button>",
          },
        },
      },
    });

    expect(wrapper.get('[data-testid="pos-thermal-preview-modal"]').exists()).toBe(true);
    const buttons = wrapper.findAll("button");
    await buttons[0].trigger("click");
    await buttons[1].trigger("click");
    expect(wrapper.emitted("close")).toBeTruthy();
    expect(wrapper.emitted("print")).toBeTruthy();
  });
});
