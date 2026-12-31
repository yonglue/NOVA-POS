// @ts-check
import { apiFetch, readApiError } from "../api";
import { saveBlob } from "./pdf";
import { quotationPdfUrl } from "./documentLinks";

/** 历史/订单对象是否属于 Mayor（Control Interno 预印纸套打）。 */
export const isMayorControlInternoRecord = (record) => {
  const mode = String(record?.sale_mode ?? record?.saleMode ?? "").trim().toLowerCase();
  return mode === "mayor";
};

/**
 * 获取 Mayor 订单的屏幕预览图（复刻预印底图 + 可变打印数据）。
 * 返回 PNG data URL 数组，多页订单按页返回；仅用于界面展示，不用于打印。
 */
export const fetchControlInternoPreviewPages = async (orderId) => {
  const id = Number(orderId);
  if (!Number.isInteger(id) || id <= 0) {
    throw new Error("No se pudo identificar el documento.");
  }
  const res = await apiFetch(`/api/quotations/control-interno/preview/${id}`);
  if (!res.ok) throw new Error(await readApiError(res));
  const data = await res.json();
  const pages = Array.isArray(data?.pages) ? data.pages : [];
  return pages
    .map((page) => (typeof page === "string" ? page : page?.data_url))
    .filter(Boolean);
};

/** 下载实际打印用 PDF（仅可变数据，不含预印背景）。 */
export const downloadControlInternoPdf = async (orderId, filename = "documento.pdf") => {
  const id = Number(orderId);
  const res = await apiFetch(quotationPdfUrl(id, { source: "order" }));
  if (!res.ok) throw new Error(await readApiError(res));
  await saveBlob(await res.blob(), filename);
};