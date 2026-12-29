import { describe, it, expect } from "vitest";
import {
  effectiveBsRate,
  resolveBsRule,
  roundBs,
  totalBsFromLines,
  usdToBs,
} from "./bsPricing";

describe("bsPricing 分类级 Bs 汇率与取整", () => {
  it("roundBs 按步长四舍五入，步长 0 取整到分", () => {
    expect(roundBs(123.456, 0)).toBe(123.46);
    expect(roundBs(99.5, 1)).toBe(100);
    expect(roundBs(1234.4, 10)).toBe(1230);
    expect(roundBs(1250, 100)).toBe(1300);
  });

  it("resolveBsRule 有分类覆盖用分类汇率，否则回退全局", () => {
    const rules = {
      Bebidas: { exchange_rate: 50, rounding_step: 1 },
      General: { exchange_rate: 0, rounding_step: 0.5 },
    };
    expect(resolveBsRule("Bebidas", rules, 100)).toEqual({ rate: 50, step: 1 });
    expect(resolveBsRule("General", rules, 100)).toEqual({ rate: 100, step: 0.5 });
    expect(resolveBsRule("SinRegla", rules, 100)).toEqual({ rate: 100, step: 0 });
    expect(resolveBsRule("", rules, 100)).toEqual({ rate: 100, step: 0 });
  });

  it("usdToBs 与后端 usd_to_bs 同口径（1.99×50 取整到 1 = 100）", () => {
    expect(usdToBs(1.99, 50, 1)).toBe(100);
    expect(usdToBs(10, 100, 0)).toBe(1000);
  });

  it("totalBsFromLines 按行换算取整后求和", () => {
    const rules = { Bebidas: { exchange_rate: 50, rounding_step: 1 } };
    const lines = [
      { usd: 1.99, category: "Bebidas" }, // 99.5 → 100
      { usd: 10, category: "General" }, // 无规则：10 × 100 = 1000
    ];
    expect(totalBsFromLines(lines, rules, 100)).toBe(1100);
  });

  it("effectiveBsRate 返回 Bs 总额 / USD 总额，缺失时回退全局", () => {
    expect(effectiveBsRate(11.99, 1100, 100)).toBeCloseTo(1100 / 11.99, 6);
    expect(effectiveBsRate(0, 1100, 100)).toBe(100);
    expect(effectiveBsRate(10, 0, 100)).toBe(100);
  });
});