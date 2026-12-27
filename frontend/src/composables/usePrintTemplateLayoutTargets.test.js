import { describe, expect, it } from "vitest";
import { ref } from "vue";
import {
  A4_LAYOUT_BLOCKS,
  A4_POSITION_DOCS,
  LABEL_LAYOUT_BLOCKS,
  PDF_FREE_LAYOUT_PAPERS,
  usePrintTemplateLayoutTargets,
} from "./usePrintTemplateLayoutTargets";

function createRefs(overrides = {}) {
  return {
    current: ref(overrides.current ?? { doc_type: "sales_order", paper: "a4", renderer: "pdf" }),
    draft: ref(overrides.draft ?? { blocks: [] }),
    family: ref(overrides.family ?? "pdf"),
    previewHtml: ref(overrides.previewHtml ?? "<div>preview</div>"),
    layoutMode: ref(overrides.layoutMode ?? false),
  };
}

describe("usePrintTemplateLayoutTargets", () => {
  it("detects A4 free-layout targets and active state", () => {
    const args = createRefs();
    const targets = usePrintTemplateLayoutTargets(args);
    expect(targets.isA4LayoutTarget.value).toBe(true);
    expect(targets.isLabelLayoutTarget.value).toBe(false);
    expect(targets.isLayoutTarget.value).toBe(true);
    expect(targets.isLayoutActive.value).toBe(false);

    args.layoutMode.value = true;
    expect(targets.isLayoutActive.value).toBe(true);

    args.current.value = { doc_type: "sales_order", paper: "thermal80", renderer: "pdf" };
    expect(targets.isA4LayoutTarget.value).toBe(false);
    expect(targets.isLayoutActive.value).toBe(false);
  });

  it("detects label free-layout targets", () => {
    const targets = usePrintTemplateLayoutTargets(
      createRefs({
        current: { doc_type: "label", paper: "label", renderer: "png" },
        family: "label",
        layoutMode: true,
      }),
    );
    expect(targets.isLabelLayoutTarget.value).toBe(true);
    expect(targets.isA4LayoutTarget.value).toBe(false);
    expect(targets.isLayoutTarget.value).toBe(true);
    expect(targets.isLayoutActive.value).toBe(true);
  });

  it("requires a loaded draft and preview HTML", () => {
    const args = createRefs();
    const targets = usePrintTemplateLayoutTargets(args);
    args.previewHtml.value = "";
    expect(targets.isLayoutTarget.value).toBe(false);
    args.previewHtml.value = "<div>preview</div>";
    args.draft.value = null;
    expect(targets.isLayoutTarget.value).toBe(false);
  });

  it("exports the shared layout constants", () => {
    expect(A4_LAYOUT_BLOCKS).toContain("header");
    expect(A4_POSITION_DOCS).toContain("quotation");
    expect(PDF_FREE_LAYOUT_PAPERS).toEqual(["a4", "a5", "letter"]);
    expect(LABEL_LAYOUT_BLOCKS).toContain("barcode");
  });
});