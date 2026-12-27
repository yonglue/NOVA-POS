// @ts-check
// 全局版本号唯一来源：后端 /api/system/version（app/__init__.py 的 __version__）
// 登录页、POS 徽标等需要显示版本的地方统一从这里取，不要再写死数字。
import { ref } from "vue";
import { apiFetch } from "./api";

export const appVersion = ref("");
export const appBuildDate = ref("");
let pending = null;

export async function loadAppVersion(force = false) {
  if (!force && (appVersion.value || pending)) return pending;
  pending = (async () => {
    try {
      const res = await apiFetch("/api/system/version", { silent: true });
      if (!res || !res.ok) return;
      const data = await res.json();
      if (data.version) appVersion.value = data.version;
      if (data.build_date) appBuildDate.value = data.build_date;
    } catch (e) {
      // 网络异常时静默，页面自行降级显示
    } finally {
      pending = null;
    }
  })();
  return pending;
}
