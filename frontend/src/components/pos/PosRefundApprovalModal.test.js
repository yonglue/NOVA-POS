import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import { setLanguage } from "../../composables/useI18n";
import PosRefundApprovalModal from "./PosRefundApprovalModal.vue";

describe("PosRefundApprovalModal", () => {
  it("renders refund lines and total", () => {
    setLanguage("es");
    const wrapper = mount(PosRefundApprovalModal, {
      props: {
        visible: true,
        requirePassword: false,
        lines: [{
          itemId: 1,
          name: "Producto",
          unitLabel: "Unidad",
          maxQty: 2,
          qty: 1,
          selected: true,
          allowDecimal: false,
        }],
        selectedCount: 1,
        allSelected: true,
        total: 10,
        method: "Cash_USD",
      },
      global: {
        mocks: { $tv: (value) => value },
        stubs: {
          ApprovalPasswordModal: {
            template: "<div><slot /></div>",
          },
        },
      },
    });

    expect(wrapper.text()).toContain("Producto");
    expect(wrapper.text()).toContain("$10,00");
  });

  it("emits line selection and method changes", async () => {
    const wrapper = mount(PosRefundApprovalModal, {
      props: {
        visible: true,
        requirePassword: false,
        lines: [{
          itemId: 1,
          name: "Producto",
          unitLabel: "Unidad",
          maxQty: 2,
          qty: 1,
          selected: true,
          allowDecimal: false,
        }],
        selectedCount: 1,
        allSelected: true,
        method: "Cash_USD",
      },
      global: {
        mocks: { $tv: (value) => value },
        stubs: {
          ApprovalPasswordModal: {
            template: "<div><slot /></div>",
          },
        },
      },
    });

    await wrapper.get('[data-testid="refund-line-select"]').setValue(false);
    expect(wrapper.emitted("update-line")).toBeTruthy();
    await wrapper.get('[data-testid="refund-method"]').setValue("Card_POS");
    expect(wrapper.emitted("update-method")).toBeTruthy();
  });
});
