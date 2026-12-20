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
  oem: "OEM-001",
  name: "Filtro de aceite",
  stock: 10,
  cross_references: "REF-9, PROV-7",
  units: [{ name: "Unidad", code: "UNIDAD", is_base: true, allows_decimal: false }],
  base_unit_allows_decimal: false,
};

const decimalPart = {
  id: 2,
  oem: "ACE-10",
  name: "Aceite 10W30",
  stock: 5.5,
  units: [{ name: "Litro", code: "LITRO", is_base: true, allows_decimal: true }],
  base_unit_allows_decimal: true,
};

describe("inventoryOps 扫码匹配", () => {
  it("归一化与精确编码匹配覆盖 OEM、内部编码和交叉引用", () => {
    expect(normalizeBarcodeValue("  oem-001 ")).toBe("OEM-001");
    expect(partMatchesCode(unitPart, "oem-001")).toBe(true);
    expect(partMatchesCode(unitPart, "ref-9")).toBe(true);
    expect(partMatchesCode(unitPart, "PROV-7")).toBe(true);
    expect(partMatchesCode(unitPart, "NO-EXISTE")).toBe(false);
  });

  it("归一化去控制字符并兼容标点、连字符与 UPC-A / EAN-13 前导 0", () => {
    expect(normalizeBarcodeValue("\ufeff oem-001 \n")).toBe("OEM-001");
    expect(normalizeBarcodeValue("ｏｅｍ－００１")).toBe("OEM-001");
    expect(normalizeCodeKey("OEM-001")).toBe(normalizeCodeKey("oem 001"));
    expect(partMatchesCode(unitPart, "OEM001")).toBe(true);
    expect(partMatchesCode({ oem: "0036000291452" }, "036000291452")).toBe(true);
    expect(partMatchesCode({ oem: "036000291452" }, "0036000291452")).toBe(true);
    expect(partMatchesCode({ oem: "036000291452" }, "036000291453")).toBe(false);
    expect(barcodeEquivalent("OEM-001", "oem 001")).toBe(true);
    expect(barcodeEquivalent("ABC-1", "ABD-1")).toBe(false);
    expect(barcodeQueryVariants("036000291452")).toEqual(["036000291452", "0036000291452"]);
    expect(barcodeQueryVariants("0036000291452")).toEqual(["0036000291452", "036000291452"]);
    expect(barcodeQueryVariants("OEM-001")).toEqual(["OEM-001"]);
    expect(cleanScannedCode("  za13\n")).toBe("ZA13");
    expect(cleanScannedCode("https://example.com/" + "x".repeat(130))).toBe("");
  });

  it("精确命中排在模糊结果前面，解析优先返回精确项", () => {
    const fuzzy = { id: 3, oem: "OEM-001-A" };
    const prioritized = prioritizeScannedParts([fuzzy, unitPart], "OEM-001");
    expect(prioritized[0]).toBe(unitPart);
    expect(findExactCodeMatch(prioritized, "OEM-001")).toBe(unitPart);
    expect(resolveScannedPart([fuzzy, unitPart], "OEM-001")).toBe(unitPart);
  });

  it("没有精确命中时只有唯一结果才自动采用，否则返回 null 让用户选择", () => {
    const one = { id: 4, oem: "OTRO" };
    const two = { id: 5, oem: "OTRO-2" };
    expect(resolveScannedPart([one], "OTRO")).toBe(one);
    expect(resolveScannedPart([one, two], "OTR")).toBeNull();
    expect(resolveScannedPart([], "OTRO")).toBeNull();
  });

  it("离线回退在本地缓存按精确编码或文本模糊过滤", () => {
    const cached = [unitPart, decimalPart, { id: 6, oem: "X-1", name: "Filtro combustible" }];
    const exact = fallbackCachedPartSearch(cached, "ref-9");
    expect(exact).toHaveLength(1);
    expect(exact[0].id).toBe(1);
    const fuzzy = fallbackCachedPartSearch(cached, "filtro");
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
      reason: " Salida a taller ",
      reference: " OT-9 ",
      requestId: "req-out-1",
    });
    expect(payload).toEqual({
      direction: "OUT",
      reason: "Salida a taller",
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