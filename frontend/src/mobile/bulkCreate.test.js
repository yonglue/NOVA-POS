import { describe, expect, it } from "vitest";
import {
  applyBulkFormToRows,
  buildBulkPayload,
  createBulkUidFactory,
  mapBulkRow,
  parseBulkPasteRows,
  summarizeBulkRows,
  validateBulkRows,
} from "./bulkCreate";

describe("mobile bulkCreate helpers", () => {
  it("maps parsed file rows and converts tax_rate to IVA percent", () => {
    const row = mapBulkRow(
      {
        code: " sku-1 ",
        name: "Producto",
        brand: "",
        category: "Varios",
        base_unit: "Unidad",
        packaging_unit: "Caja",
        packaging_qty: 12,
        tax_rate: 0.08,
        cost_price: 4.2,
        price: 0,
        margin_pct: 35,
      },
      7,
    );
    expect(row).toMatchObject({
      uid: 7,
      code: "SKU-1",
      brand: "GENERAL",
      packaging_unit: "Caja",
      packaging_qty: "12",
      iva_pct: "8",
      cost_price: "4.20",
      margin_pct: "35",
      price: "5.67",
    });
  });

  it("parses pasted header list and recalculates regular price", () => {
    const nextUid = createBulkUidFactory();
    const rows = parseBulkPasteRows(
      "Código;Descripción;Marca;Empaque;Uds. por empaque;IVA (%);Costo;Margen (%)\n" +
        "P-100;Producto de ejemplo;GENÉRICA;Caja;10;16;4,20;35\n" +
        "P-101;Artículo de ejemplo;GENERAL;;;8;2,00;40",
      nextUid,
    );
    expect(rows).toHaveLength(2);
    expect(rows[0]).toMatchObject({
      uid: 1,
      code: "P-100",
      name: "Producto de ejemplo",
      brand: "GENÉRICA",
      packaging_qty: "10",
      iva_pct: "16",
      price: "5.67",
    });
    expect(rows[1]).toMatchObject({ uid: 2, brand: "GENERAL", price: "2.80" });
  });

  it("validates duplicates, existing pairs and invalid numeric fields", () => {
    const uid = createBulkUidFactory();
    const badUnits = mapBulkRow({ code: "BAD-2", name: "Unidades", packaging_unit: "Caja", packaging_qty: 1, price: 10 }, uid());
    badUnits.packaging_qty = "1.5";
    const rows = [
      mapBulkRow({ code: "NEW-1", name: "Nuevo", price: 10, cost_price: 5 }, uid()),
      mapBulkRow({ code: "EX-1", name: "Existente", brand: "genérica", price: 3, cost_price: 1 }, uid()),
      mapBulkRow({ code: "", name: "Sin código", price: 3, cost_price: 1 }, uid()),
      mapBulkRow({ code: "DUP-1", name: "Primero", brand: "GENÉRICA", price: 10, cost_price: 5 }, uid()),
      mapBulkRow({ code: "dup-1", name: "Segundo", brand: "genérica", price: 11, cost_price: 5 }, uid()),
      mapBulkRow({ code: "BAD-1", name: "Precio cero", price: -1, cost_price: 0 }, uid()),
      badUnits,
    ];
    const existing = new Set(["EX-1|GENÉRICA"]);
    const map = validateBulkRows(rows, existing);
    expect(map.get(rows[0].uid)).toMatchObject({ type: "ready" });
    expect(map.get(rows[1].uid)).toMatchObject({ type: "existing" });
    expect(map.get(rows[2].uid)).toMatchObject({ type: "error", code: "missingCode" });
    expect(map.get(rows[3].uid)).toMatchObject({ type: "ready" });
    expect(map.get(rows[4].uid)).toMatchObject({ type: "error", code: "duplicate" });
    expect(map.get(rows[5].uid)).toMatchObject({ type: "error", code: "invalidPrice" });
    expect(map.get(rows[6].uid)).toMatchObject({ type: "error", code: "invalidUnits" });
    expect(summarizeBulkRows(map, rows)).toEqual({ ready: 2, existing: 1, error: 4, total: 7 });
  });

  it("builds payload with decimal tax rate and respects cost permission", () => {
    const uid = createBulkUidFactory();
    const rows = [
      mapBulkRow(
        {
          code: "new-1",
          name: "Nuevo",
          brand: "general",
          category: "Varios",
          base_unit: "Unidad",
          packaging_unit: "Caja",
          packaging_qty: 6,
          price: 10,
          cost_price: 5,
          tax_rate: 0.16,
        },
        uid(),
      ),
      mapBulkRow({ code: "", name: "Sin código", price: 2 }, uid()),
    ];
    const map = validateBulkRows(rows, new Set());
    expect(buildBulkPayload(rows, map)).toEqual([
      {
        code: "NEW-1",
        name: "Nuevo",
        brand: "GENERAL",
        category: "Varios",
        base_unit: "Unidad",
        packaging_unit: "Caja",
        packaging_qty: 6,
        price: "10.00",
        cost_price: "5.00",
        tax_rate: "0.16",
      },
    ]);
    const hiddenCostMap = validateBulkRows(
      [mapBulkRow({ code: "NOCOST", name: "Sin costo", price: 10, cost_price: "abc" }, uid())],
      new Set(),
      { includeCost: false },
    );
    expect(hiddenCostMap.get(rows[0].uid + 2)?.type).toBe("ready");
    expect(
      buildBulkPayload(
        [mapBulkRow({ code: "NOCOST", name: "Sin costo", price: 10, cost_price: 99 }, 99)],
        new Map([[99, { type: "ready" }]]),
        { includeCost: false },
      )[0],
    ).toMatchObject({ cost_price: "0.00" });
  });

  it("applies common values to all rows and blocks invalid units", () => {
    const uid = createBulkUidFactory();
    const rows = [
      mapBulkRow({ code: "A-1", name: "A", cost_price: 2, price: 3 }, uid()),
      mapBulkRow({ code: "A-2", name: "B", cost_price: 4, price: 5 }, uid()),
    ];
    expect(applyBulkFormToRows(rows, {})).toEqual({ ok: false, code: "empty" });
    expect(applyBulkFormToRows(rows, { units: "1.5" })).toEqual({ ok: false, code: "invalidUnits" });
    const result = applyBulkFormToRows(rows, {
      category: "Frenos",
      pack: "Caja",
      units: "12",
      iva: "8",
      margin: "50",
    });
    expect(result).toEqual({ ok: true, count: 2 });
    expect(rows[0]).toMatchObject({
      category: "Frenos",
      packaging_unit: "Caja",
      packaging_qty: "12",
      iva_pct: "8",
      margin_pct: "50",
      price: "3",
    });
    expect(rows[1]).toMatchObject({ price: "6" });
    expect(applyBulkFormToRows(rows, { pack: "__none__" }).ok).toBe(true);
    expect(rows[0]).toMatchObject({ packaging_unit: "", packaging_qty: "1" });
  });
});