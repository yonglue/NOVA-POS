// src/composables/useUpdateCheck.js
//
// 「Sistema → Actualizaciones」手动检查新版本：调用后端 /api/system/update-check，
// 后端去查 GitHub Release（或自定义源）；前端只负责展示「有/没有新版本/查不到」。
// 不自动下载、不自动安装。
import { ref, computed } from "vue";
import { apiFetch } from "../utils/api";

export function useUpdateCheck() {
  const checking = ref(false);
  const result = ref(null);

  const hasUpdate = computed(() => Boolean(result.value?.has_update));
  const failed = computed(() =>
    Boolean(
      !result.value ||
        result.value.error ||
        result.value.enabled === false,
    ),
  );

  const check = async ({ force = true } = {}) => {
    if (checking.value) return null;
    checking.value = true;
    try {
      const url = `/api/system/update-check${force ? "?force=true" : ""}`;
      const res = await apiFetch(url, { silent: true });
      if (!res || !res.ok) {
        result.value = null;
        return null;
      }
      const data = await res.json();
      result.value = data;
      return data;
    } catch (e) {
      result.value = null;
      return null;
    } finally {
      checking.value = false;
    }
  };

  const reset = () => {
    result.value = null;
  };

  return { checking, result, hasUpdate, failed, check, reset };
}