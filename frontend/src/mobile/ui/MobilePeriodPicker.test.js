import { mount } from "@vue/test-utils";
import { nextTick } from "vue";
import { afterEach, describe, expect, it, vi } from "vitest";

vi.mock("./overlay", () => ({
  useMobileBack: vi.fn(),
}));

import MobilePeriodPicker from "./MobilePeriodPicker.vue";

function mountPicker(props = {}) {
  return mount(MobilePeriodPicker, {
    props: { preset: "today", startDate: "", endDate: "", ...props },
    attachTo: document.body,
    global: { config: { globalProperties: { $tv: (text) => text } } },
  });
}

function findButton(wrapper, text) {
  return wrapper.findAll("button").find((button) => button.text() === text);
}

afterEach(() => {
  document.body.innerHTML = "";
});

describe("MobilePeriodPicker", () => {
  it("提供 今天 / 7日 / 本月 / 全部 / 自定义 五个选项", () => {
    const wrapper = mountPicker();
    const labels = wrapper.findAll("button").map((button) => button.text());
    expect(labels).toEqual(["Hoy", "7 días", "Este mes", "Todo", "Personalizar"]);
    wrapper.unmount();
  });

  it("点击全部输出空起止日期", async () => {
    const wrapper = mountPicker();
    await findButton(wrapper, "Todo").trigger("click");
    expect(wrapper.emitted("change").at(-1)).toEqual([
      { preset: "all", start: "", end: "" },
    ]);
    wrapper.unmount();
  });

  it("点击面板外部只收起面板，不触发下面元素的点击", async () => {
    const wrapper = mountPicker();
    await findButton(wrapper, "Personalizar").trigger("click");
    await nextTick();
    expect(wrapper.find('[data-testid="period-custom-panel"]').exists()).toBe(true);

    const outside = document.createElement("button");
    const outsideClick = vi.fn();
    outside.addEventListener("click", outsideClick);
    document.body.appendChild(outside);

    outside.dispatchEvent(new Event("pointerdown", { bubbles: true, cancelable: true }));
    await nextTick();
    expect(wrapper.find('[data-testid="period-custom-panel"]').exists()).toBe(false);

    outside.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true }));
    expect(outsideClick).not.toHaveBeenCalled();

    // 下一次正常点击不再被吞掉
    outside.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true }));
    expect(outsideClick).toHaveBeenCalledTimes(1);
    wrapper.unmount();
  });

  it("再次点击自定义可切换收起", async () => {
    const wrapper = mountPicker();
    await findButton(wrapper, "Personalizar").trigger("click");
    await nextTick();
    expect(wrapper.find('[data-testid="period-custom-panel"]').exists()).toBe(true);

    await findButton(wrapper, "Personalizar").trigger("click");
    await nextTick();
    expect(wrapper.find('[data-testid="period-custom-panel"]').exists()).toBe(false);
    wrapper.unmount();
  });
});
