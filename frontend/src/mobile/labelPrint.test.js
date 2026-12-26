import { describe, expect, it, vi } from "vitest";
import {
  LABEL_PRESETS,
  buildFirstA4Slots,
  buildLabelPrintDocument,
  calculateTotalPages,
  displayPrice,
  flattenLabels,
  labelPresetForTemplate,
  parseLabelLine,
  printHtmlDocument,
  resolveLabelList,
} from "./labelPrint";

const parts = [
  { id: 1, code: "ABC-1", name: "Producto de ejemplo", brand: "GENÉRICA", price: 10, mayorista_price: 8, mayor2_price: 6 },
  { id: 2, code: "ABC-1", name: "Producto general", brand: "GENERAL", price: 7 },
  { id: 3, code: "X-2", name: "Artículo de ejemplo", brand: "GENERAL", price: 20, internal_code: "INT-3" },
];

describe("mobile labelPrint helpers", () => {
  it("selects price tier with fallbacks and formats currency per mode", () => {
    expect(displayPrice(parts[0], { priceType: "retail" }).primary).toContain("$");
    expect(displayPrice(parts[0], { priceType: "wholesale" }).primary).not.toBe(displayPrice(parts[0], { priceType: "retail" }).primary);
    expect(displayPrice(parts[1], { priceType: "special" }).primary).toBe(displayPrice(parts[1], { priceType: "retail" }).primary);
    const a4 = displayPrice(parts[0], { mode: "a4", currency: "USD" });
    expect(a4.primary.startsWith("$")).toBe(false);
    expect(displayPrice(parts[0], { currency: "BS", bcvRate: 36.5 }).primary).toContain("Bs.");
    const both = displayPrice(parts[0], { currency: "BOTH", bcvRate: 36.5 });
    expect(both.primary).toContain("$");
    expect(both.secondary).toContain("Bs.");
  });

  it("flattens copies and calculates thermal/A4 page counts and first-sheet slots", () => {
    const standard = LABEL_PRESETS[1];
    expect(flattenLabels(parts.slice(0, 2), 2).map((p) => p.id)).toEqual([1, 1, 2, 2]);
    expect(calculateTotalPages({ partsCount: 2, copies: 5, mode: "thermal", preset: standard })).toBe(10);
    expect(calculateTotalPages({ partsCount: 2, copies: 5, mode: "a4", preset: standard, startCell: 10 })).toBe(2);
    const { slots, hasMore } = buildFirstA4Slots({ parts: parts.slice(0, 2), copies: 5, preset: standard, startCell: 3 });
    expect(slots).toHaveLength(16);
    expect(slots[0]).toBeNull();
    expect(slots[1]).toBeNull();
    expect(slots[2]).toMatchObject({ id: 1 });
    expect(slots[11]).toMatchObject({ id: 2 });
    expect(slots[12]).toBeNull();
    expect(hasMore).toBe(false);
  });

  it("parses pasted lines and resolves codes/quantities/brands against catalog", () => {
    expect(parseLabelLine("ABC-123 5")).toMatchObject({ code: "ABC-123", quantity: 5, brand: "" });
    expect(parseLabelLine("ABC-123, 2, GENERAL")).toMatchObject({ code: "ABC-123", quantity: 2, brand: "GENERAL" });
    const result = resolveLabelList(
      [
        "ABC-1, 2, genérica",
        "abc-1 3",
        "abc-1, 1, GENERAL",
        "INT-3, 0",
        "NOPE, 5",
      ].join("\n"),
      parts,
    );
    expect(result.rows.map((row) => row.id)).toEqual([1, 1, 2]);
    expect(result.ambiguous).toEqual([{ line: "abc-1 3", code: "abc-1", count: 2 }]);
    expect(result.invalid).toEqual(["INT-3, 0"]);
    expect(result.missing).toEqual(["NOPE, 5"]);
    expect(resolveLabelList("INT-3 2", parts).rows.map((row) => row.id)).toEqual([3, 3]);
  });

  it("builds thermal and A4 print HTML with barcode and content options", () => {
    const thermal = buildLabelPrintDocument({
      parts: parts.slice(0, 1),
      preset: LABEL_PRESETS[1],
      mode: "thermal",
      copies: 2,
      priceType: "retail",
      currency: "BOTH",
      bcvRate: 36.5,
    });
    expect(thermal).toContain("@page { size: 80mm 60mm; margin: 0; }");
    expect((thermal.match(/<div class="page">/g) || []).length).toBe(2);
    expect(thermal).toContain("Producto de ejemplo");
    expect(thermal).toContain("DETAL");
    expect(thermal).toContain("Bs.");
    expect(thermal).toContain('class="label');
    const a4 = buildLabelPrintDocument({
      parts: parts.slice(0, 1),
      preset: LABEL_PRESETS[0],
      mode: "a4",
      copies: 2,
      startCell: 2,
      showBarcode: false,
      showPriceType: false,
    });
    expect(a4).toContain("@page { size: A4; margin: 8mm; }");
    expect(a4).toContain("grid-template-columns: repeat(6, 30mm)");
    expect(a4).toContain("grid-template-rows: repeat(5, 50mm)");
    expect(a4).toContain('<div class="slot"></div><div class="slot">');
    expect(a4).not.toContain('class="ptype"');
    expect(a4).not.toContain("<svg");
  });

  it("prefers a print window and records document/print call", () => {
    vi.useFakeTimers();
    const written = [];
    const fakeWindow = {
      document: {
        open: vi.fn(),
        write: vi.fn((html) => written.push(html)),
        close: vi.fn(),
      },
      focus: vi.fn(),
      print: vi.fn(),
      close: vi.fn(),
      addEventListener: vi.fn(),
    };
    const envWindow = { open: vi.fn(() => fakeWindow) };
    const mode = printHtmlDocument("<html>label</html>", { window: envWindow, document: {} });
    expect(mode).toBe("window");
    expect(written).toEqual(["<html>label</html>"]);
    vi.advanceTimersByTime(300);
    expect(fakeWindow.focus).toHaveBeenCalled();
    expect(fakeWindow.print).toHaveBeenCalledTimes(1);
    vi.useRealTimers();
  });

  it("falls back to hidden iframe when popup is blocked", () => {
    const appended = [];
    const fakeDoc = {
      body: { appendChild: vi.fn((el) => appended.push(el)) },
      createElement: vi.fn(() => {
        const doc = { open: vi.fn(), write: vi.fn(), close: vi.fn() };
        return {
          style: {},
          dataset: {},
          contentWindow: { document: doc, focus: vi.fn(), print: vi.fn(), addEventListener: vi.fn() },
          setAttribute: vi.fn(),
          remove: vi.fn(),
        };
      }),
    };
    const mode = printHtmlDocument("<html>x</html>", {
      window: { open: vi.fn(() => null) },
      document: fakeDoc,
    });
    expect(mode).toBe("iframe");
    expect(appended).toHaveLength(1);
    expect(fakeDoc.createElement).toHaveBeenCalledWith("iframe");
  });
});
describe("label template support", () => {
  const tpl = (overrides = {}) => ({
    paper_size: { width_mm: 45, height_mm: 65 },
    blocks: ["name", "barcode", "price", "product_code", "type"].map((type) => ({
      type,
      enabled: true,
      options: overrides[type] || {},
    })),
  });

  it("overrides label size and scales the preset proportionally", () => {
    const base = LABEL_PRESETS[1];
    const scaled = labelPresetForTemplate(base, {
      paper_size: { width_mm: 30, height_mm: 45 },
      blocks: [],
    });
    expect(scaled.w).toBe(30);
    expect(scaled.h).toBe(45);
    expect(scaled.nameSize).toBeLessThan(base.nameSize);
    expect(labelPresetForTemplate(base, null)).toBe(base);
  });

  it("renders only enabled blocks in template order and honours price/barcode options", () => {
    const template = {
      paper_size: { width_mm: 45, height_mm: 65 },
      blocks: [
        { type: "price", enabled: true, options: { show_usd: true, show_bs: false } },
        { type: "name", enabled: true, options: { lines: 3, show_brand: false } },
        { type: "product_code", enabled: true, options: { show_product_code: false, show_code: true } },
        { type: "barcode", enabled: false, options: {} },
        { type: "type", enabled: true, options: { show_type: true } },
      ],
    };
    const html = buildLabelPrintDocument({
      parts: [parts[2]],
      mode: "thermal",
      currency: "BOTH",
      bcvRate: 36.5,
      template,
    });
    expect(html).toContain("45mm");
    expect(html).toContain("65mm");
    expect(html).not.toContain("Bs.");
    expect(html).not.toContain('class="barcode"');
    expect(html).not.toContain("GENÉRICA");
    expect(html).not.toContain("X-2");
    expect(html).toContain("INT-3");
    expect(html).toContain("-webkit-line-clamp:3");
    expect(html.indexOf("Artículo de ejemplo")).toBeLessThan(html.indexOf("INT-3"));
    expect(html.indexOf("INT-3")).toBeLessThan(html.indexOf("DETAL"));
  });

  it("G7: @page sizes follow 30×50 / 40×60 presets and custom 55×35 templates", () => {
    const small = buildLabelPrintDocument({
      parts: [parts[0]],
      preset: LABEL_PRESETS[0],
      mode: "thermal",
      priceType: "retail",
      currency: "USD",
      copies: 1,
    });
    expect(small).toContain("@page { size: 80mm 50mm; margin: 0; }");

    const standard = buildLabelPrintDocument({
      parts: [parts[0]],
      preset: LABEL_PRESETS[1],
      mode: "thermal",
      priceType: "retail",
      currency: "USD",
      copies: 1,
    });
    expect(standard).toContain("@page { size: 80mm 60mm; margin: 0; }");

    const custom = buildLabelPrintDocument({
      parts: [parts[0]],
      mode: "thermal",
      currency: "USD",
      copies: 1,
      template: {
        paper_size: { width_mm: 55, height_mm: 35 },
        blocks: [
          { type: "price", enabled: true, options: { show_usd: true, show_bs: false } },
          { type: "name", enabled: false, options: {} },
        ],
      },
    });
    expect(custom).toContain("@page { size: 80mm 35mm; margin: 0; }");
    expect(custom).toContain("width: 55mm");
    expect(custom).toContain("height: 35mm");

    const customA4 = buildLabelPrintDocument({
      parts: [parts[0]],
      mode: "a4",
      currency: "USD",
      copies: 1,
      template: { paper_size: { width_mm: 55, height_mm: 35 }, blocks: [{ type: "price", enabled: true, options: {} }] },
    });
    expect(customA4).toContain("grid-template-columns: repeat(3, 55mm)");
  });

  it("keeps the legacy document untouched when no template block is enabled", () => {
    const html = buildLabelPrintDocument({
      parts: [parts[0]],
      preset: LABEL_PRESETS[1],
      mode: "thermal",
      currency: "BOTH",
      bcvRate: 36.5,
      template: { blocks: [{ type: "name", enabled: false }] },
    });
    expect(html).toContain("@page { size: 80mm 60mm; margin: 0; }");
    expect(html).toContain("DETAL");
  });
});

