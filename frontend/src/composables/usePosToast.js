import { ref } from "vue";

/** 收银台轻提示：3 秒自动消失，每次提示都清空扫码缓冲避免串码。 */
export function usePosToast({ resetScanBuffer }) {
  const toastMessage = ref("");
  const toastType = ref("success");
  let toastTimer = null;

  const showToast = (msg, type = "error") => {
    toastMessage.value = msg;
    toastType.value = type;
    if (toastTimer) clearTimeout(toastTimer);
    resetScanBuffer();
    toastTimer = setTimeout(() => {
      toastMessage.value = "";
    }, 3000);
  };

  const clearToastTimer = () => {
    if (toastTimer) {
      clearTimeout(toastTimer);
      toastTimer = null;
    }
  };

  return { toastMessage, toastType, showToast, clearToastTimer };
}
