// @ts-check
import { localize, localizeTemplate } from "../composables/useI18n";

/**
 * 解析后端存的 detail_params_json（JSON 字符串或对象）。
 * @param {unknown} raw
 * @returns {Record<string, unknown>}
 */
function parseParams(raw) {
  if (!raw) return {};
  if (typeof raw === "object") {
    return /** @type {Record<string, unknown>} */ (raw);
  }
  try {
    const parsed = JSON.parse(String(raw));
    return parsed && typeof parsed === "object" ? parsed : {};
  } catch {
    return {};
  }
}

/**
 * 渲染审计日志详情：后端存西语源模板 detail_template + 参数 detail_params_json，
 * 这里按当前界面语言查词库翻译模板；键名以 _i18n 结尾的参数值本身也是西语源文案，
 * 先走一次词库翻译。旧数据没有模板时回退到 details 文本。
 * @param {{ detail_template?: string | null, detail_params_json?: string | null, details?: string | null }} log
 * @returns {string}
 */
export function formatAuditDetail(log) {
  if (!log) return "";
  const template = log.detail_template;
  if (template) {
    const params = parseParams(log.detail_params_json);
    /** @type {Record<string, string>} */
    const resolved = {};
    for (const [key, value] of Object.entries(params)) {
      let text = value === null || value === undefined ? "" : String(value);
      if (key.endsWith("_i18n")) text = localize(text);
      resolved[key] = text;
    }
    return localizeTemplate(template, resolved);
  }
  const details = log.details;
  if (!details) return "";
  return String(details).replace(
    "Exportó informe de ganancias",
    localize("Exportó informe de ganancias"),
  );
}