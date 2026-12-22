// 客户账期与信用额度总开关：全局单例（默认开启 true）。
// 从公开的 /api/capabilities 读取；读取失败或未返回时回退 true，保持既有管控行为。
import { ref } from "vue";
import { apiFetch } from "../utils/api";

const clientCreditControlEnabled = ref(true);
const loaded = ref(false);
let inflight = null;

function normalizeEnabled(value) {
  if (value === undefined || value === null) return true;
  return Boolean(value);
}

async function loadClientCreditControl(force = false) {
  if (loaded.value && !force) return clientCreditControlEnabled.value;
  if (inflight) return inflight;
  inflight = (async () => {
    try {
      const res = await apiFetch("/api/capabilities", { silent: true });
      if (res.ok) {
        const data = await res.json();
        clientCreditControlEnabled.value = normalizeEnabled(
          data?.client_credit_control_enabled,
        );
      }
    } catch (e) {
      // 保留上一次值；失败不阻断旧界面。
    } finally {
      loaded.value = true;
      inflight = null;
    }
    return clientCreditControlEnabled.value;
  })();
  return inflight;
}

function setClientCreditControl(value) {
  clientCreditControlEnabled.value = normalizeEnabled(value);
  loaded.value = true;
}

export function useClientCreditControl() {
  return {
    clientCreditControlEnabled,
    loadClientCreditControl,
    setClientCreditControl,
  };
}
