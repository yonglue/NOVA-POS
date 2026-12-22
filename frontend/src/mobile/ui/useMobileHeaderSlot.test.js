// 顶栏槽位行为：页面顶栏要真的进到布局槽位里，切页时不残留上一个页面的顶栏。
import { beforeEach, describe, expect, it } from "vitest";
import { defineComponent, h, KeepAlive, nextTick, ref, Teleport } from "vue";
import { mount } from "@vue/test-utils";
import { MOBILE_HEADER_SLOT_ID, useMobileHeaderSlot } from "./useMobileHeaderSlot.js";

const active = ref("a");

const PageWithHeader = defineComponent({
  name: "PageWithHeader",
  props: { label: { type: String, required: true } },
  setup(props) {
    const { target, disabled } = useMobileHeaderSlot();
    return () =>
      h("div", { class: "page" }, [
        h(Teleport, { to: target, defer: true, disabled: disabled.value }, [
          h("header", { class: "page-header" }, props.label),
        ]),
        h("div", { class: "page-body" }, "contenido"),
      ]);
  },
});

const Host = defineComponent({
  name: "Host",
  setup() {
    return () =>
      h("div", [
        h("div", { id: MOBILE_HEADER_SLOT_ID, class: "slot" }),
        h("div", { class: "main" }, [
          h(KeepAlive, null, [
            active.value === "a"
              ? h(PageWithHeader, { key: "a", label: "Titulo A" })
              : h(PageWithHeader, { key: "b", label: "Titulo B" }),
          ]),
        ]),
      ]);
  },
});

const mountHost = async () => {
  const wrapper = mount(Host, { attachTo: document.body });
  await nextTick();
  await nextTick();
  return wrapper;
};

describe("useMobileHeaderSlot", () => {
  beforeEach(() => {
    active.value = "a";
  });

  it("把页面顶栏放进布局槽位，而不是留在滚动内容里", async () => {
    const wrapper = await mountHost();
    expect(wrapper.find(`#${MOBILE_HEADER_SLOT_ID} .page-header`).text()).toBe("Titulo A");
    expect(wrapper.find(".main .page-header").exists()).toBe(false);
    wrapper.unmount();
  });

  it("切换到缓存中的另一页时，槽位只剩当前页的顶栏", async () => {
    const wrapper = await mountHost();
    active.value = "b";
    await nextTick();
    await nextTick();
    const headers = wrapper.findAll(`#${MOBILE_HEADER_SLOT_ID} .page-header`);
    expect(headers).toHaveLength(1);
    expect(headers[0].text()).toBe("Titulo B");
    wrapper.unmount();
  });
});
