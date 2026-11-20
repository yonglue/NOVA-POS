// src/composables/useNotifications.js
//
// 全局轻提示（Toast）。模块级单例：任何组件调用 useNotifications()
// 拿到的都是同一份提示状态。
//
// 约定：成功 2 秒自动消失；错误至少留 6 秒，保证用户能看清字段名。

import { ref } from "vue";

const ERROR_KEYWORDS = [

  "拒绝",
  "不足",
  "失败",
  "错误",
  "异常",
  "500",
  "error",
  "denied",
  "denegado",
  "incorrect",
  "fail",
  "invalid",
  "existe",
  "obligatorio",
  "inválido",
  "required",
];

function looksLikeError(msg) {
  const text = typeof msg === "string" ? msg : "";
  const lowerText = text.toLowerCase();
  return ERROR_KEYWORDS.some((kw) => lowerText.includes(kw.toLowerCase()));
}

const toastMessage = ref("");
const toastType = ref("success");
let toastTimer = null;

const TOAST_DURATION = { success: 2000, error: 6000 };

export function useNotifications() {
  /**
   * 统一提示：成功 2 秒自动关闭；错误停留 6 秒（含 422 字段名，2 秒读不完）。
   * @param {string} msg
   * @param {"success"|"error"} [type] 不传则按关键词推断
   */
  const showToast = (msg, type) => {
    const text = typeof msg === "string" ? msg : String(msg ?? "");
    const finalType = type || (looksLikeError(text) ? "error" : "success");
    toastMessage.value = text;
    toastType.value = finalType;
    if (toastTimer) clearTimeout(toastTimer);
    toastTimer = setTimeout(() => {
      toastMessage.value = "";
    }, TOAST_DURATION[finalType] ?? 2000);
  };

  return {
    toastMessage,
    toastType,
    showToast,
  };
}
