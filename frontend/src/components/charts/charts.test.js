import { mount } from "@vue/test-utils";
import { describe, expect, it, vi } from "vitest";
import TrendChart from "../TrendChart.vue";
import FinancialTrendChart from "./FinancialTrendChart.vue";
import DonutChart from "./DonutChart.vue";

describe("轻量 SVG 图表组件", () => {
  it("TrendChart 渲染折线、面积路径和日期刻度", () => {
    const wrapper = mount(TrendChart, {
      props: {
        dates: ["2026-12-29", "2026-12-30"],
        amounts: [12.5, 30],
        ariaLabel: "Ventas",
      },
    });
    const svg = wrapper.find('[data-testid="line-area-chart"] svg');
    expect(svg.exists()).toBe(true);
    expect(svg.attributes("aria-label")).toBe("Ventas");
    expect(wrapper.findAll("path").length).toBeGreaterThanOrEqual(2);
    expect(wrapper.text()).toContain("12-29");
    expect(wrapper.text()).toContain("12-30");
    wrapper.unmount();
  });

  it("TrendChart 对全零数据也能安全渲染", () => {
    const wrapper = mount(TrendChart, {
      props: {
        dates: ["2026-12-30"],
        amounts: [0],
      },
    });
    expect(wrapper.find('[data-testid="line-area-chart"] svg').exists()).toBe(true);
    wrapper.unmount();
  });

  it("FinancialTrendChart 渲染柱状、利润线和图例", () => {
    const wrapper = mount(FinancialTrendChart, {
      props: {
        dates: ["2026-12-29", "2026-12-30"],
        revenue: [100, 200],
        profit: [40, 80],
        revenueLabel: "Ventas netas",
        profitLabel: "Ganancia Bruta",
        amountLabel: "Monto (USD)",
        formatValue: (value) => String(value),
        ariaLabel: "Tendencia",
      },
    });
    expect(wrapper.find('[data-testid="financial-trend-chart"] svg').exists()).toBe(true);
    expect(wrapper.findAll('[data-testid="trend-bar"]')).toHaveLength(2);
    expect(wrapper.find('[data-testid="profit-line"]').exists()).toBe(true);
    expect(wrapper.text()).toContain("Ventas netas");
    expect(wrapper.text()).toContain("Ganancia Bruta");
    wrapper.unmount();
  });

  it("FinancialTrendChart 在成本未录入时隐藏利润线和利润提示", async () => {
    const wrapper = mount(FinancialTrendChart, {
      props: {
        dates: ["2026-12-30"],
        revenue: [100],
        profit: [null],
        revenueLabel: "Ventas netas",
        profitLabel: "Ganancia Bruta",
        formatValue: (value) => String(value),
        emptyLabel: "Sin datos",
      },
    });
    expect(wrapper.find('[data-testid="profit-line"]').exists()).toBe(false);
    const svg = wrapper.find('[data-testid="financial-trend-chart"] svg');
    svg.element.getBoundingClientRect = vi.fn(() => ({
      left: 0,
      top: 0,
      right: 640,
      bottom: 288,
      width: 640,
      height: 288,
      x: 0,
      y: 0,
      toJSON: () => ({}),
    }));
    await svg.trigger("pointermove", { clientX: 320 });
    expect(wrapper.text()).toContain("Sin datos");
    wrapper.unmount();
  });

  it("DonutChart 渲染扇区、图例，并在悬浮时显示金额和占比", async () => {
    const wrapper = mount(DonutChart, {
      props: {
        data: [
          { name: "Efectivo USD", value: 75 },
          { name: "Pago Móvil", value: 25 },
        ],
        palette: ["#0284c7", "#059669"],
        formatValue: (value) => String(value),
        ariaLabel: "Distribución de Pagos",
      },
    });
    const segments = wrapper.findAll('[data-testid="donut-segment"]');
    expect(segments).toHaveLength(2);
    expect(wrapper.text()).toContain("Efectivo USD");
    expect(wrapper.text()).toContain("Pago Móvil");
    await segments[0].trigger("pointerenter");
    expect(wrapper.text()).toContain("$75 (75%)");
    wrapper.unmount();
  });
});
