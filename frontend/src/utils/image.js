// 图片压缩：上传前把长边缩到 1600px，避免手机原图（3-5MB）直接落盘
export async function compressImage(file, { maxEdge = 1600, quality = 0.82 } = {}) {
  if (!file || !file.type || !file.type.startsWith("image/")) return file;
  // GIF 保留动画，不压缩
  if (file.type === "image/gif") return file;
  // 小图不处理
  if (file.size < 300 * 1024) return file;

  let bitmap;
  try {
    bitmap = await createImageBitmap(file);
  } catch {
    return file; // 浏览器不支持/解码失败，退回原文件
  }

  const { width, height } = bitmap;
  const scale = Math.min(1, maxEdge / Math.max(width, height));
  const targetW = Math.max(1, Math.round(width * scale));
  const targetH = Math.max(1, Math.round(height * scale));

  const canvas = document.createElement("canvas");
  canvas.width = targetW;
  canvas.height = targetH;
  canvas.getContext("2d").drawImage(bitmap, 0, 0, targetW, targetH);
  bitmap.close?.();

  const blob = await new Promise((resolve) =>
    canvas.toBlob(resolve, "image/jpeg", quality),
  );
  if (!blob || blob.size >= file.size) return file;

  const name = file.name.replace(/\.\w+$/, "") + ".jpg";
  return new File([blob], name, { type: "image/jpeg" });
}
