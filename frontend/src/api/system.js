import { apiFetch } from "../utils/api"

/** 系统信息与运维动作。 */
export const systemApi = {
  version: () => apiFetch("/api/system/version"),
  lanInfo: () => apiFetch("/api/system/lan-info"),
  changePassword: (oldPassword, newPassword) =>
    apiFetch("/api/auth/password", {
      method: "PUT",
      body: JSON.stringify({ old_password: oldPassword, new_password: newPassword }),
    }),
  cleanup: () => apiFetch("/api/settings/cleanup", { method: "POST" }),
  bcvAuto: () => apiFetch("/api/settings/bcv-rate/auto", { method: "POST" }),
  bcvHistory: (days = 60) => apiFetch(`/api/settings/bcv-rate/history?days=${days}`),
  integrityCheck: (limit = 20) => apiFetch(`/api/system/integrity-check?limit=${limit}`),
  integrityCheckDetail: (category, { skip = 0, limit = 200 } = {}) =>
    apiFetch(
      `/api/system/integrity-check/details?category=${encodeURIComponent(category)}&skip=${skip}&limit=${limit}`,
    ),
}

/** 店铺配置（名称、RIF、Logo、汇率模式）。 */
export const settingsApi = {
  load: () => apiFetch("/api/settings"),
  save: (settings) =>
    apiFetch("/api/settings", {
      method: "POST",
      body: JSON.stringify(settings),
    }),
  uploadLogo: (file) => {
    const form = new FormData()
    form.append("file", file)
    return apiFetch("/api/settings/logo", { method: "POST", body: form })
  },
  removeLogo: () => apiFetch("/api/settings/logo", { method: "DELETE" }),
}