describe("label template layout parameters", () => {
  it("applies font size, alignment, uppercase and QR barcode options", () => {
    const template = {
      paper_size: { width_mm: 45, height_mm: 65 },
      blocks: [
        {
          type: "name",
          enabled: true,
          options: { lines: 3, show_brand: true, font_size: 10, align: "left", uppercase: true },
        },
        { type: "barcode", enabled: true, options: { format: "qr", height_mm: 18, show_text: false } },
        { type: "price", enabled: true, options: { font_size: 16, align: "center", show_usd: true, show_bs: false } },
        { type: "product_code", enabled: true, options: { font_size: 7, align: "right", show_product_code: true, show_code: true } },
        { type: "type", enabled: true, options: { font_size: 8, align: "center", show_type: true } },
      ],
    };
    const html = buildLabelPrintDocument({
      parts: [parts[2]],
      mode: "thermal",
      currency: "USD",
      template,
    });
    expect(html).toContain("ARTÍCULO DE EJEMPLO");
    expect(html).toContain("text-align:left");
    expect(html).toContain("font-size:10pt");
    expect(html).toContain("font-size:16pt");
    expect(html).toContain('role="img" aria-label="X-2"');
    expect(html).toContain("font-size:7pt");
    expect(html).toContain("font-size:8pt");
    expect(html).toContain("text-align:center");
    expect(html).toContain("text-align:right");
  });
});

