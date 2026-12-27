// @ts-check
/**
 * 二维码渲染助手（前端 HTML / SVG / Canvas 共用）。
 * 使用 qrcode-generator 生成矩阵，不依赖图片资源。
 */
import qrcode from "qrcode-generator";

// qrcode-generator 默认按 Latin-1 截断字节；中文、符号与 emoji 必须统一按 UTF-8 编码，
// 既避免扫码内容乱码，也让容量判断与后端 ReportLab 生成结果一致。
const utf8Bytes = (value) => Array.from(new TextEncoder().encode(String(value ?? "")));
qrcode.stringToBytes = utf8Bytes;

const escapeAttr = (value) =>
  String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");

/** 返回二维码矩阵：{ size, isDark(row, col) }；空内容或生成失败返回 null。 */
export function qrMatrix(value, ecLevel = "M") {
  const text = String(value ?? "").trim();
  if (!text) return null;
  try {
    const rawLevel = String(ecLevel);
    /** @type {"L" | "M" | "Q" | "H"} */
    const level = rawLevel === "L" || rawLevel === "Q" || rawLevel === "H" ? rawLevel : "M";
    const qr = qrcode(0, level);
    qr.addData(text);
    qr.make();
    const size = qr.getModuleCount();
    return { size, isDark: (row, col) => qr.isDark(row, col) };
  } catch {
    return null;
  }
}

/** 生成内联 SVG（带 2 格静区，确保可扫码）。 */
export function qrSvg(value, { label = "QR", margin = 2, ecLevel = "M" } = {}) {
  const matrix = qrMatrix(value, ecLevel);
  if (!matrix) return "";
  const total = matrix.size + margin * 2;
  const rects = [];
  for (let r = 0; r < matrix.size; r += 1) {
    for (let c = 0; c < matrix.size; c += 1) {
      if (matrix.isDark(r, c)) {
        rects.push(`<rect x="${c + margin}" y="${r + margin}" width="1" height="1"/>`);
      }
    }
  }
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${total}" height="${total}" viewBox="0 0 ${total} ${total}" shape-rendering="crispEdges" role="img" aria-label="${escapeAttr(label)}"><rect width="${total}" height="${total}" fill="#fff"/><g fill="#000">${rects.join("")}</g></svg>`;
}
