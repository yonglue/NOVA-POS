import { describe, expect, it } from "vitest";
import {
  auditEntriesHaveDiff,
  auditLineDiff,
  barcodeEquivalent,
  barcodeQueryVariants,
  buildAuditPayload,
  buildStockInPayload,
  buildStockOutPayload,
  cleanScannedCode,
  fallbackCachedPartSearch,
  findExactCodeMatch,
  normalizeBarcodeValue,
  normalizeCodeKey,
  normalizeOpsQuantity,
  partMatchesCode,
  prioritizeScannedParts,
  resolveScannedPart,
} from "./inventoryOps";

const unitPart = {
  id: 1,
  code: "SKU-001",
  name: "Producto de ejemplo",
  stock: 10,
  cross_references: "REF-9, PROV-7",
  units: [{ name: "Unidad", code: "UNIDAD", is_base: true, allows_decimal: false }],
  base_unit_allows_decimal: false,
};

const decimalPart = {
  id: 2,
  code: "SKU-010",
  name: "Artículo líquido",
  stock: 5.5,
  units: [{ name: "Litro", code: "LITRO", is_base: true, allows_decimal: true }],
  base_unit_allows_decimal: true,
};

describe("inventoryOps 扫码匹配", () => {
  it("归一化与精确编码匹配覆盖商品编码、内部编码和交叉引用", () => {
    expect(normalizeBarcodeValue("  sku-001 ")).toBe("SKU-001");
    expect(partMatchesCode(unitPart, "sku-001")).toBe(true);
    expect(partMatchesCode(unitPart, "ref-9")).toBe(true);
    expect(partMatchesCode(unitPart, "PROV-7")).toBe(true);
    expect(partMatchesCode(unitPart, "NO-EXISTE")).toBe(false);
  });

  it("归一化去控制字符并兼容标点、连字符与 UPC-A / EAN-13 前导 0", () => {
    expect(normalizeBarcodeValue("\ufeff sku-001 \n")).toBe("SKU-001");
    expect(normalizeBarcodeValue("ｓｋｕ－００１")).toBe("SKU-001");
    expect(normalizeCodeKey("SKU-001")).toBe(normalizeCodeKey("sku 001"));
    expect(partMatchesCode(unitPart, "SKU001")).toBe(true);
    expect(partMatchesCode({ code: "0036000291452" }, "036000291452")).toBe(true);
    expect(partMatchesCode({ code: "036000291452" }, "0036000291452")).toBe(true);
    expect(partMatchesCode({ code: "036000291452" }, "036000291453")).toBe(false);
    expect(barcodeEquivalent("SKU-001", "sku 001")).toBe(true);
    expect(barcodeEquivalent("ABC-1", "ABD-1")).toBe(false);
    expect(barcodeQueryVariants("036000291452")).toEqual(["036000291452", "0036000291452"]);
    expect(barcodeQueryVariants("0036000291452")).toEqual(["0036000291452", "036000291452"]);
    expect(barcodeQueryVariants("SKU-001")).toEqual(["SKU-001"]);
    expect(cleanScannedCode("  za13\n")).toBe("ZA13");
    expect(cleanScannedCode("https://example.com/" + "x".repeat(130))).toBe("");
  });

  it("精确命中排在模糊结果前面，解析优先返回精确项", () => {
    const fuzzy = { id: 3, code: "SKU-001-A" };
    const prioritized = prioritizeScannedParts([fuzzy, unitPart], "SKU-001");
    expect(prioritized[0]).toBe(unitPart);
    expect(findExactCodeMatch(prioritized, "SKU-001")).toBe(unitPart);
    expect(resolveScannedPart([fuzzy, unitPart], "SKU-001")).toBe(unitPart);
  });

  it("没有精确命中时只有唯一结果才自动采用，否则返回 null 让用户选择", () => {
    const one = { id: 4, code: "OTRO" };
    const two = { id: 5, code: "OTRO-2" };
    expect(resolveScannedPart([one], "OTRO")).toBe(one);
    expect(resolveScannedPart([one, two], "OTR")).toBeNull();
    expect(resolveScannedPart([], "OTRO")).toBeNull();
  });

  it("离线回退在本地缓存按精确编码或文本模糊过滤", () => {
    const cached = [unitPart, decimalPart, { id: 6, code: "X-1", name: "Producto de ejemplo B" }];
    const exact = fallbackCachedPartSearch(cached, "ref-9");
    expect(exact).toHaveLength(1);
    expect(exact[0].id).toBe(1);
    const fuzzy = fallbackCachedPartSearch(cached, "producto");
    expect(fuzzy.map((part) => part.id)).toEqual([1, 6]);
    expect(fallbackCachedPartSearch(cached, "")).toEqual([]);
  });
});

describe("inventoryOps 数量与请求载荷", () => {
  it("整数单位向下取整，小数单位保留三位", () => {
    expect(normalizeOpsQuantity(unitPart, "2.9")).toBe(2);
    expect(normalizeOpsQuantity(unitPart, "0")).toBe(1);
    expect(normalizeOpsQuantity(decimalPart, "2.3456")).toBe(2.346);
    expect(normalizeOpsQuantity(decimalPart, "", { min: 0 })).toBe(0);
  });

  it("入库载荷只提交正整数数量并保留 request_id", () => {
    const payload = buildStockInPayload(
      [
        { part: unitPart, quantity: 3 },
        { part: decimalPart, quantity: 1.5 },
        { part: { id: 9 }, quantity: 0 },
      ],
      "req-in-1",
    );
    expect(payload).toEqual({
      request_id: "req-in-1",
      items: [
        { part_id: 1, quantity: 3 },
        { part_id: 2, quantity: 1.5 },
      ],
    });
  });

  it("出库载荷固定 OUT、base 单位并带原因和参考号", () => {
    const payload = buildStockOutPayload([{ part: unitPart, quantity: 2 }], {
      reason: " Salida interna ",
      reference: " OT-9 ",
      requestId: "req-out-1",
    });
    expect(payload).toEqual({
      direction: "OUT",
      reason: "Salida interna",
      reference: "OT-9",
      request_id: "req-out-1",
      items: [{ part_id: 1, quantity: 2, unit: "base", unit_price: 0 }],
    });
  });

  it("盘点载荷带 expected_stock/actual_stock 与原因", () => {
    const payload = buildAuditPayload(
      [{ part: unitPart, expected_stock: 10, actual_stock: 8 }],
      { reason: "Merma", note: "Conteo ciego", requestId: "req-count-1" },
    );
    expect(payload).toEqual({
      reason: "Merma",
      note: "Conteo ciego",
      request_id: "req-count-1",
      items: [{ part_id: 1, expected_stock: 10, actual_stock: 8, reason: "Merma" }],
    });
  });

  it("盘点差异按三位小数计算并识别零差异", () => {
    expect(auditLineDiff({ expected_stock: 10, actual_stock: 8.5 })).toBe(-1.5);
    expect(auditLineDiff({ expected_stock: 2.3456, actual_stock: 2.3456 })).toBe(0);
    expect(auditEntriesHaveDiff([{ expected_stock: 1, actual_stock: 1 }])).toBe(false);
    expect(
      auditEntriesHaveDiff([
        { expected_stock: 1, actual_stock: 1 },
        { expected_stock: 3, actual_stock: 2 },
      ]),
    ).toBe(true);
  });
});