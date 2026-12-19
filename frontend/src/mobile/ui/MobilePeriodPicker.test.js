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
    const labels = wrapper
      .findAll('[data-testid^="period-preset-"]')
      .map((button) => button.text());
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

  it("打开自定义后点击日期字段显示日历，点选日期后自动选中并收起日历", async () => {
    const wrapper = mountPicker();
    await wrapper.get('[data-testid="period-preset-custom"]').trigger("click");
    await nextTick();
    expect(wrapper.find('[data-testid="period-calendar"]').exists()).toBe(false);

    const startButton = wrapper.get('[data-testid="period-custom-start"]');
    const beforeText = startButton.text();
    await startButton.trigger("click");
    await nextTick();
    expect(wrapper.find('[data-testid="period-calendar"]').exists()).toBe(true);

    const today = new Date();
    const key = `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, "0")}-${String(today.getDate()).padStart(2, "0")}`;
    const dayButton = wrapper.find(`[data-date="${key}"]`);
    if (dayButton.exists()) {
      await dayButton.trigger("click");
    } else {
      // 浏览器本地日期和委内瑞拉日期跨天时，点选当前月份任意可用日期
      await wrapper.findAll("[data-date]:not([disabled])")[0].trigger("click");
    }
    await nextTick();
    expect(wrapper.find('[data-testid="period-calendar"]').exists()).toBe(false);
    expect(wrapper.get('[data-testid="period-custom-start"]').text()).not.toBe(beforeText);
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

  it("范围说明行始终存在，切换预设不改变布局占位", async () => {
    const today = new Date();
    const key = `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, "0")}-${String(today.getDate()).padStart(2, "0")}`;
    const wrapper = mountPicker({ preset: "today", startDate: key, endDate: key });
    const label = wrapper.get('[data-testid="period-range-label"]');
    expect(label.text()).not.toBe("");
    expect(label.text()).not.toContain("→");

    await wrapper.setProps({
      preset: "7d",
      startDate: key,
      endDate: key,
    });
    await nextTick();
    expect(wrapper.get('[data-testid="period-range-label"]').text()).toContain("→");
    wrapper.unmount();
  });
});
