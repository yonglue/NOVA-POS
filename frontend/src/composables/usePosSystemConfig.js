import { ref, computed } from "vue";
import { apiFetch } from "../utils/api";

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
      } else {
        console.error("【POS】拉取配置失败，状态码:", res.status);
      }
    } catch (e) {
      console.error("【POS】拉取配置异常:", e);
    }
  };

  return { systemConfig, isFiscalMode, fetchSystemSettings };
}
