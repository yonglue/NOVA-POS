import { mount } from "@vue/test-utils";
import { nextTick } from "vue";
import { afterEach, describe, expect, it, vi } from "vitest";

vi.mock("./overlay", () => ({
  useMobileBack: vi.fn(),
}));

import MobilePeriodPicker from "./MobilePeriodPicker.vue";
import { primePhrasebook, useI18n } from "../../composables/useI18n";

function mountPicker(props = {}) {
  return mount(MobilePeriodPicker, {
    props: { preset: "today", startDate: "", endDate: "", ...props },
    attachTo: document.body,
    global: { config: { globalProperties: { $tv: (text) => text } } },
  });
}

afterEach(() => {
  useI18n().currentLang.value = "es";
  document.body.innerHTML = "";
});

describe("MobilePeriodPicker", () => {
  it("西语全部使用文字 1d / 7d / 1m / Todo / Rango，完整名称保留在无障碍标签", async () => {
    const wrapper = mountPicker();
    const buttons = wrapper.findAll('[data-testid^="period-preset-"]');
    expect(buttons.map((button) => button.text().trim())).toEqual(["1d", "7d", "1m", "Todo", "Rango"]);
    expect(buttons.map((button) => button.attributes("aria-label"))).toEqual([
      "Hoy",
      "7 días",
      "Este mes",
      "Todo",
      "Personalizar",
    ]);
    for (const button of buttons) expect(button.classes()).toContain("!justify-center");
    wrapper.unmount();
  });

  it("中文使用 1天 / 7天 / 本月 / 全部 / 自定义，并保持居中胶囊", async () => {
    primePhrasebook("zh", {
      "Hoy": "今天",
      "7 días": "7天",
      "Este mes": "本月",
      "Todo": "全部",
      "Personalizar": "自定义",
    });
    useI18n().currentLang.value = "zh";
    const wrapper = mountPicker();
    await nextTick();
    const buttons = wrapper.findAll('[data-testid^="period-preset-"]');
    expect(buttons.map((button) => button.text().trim())).toEqual(["1天", "7天", "本月", "全部", "自定义"]);
    expect(buttons.map((button) => button.attributes("aria-label"))).toEqual([
      "今天",
      "7天",
      "本月",
      "全部",
      "自定义",
    ]);
    wrapper.unmount();
  });

  it("英语使用 1d / 7d / 1m / All / Custom", async () => {
    useI18n().currentLang.value = "en";
    const wrapper = mountPicker();
    await nextTick();
    const buttons = wrapper.findAll('[data-testid^="period-preset-"]');
    expect(buttons.map((button) => button.text().trim())).toEqual(["1d", "7d", "1m", "All", "Custom"]);
    wrapper.unmount();
  });

  it("点击全部输出空起止日期", async () => {
    const wrapper = mountPicker();
    await wrapper.get('[data-testid="period-preset-all"]').trigger("click");
    expect(wrapper.emitted("change").at(-1)).toEqual([
      { preset: "all", start: "", end: "" },
    ]);
    wrapper.unmount();
  });

  it("点击面板外部只收起面板，不触发下面元素的点击", async () => {
    const wrapper = mountPicker();
    await wrapper.get('[data-testid="period-preset-custom"]').trigger("click");
    await nextTick();
    expect(document.querySelector('[data-testid="period-custom-panel"]')).not.toBeNull();

    const outside = document.createElement("button");
    const outsideClick = vi.fn();
    outside.addEventListener("click", outsideClick);
    document.body.appendChild(outside);

    outside.dispatchEvent(new Event("pointerdown", { bubbles: true, cancelable: true }));
    await nextTick();
    expect(document.querySelector('[data-testid="period-custom-panel"]')).toBeNull();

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
    expect(document.querySelector('[data-testid="period-calendar"]')).toBeNull();

    const startButton = document.querySelector('[data-testid="period-custom-start"]');
    const beforeText = startButton.textContent;
    startButton.click();
    await nextTick();
    expect(document.querySelector('[data-testid="period-calendar"]')).not.toBeNull();

    const today = new Date();
    const key = `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, "0")}-${String(today.getDate()).padStart(2, "0")}`;
    const dayButton =
      document.querySelector(`[data-date="${key}"]`) ||
      document.querySelector("[data-date]:not([disabled])");
    dayButton.click();
    await nextTick();
    expect(document.querySelector('[data-testid="period-calendar"]')).toBeNull();
    expect(document.querySelector('[data-testid="period-custom-start"]').textContent).not.toBe(beforeText);
    wrapper.unmount();
  });

  it("再次点击自定义可切换收起", async () => {
    const wrapper = mountPicker();
    await wrapper.get('[data-testid="period-preset-custom"]').trigger("click");
    await nextTick();
    expect(document.querySelector('[data-testid="period-custom-panel"]')).not.toBeNull();

    await wrapper.get('[data-testid="period-preset-custom"]').trigger("click");
    await nextTick();
    expect(document.querySelector('[data-testid="period-custom-panel"]')).toBeNull();
    wrapper.unmount();
  });

  it("预设胶囊保持 36px 高、有富余宽度时伸展撑满，并可横向滚动不截断文字", async () => {
    const wrapper = mountPicker();
    const row = wrapper.get('[data-testid="period-presets"]');
    expect(row.classes()).toContain("overflow-x-auto");
    for (const button of wrapper.findAll('[data-testid^="period-preset-"]')) {
      expect(button.classes()).toContain("!h-9");
      expect(button.classes()).toContain("whitespace-nowrap");
      expect(button.classes()).toContain("period-preset-chip");
      expect(button.attributes("aria-label")).toBeTruthy();
    }
    wrapper.unmount();
  });

  it("自定义面板底部应用按钮固定在滚动区外，月切换按钮为圆形", async () => {
    const wrapper = mountPicker();
    await wrapper.get('[data-testid="period-preset-custom"]').trigger("click");
    await nextTick();
    const panel = document.querySelector('[data-testid="period-custom-panel"]');
    expect(panel.querySelector('[data-testid="period-custom-apply"]')).not.toBeNull();
    const scrollArea = panel.firstElementChild;
    expect(scrollArea.contains(panel.querySelector('[data-testid="period-custom-apply"]'))).toBe(false);
    const startButton = document.querySelector('[data-testid="period-custom-start"]');
    startButton.click();
    await nextTick();
    expect(document.querySelector('[data-testid="calendar-prev-month"]').className).toContain("rounded-full");
    expect(document.querySelector('[data-testid="calendar-next-month"]').className).toContain("rounded-full");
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
