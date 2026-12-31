import { ref, computed } from "vue";
import { apiFetch } from "../utils/api";
import { loadOfflineCache, saveOfflineCache } from "../offline/cache";

/** 收银台读取门店抬头/税控配置。 */
export function usePosSystemConfig() {
  const systemConfig = ref({
    company_name: "",
    rif: "",
    address: "",
  });
  const isFiscalMode = computed(() => Boolean(systemConfig.value.fiscal_mode_enabled));

  const fetchSystemSettings = async () => {
    try {
      const res = await apiFetch("/api/settings");
      if (res.ok) {
        const data = await res.json();
        systemConfig.value = { ...systemConfig.value, ...data };
        saveOfflineCache("system_settings", data);
        return;
      }
      console.error("【POS】拉取配置失败，状态码:", res.status);
    } catch (e) {
      console.error("【POS】拉取配置异常:", e);
    }
    // 离线兜底：用上次成功同步的门店配置（抬头/税率/税控开关），小票抬头不空白。
    const cached = loadOfflineCache("system_settings");
    if (cached && typeof cached === "object") {
      systemConfig.value = { ...systemConfig.value, ...cached };
    }
  };

  return { systemConfig, isFiscalMode, fetchSystemSettings };
}
