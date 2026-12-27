// @ts-check
import { apiFetch } from "../utils/api"

/**
 * 备份与恢复接口的唯一入口。
 *
 * 返回原始 Response，由调用方决定错误提示（有的轮询要吞错重试，有的要弹 toast），
 * 这里只负责把路径和请求形状集中起来，避免散落在 2000 行的 Sistema 视图里。
 */
export const backupApi = {
  status: () => apiFetch("/api/backup/status"),
  list: () => apiFetch("/api/backup/list"),
  trigger: () => apiFetch("/api/backup/trigger", { method: "POST" }),
  restoreStatus: () => apiFetch("/api/backup/restore-status"),
  /** @param {File} file */
  uploadRestore: (file) => {
    const form = new FormData()
    form.append("file", file)
    return apiFetch("/api/backup/upload-restore", { method: "POST", body: form })
  },
  /** @param {string} filename */
  restore: (filename) =>
    apiFetch(`/api/backup/restore/${encodeURIComponent(filename)}`, { method: "POST" }),
}
