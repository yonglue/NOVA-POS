import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import PayslipHistoryModal from "./PayslipHistoryModal.vue";

describe("PayslipHistoryModal", () => {
  it("renders employee and issue hash data", () => {
    const wrapper = mount(PayslipHistoryModal, {
      props: {
        visible: true,
        row: { employee_name: "Ana", employee_code: "EMP-001" },
        issues: [{
          id: 1,
          copy_no: 2,
          issued_at: "2026-12-11",
          doc_no: "REC-1-2",
          issued_by: "admin",
          pdf_sha256: "abcdef1234567890",
        }],
      },
      global: {
        mocks: { $tv: (value) => value },
        stubs: {
          BaseModal: {
            props: ["visible", "title"],
            template: "<div><slot /><slot name=\"footer\" /></div>",
          },
          AppButton: {
            template: "<button @click=\"$emit('click')\"><slot /></button>",
          },
        },
      },
    });

    expect(wrapper.text()).toContain("Ana");
    expect(wrapper.text()).toContain("EMP-001");
    expect(wrapper.text()).toContain("abcdef123456");
  });

  it("emits close from the footer action", async () => {
    const wrapper = mount(PayslipHistoryModal, {
      props: { visible: true, row: null, issues: [], busy: false },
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

    await wrapper.get("button").trigger("click");
    expect(wrapper.emitted("close")?.length).toBeGreaterThanOrEqual(1);
  });
});
