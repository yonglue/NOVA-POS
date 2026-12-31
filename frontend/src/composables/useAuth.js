// src/composables/useAuth.js
//
// 登录 / 登出 / 重置管理员密码 / 首次初始化系统。
// 登录态：手机/平板用 localStorage（杀后台仍保持），桌面用 sessionStorage（关窗即退）。

import { ref } from "vue";
import {
  apiFetch,
  readApiError,
  clearAuthStorage,
  getToken,
  setToken,
  authStorage,
  AUTH_CURRENT_USER_KEY,
  AUTH_EXPIRED_EVENT,
  AUTH_LOGGED_IN_KEY,
  AUTH_USERNAME_KEY,
  setAuthReadCacheCleaner,
} from "../utils/api";
import { clearMobileReadCache } from "../offline/db";
import { useI18n, t as translate, localize } from "./useI18n";

// 退出登录/会话失效时只清理只读快照与商品缓存；待同步回款队列保留在原账号库里。
setAuthReadCacheCleaner(() => clearMobileReadCache());

const EMPTY_USER = { username: "", role: "staff", permissions: [] };

function readStoredUser() {
  try {
    const stored = authStorage.getItem(AUTH_CURRENT_USER_KEY);
    if (stored) {
      const parsed = JSON.parse(stored);
      return {
        username: parsed.username || "",
        role: parsed.role || "staff",
        permissions: Array.isArray(parsed.permissions)
          ? parsed.permissions
          : [],
      };
    }
  } catch (e) {}
  return { ...EMPTY_USER };
}

const hadLoggedInFlag = authStorage.getItem(AUTH_LOGGED_IN_KEY) === "true";
const hasSession = hadLoggedInFlag && !!getToken();
if (!hasSession) {
  clearAuthStorage();
    sessionStorage.removeItem('tos_welcome_shown');
}

const isLoggedIn = ref(hasSession);
const currentAdminUser = ref(
  hasSession ? authStorage.getItem(AUTH_USERNAME_KEY) || "" : "",
);
const currentUserObj = ref(hasSession ? readStoredUser() : { ...EMPTY_USER });

const loginForm = ref({ username: "", password: "" });
const loginError = ref("");
const resetMessage = ref("");
const resetModalVisible = ref(false);
const resetPinInput = ref("");
const resetUsername = ref("admin");
const resetNewPassword = ref("");
const isSubmittingReset = ref(false);

const SESSION_REFRESH_MS = 60_000;
const SESSION_FOCUS_THROTTLE_MS = 10_000;
let sessionAutoRefreshStarted = false;
let lastSessionRefreshAt = 0;
let sessionRefreshInFlight = false;

const handleAuthExpired = () => {
  isLoggedIn.value = false;
  currentAdminUser.value = "";
  currentUserObj.value = { ...EMPTY_USER };
  loginError.value = translate("auth_ext.expired");
  loginForm.value.password = "";
};

if (typeof window !== "undefined") {
  window.addEventListener(AUTH_EXPIRED_EVENT, handleAuthExpired);
}

