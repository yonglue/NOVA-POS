import { describe, expect, it } from "vitest";
import { applyPresetToDraft, presetMatchesDraft } from "./templatePresets";

const preset = {
  schema: 1,
  settings: { copies: 1, hide_empty_blocks: false },
  blocks: [
    {
      type: "header",
      enabled: true,
      options: { title_text: "", title_color: "#c00000" },
    },
    {
      type: "items",
      enabled: true,
      options: {
        compact: true,
        font_size: "small",
        label_code: "",
        columns: [
          { key: "code", visible: false, width: 0, align: "auto", label: "" },
          { key: "desc", visible: true, width: 0, align: "auto", label: "" },
        ],
      },
    },
    { type: "footer", enabled: true, options: { text: "", thanks_text: "¡Gracias por su compra!" } },
  ],
};

const current = {
  schema: 1,
  settings: { copies: 2, hide_empty_blocks: true },
  positions: { header: { x_mm: 10, w_mm: 80 } },
  blocks: [
    { type: "header", enabled: true, options: { title_text: "Mi documento", title_color: "#000000" } },
    {
      type: "items",
      enabled: true,
      options: {
        compact: false,
        font_size: "normal",
        label_code: "SKU",
        columns: [
          { key: "code", visible: true, width: 18, align: "left", label: "Cód." },
          { key: "desc", visible: true, width: 0, align: "auto", label: "" },
        ],
      },
    },
    { type: "footer", enabled: true, options: { text: "Gracias por venir", thanks_text: "¡Vuelva pronto!" } },
  ],
};

describe("template presets", () => {
  it("applies preset styling while keeping custom texts, column layout and settings", () => {
    const next = applyPresetToDraft(current, preset, "pdf");
    expect(next.settings).toEqual(current.settings);
    expect(next.positions).toBeUndefined();
    const header = next.blocks.find((b) => b.type === "header");
    const items = next.blocks.find((b) => b.type === "items");
    const footer = next.blocks.find((b) => b.type === "footer");
    expect(header.options.title_text).toBe("Mi documento");
    expect(header.options.title_color).toBe("#c00000");
    expect(items.options.font_size).toBe("small");
    expect(items.options.columns[0]).toMatchObject({ key: "code", visible: false, width: 18, align: "left", label: "Cód." });
    expect(items.options.columns[0].label).toBe("Cód.");
    expect(items.options.label_code).toBe("SKU");
    expect(footer.options.text).toBe("Gracias por venir");
    expect(footer.options.thanks_text).toBe("¡Vuelva pronto!");
  });

  it("preserves label paper size separately from preset layout", () => {
    const labelPreset = {
      schema: 1,
      settings: { copies: 1, hide_empty_blocks: false },
      paper_size: { width_mm: 40, height_mm: 60 },
      layout: { padding_mm: 1, font_scale: 85 },
      blocks: [{ type: "name", enabled: true, options: { lines: 1 } }],
    };
    const labelDraft = {
      schema: 1,
      settings: { copies: 1, hide_empty_blocks: false },
      paper_size: { width_mm: 55, height_mm: 35 },
      layout: { padding_mm: 2, font_scale: 100 },
      blocks: [{ type: "name", enabled: true, options: { lines: 3 } }],
    };
    const next = applyPresetToDraft(labelDraft, labelPreset, "label");
    expect(next.paper_size).toEqual({ width_mm: 55, height_mm: 35 });
    expect(next.layout.font_scale).toBe(85);
    expect(next.blocks[0].options.lines).toBe(1);
  });

  it("matches on style only, ignoring text and column widths but detecting style edits", () => {
    const applied = applyPresetToDraft(current, preset, "pdf");
    expect(presetMatchesDraft(applied, preset, "pdf")).toBe(true);
    expect(presetMatchesDraft(current, preset, "pdf")).toBe(false);
    applied.blocks[0].enabled = true;
    applied.blocks[1].options.font_size = "large";
    expect(presetMatchesDraft(applied, preset, "pdf")).toBe(false);
  });
});
