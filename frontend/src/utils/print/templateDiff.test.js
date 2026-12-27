import { describe, expect, it } from "vitest";
import { diffBodies } from "./templateDiff";

describe("diffBodies", () => {
  it("detects paper size, orientation, settings, layout, and position diffs", () => {
    const base = {
      paper_size: { width_mm: 210, height_mm: 297 },
      orientation: "portrait",
      settings: { copies: 1 },
      layout: { columns: 2 },
      positions: { header: { x_mm: 10, y_mm: 5 } },
      blocks: [],
    };
    const next = {
      paper_size: { width_mm: 297, height_mm: 210 },
      orientation: "landscape",
      settings: { copies: 2 },
      layout: { columns: 3 },
      positions: { header: { x_mm: 12, y_mm: 5 } },
      blocks: [],
    };
    const rows = diffBodies(base, next, {
      templateSettingsOptions: [{ key: "copies" }],
      labelLayoutOptions: [{ key: "columns" }],
    });
    expect(rows).toEqual([
      { label: "paper_size", from: "210×297 mm", to: "297×210 mm" },
      { label: "orientation", from: "portrait", to: "landscape" },
      { label: "settings.copies", from: "1", to: "2" },
      { label: "layout.columns", from: "2", to: "3" },
      { label: "positions.header.x_mm", from: "10", to: "12" },
    ]);
  });

  it("detects block order, enabled state, and table column diffs", () => {
    const base = {
      blocks: [
        { type: "header", enabled: true, options: {} },
        {
          type: "items",
          enabled: true,
          options: {
            columns: [
              { key: "desc", visible: true, width: 60, align: "left", label: "Desc" },
              { key: "qty", visible: true, width: 40, align: "right", label: "Qty" },
            ],
          },
        },
      ],
    };
    const next = {
      blocks: [
        {
          type: "items",
          enabled: true,
          options: {
            columns: [
              { key: "qty", visible: true, width: 40, align: "right", label: "Cant" },
              { key: "desc", visible: false, width: 60, align: "left", label: "Desc" },
            ],
          },
        },
        { type: "header", enabled: false, options: {} },
      ],
    };
    const rows = diffBodies(base, next);
    expect(rows).toContainEqual({ label: "orden", from: "header → items", to: "items" });
    expect(rows).toContainEqual({ label: "header.enabled", from: "true", to: "false" });
    expect(rows).toContainEqual({ label: "items.columns.orden", from: "desc → qty", to: "qty → desc" });
    expect(rows).toContainEqual({ label: "items.columns.qty.label", from: "Qty", to: "Cant" });
    expect(rows).toContainEqual({ label: "items.columns.desc.visible", from: "true", to: "false" });
  });

  it("returns empty array for identical bodies", () => {
    const body = { blocks: [{ type: "header", enabled: true, options: { title: "A" } }] };
    expect(diffBodies(body, body)).toEqual([]);
  });
});
