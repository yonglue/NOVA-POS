import { defineComponent, h, nextTick } from "vue";
import { mount } from "@vue/test-utils";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import MobileExportSheet from "./MobileExportSheet.vue";

const BottomSheetStub = defineComponent({
  name: "MobileBottomSheet",
  props: { open: { type: Boolean, default: false } },
  setup(props, { slots }) {
    return () =>
      props.open
        ? h("div", { class: "sheet" }, [slots.default?.(), slots.footer?.()])
        : null;
  },
});

async function mountSheet(props = {}) {
  const wrapper = mount(MobileExportSheet, {
    props: {
      open: false,
      defaultLang: "zh",
      defaultFormat: "xlsx",
      allowedFormats: ["xlsx", "csv", "pdf"],
      ...props,
    },
    global: {
      stubs: { MobileBottomSheet: BottomSheetStub },
    },
  });
  await nextTick();
  await wrapper.setProps({ open: true });
  await nextTick();
  return wrapper;
}

function clickButton(wrapper, label) {
  const button = wrapper.findAll("button").find((item) => item.text().trim() === label);
  if (!button) throw new Error(`button not found: ${label}`);
  return button.trigger("click");
}

describe("MobileExportSheet 导出偏好记忆", () => {
  beforeEach(() => {
    localStorage.clear();
  });

  afterEach(() => {
    localStorage.clear();
  });

  it("确认后记住本次选择的语言和格式", async () => {
    const wrapper = await mountSheet();
    await clickButton(wrapper, "Español");
    await clickButton(wrapper, "PDF");
    await wrapper.get('[data-testid="mobile-export-confirm"]').trigger("click");

    expect(wrapper.emitted("confirm")[0][0]).toEqual({ lang: "es", format: "pdf", scope: "all" });
    expect(localStorage.getItem("nova_mobile_export_lang")).toBe("es");
    expect(localStorage.getItem("nova_mobile_export_format")).toBe("pdf");
    wrapper.unmount();
  });

  it("再次打开优先使用上次选择，而不是重置为界面语言", async () => {
    localStorage.setItem("nova_mobile_export_lang", "es");
    localStorage.setItem("nova_mobile_export_format", "pdf");
    const wrapper = await mountSheet({ defaultLang: "zh", defaultFormat: "xlsx" });
    await wrapper.get('[data-testid="mobile-export-confirm"]').trigger("click");
    expect(wrapper.emitted("confirm")[0][0]).toEqual({ lang: "es", format: "pdf", scope: "all" });
    wrapper.unmount();
  });

  it("当前场景不支持上次格式时回退到默认格式", async () => {
    localStorage.setItem("nova_mobile_export_lang", "en");
    localStorage.setItem("nova_mobile_export_format", "pdf");
    const wrapper = await mountSheet({
      defaultLang: "zh",
      defaultFormat: "csv",
      allowedFormats: ["xlsx", "csv"],
    });
    await wrapper.get('[data-testid="mobile-export-confirm"]').trigger("click");
    expect(wrapper.emitted("confirm")[0][0]).toEqual({ lang: "en", format: "csv", scope: "all" });
    wrapper.unmount();
  });
});