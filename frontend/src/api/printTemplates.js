// @ts-check
import { apiFetch, readApiError } from "../utils/api";

/** @typedef {import("./schema").components["schemas"]["TemplateSavePayload"]} TemplateSavePayload */
/** @typedef {import("./schema").components["schemas"]["TemplateSamplePayload"]} TemplateSamplePayload */

const base = (docType, paper, renderer) =>
  `/api/print-templates/${encodeURIComponent(docType)}/${encodeURIComponent(paper)}/${encodeURIComponent(renderer)}`;

/**
 * apiFetch 返回原始 Response；这里统一解析 JSON，并把后端 detail.message 转成 Error。
 * @param {string} url
 * @param {RequestInit} [options]
 * @returns {Promise<any>}
 */
const request = async (url, options = {}) => {
  const res = await apiFetch(url, options);
  if (!res.ok) {
    const message = await readApiError(res);
    /** @type {Error & { status?: number }} */
    const err = new Error(message || `HTTP ${res.status}`);
    err.status = res.status;
    throw err;
  }
  return res.json();
};

/** 打印格式模板（单据 × 纸张 × 渲染器）。 */
export const printTemplatesApi = {
  meta: () => request("/api/print-templates/meta"),
  list: () => request("/api/print-templates"),
  /**
   * @param {string} docType
   * @param {string} paper
   * @param {string} renderer
   * @param {number|null} [version]
   */
  get: (docType, paper, renderer, version = null) =>
    request(`${base(docType, paper, renderer)}${version ? `?version=${version}` : ""}`),
  /**
   * @param {string} docType
   * @param {string} paper
   * @param {string} renderer
   */
  presets: (docType, paper, renderer) =>
    request(`/api/print-templates/presets/${encodeURIComponent(docType)}/${encodeURIComponent(paper)}/${encodeURIComponent(renderer)}`),
  /**
   * @param {string} docType
   * @param {string} paper
   * @param {string} renderer
   */
  versions: (docType, paper, renderer) => request(`${base(docType, paper, renderer)}/versions`),
  /**
   * @param {string} docType
   * @param {string} paper
   * @param {string} renderer
   * @param {TemplateSavePayload} payload
   */
  save: (docType, paper, renderer, { body, name = "", note = "", activate = false }) =>
    request(base(docType, paper, renderer), {
      method: "PUT",
      body: JSON.stringify({ body, name, note, activate }),
    }),
  /**
   * @param {string} docType
   * @param {string} paper
   * @param {string} renderer
   * @param {number} version
   */
  activate: (docType, paper, renderer, version) =>
    request(`${base(docType, paper, renderer)}/activate`, {
      method: "POST",
      body: JSON.stringify({ version }),
    }),
  /**
   * @param {string} docType
   * @param {string} paper
   * @param {string} renderer
   */
  reset: (docType, paper, renderer) =>
    request(`${base(docType, paper, renderer)}/reset`, { method: "POST" }),
  /**
   * @param {string} docType
   * @param {string} paper
   * @param {string} renderer
   * @param {number|null} [version]
   */
  deleteDraft: (docType, paper, renderer, version = null) =>
    request(`${base(docType, paper, renderer)}/draft${version ? `?version=${version}` : ""}`, {
      method: "DELETE",
    }),
  /**
   * PDF 试打样张：用当前草稿 body 返回 PDF Blob（假数据，不落账不占号）。
   * @param {string} docType
   * @param {string} paper
   * @param {string} renderer
   * @param {TemplateSamplePayload["body"]} body
   */
  sample: async (docType, paper, renderer, body) => {
    const res = await apiFetch(
      `/api/print-templates/sample/${encodeURIComponent(docType)}/${encodeURIComponent(paper)}/${encodeURIComponent(renderer)}`,
      { method: "POST", body: JSON.stringify({ body }) },
    );
    if (!res.ok) throw new Error((await readApiError(res)) || `HTTP ${res.status}`);
    return res.blob();
  },
  /** 整店模板包：导出全部自定义模板（生效版本 + 最新草稿）。 */
  exportPackage: () => request("/api/print-templates/package"),
  /**
   * 整店模板包：导入前预检（新增 / 覆盖 / 无变化），不写库。
   * @param {Record<string, unknown>} payload
   */
  previewPackage: (payload) =>
    request("/api/print-templates/package/preview", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  /**
   * 整店模板包：确认后原子导入并发布 active 项。
   * @param {Record<string, unknown>} payload
   */
  importPackage: (payload) =>
    request("/api/print-templates/package", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
};