describe("label layout options", () => {
  const baseTemplate = (layout) => ({
    paper_size: { width_mm: 40, height_mm: 60 },
    layout,
    blocks: [
      { type: "name", enabled: true, options: {} },
      { type: "barcode", enabled: false, options: {} },
      { type: "price", enabled: true, options: {} },
      { type: "product_code", enabled: true, options: {} },
      { type: "type", enabled: true, options: {} },
    ],
  });

  it("applies padding, border, block gap and global font scale on thermal labels", () => {
    const html = buildLabelPrintDocument({
      parts: [parts[0]],
      mode: "thermal",
      currency: "USD",
      template: baseTemplate({
        padding_mm: 3,
        border_style: "dashed",
        border_width: 1,
        block_gap_mm: 2,
        font_scale: 120,
      }),
    });
    expect(html).toContain("padding: 3mm");
    expect(html).toContain("border: 1mm dashed #111");
    expect(html).toContain("gap: 2mm");
    // 基准 40×60 标准版 nameSize 8.6pt × 120% = 10.3pt
    expect(html).toContain("font-size: 10.3pt");
  });

  it("applies A4 columns, rows, margin, explicit border and default start cell", () => {
    const html = buildLabelPrintDocument({
      parts: [parts[0]],
      mode: "a4",
      currency: "USD",
      template: baseTemplate({
        border_style: "solid",
        border_width: 1,
        a4_cols: 3,
        a4_rows: 4,
        a4_margin_mm: 10,
        start_cell: 5,
      }),
    });
    expect(html).toContain("@page { size: A4; margin: 10mm; }");
    expect(html).toContain("width: 190mm; height: 277mm");
    expect(html).toContain("grid-template-columns: repeat(3, 40mm)");
    expect(html).toContain("grid-template-rows: repeat(4, 60mm)");
    expect(html).toContain("border: 1mm solid #111");
    // default start_cell=5 → 前 4 格留空
    expect(html).toContain('<div class="slot"></div><div class="slot"></div><div class="slot"></div><div class="slot"></div><div class="slot"><div class="label');
  });

  it("keeps legacy label output when template has no layout", () => {
    const html = buildLabelPrintDocument({
      parts: [parts[0]],
      preset: LABEL_PRESETS[1],
      mode: "thermal",
      currency: "USD",
      template: baseTemplate(undefined),
    });
    expect(html).toContain("padding: 2mm");
    expect(html).toContain("border: 0.2mm solid #111");
    expect(html).toContain("font-size: 8.6pt");
  });
});

