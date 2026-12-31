import { getLanguage } from "../../composables/useI18n";
import { pdfPaperQuery } from "./pdfPaper";

const SUPPORTED_LANGS = ["es", "zh", "en"];

export function normalizeDocumentLang(lang) {
  const primary = String(lang || "es").trim().toLowerCase().split("-")[0];
  return SUPPORTED_LANGS.includes(primary) ? primary : "es";
}

/**
 * 订单 / 报价单 A4 PDF 的统一下载地址（PC、移动端与打印代理共用）。
 * 默认西语、A4 不下发参数，保持与旧链接兼容；非默认语言/纸张/份数才追加。
 */
export function quotationPdfUrl(
  recordId,
  { source = "order", lang = getLanguage(), copies = 1 } = {},
) {
  const id = Number(recordId);
  if (!Number.isInteger(id) || id <= 0) {
    throw new Error("No se pudo identificar el documento.");
  }
  const params = new URLSearchParams();
  params.set("source", source);
  const normalizedLang = normalizeDocumentLang(lang);
  if (normalizedLang !== "es") params.set("lang", normalizedLang);
  const copyCount = Number.isInteger(copies) && copies > 1 ? Math.min(copies, 5) : 1;
  if (copyCount > 1) params.set("copies", String(copyCount));
  const paper = pdfPaperQuery().replace(/^&paper=/, "");
  if (paper) params.set("paper", paper);
  return `/api/quotations/download/${id}?${params.toString()}`;
}

/** 客户对账单 PDF 的统一下载地址。 */
export function clientStatementPdfUrl(clientId, { lang = getLanguage() } = {}) {
  const id = Number(clientId);
  if (!Number.isInteger(id) || id <= 0) {
    throw new Error("No se pudo identificar el cliente.");
  }
  const normalizedLang = normalizeDocumentLang(lang);
  const query = normalizedLang === "es" ? "" : `?lang=${normalizedLang}`;
  return `/api/clients/${id}/statement${query}`;
}

export function clientStatementPdfFilename(client = {}) {
  const code = client.client_code || client.code || client.id || "cliente";
  return `Estado_Cuenta_${code}.pdf`;
}