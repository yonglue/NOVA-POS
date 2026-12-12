import { describe, expect, it } from "vitest";
import { setLanguage } from "../composables/useI18n";
import {
  formatReportMoney,
  formatReportText,
  isReportStatusColumn,
  reportBadgeType,
  reportDifferenceClass,
  reportCellClass,
} from "./reportFormat";

describe("report format utilities", () => {
  it("uses report field keys for Bs and USD display", () => {
    setLanguage("es");
    expect(formatReportMoney(1234.56, "total_bs")).toContain("Bs.");
    expect(formatReportMoney(1234.56, "amount")).not.toContain("$");
    expect(formatReportMoney(1234.56, "total_usd")).toContain("$");
  });

  it("formats text and dates without leaking raw timestamps", () => {
    expect(formatReportText({ kind: "text", value_labels: { PAID: "Pagado" } }, "PAID")).toBe("Pagado");
    expect(formatReportText({ kind: "date" }, "2026-12-11T12:30:00Z")).toBe("2026-12-11 12:30");
  });

  it("maps report status and difference classes", () => {
    expect(isReportStatusColumn({ kind: "payment_status" })).toBe(true);
    expect(reportBadgeType({ kind: "payment_status" }, "PAID")).toBe("success");
    expect(reportBadgeType({ kind: "payment_status" }, "UNPAID")).toBe("danger");
    expect(reportDifferenceClass(-1)).toBe("text-danger");
    expect(reportDifferenceClass(1)).toBe("text-success");
    expect(reportDifferenceClass(0)).toBe("text-muted");
  });

  it("returns stable report cell classes", () => {
    expect(reportCellClass({ key: "phone" })).toContain("whitespace-nowrap");
    expect(reportCellClass({ key: "details" })).toContain("truncate");
  });
});
