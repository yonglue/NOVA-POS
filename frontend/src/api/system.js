// @ts-check
import { apiFetch } from "../utils/api"

/** @typedef {import("./schema").components["schemas"]["SystemSettingsPayload"]} SystemSettingsPayload */

/** 系统信息与运维动作。 */
export const systemApi = {
  version: () => apiFetch("/api/system/version"),
  lanInfo: () => apiFetch("/api/system/lan-info"),
  /**
   * @param {string} oldPassword
   * @param {string} newPassword
   */
  changePassword: (oldPassword, newPassword) =>
    apiFetch("/api/auth/password", {
      method: "PUT",
      body: JSON.stringify({ old_password: oldPassword, new_password: newPassword }),
    }),
  cleanup: () => apiFetch("/api/settings/cleanup", { method: "POST" }),
  bcvAuto: () => apiFetch("/api/settings/bcv-rate/auto", { method: "POST" }),
  /** @param {number} [days] */
  bcvHistory: (days = 60) => apiFetch(`/api/settings/bcv-rate/history?days=${days}`),
  /** @param {number} [limit] */
  integrityCheck: (limit = 20) => apiFetch(`/api/system/integrity-check?limit=${limit}`),
  /**
   * @param {string} category
   * @param {{ skip?: number, limit?: number }} [options]
   */
  integrityCheckDetail: (category, { skip = 0, limit = 200 } = {}) =>
    apiFetch(
      `/api/system/integrity-check/details?category=${encodeURIComponent(category)}&skip=${skip}&limit=${limit}`,
    ),
}

/** 店铺配置（名称、RIF、Logo、汇率模式）。 */
export const settingsApi = {
  load: () => apiFetch("/api/settings"),
  /** @param {SystemSettingsPayload} settings */
  save: (settings) =>
    apiFetch("/api/settings", {
      method: "POST",
      body: JSON.stringify(settings),
    }),
  /** @param {File} file */
  uploadLogo: (file) => {
    const form = new FormData()
    form.append("file", file)
    return apiFetch("/api/settings/logo", { method: "POST", body: form })
  },
  removeLogo: () => apiFetch("/api/settings/logo", { method: "DELETE" }),
}
