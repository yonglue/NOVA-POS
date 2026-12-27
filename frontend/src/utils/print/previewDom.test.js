import { describe, expect, it } from "vitest";
import { readColumnPercents } from "./previewDom";

describe("readColumnPercents", () => {
  it("reads explicit percentage widths from inline styles", () => {
    const cols = [
      { style: { width: "40%" }, getBoundingClientRect: () => ({ width: 10 }) },
      { style: { width: "60%" }, getBoundingClientRect: () => ({ width: 10 }) },
    ];
    expect(readColumnPercents(cols)).toEqual([40, 60]);
  });

  it("falls back to rendered bounding box proportions when style widths are absent", () => {
    const cols = [
      { style: { width: "" }, getBoundingClientRect: () => ({ width: 100 }) },
      { style: { width: "" }, getBoundingClientRect: () => ({ width: 300 }) },
    ];
    expect(readColumnPercents(cols)).toEqual([25, 75]);
  });
});
