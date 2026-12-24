import { describe, expect, it } from "vitest";
import { allocateColumnWidths, dragColumnWidths } from "./columnResize";

describe("print preview column resize helpers", () => {
  it("moves width between adjacent columns and clamps minimums", () => {
    const base = [20, 40, 40];
    expect(dragColumnWidths(base, 0, 10)).toEqual([30, 30, 40]);
    const tiny = dragColumnWidths([20, 40, 40], 0, -100);
    expect(tiny[0]).toBeCloseTo(4);
    expect(tiny[1]).toBeCloseTo(56);
    expect(tiny[0] + tiny[1]).toBeCloseTo(60);
  });

  it("allocates integer widths summing to 100 when all columns fit within 60", () => {
    const widths = allocateColumnWidths([8, 16, 38, 13, 9, 16]);
    expect(widths.every((w) => Number.isInteger(w) && w >= 1 && w <= 60)).toBe(true);
    expect(widths.reduce((a, b) => a + b, 0)).toBe(100);
    const pcts = widths.map((w) => (w / 100) * 100);
    expect(Math.abs(pcts[2] - 38)).toBeLessThanOrEqual(1.5);
  });

  it("scales down when a column is wider than the 60 cap", () => {
    const widths = allocateColumnWidths([84, 16]);
    expect(widths.every((w) => w >= 1 && w <= 60)).toBe(true);
    const sum = widths.reduce((a, b) => a + b, 0);
    expect(widths[0] / sum).toBeGreaterThan(0.8);
    expect(widths[1] / sum).toBeLessThan(0.2);
  });
});
