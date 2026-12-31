import { describe, expect, it } from "vitest";
import { setLanguage } from "../composables/useI18n";
import {
  formatBsAmount,
  formatCompactMoney,
  formatMoney,
  formatNumber,
  formatPlainNumber,
  parseMoneyInput,
  toMoney,
} from "./money";

describe("public money utilities", () => {
  it("normalizes money and parses locale variants", () => {
    setLanguage("es");
    expect(toMoney(1.005)).toBe(1.01);
    expect(parseMoneyInput("1.234,56")).toBe(1234.56);
    expect(parseMoneyInput("1,234.56")).toBe(1234.56);
  });

  it("formats money with explicit currency options", () => {
    setLanguage("es");
    expect(formatMoney(1234.56)).toContain("1.234,56");
    expect(formatMoney(1234.56, { withSymbol: false })).not.toContain("$");
    expect(formatBsAmount(1234.56)).toContain("Bs.");
  });

  it("keeps machine-readable output independent from locale", () => {
    setLanguage("es");
    expect(formatPlainNumber(1234.56)).toBe("1234.56");
  });

  it("reuses cached formatters across locales without changing output", () => {
    setLanguage("es");
    expect(formatNumber(1234.5)).toBe("1.234,50");
    expect(formatNumber(NaN)).toBe("0,00");
    expect(formatCompactMoney(1500)).toBe("$1,50K");
    expect(formatPlainNumber(1234.5, 2, { grouping: true })).toBe("1,234.50");

    setLanguage("en");
    expect(formatNumber(1234.5)).toBe("1,234.50");
    expect(formatMoney(1234.5)).toBe("$1,234.50");

    setLanguage("zh");
    expect(formatNumber(1234.5)).toBe("1,234.50");
    setLanguage("es");
  });
});