describe("label template general settings", () => {
  it("uses template default copies and can hide empty name", () => {
    const template = {
      paper_size: { width_mm: 40, height_mm: 60 },
      settings: { copies: 2, hide_empty_blocks: true },
      blocks: [
        { type: "name", enabled: true, options: {} },
        { type: "price", enabled: true, options: {} },
      ],
    };
    const html = buildLabelPrintDocument({
      parts: [parts[0]],
      mode: "thermal",
      currency: "USD",
      template,
    });
    expect((html.match(/<div class="page">/g) || []).length).toBe(2);
    const emptyName = buildLabelPrintDocument({
      parts: [{ id: 9, code: "", name: "", price: 5 }],
      mode: "thermal",
      currency: "USD",
      template: {
        ...template,
        settings: { copies: 1, hide_empty_blocks: true },
        blocks: [
          { type: "name", enabled: true, options: {} },
          { type: "price", enabled: true, options: {} },
        ],
      },
    });
    expect(emptyName).not.toContain('data-block-type="name"');
  });
});

describe("label template free layout positions", () => {
  const boxed = (overrides = {}) => ({
    paper_size: { width_mm: 45, height_mm: 65 },
    blocks: ["name", "barcode", "price", "product_code", "type"].map((type) => ({
      type,
      enabled: true,
      options: type === "barcode" ? { format: "qr" } : {},
    })),
    positions: {
      name: { x_mm: 2, y_mm: 3, w_mm: 40, h_mm: 14 },
      barcode: { x_mm: 3, y_mm: 18, w_mm: 38, h_mm: 16 },
      price: { x_mm: 2, y_mm: 36, w_mm: 40, h_mm: 12 },
      product_code: { x_mm: 2, y_mm: 50, w_mm: 40, h_mm: 7 },
      type: { x_mm: 2, y_mm: 58, w_mm: 20, h_mm: 5 },
      ...overrides,
    },
  });

  it("uses absolute mm boxes only when every enabled block has a valid position", () => {
    const html = buildLabelPrintDocument({
      parts: [parts[0]],
      preset: LABEL_PRESETS[1],
      mode: "thermal",
      copies: 1,
      currency: "BOTH",
      bcvRate: 36.5,
      template: boxed(),
    });
    expect(html).toContain('class="label positioned"');
    expect(html).toContain("left:2mm;top:3mm;width:40mm;height:14mm;");
    expect(html).toContain("left:3mm;top:18mm;width:38mm;height:16mm;");
    expect(html).toContain("left:2mm;top:36mm;width:40mm;height:12mm;");
    expect(html).toContain("left:2mm;top:50mm;width:40mm;height:7mm;");
    expect(html).toContain("left:2mm;top:58mm;width:20mm;height:5mm;");
  });

  it("falls back to flow layout when a position is missing or invalid", () => {
    const missing = boxed();
    delete missing.positions.price;
    const missingHtml = buildLabelPrintDocument({
      parts: [parts[0]],
      preset: LABEL_PRESETS[1],
      mode: "thermal",
      copies: 1,
      template: missing,
    });
    expect(missingHtml).not.toContain('class="label positioned"');
    expect(missingHtml).not.toContain("left:2mm;top:3mm;");

    const invalid = boxed({ name: { x_mm: 2, y_mm: 3, w_mm: 0, h_mm: 14 } });
    const invalidHtml = buildLabelPrintDocument({
      parts: [parts[0]],
      preset: LABEL_PRESETS[1],
      mode: "thermal",
      copies: 1,
      template: invalid,
    });
    expect(invalidHtml).not.toContain('class="label positioned"');
  });

  it("honours showName, showProductCode and showPriceType in template mode", () => {
    const html = buildLabelPrintDocument({
      parts: [parts[2]],
      mode: "thermal",
      currency: "USD",
      showName: false,
      showProductCode: false,
      showPriceType: false,
      template: {
        paper_size: { width_mm: 40, height_mm: 60 },
        blocks: [
          { type: "name", enabled: true, options: {} },
          { type: "product_code", enabled: true, options: {} },
          { type: "type", enabled: true, options: { show_type: true } },
          { type: "price", enabled: true, options: { show_usd: true, show_bs: false } },
        ],
      },
    });
    expect(html).not.toContain('data-block-type="name"');
    expect(html).not.toContain('data-block-type="product_code"');
    expect(html).not.toContain('data-block-type="type"');
    expect(html).toContain('data-block-type="price"');
  });

  it("accounts for layout.a4_margin_mm when computing automatic A4 columns", () => {
    const narrowMargin = labelPresetForTemplate(LABEL_PRESETS[1], {
      paper_size: { width_mm: 40, height_mm: 60 },
      layout: { a4_margin_mm: 5 },
      blocks: [],
    });
    const wideMargin = labelPresetForTemplate(LABEL_PRESETS[1], {
      paper_size: { width_mm: 40, height_mm: 60 },
      layout: { a4_margin_mm: 20 },
      blocks: [],
    });
    expect(narrowMargin.a4Cols).toBeGreaterThan(wideMargin.a4Cols);
    expect(wideMargin.a4Cols).toBe(3);
  });

  it("removes iframe if writing print document fails", () => {
    const frame = {
      style: {},
      dataset: {},
      contentWindow: {
        document: {
          open: vi.fn(),
          write: vi.fn(() => {
            throw new Error("write_failed");
          }),
          close: vi.fn(),
        },
        focus: vi.fn(),
        print: vi.fn(),
        addEventListener: vi.fn(),
      },
      setAttribute: vi.fn(),
      remove: vi.fn(),
    };
    const fakeDoc = {
      body: { appendChild: vi.fn() },
      createElement: vi.fn(() => frame),
    };
    expect(() =>
      printHtmlDocument("<html>boom</html>", {
        window: { open: vi.fn(() => null) },
        document: fakeDoc,
      }),
    ).toThrow("write_failed");
    expect(frame.remove).toHaveBeenCalledTimes(1);
  });
});

