// 设备身份：首次登录后向服务端注册本机，拿到 device_id 后所有请求自动携带。
// 这里只负责“注册/展示状态”，真正的终端绑定由管理员在 Configuración > Dispositivos 完成。
import { computed, ref } from "vue";
import {
  apiFetch,
  getDeviceId,
  getInstallId,
  readApiError,
  DEVICE_ID_KEY,
} from "../utils/api";

const deviceId = ref(getDeviceId());
const status = ref("");
const registerCode = ref("");
const hostname = ref("");
const alias = ref("");
const recoveryCode = ref("");
const recoveryRequestedAt = ref("");
const recoveryRequestedBy = ref("");
const error = ref("");
const lastCheckedAt = ref(0);
let inflight = null;

const browserOs = () => {
  try {
    const ua = navigator.userAgent || "";
    if (/Windows/i.test(ua)) return "Windows";
    if (/Mac OS X|Macintosh/i.test(ua)) return "macOS";
    if (/Android/i.test(ua)) return "Android";
    if (/iPhone|iPad|iPod/i.test(ua)) return "iOS";
    if (/Linux/i.test(ua)) return "Linux";
    return navigator.platform || "Navegador";
  } catch (e) {
    return "Navegador";
  }
};

const browserName = () => {
  try {
    const ua = navigator.userAgent || "";
    if (/Edg\//i.test(ua)) return "Edge";
    if (/Chrome\//i.test(ua)) return "Chrome";
    if (/Firefox\//i.test(ua)) return "Firefox";
    if (/Safari\//i.test(ua)) return "Safari";
    return "Navegador";
  } catch (e) {
    return "Navegador";
  }
};

export function useDeviceIdentity() {
  const devicePending = computed(
    () => !!status.value && status.value !== "BOUND",
  );
  const deviceBound = computed(() => status.value === "BOUND");
  const displayName = computed(
    () => alias.value || hostname.value || deviceId.value,
  );

  const ensureDevice = async ({ force = false } = {}) => {
    if (inflight) return inflight;
    if (!force && status.value && Date.now() - lastCheckedAt.value < 60_000) {
      return { device_id: deviceId.value, status: status.value, register_code: registerCode.value };
    }
    inflight = (async () => {
      error.value = "";
      try {
        const res = await apiFetch("/api/pos/device/enroll", {
          method: "POST",
          body: JSON.stringify({
            install_id: getInstallId(),
            hostname: `${browserOs()} · ${browserName()}`,
            os_name: browserOs(),
            app_version: "web",
          }),
        });
        if (!res.ok) {
          error.value = await readApiError(res);
          return null;
        }
        const data = await res.json();
        if (data.device_id) {
          deviceId.value = data.device_id;
          try {
            localStorage.setItem(DEVICE_ID_KEY, data.device_id);
          } catch (e) {}
        }
        status.value = data.status || "";
        registerCode.value = data.register_code || "";
        hostname.value = data.hostname || "";
        alias.value = data.alias || "";
        recoveryCode.value = data.recovery_code || "";
        recoveryRequestedAt.value = data.recovery_requested_at || "";
        recoveryRequestedBy.value = data.recovery_requested_by || "";
        lastCheckedAt.value = Date.now();
        return data;
      } catch (e) {
        error.value = "No se pudo registrar este equipo";
        return null;
      } finally {
        inflight = null;
      }
    })();
    return inflight;
  };

  return {
    deviceId,
    status,
    registerCode,
    hostname,
    alias,
    displayName,
    recoveryCode,
    recoveryRequestedAt,
    recoveryRequestedBy,
    error,
    devicePending,
    deviceBound,
    ensureDevice,
  };
}
