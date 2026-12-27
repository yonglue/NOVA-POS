// @ts-check
import { apiFetch, readApiError } from "./api";

// 支出凭证图片：前端先压缩成 JPEG（最长边 1600px），再上传到 /api/expenses/receipt。
export const RECEIPT_IMAGE_MAX_BYTES = 5 * 1024 * 1024;
const ALLOWED_TYPES = ["image/jpeg", "image/png", "image/webp", "image/heic", "image/heif"];
const ALLOWED_EXT_RE = /\.(jpe?g|png|webp|heic|heif)$/i;

export function isImageReceiptUrl(url) {
  const value = String(url || "").trim();
  if (!value) return false;
  if (value.startsWith("/uploads/")) return true;
  return /\.(jpe?g|png|webp|gif)(\?|#|$)/i.test(value);
}

function loadImage(file) {
  return new Promise((resolve, reject) => {
    const url = URL.createObjectURL(file);
    const img = new Image();
    img.onload = () => {
      URL.revokeObjectURL(url);
      resolve(img);
    };
    img.onerror = () => {
      URL.revokeObjectURL(url);
      reject(new Error("IMAGE_DECODE_FAILED"));
    };
    img.src = url;
  });
}

export async function prepareReceiptFile(file) {
  if (!file) throw new Error("IMAGE_EMPTY");
  const type = String(file.type || "").toLowerCase();
  if ((type && !ALLOWED_TYPES.includes(type)) && !ALLOWED_EXT_RE.test(file.name || "")) {
    throw new Error("IMAGE_UNSUPPORTED");
  }
  if (file.size > 25 * 1024 * 1024) throw new Error("IMAGE_TOO_LARGE");

  try {
    const img = await loadImage(file);
    const maxSide = 1600;
    const scale = Math.min(1, maxSide / Math.max(img.naturalWidth || 1, img.naturalHeight || 1));
    const width = Math.max(1, Math.round((img.naturalWidth || 1) * scale));
    const height = Math.max(1, Math.round((img.naturalHeight || 1) * scale));
    const canvas = document.createElement("canvas");
    canvas.width = width;
    canvas.height = height;
    const ctx = canvas.getContext("2d");
    if (ctx) {
      ctx.fillStyle = "#ffffff";
      ctx.fillRect(0, 0, width, height);
      ctx.drawImage(img, 0, 0, width, height);
      const blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.82));
      if (blob && blob.size > 0 && blob.size <= RECEIPT_IMAGE_MAX_BYTES) {
        return new File([blob], "comprobante.jpg", { type: "image/jpeg" });
      }
      if (blob && blob.size > RECEIPT_IMAGE_MAX_BYTES) throw new Error("IMAGE_TOO_LARGE");
    }
  } catch (error) {
    if (error?.message === "IMAGE_TOO_LARGE") throw error;
    // 解码失败（如部分浏览器不支持 HEIC）时回退原文件；仅接受白名单内且不超限的图片。
    if ((type && ALLOWED_TYPES.includes(type)) && file.size <= RECEIPT_IMAGE_MAX_BYTES) {
      return file;
    }
    throw new Error("IMAGE_UNSUPPORTED");
  }

  if ((type && ALLOWED_TYPES.includes(type)) && file.size <= RECEIPT_IMAGE_MAX_BYTES) {
    return file;
  }
  throw new Error("IMAGE_UNSUPPORTED");
}

export async function uploadExpenseReceipt(file) {
  const prepared = await prepareReceiptFile(file);
  const form = new FormData();
  form.append("file", prepared, prepared.name || "comprobante.jpg");
  const res = await apiFetch("/api/expenses/receipt", {
    method: "POST",
    body: form,
  });
  if (!res.ok) throw new Error(await readApiError(res));
  const data = await res.json();
  if (!data?.url) throw new Error("UPLOAD_FAILED");
  return data.url;
}
