import { describe, expect, it } from "vitest";
import {
  addLabelQueueItem,
  addLabelQueueItems,
  buildLabelPrintParts,
  buildLabelQueueEntries,
  clampLabelCopies,
  labelQueueTotalCopies,
  normalizeLabelQueue,
  removeLabelQueueItem,
  updateLabelQueueCopies,
} from "./labelQueue";

describe("labelQueue", () => {
  it("adds a product once and a second click is a no-op", () => {
    const first = addLabelQueueItem([], 11);
    expect(first.added).toBe(true);
    expect(first.queue).toEqual([{ id: 11, copies: 1 }]);

    const second = addLabelQueueItem(first.queue, 11);
    expect(second.added).toBe(false);
    expect(second.queue).toEqual([{ id: 11, copies: 1 }]);
  });

  it("batch add keeps existing items untouched and reports added count", () => {
    const result = addLabelQueueItems([{ id: 1, copies: 3 }], [1, 2, 2, 3]);
    expect(result.added).toBe(2);
    expect(result.queue).toEqual([
      { id: 1, copies: 3 },
      { id: 2, copies: 1 },
      { id: 3, copies: 1 },
    ]);
  });

  it("clamps copies to 1..99 and removes items", () => {
    expect(clampLabelCopies(0)).toBe(1);
    expect(clampLabelCopies(150)).toBe(99);
    const next = updateLabelQueueCopies([{ id: 1, copies: 1 }], 1, 120);
    expect(next).toEqual([{ id: 1, copies: 99 }]);
    expect(removeLabelQueueItem(next, 1)).toEqual([]);
  });

  it("normalizes stored data and drops bad or duplicate ids", () => {
    expect(normalizeLabelQueue([
      { id: "5", copies: "2" },
      { id: 5, copies: 8 },
      { id: null, copies: 1 },
      { id: 6, copies: 0 },
    ])).toEqual([
      { id: 5, copies: 2 },
      { id: 6, copies: 1 },
    ]);
    expect(normalizeLabelQueue(null)).toEqual([]);
  });

  it("resolves latest parts and expands print copies", () => {
    const parts = [{ id: 1, code: "A" }, { id: 2, code: "B" }];
    const entries = buildLabelQueueEntries([{ id: 1, copies: 2 }, { id: 99, copies: 5 }, { id: 2, copies: 1 }], parts);
    expect(entries.map((e) => [e.part.code, e.copies])).toEqual([["A", 2], ["B", 1]]);
    expect(buildLabelPrintParts(entries).map((p) => p.code)).toEqual(["A", "A", "B"]);
    expect(labelQueueTotalCopies([{ id: 1, copies: 2 }, { id: 2, copies: 3 }])).toBe(5);
  });
});
