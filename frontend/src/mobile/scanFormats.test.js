import { describe, expect, it } from "vitest";
import { BarcodeFormat } from "@zxing/library";
import { SCAN_FORMATS } from "./scanFormats";

describe("SCAN_FORMATS", () => {
  it("包含日常零售与汽配用到的 9 种码制", () => {
    for (const format of [
      BarcodeFormat.EAN_13,
      BarcodeFormat.EAN_8,
      BarcodeFormat.UPC_A,
      BarcodeFormat.UPC_E,
      BarcodeFormat.CODE_128,
      BarcodeFormat.CODE_39,
      BarcodeFormat.ITF,
      BarcodeFormat.QR_CODE,
      BarcodeFormat.DATA_MATRIX,
    ]) {
      expect(SCAN_FORMATS).toContain(format);
    }
    expect(SCAN_FORMATS).toHaveLength(9);
  });

  it("不启用用不到的码制，避免拖慢每帧解码", () => {
    for (const format of [BarcodeFormat.CODABAR, BarcodeFormat.PDF_417, BarcodeFormat.AZTEC]) {
      expect(SCAN_FORMATS).not.toContain(format);
    }
  });

  it("没有重复项", () => {
    expect(new Set(SCAN_FORMATS).size).toBe(SCAN_FORMATS.length);
  });
});
