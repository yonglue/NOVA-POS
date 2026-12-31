import { describe, expect, it } from "vitest";
import { mergeRefreshedFirstPage } from "./refreshInfinite";

describe("mergeRefreshedFirstPage", () => {
  it("keeps loaded later pages while replacing first page with fresh data", () => {
    const oldData = {
      pages: [
        { items: [{ id: 1, name: "old-a" }, { id: 2, name: "old-b" }], total: 4 },
        { items: [{ id: 3, name: "c" }, { id: 4, name: "d" }], total: 4 },
      ],
      pageParams: [1, 2],
    };
    const firstPage = { items: [{ id: 1, name: "new-a" }, { id: 2, name: "new-b" }], total: 4 };
    const merged = mergeRefreshedFirstPage(oldData, firstPage);
    expect(merged.pages[0].items).toEqual(firstPage.items);
    expect(merged.pages[1].items).toEqual([{ id: 3, name: "c" }, { id: 4, name: "d" }]);
    expect(merged.pageParams).toEqual([1, 2]);
    expect(merged.pages[0].total).toBe(4);
  });

  it("drops duplicate ids across pages after first page refresh", () => {
    const oldData = {
      pages: [
        { items: [{ id: 1 }, { id: 2 }] },
        { items: [{ id: 2 }, { id: 3 }] },
      ],
      pageParams: [1, 2],
    };
    const firstPage = { items: [{ id: 1 }, { id: 2 }, { id: 3 }] };
    const merged = mergeRefreshedFirstPage(oldData, firstPage);
    expect(merged.pages[0].items).toEqual([{ id: 1 }, { id: 2 }, { id: 3 }]);
    expect(merged.pages[1].items).toEqual([]);
  });

  it("uses custom key getter for order rows", () => {
    const getKey = (order) => order?.orderId;
    const oldData = {
      pages: [
        { items: [{ orderId: "A" }, { orderId: "B" }] },
        { items: [{ orderId: "C" }] },
      ],
    };
    const merged = mergeRefreshedFirstPage(
      oldData,
      { items: [{ orderId: "A", total: 9 }, { orderId: "B" }] },
      getKey,
    );
    expect(merged.pages[0].items[0].total).toBe(9);
    expect(merged.pages[1].items).toEqual([{ orderId: "C" }]);
  });

  it("returns old data unchanged when there is nothing to merge", () => {
    expect(mergeRefreshedFirstPage(undefined, { items: [] })).toBeUndefined();
    const oldData = { pages: [] };
    expect(mergeRefreshedFirstPage(oldData, { items: [] })).toBe(oldData);
  });
});