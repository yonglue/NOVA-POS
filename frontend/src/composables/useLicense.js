// src/composables/useLicense.js
//
// License 运行态的前端唯一入口：
//  * 启动时读取 /api/license/status
//  * 全局共享 trial / expired / days_left / read_only
//  * 收到后端 423 时立即标记只读并弹提示
//  * 激活 License 后刷新状态

import { computed, ref } from "vue";
import { apiFetch, readApiError } from "../utils/api";

const status = ref(null);
const loading = ref(false);
const lastError = ref("");
const machineId = ref("");
const machineSources = ref([]);
const activationVisible = ref(false);
const readOnlyNoticeVisible = ref(false);
const readOnlyMessage = ref("");

let inFlight = null;
let listenerBound = false;
let noticeTimer = null;

const readOnly = computed(() => Boolean(status.value?.read_only));
const trial = computed(() => Boolean(status.value?.trial || status.value?.edition === "trial"));
const expired = computed(() => status.value?.status === "expired" || Boolean(status.value?.read_only && status.value?.status !== "dev"));
const daysLeft = computed(() => Number(status.value?.days_left || 0));

const isDev = computed(() => status.value?.status === "dev");

// 授权功能与数量上限（旧 License 无 features/limits 时后端按全功能、不限数量下发）
const features = computed(() => {
  const raw = status.value?.features;
  return Array.isArray(raw) ? raw : ["all"];
});
const limits = computed(() => {
  const raw = status.value?.limits;
  return raw && typeof raw === "object" ? raw : {};
});
const hasFeature = (code) => {
  if (!code) return true;
  const list = features.value;
  if (list.includes("all") || list.includes(code)) return true;
  // 状态尚未加载时不抢先隐藏入口，交由后端 403 最终裁决
  return !status.value;
};
const limitOf = (name) => {
  const value = limits.value?.[name];
  if (value === null || value === undefined || value === "") return null;
  const num = Number(value);
  return Number.isFinite(num) && num >= 0 ? num : null;
};

const shouldShowBanner = computed(() => {
  if (!status.value || isDev.value) return false;
  if (expired.value) return true;
  if (trial.value) return true;
  return daysLeft.value > 0 && daysLeft.value <= 14;
});

const syncReadOnlyClass = (value) => {
  if (typeof document === "undefined") return;
  document.documentElement.classList.toggle("license-read-only", Boolean(value));
};

const applyStatus = (data) => {
  if (!data || typeof data !== "object") return;
  status.value = {
    ...data,
    read_only: Boolean(data.read_only),
    trial: Boolean(data.trial || data.edition === "trial"),
  };
  syncReadOnlyClass(status.value.read_only);
};

const handleReadOnlyEvent = (event) => {
  if (status.value && status.value.status !== "dev") {
    status.value = { ...status.value, read_only: true, valid: false };
    syncReadOnlyClass(true);
  }
  readOnlyMessage.value =
    event?.detail?.message ||
    "La licencia venció. El sistema está en modo de solo lectura.";
  if (noticeTimer) clearTimeout(noticeTimer);
  noticeTimer = setTimeout(() => {
    readOnlyNoticeVisible.value = true;
  }, 120);
};

const installLicenseListener = () => {
  if (listenerBound || typeof window === "undefined") return;
  listenerBound = true;
  window.addEventListener("license:read-only", handleReadOnlyEvent);
};

const fetchLicenseStatus = async (force = false) => {
  if (inFlight && !force) return inFlight;
  loading.value = true;
  lastError.value = "";
  inFlight = (async () => {
    try {
      const res = await apiFetch("/api/license/status", { silent: true });
      if (!res.ok) {
        lastError.value = await readApiError(res);
        return null;
      }
      const data = await res.json();
      applyStatus(data);
      return data;
    } catch (error) {
      lastError.value = error?.message || "No se pudo consultar la licencia.";
      return null;
    } finally {
      loading.value = false;
      inFlight = null;
    }
  })();
  return inFlight;
};

const fetchMachineId = async () => {
  if (machineId.value) return machineId.value;
  try {
    const res = await apiFetch("/api/license/machine_id", { silent: true });
    if (!res.ok) return "";
    const data = await res.json();
    machineId.value = data.machine_id || "";
    machineSources.value = data.sources || [];
    return machineId.value;
  } catch {
    return "";
  }
};

const activate = async (document) => {
  const res = await apiFetch("/api/license/activate", {
    method: "POST",
    body: JSON.stringify(document),
  });
  if (!res.ok) {
    throw new Error(await readApiError(res));
  }
  const data = await res.json();
  applyStatus(data);
  readOnlyNoticeVisible.value = false;
  return data;
};

const openActivation = () => {
  activationVisible.value = true;
  fetchMachineId();
};

const openReadOnlyNotice = () => {
  readOnlyNoticeVisible.value = true;
};

const closeReadOnlyNotice = () => {
  readOnlyNoticeVisible.value = false;
};

installLicenseListener();

export function useLicense() {
  installLicenseListener();
  return {
    status,
    loading,
    lastError,
    machineId,
    machineSources,
    activationVisible,
    readOnlyNoticeVisible,
    readOnlyMessage,
    readOnly,
    trial,
    expired,
    daysLeft,
    isDev,
    features,
    limits,
    hasFeature,
    limitOf,
    shouldShowBanner,
    fetchLicenseStatus,
    fetchMachineId,
    activate,
    openActivation,
    openReadOnlyNotice,
    closeReadOnlyNotice,
  };
}
