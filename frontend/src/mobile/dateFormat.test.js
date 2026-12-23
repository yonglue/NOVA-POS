import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  formatCompactPeriodDate,
  formatCompactPeriodRange,
  formatMobileDateOnly,
  formatMobileDateTime,
} from "./dateFormat";

describe("mobile dateFormat helpers", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date("2026-12-23T15:00:00Z"));
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it("formats basic mobile date and datetime strings by language", () => {
    expect(formatMobileDateOnly("2026-12-23", "zh")).toBe("2026-12-23");
    expect(formatMobileDateOnly("2026-12-23", "en")).toBe("12/23/2026");
    expect(formatMobileDateOnly("2026-12-23", "es")).toBe("23/12/2026");
    expect(formatMobileDateTime("2026-12-23T14:05:00", "zh")).toBe("2026-12-23 14:05");
    expect(formatMobileDateTime("2026-12-23 14:05:00", "es")).toBe("23/12/2026 14:05");
    expect(formatMobileDateOnly("", "es")).toBe("");
  });

  it("omits current year and preserves cross-year dates", () => {
    const currentZh = formatCompactPeriodDate("2026-12-23", "zh");
    const prevZh = formatCompactPeriodDate("2025-12-23", "zh");
    expect(currentZh).not.toContain("2026");
    expect(prevZh).toContain("2025");

    const currentEn = formatCompactPeriodDate("2026-07-04", "en");
    const nextEn = formatCompactPeriodDate("2027-01-02", "en");
    expect(currentEn).not.toContain("2026");
    expect(nextEn).toContain("2027");

    const currentEs = formatCompactPeriodDate("2026-03-15", "es");
    const prevEs = formatCompactPeriodDate("2024-03-15", "es");
    expect(currentEs).not.toContain("2026");
    expect(prevEs).toContain("2024");
  });

  it("handles single-day, multi-day, empty, and malformed inputs in range helper", () => {
    expect(formatCompactPeriodRange("", "2026-12-23", "zh")).toBe("");
    expect(formatCompactPeriodRange("2026-12-23", "", "zh")).toBe("");
    expect(formatCompactPeriodDate("", "es")).toBe("");
    expect(formatCompactPeriodDate("not-a-date", "es")).toBe("not-a-date");

    const single = formatCompactPeriodRange("2026-12-23", "2026-12-23", "en");
    expect(single).toBe(formatCompactPeriodDate("2026-12-23", "en"));
    expect(single).not.toContain("–");

    const range = formatCompactPeriodRange("2025-12-28", "2026-01-03", "zh");
    expect(range).toContain(" – ");
    expect(range).toContain("2025");
    expect(range).not.toContain("2026");
  });
});
