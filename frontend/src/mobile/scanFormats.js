import { BarcodeFormat } from "@zxing/library";

/**
 * 摄像头 / 相册允许解码的码制白名单。
 *
 * 一维：EAN-13 / EAN-8 / UPC-A / UPC-E / CODE-128 / CODE-39 / ITF
 *   - ITF 对应外箱上的 ITF-14 箱码，进货按箱扫时用得到。
 * 二维：QR_CODE / DATA_MATRIX
 *   - DATA_MATRIX 是工业小件、商品标签上常见的小方块码。
 *
 * 没启用的：CODABAR、PDF_417、AZTEC —— 当前业务用不到，
 * 加进白名单只会让每帧解码多试几种格式、拖慢识别。
 */
export const SCAN_FORMATS = [
  BarcodeFormat.QR_CODE,
  BarcodeFormat.DATA_MATRIX,
  BarcodeFormat.EAN_13,
  BarcodeFormat.EAN_8,
  BarcodeFormat.CODE_128,
  BarcodeFormat.CODE_39,
  BarcodeFormat.ITF,
  BarcodeFormat.UPC_A,
  BarcodeFormat.UPC_E,
];
