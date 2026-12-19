// 收银管控模式：全局单例，极简（simple）/ 内控（strict）。
// 从公开的 /api/capabilities 读取（登录前即可拿到，避免首屏按 strict 闪烁）；
// 读取失败或未返回时回退 strict，保持旧的强开班/强绑定行为。
import { computed, ref } from "vue";
import { apiFetch } from "../utils/api";

const cashControlMode = ref("strict");
const loaded = ref(false);
let inflight = null;

function normalizeMode(value) {
  return String(value || "").trim().toLowerCase() === "simple"
    ? "simple"
    : "strict";
}

async function loadCashControlMode(force = false) {
  if (loaded.value && !force) return cashControlMode.value;
  if (inflight) return inflight;
  inflight = (async () => {
    try {
      const res = await apiFetch("/api/capabilities", { silent: true });
      if (res.ok) {
        const data = await res.json();
        cashControlMode.value = normalizeMode(data?.cash_control_mode);
      }
    } catch (e) {
      // 保留上一次值；失败不阻断旧界面，保持 strict。
    } finally {
      loaded.value = true;
      inflight = null;
    }
    return cashControlMode.value;
  })();
  return inflight;
}

function setCashControlMode(value) {
  cashControlMode.value = normalizeMode(value);
  loaded.value = true;
}

const isSimpleMode = computed(() => cashControlMode.value === "simple");
const isStrictMode = computed(() => cashControlMode.value === "strict");

export function useCashControlMode() {
  return {
    cashControlMode,
    isSimpleMode,
    isStrictMode,
    loadCashControlMode,
    setCashControlMode,
  };
}