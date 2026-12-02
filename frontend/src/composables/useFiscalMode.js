// 税控模式开关：全局单例，避免每个组件重复请求 /api/settings。
import { ref } from "vue";
import { apiFetch } from "../utils/api";

const fiscalModeEnabled = ref(false);
const loaded = ref(false);
let inflight = null;

async function loadFiscalMode(force = false) {
  if (loaded.value && !force) return fiscalModeEnabled.value;
  if (inflight) return inflight;
  inflight = (async () => {
    try {
      const res = await apiFetch("/api/settings");
      if (res.ok) {
        const data = await res.json();
        fiscalModeEnabled.value = Boolean(data.fiscal_mode_enabled);
      }
    } catch (e) {
      // 保留上一次值；失败不阻断旧界面。
    } finally {
      loaded.value = true;
      inflight = null;
    }
    return fiscalModeEnabled.value;
  })();
  return inflight;
}

function setFiscalMode(value) {
  fiscalModeEnabled.value = Boolean(value);
  loaded.value = true;
}

export function useFiscalMode() {
  return { fiscalModeEnabled, loadFiscalMode, setFiscalMode };
}
