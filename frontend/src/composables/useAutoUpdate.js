// src/composables/useAutoUpdate.js
//
// 「Sistema → Actualizaciones」应用内自动更新：
//   POST /api/system/update-download  → 后端后台下载安装包并校验 SHA256
//   GET  /api/system/update-status    → phase: idle/downloading/verifying/ready/installing/error
//   POST /api/system/update-install   → 通过 SYSTEM 计划任务启动静默安装（服务会重启）
// 组件里只负责展示和确认；本 composable 只管请求 + 轮询下载进度。
import { computed, getCurrentInstance, onBeforeUnmount, ref } from "vue";
import { apiFetch } from "../utils/api";

const BUSY_PHASES = ["downloading", "verifying"];

export function useAutoUpdate({ pollIntervalMs = 1000 } = {}) {
  const status = ref(null);
  const loading = ref(false);
  const errorCode = ref("");
  const polling = ref(false);
  let pollTimer = null;

  const phase = computed(() => status.value?.phase || "idle");
  const percent = computed(() => {
    const n = Number(status.value?.percent || 0);
    return Number.isFinite(n) ? Math.max(0, Math.min(100, Math.round(n))) : 0;
  });
  const busy = computed(() => BUSY_PHASES.includes(phase.value));
  const supported = computed(() => Boolean(status.value?.supported));
  const pgPasswordSaved = computed(() => Boolean(status.value?.pg_password_saved));

  const stopPolling = () => {
    if (pollTimer) clearInterval(pollTimer);
    pollTimer = null;
    polling.value = false;
  };

  const fetchStatus = async () => {
    try {
      const res = await apiFetch("/api/system/update-status", { silent: true });
      if (!res || !res.ok) return null;
      const data = await res.json();
      status.value = data;
      return data;
    } catch (e) {
      return null;
    }
  };

  const readErrorCode = async (res) => {
    if (!res) return "unavailable";
    try {
      const data = await res.json();
      const detail = data?.detail;
      if (typeof detail === "string" && detail) return detail;
    } catch (e) {}
    return res.status === 403 ? "forbidden" : "unavailable";
  };

  const startPolling = () => {
    if (pollTimer) return;
    polling.value = true;
    pollTimer = setInterval(async () => {
      const data = await fetchStatus();
      if (!data || !BUSY_PHASES.includes(data.phase || "")) stopPolling();
    }, pollIntervalMs);
  };

  const startDownload = async () => {
    if (loading.value) return null;
    loading.value = true;
    errorCode.value = "";
    try {
      const res = await apiFetch("/api/system/update-download", {
        method: "POST",
        silent: true,
      });
      if (!res || !res.ok) {
        errorCode.value = await readErrorCode(res);
        return null;
      }
      const data = await res.json();
      status.value = data;
      if (BUSY_PHASES.includes(data?.phase || "")) startPolling();
      return data;
    } catch (e) {
      errorCode.value = "unavailable";
      return null;
    } finally {
      loading.value = false;
    }
  };

  const startInstall = async ({ postgresPassword = "" } = {}) => {
    if (loading.value) return null;
    loading.value = true;
    errorCode.value = "";
    try {
      const body = postgresPassword ? { postgres_password: postgresPassword } : {};
      const res = await apiFetch("/api/system/update-install", {
        method: "POST",
        silent: true,
        body: JSON.stringify(body),
      });
      if (!res || !res.ok) {
        errorCode.value = await readErrorCode(res);
        return null;
      }
      const data = await res.json();
      status.value = data;
      return data;
    } catch (e) {
      errorCode.value = "unavailable";
      return null;
    } finally {
      loading.value = false;
    }
  };

  // 允许在组件外（单元测试）调用而不触发 Vue 生命周期警告
  if (getCurrentInstance()) onBeforeUnmount(stopPolling);

  return {
    status,
    loading,
    errorCode,
    polling,
    phase,
    percent,
    busy,
    supported,
    pgPasswordSaved,
    fetchStatus,
    startPolling,
    stopPolling,
    startDownload,
    startInstall,
  };
}