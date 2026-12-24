import { apiFetch, readApiError } from "../utils/api";

const base = (docType, paper, renderer) =>
  `/api/print-templates/${encodeURIComponent(docType)}/${encodeURIComponent(paper)}/${encodeURIComponent(renderer)}`;

/** apiFetch 返回原始 Response；这里统一解析 JSON，并把后端 detail.message 转成 Error。 */
const request = async (url, options = {}) => {
  const res = await apiFetch(url, options);
  if (!res.ok) {
    const message = await readApiError(res);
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
  get: (docType, paper, renderer, version = null) =>
    request(`${base(docType, paper, renderer)}${version ? `?version=${version}` : ""}`),
  presets: (docType, paper, renderer) =>
    request(`/api/print-templates/presets/${encodeURIComponent(docType)}/${encodeURIComponent(paper)}/${encodeURIComponent(renderer)}`),
  versions: (docType, paper, renderer) => request(`${base(docType, paper, renderer)}/versions`),
  save: (docType, paper, renderer, { body, name = "", note = "", activate = false }) =>
    request(base(docType, paper, renderer), {
      method: "PUT",
      body: JSON.stringify({ body, name, note, activate }),
    }),
  activate: (docType, paper, renderer, version) =>
    request(`${base(docType, paper, renderer)}/activate`, {
      method: "POST",
      body: JSON.stringify({ version }),
    }),
  reset: (docType, paper, renderer) =>
    request(`${base(docType, paper, renderer)}/reset`, { method: "POST" }),
  deleteDraft: (docType, paper, renderer, version = null) =>
    request(`${base(docType, paper, renderer)}/draft${version ? `?version=${version}` : ""}`, {
      method: "DELETE",
    }),
  /** PDF 试打样张：用当前草稿 body 返回 PDF Blob（假数据，不落账不占号）。 */
  sample: async (docType, paper, renderer, body) => {
    const res = await apiFetch(
      `/api/print-templates/sample/${encodeURIComponent(docType)}/${encodeURIComponent(paper)}/${encodeURIComponent(renderer)}`,
      { method: "POST", body: JSON.stringify({ body }) },
    );
    if (!res.ok) throw new Error((await readApiError(res)) || `HTTP ${res.status}`);
    return res.blob();
  },
};