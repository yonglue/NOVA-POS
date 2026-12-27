// @ts-check
/** 80mm 热敏位图：把 canvas 转成 ESC/POS GS v 0 需要的 1bpp 数据。 */
export const THERMAL_WIDTH_DOTS = 576; // 80mm @ 203dpi
export const DOTS_PER_MM = 8;

export function canvasToRasterPayload(canvas) {
  const width = Math.min(THERMAL_WIDTH_DOTS, canvas.width || THERMAL_WIDTH_DOTS);
  const height = canvas.height || 0;
  const widthBytes = Math.ceil(width / 8);
  const ctx = canvas.getContext("2d", { willReadFrequently: true });
  const { data } = ctx.getImageData(0, 0, width, height);
  const out = new Uint8Array(widthBytes * height);
  for (let y = 0; y < height; y += 1) {
    for (let x = 0; x < width; x += 1) {
      const i = (y * width + x) * 4;
      const alpha = data[i + 3] / 255;
      // 白底上的黑字：按 alpha 混到白底再判断，避免透明区域被当成黑点。
      const lum =
        (0.299 * data[i] + 0.587 * data[i + 1] + 0.114 * data[i + 2]) * alpha +
        255 * (1 - alpha);
      if (lum < 128) {
        out[y * widthBytes + (x >> 3)] |= 0x80 >> (x & 7);
      }
    }
  }
  let binary = "";
  const chunk = 0x8000;
  for (let i = 0; i < out.length; i += chunk) {
    binary += String.fromCharCode.apply(null, out.subarray(i, i + chunk));
  }
  return {
    width_bytes: widthBytes,
    height,
    data: btoa(binary),
  };
}