export function useAuth() {
  const { t } = useI18n();

  // ============================================================
  // 🌟 新增 1：检测系统是否已初始化
  // ============================================================
  const checkSetupStatus = async () => {
    try {
      const res = await apiFetch("/api/auth/setup-status");
      if (res.ok) {
        const data = await res.json();
        return !!data.setup_needed;
      }
    } catch (e) {
      console.error("检测初始化状态失败", e);
    }
    return false;
  };

  // ============================================================
  // 🌟 新增 2：首次初始化（创建超级管理员）
  // ============================================================
  const initializeSystem = async (username, password) => {
    try {
      return await apiFetch("/api/auth/setup", {
        method: "POST",
        body: JSON.stringify({ username, password }),
      });
    } catch (e) {
      return { ok: false, json: async () => ({ detail: t.value.auth_ext.networkError }) };
    }
  };

  // ============================================================
  // 登录
  // ============================================================
  const handleLogin = async () => {
    loginError.value = "";
    resetMessage.value = "";
    if (!loginForm.value.username || !loginForm.value.password) {
      loginError.value = t.value.auth_ext.enterCredentials;
      return;
    }
    try {
      const res = await apiFetch("/api/auth/login", {
        method: "POST",
        body: JSON.stringify(loginForm.value),
      });
      if (res.ok) {
        const data = await res.json();
        if (!data.access_token) {
          loginError.value = t.value.auth_ext.missingToken;
          return;
        }

        const userData = {
          username: data.username,
          role: data.role || "staff",
          permissions: data.permissions || [],
        };

        setToken(data.access_token);
        authStorage.setItem(AUTH_LOGGED_IN_KEY, "true");
        authStorage.setItem(AUTH_USERNAME_KEY, data.username);
        authStorage.setItem(AUTH_CURRENT_USER_KEY, JSON.stringify(userData));

        currentAdminUser.value = data.username;
        currentUserObj.value = userData;
        isLoggedIn.value = true;
      } else {
        loginError.value = await readApiError(res);
      }
    } catch (e) {
      loginError.value = t.value.auth_ext.serverFailed;
    }
  };

  const handleLogout = () => {
    const token = getToken();
    if (token) {
      // 显式携带 token 发起无阻塞退出审计，避免立即清理本地存储造成竞态或断网卡住退出。
      void apiFetch("/api/auth/logout", {
        method: "POST",
        headers: { Authorization: `Bearer ${token}` },
        silent: true,
      }).catch(() => {});
    }
    isLoggedIn.value = false;
    currentAdminUser.value = "";
    currentUserObj.value = { ...EMPTY_USER };
    clearAuthStorage();
    sessionStorage.removeItem('tos_welcome_shown');
    loginForm.value.username = "";
    loginForm.value.password = "";
    loginError.value = "";
  };

  const validateSession = async () => {
    if (!isLoggedIn.value || !getToken()) {
      if (isLoggedIn.value) handleAuthExpired();
      return false;
    }
    try {
      // 后台会话刷新失败（例如离线打开 PWA）由离线状态条提示，不再弹全局红色网络错误。
      const res = await apiFetch("/api/auth/me", { silent: true });
      if (!res.ok) return false;
      const data = await res.json();
      const userData = {
        username: data.username,
        role: data.role || "staff",
        permissions: data.permissions || [],
      };
      currentAdminUser.value = userData.username;
      currentUserObj.value = userData;
      authStorage.setItem(AUTH_USERNAME_KEY, userData.username);
      authStorage.setItem(AUTH_CURRENT_USER_KEY, JSON.stringify(userData));
      return true;
    } catch (e) {
      return false;
    }
  };

  // 权限热刷新：管理员改完权限后，已登录端无需重登。
  // 触发点：窗口重新获得焦点、页面重新可见、网络恢复，以及 60 秒兜底轮询。
  if (typeof window !== "undefined" && !sessionAutoRefreshStarted) {
    sessionAutoRefreshStarted = true;
    const refreshSessionIfDue = async () => {
      if (!isLoggedIn.value || !getToken() || sessionRefreshInFlight) return;
      if (document.visibilityState === "hidden") return;
      const now = Date.now();
      if (now - lastSessionRefreshAt < SESSION_FOCUS_THROTTLE_MS) return;
      lastSessionRefreshAt = now;
      sessionRefreshInFlight = true;
      try {
        await validateSession();
      } finally {
        sessionRefreshInFlight = false;
      }
    };
    window.addEventListener("focus", refreshSessionIfDue);
    window.addEventListener("online", refreshSessionIfDue);
    document.addEventListener("visibilitychange", () => {
      if (document.visibilityState === "visible") refreshSessionIfDue();
    });
    window.setInterval(refreshSessionIfDue, SESSION_REFRESH_MS);
  }

  const openResetModal = () => {
    loginError.value = "";
    resetMessage.value = "";
    resetPinInput.value = "";
    resetUsername.value = "admin";
    resetNewPassword.value = "";
    resetModalVisible.value = true;
  };

  const submitResetPassword = async () => {
    loginError.value = "";
    resetMessage.value = "";

    if (!resetPinInput.value) {
      loginError.value = localize("Por favor ingrese el PIN de seguridad");
      return;
    }

    isSubmittingReset.value = true;
    try {
      const res = await apiFetch("/api/auth/reset-admin", {
        method: "POST",
        body: JSON.stringify({
          security_pin: resetPinInput.value,
          username: resetUsername.value.trim() || "admin",
          ...(resetNewPassword.value ? { new_password: resetNewPassword.value } : {}),
        }),
      });
      if (res.ok) {
        resetMessage.value = translate("resetSuccess");
        // 延迟 2 秒关闭 Modal，让用户看到绿色提示
        setTimeout(() => {
          resetModalVisible.value = false;
          resetMessage.value = "";
        }, 2000);
      } else {
        let errMsg = t.value.auth_ext.masterKeyWrong;
        try {
          errMsg = await readApiError(res);
        } catch (_) {}
        loginError.value = errMsg;
        // 不关闭 Modal，让用户看到错误并重试
      }
    } catch (e) {
      loginError.value = t.value.auth_ext.serverFailedRetry;
      // 不关闭 Modal
    } finally {
      isSubmittingReset.value = false;
    }
  };

  return {
    isLoggedIn,
    currentAdminUser,
    currentUserObj,
    loginForm,
    loginError,
    resetMessage,
    resetModalVisible,
    resetPinInput,
    resetUsername,
    resetNewPassword,
    isSubmittingReset,
    handleLogin,
    handleLogout,
    openResetModal,
    submitResetPassword,
    validateSession,
    // 🌟 暴露新增的两个方法
    checkSetupStatus,
    initializeSystem,
  };
}
