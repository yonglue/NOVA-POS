import { describe, expect, it } from "vitest";
import {
  coerceImportBoolean,
  makeImportElementId,
  mergeKnownImportObject,
  normalizeImportElements,
  normalizeImportedBody,
  normalizeImportedSnippets,
} from "./templateImport";

const baseDefaults = {
  enabled: true,
  locked: false,
  page_scope: "first",
  parent_id: "",
  x_mm: 0,
  y_mm: 0,
  w_mm: 40,
  h_mm: 8,
  text: "",
  font_size: 10,
  padding_mm: 0,
  flip_h: false,
  flip_v: false,
  underline: false,
  uppercase: false,
  border: false,
};

const elementCtx = {
  defaults: baseDefaults,
  typeKeys: new Set(["text", "field", "group"]),
  fieldKeys: new Set(["doc_no", "client_name"]),
  allowedKeys: new Set(["id", "type", "field", ...Object.keys(baseDefaults)]),
  fallbackField: "doc_no",
};

describe("templateImport", () => {
  it("coerces booleans consistently", () => {
    expect(coerceImportBoolean(true, false)).toBe(true);
    expect(coerceImportBoolean("true", false)).toBe(true);
    expect(coerceImportBoolean(1, false)).toBe(true);
    expect(coerceImportBoolean("false", true)).toBe(false);
    expect(coerceImportBoolean(0, true)).toBe(false);
    expect(coerceImportBoolean("invalid", true)).toBe(true);
  });

  it("generates unique valid element ids", () => {
    const used = new Set(["el_text_imp_1"]);
    expect(makeImportElementId("text", used)).toBe("el_text_imp_2");
  });

  it("merges known settings and records unknown fields", () => {
    const fixes = {};
    const merged = mergeKnownImportObject(
      { copies: "bad", hide_empty_blocks: "true", extra: 123 },
      { copies: 1, hide_empty_blocks: false },
      fixes,
    );
    expect(merged).toEqual({ copies: 1, hide_empty_blocks: true });
    expect(fixes["Se omitieron campos desconocidos"]).toBe(1);
    expect(fixes["Se corrigieron valores fuera de rango"]).toBe(2);
  });

  it("normalizes elements, renames duplicate ids, clamps ranges, and cleans invalid parents", () => {
    const result = normalizeImportElements(
      [
        { id: "grp_1", type: "group", parent_id: "ghost", x_mm: -5, font_size: 99, padding_mm: 20, extra: true },
        { id: "grp_1", type: "text", parent_id: "grp_1", enabled: "false" },
        { id: "bad!", type: "field", field: "unknown_field" },
        { id: "nope", type: "unsupported" },
      ],
      elementCtx,
    );
    expect(result.elements).toHaveLength(3);
    expect(result.elements[0].parent_id).toBe("");
    expect(result.elements[0].x_mm).toBe(0);
    expect(result.elements[0].font_size).toBe(10);
    expect(result.elements[0].padding_mm).toBe(0);
    expect(result.elements[1].id).toBe("el_text_imp_1");
    expect(result.elements[1].parent_id).toBe("grp_1");
    expect(result.elements[1].enabled).toBe(false);
    expect(result.elements[2].id).toBe("el_field_imp_1");
    expect(result.elements[2].field).toBe("doc_no");
    expect(result.fixes["Se omitieron elementos inválidos"]).toBe(1);
    expect(result.fixes["Se renombraron ID duplicados"]).toBe(1);
    expect(result.fixes["Se limpiaron referencias de contenedor inválidas"]).toBe(1);
  });

  it("normalizes imported snippets and drops invalid entries", () => {
    const res = normalizeImportedSnippets(
      {
        snippets: [
          { name: "Cabecera", elements: [{ id: "el_1", type: "text", text: "Hola" }] },
          { name: "", elements: [] },
        ],
      },
      elementCtx,
    );
    expect(res.items).toHaveLength(1);
    expect(res.items[0].name).toBe("Cabecera");
    expect(res.items[0].elements).toHaveLength(1);
    expect(res.fixes.some((f) => f.key === "Se omitieron fragmentos inválidos")).toBe(true);
  });

  it("normalizes template body, deduplicates blocks, and enforces element limit", () => {
    const ok = normalizeImportedBody(
      {
        blocks: [
          { type: "header", enabled: true },
          { type: "header", enabled: false },
          { type: "unknown" },
        ],
        orientation: "weird",
        settings: { copies: 2, foo: 1 },
        elements: [{ id: "t1", type: "text", text: "A" }],
      },
      {
        blockDefs: { header: {}, items: {} },
        family: "pdf",
        orientationSupported: true,
        orientationDefault: "portrait",
        elementsAvailable: true,
        elementLimit: 2,
        elementCtx,
      },
    );
    expect(ok.body.blocks).toHaveLength(1);
    expect(ok.body.orientation).toBe("portrait");
    expect(ok.body.settings.copies).toBe(2);
    expect(ok.body.elements).toHaveLength(1);

    const overLimit = normalizeImportedBody(
      {
        blocks: [{ type: "header" }],
        elements: [
          { id: "t1", type: "text" },
          { id: "t2", type: "text" },
        ],
      },
      {
        blockDefs: { header: {} },
        family: "pdf",
        orientationSupported: false,
        orientationDefault: "portrait",
        elementsAvailable: true,
        elementLimit: 1,
        elementCtx,
      },
    );
    expect(overLimit.errorKey).toBe("El archivo supera el límite de elementos");
    expect(overLimit.errorDetail).toBe("2/1");
  });
});