describe("label orientation presets", () => {
  it("exposes portrait and landscape quick presets in matching sizes", () => {
    const dimensions = LABEL_PRESETS.map((preset) => `${preset.w}x${preset.h}`);
    for (const pair of ["50x30", "60x40", "70x50", "30x50", "40x60", "50x70"]) {
      expect(dimensions).toContain(pair);
    }
    const landscape = LABEL_PRESETS.find((preset) => preset.w === 60 && preset.h === 40);
    expect(landscape).toBeTruthy();
  });

  it("rotates preset base dimensions to avoid shrinking a landscape template", () => {
    const template = {
      paper_size: { width_mm: 60, height_mm: 40 },
      blocks: [{ type: "name", enabled: true, options: {} }],
    };
    const portrait = LABEL_PRESETS.find((preset) => preset.w === 40 && preset.h === 60);
    const landscape = LABEL_PRESETS.find((preset) => preset.w === 60 && preset.h === 40);
    const fromPortrait = labelPresetForTemplate(portrait, template);
    const fromLandscape = labelPresetForTemplate(landscape, template);
    expect(fromPortrait).toMatchObject({ w: 60, h: 40 });
    expect(fromPortrait.nameSize).toBe(8.6);
    expect(fromLandscape.nameSize).toBe(8.6);
    const html = buildLabelPrintDocument({ parts: parts.slice(0, 1), preset: portrait, mode: "thermal", template });
    expect(html).toContain(".label { width: 60mm; height: 40mm;");
  });
});
