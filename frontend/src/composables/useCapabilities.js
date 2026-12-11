// 云端镜像的运行时能力。只认服务端下发的 /api/capabilities，
// 不用构建时开关，避免本地包和云端包行为漂移。
import { computed, ref } from "vue";
import { apiFetch } from "../utils/api";

const EMPTY = {
  mode: "local",
  readonly: false,
  data_as_of: null,
  stale: false,
  stale_after_minutes: 120,
  can_export: true,
  version: "",
};

const capabilities = ref({ ...EMPTY });
const loading = ref(false);
const lastError = ref("");
let started = false;
let inFlight = null;
let timer = null;

const fetchCapabilities = async (force = false) => {
  if (inFlight && !force) return inFlight;
  loading.value = true;
  inFlight = (async () => {
    try {
      const res = await apiFetch("/api/capabilities", { silent: true });
      if (!res.ok) {
        lastError.value = `HTTP ${res.status}`;
        return capabilities.value;
      }
      const data = await res.json();
      capabilities.value = { ...EMPTY, ...data, readonly: Boolean(data.readonly) };
      lastError.value = "";
      return capabilities.value;
    } catch (error) {
      lastError.value = error?.message || "capabilities unavailable";
      return capabilities.value;
    } finally {
      loading.value = false;
      inFlight = null;
    }
  })();
  return inFlight;
};

const ensureStarted = () => {
  if (started || typeof window === "undefined") return;
  started = true;
  fetchCapabilities();
  timer = window.setInterval(() => fetchCapabilities(true), 5 * 60 * 1000);
  window.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "visible") fetchCapabilities(true);
  });
};

export function useCapabilities() {
  ensureStarted();
  return {
    capabilities,
    loading,
    lastError,
    readonly: computed(() => Boolean(capabilities.value.readonly)),
    dataAsOf: computed(() => capabilities.value.data_as_of),
    stale: computed(() => Boolean(capabilities.value.stale)),
    canExport: computed(() => Boolean(capabilities.value.can_export)),
    fetchCapabilities,
    stop() {
      if (timer) window.clearInterval(timer);
      timer = null;
      started = false;
    },
  };
}
