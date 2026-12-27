import { describe, expect, it } from "vitest";

import { veAddDays, veDateKey, veMonthEnd, veMonthStart, vePreviousMonthRange } from "./veDate";

describe("veDate 业务日界（America/Caracas）", () => {
  it("Caracas 23:30 仍算当天，不跟北京日期漂移", () => {
    // 2026-12-27 03:30 UTC = Caracas 2026-12-26 23:30 = 北京 2026-12-27 11:30
    expect(veDateKey(new Date("2026-12-27T03:30:00Z"))).toBe("2026-12-26");
    // Caracas 00:30 跨日后切到新一天
    expect(veDateKey(new Date("2026-12-27T04:30:00Z"))).toBe("2026-12-27");
  });

  it("跨月与跨年加减天数不依赖浏览器时区", () => {
    expect(veAddDays("2026-12-31", 1)).toBe("2027-01-01");
    expect(veAddDays("2027-01-01", -1)).toBe("2026-12-31");
    expect(veAddDays("2026-03-01", -1)).toBe("2026-02-28");
    expect(veMonthStart("2026-12-26")).toBe("2026-12-01");
    expect(veMonthEnd("2026-12-26")).toBe("2026-12-31");
    expect(veMonthEnd("2024-02-10")).toBe("2024-02-29");
    expect(vePreviousMonthRange("2027-01-05")).toEqual({ start: "2026-12-01", end: "2026-12-31" });
  });
});
