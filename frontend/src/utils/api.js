// @ts-check
import { localize, t } from "../composables/useI18n";
import { isMobileLayout } from "./layout";
// src/utils/api.js
//
// 统一请求层：
//  * 后端地址由 .env 的 VITE_API_BASE 控制，组件里不再硬编码 localhost:8000
//  * 登录后自动携带 Authorization: Bearer <token>
//  * 401 不再“一票否决”直接清 Token：先调用 /api/auth/me 复核，
//    只有确认 Token 失效才清理登录态并通知 UI 回到登录页。
import { getLanguage } from "../composables/useI18n.js";
import { formatMoney, parseMoneyInput } from "./money";

export const API_BASE = import.meta.env.VITE_API_BASE ?? "";

/** 相对路径拼成完整地址；已是 http(s) 绝对地址则原样返回 */
export const apiUrl = (url) =>
  url?.startsWith("http") ? url : `${API_BASE}${url}`;

// 登录页、请求层、员工/用户缓存必须共用同一套键名
export const AUTH_TOKEN_KEY = "tostiyk_token";

// 终端号：一台收银机 = 一个钱箱抽屉。
// 后端跑在门店服务器上，无法从请求推断是哪台机器，所以由前端生成一次、
// 存在 localStorage，之后每个请求都带上，钱箱按「终端 + 收银员」隔离。
export const TERMINAL_ID_KEY = "novapos_terminal_id";
// 服务端签发的设备号 + 安装实例值（只在本机生成一次）。
// 设备号可以通过 URL 由桌面壳注入；安装实例值用于服务端指纹校验，
// 只改 URL 里的 device_id 不能冒充另一台机器。
export const DEVICE_ID_KEY = "novapos_device_id";
export const INSTALL_ID_KEY = "novapos_install_id";

const randomToken = (prefix = "") => {
  const rand =
    typeof crypto !== "undefined" && crypto.randomUUID
      ? crypto.randomUUID().replace(/-/g, "")
      : Math.random().toString(36).slice(2) + Date.now().toString(36);
  return `${prefix}${rand}`;
};

export const getInstallId = () => {
  try {
    // 桌面壳可以把 device.json 里的安装实例值通过 URL 注入，
    // 这样清浏览器缓存也不会变成一台新设备。
    const params = new URLSearchParams(window.location.search);
    const fromUrl = (params.get("install_id") || "").trim();
    if (fromUrl) {
      localStorage.setItem(INSTALL_ID_KEY, fromUrl);
      return fromUrl;
    }
    const saved = localStorage.getItem(INSTALL_ID_KEY);
    if (saved) return saved;
    const created = randomToken("inst-");
    localStorage.setItem(INSTALL_ID_KEY, created);
    return created;
  } catch (e) {
    return "inst-fallback";
  }
};

export const getTerminalOverride = () => {
  try {
    const params = new URLSearchParams(window.location.search);
    return !!(params.get("t") || "").trim() || !!(params.get("caja") || "").trim();
  } catch (e) {
    return false;
  }
};

export const getDeviceId = () => {
  try {
    const params = new URLSearchParams(window.location.search);
    const fromUrl = (params.get("device_id") || params.get("device") || "").trim();
    if (fromUrl) {
      localStorage.setItem(DEVICE_ID_KEY, fromUrl);
      return fromUrl;
    }
    return localStorage.getItem(DEVICE_ID_KEY) || "";
  } catch (e) {
    return "";
  }
};

const randomTerminalId = () => randomToken("caja-").slice(0, 15);

export const getTerminalId = () => {
  try {
    // 允许安装快捷方式用 ?t=caja1 固定终端号：换浏览器/清缓存/换访问地址
    // （localhost 与 LAN IP 是两个源）都不会漂移。审计 4.12 终端漂移修复。
    const fromUrl = (() => {
      try {
        const params = new URLSearchParams(window.location.search);
        return (params.get("t") || params.get("caja") || "").trim();
      } catch (e) {
        return "";
      }
    })();
    if (fromUrl) {
      if (localStorage.getItem(TERMINAL_ID_KEY) !== fromUrl) {
        localStorage.setItem(TERMINAL_ID_KEY, fromUrl);
      }
      return fromUrl;
    }
    const saved = localStorage.getItem(TERMINAL_ID_KEY);
    if (saved) return saved;
    const created = randomTerminalId();
    localStorage.setItem(TERMINAL_ID_KEY, created);
    return created;
  } catch (e) {
    return "caja-local";
  }
};
export const AUTH_LOGGED_IN_KEY = "tostiyk_logged_in";
export const AUTH_USERNAME_KEY = "tostiyk_username";
export const AUTH_CURRENT_USER_KEY = "tostiyk_current_user";

// 登录态存储：
// - 手机/平板：localStorage，杀掉 App 或锁屏后重新打开仍保持登录
// - 桌面：sessionStorage，保持原来的“关窗即退”
// 仍保留 localStorage 作为旧版本迁移兼容；桌面读写只认 sessionStorage。
export const AUTH_PERSIST_KEY = "tostiyk_mobile_persist";

const usePersistentAuthStorage = () => {
  if (typeof window === "undefined" || typeof navigator === "undefined") {
    return false;
  }
  const mobileUserAgent =
    /Android|iPhone|iPad|iPod|Mobile|HarmonyOS/i.test(navigator.userAgent);
  const coarsePointer = window.matchMedia?.("(pointer: coarse)").matches;
  return mobileUserAgent || (coarsePointer && isMobileLayout());
};

const persistentAuth = usePersistentAuthStorage();

export const authStorage =
  persistentAuth && typeof localStorage !== "undefined"
    ? localStorage
    : typeof sessionStorage !== "undefined"
      ? sessionStorage
      : localStorage;

// 升级到移动端持久登录时，清掉旧版本可能残留在 localStorage 的登录态。
// 只有本次新登录写入 AUTH_PERSIST_KEY 后，才允许从 localStorage 恢复。
if (persistentAuth && authStorage.getItem(AUTH_PERSIST_KEY) !== "true") {
  for (const key of [
    AUTH_TOKEN_KEY,
    AUTH_LOGGED_IN_KEY,
    AUTH_USERNAME_KEY,
    AUTH_CURRENT_USER_KEY,
  ]) {
    try {
      localStorage.removeItem(key);
    } catch (e) {}
  }
}

// 热更新/升级时，如果用户当前确实还登录着（sessionStorage 有完整会话），
// 平滑迁移到 localStorage，避免第一次打开新版本被强制退出。
if (persistentAuth && typeof sessionStorage !== "undefined") {
  const sessionToken = sessionStorage.getItem(AUTH_TOKEN_KEY);
  const sessionLoggedIn = sessionStorage.getItem(AUTH_LOGGED_IN_KEY) === "true";
  if (sessionToken && sessionLoggedIn && !authStorage.getItem(AUTH_TOKEN_KEY)) {
    for (const key of [
      AUTH_TOKEN_KEY,
      AUTH_LOGGED_IN_KEY,
      AUTH_USERNAME_KEY,
      AUTH_CURRENT_USER_KEY,
    ]) {
      const value = sessionStorage.getItem(key);
      if (value !== null) authStorage.setItem(key, value);
    }
    authStorage.setItem(AUTH_PERSIST_KEY, "true");
  }
}

/** 401 复核失败后广播；useAuth 监听后把 isLoggedIn 置 false，显示登录页 */
export const AUTH_EXPIRED_EVENT = "tostiyk:auth-expired";

const AUTH_PUBLIC_PATHS = ["/api/auth/login", "/api/auth/reset-admin"];

export const getToken = () => authStorage.getItem(AUTH_TOKEN_KEY) || "";

export const setToken = (token) => {
  if (token) {
    authStorage.setItem(AUTH_TOKEN_KEY, token);
    if (persistentAuth) authStorage.setItem(AUTH_PERSIST_KEY, "true");
  }
  // 清掉旧版本留在 localStorage 的 token，避免升级后又被旧登录态带进去。
  try {
    if (!persistentAuth) localStorage.removeItem(AUTH_TOKEN_KEY);
  } catch (e) {}
};

export const clearToken = () => {
  authStorage.removeItem(AUTH_TOKEN_KEY);
  if (persistentAuth) authStorage.removeItem(AUTH_PERSIST_KEY);
  try {
    localStorage.removeItem(AUTH_TOKEN_KEY);
  } catch (e) {}
};

/** 清空 Service Worker 中遗留的 API 缓存（旧版本可能缓存过成本/利润）。 */
export const clearApiCache = async () => {
  if (typeof caches === "undefined") return;
  try {
    const keys = await caches.keys();
    await Promise.all(
      keys
        .filter((key) => key.startsWith("tos-erp-api-"))
        .map((key) => caches.delete(key)),
    );
  } catch (e) {
    // 缓存清理失败不应阻断退出登录
  }
};

// 由应用层注入的“只读缓存”清理钩子（移动端快照/商品缓存），
// 用依赖注入避免 api.js 反向依赖 offline/db.js。
let _authReadCacheCleaner = null;
export const setAuthReadCacheCleaner = (fn) => {
  _authReadCacheCleaner = typeof fn === "function" ? fn : null;
};

/** 清理本地登录态；仅由“确认失效”或主动退出调用 */
export const clearAuthStorage = () => {
  // 必须在移除 current_user 之前触发：离线库按当前账号作用域命名。
  const hadSession =
    !!getToken() ||
    authStorage.getItem(AUTH_LOGGED_IN_KEY) === "true" ||
    !!authStorage.getItem(AUTH_CURRENT_USER_KEY);
  if (hadSession && _authReadCacheCleaner) {
    try {
      const result = _authReadCacheCleaner();
      if (result && typeof result.catch === "function") void result.catch(() => {});
    } catch (e) {}
  }
  for (const key of [
    AUTH_TOKEN_KEY,
    AUTH_LOGGED_IN_KEY,
    AUTH_USERNAME_KEY,
    AUTH_CURRENT_USER_KEY,
    AUTH_PERSIST_KEY,
  ]) {
    authStorage.removeItem(key);
    try {
      localStorage.removeItem(key);
    } catch (e) {}
    try {
      sessionStorage.removeItem(key);
    } catch (e) {}
  }
  void clearApiCache();
};

const requestPath = (url) => {
  try {
    return new URL(url, window.location.origin).pathname;
  } catch (e) {
    return String(url || "").split("?")[0];
  }
};

const isAuthPublicPath = (url) => AUTH_PUBLIC_PATHS.includes(requestPath(url));

// 同一时刻的多个 401 只发一次 /api/auth/me 复核
let sessionCheckPromise = null;

const verifySessionToken = (tokenToCheck) => {
  if (!sessionCheckPromise) {
    sessionCheckPromise = fetch(apiUrl("/api/auth/me"), {
      method: "GET",
      headers: {
        Authorization: `Bearer ${tokenToCheck}`,
        "Accept-Language": getLanguage(),
      },
      cache: "no-store",
    })
      .then((res) => {
        if (res.ok) return true;
        if (res.status === 401) return false;
        return null; // 后端异常/404/网络问题：不据此踢人
      })
      .catch(() => null)
      .finally(() => {
        sessionCheckPromise = null;
      });
  }
  return sessionCheckPromise;
};

const notifyAuthExpired = () => {
  // 已经清理过（同一批并发 401 的后到者）就不再重复广播
  const hasSessionMarkers =
    !!getToken() || authStorage.getItem(AUTH_LOGGED_IN_KEY) === "true";
  if (!hasSessionMarkers) return;

  clearAuthStorage();
  if (typeof window !== "undefined") {
    window.dispatchEvent(new CustomEvent(AUTH_EXPIRED_EVENT));
  }
};

// 🌟 4.3.3：离线入队钩子（由 OfflineIndicator 在 mount 时注入）
// 用依赖注入而不用 import useOfflineQueue，避免循环依赖：
//   useOfflineQueue.flush → apiFetch → useOfflineQueue
let _offlineEnqueue = null;
export const setOfflineEnqueue = (fn) => {
  _offlineEnqueue = fn;
};

/**
 * @param {string} url
 * @param {RequestInit & { silent?: boolean, offline?: { queueOnFail?: boolean } | null, requestId?: string }} [options]
 */
const ACTIVE_STORE_KEY = "nova_active_store_id";

export const getActiveStoreSelection = () => {
  try {
    return (typeof localStorage !== "undefined" && localStorage.getItem(ACTIVE_STORE_KEY)) || "";
  } catch {
    return "";
  }
};

// 供 API 请求头使用：全部门店只读模式不携带具体门店。
export const getActiveStoreId = () => {
  const raw = getActiveStoreSelection();
  return raw === "ALL" ? "" : raw;
};

export const getActiveStoreHeader = getActiveStoreId;

export const setActiveStoreId = (storeId) => {
  try {
    if (typeof localStorage === "undefined") return;
    if (storeId === null || storeId === undefined || storeId === "") {
      localStorage.removeItem(ACTIVE_STORE_KEY);
    } else {
      localStorage.setItem(ACTIVE_STORE_KEY, String(storeId));
    }
  } catch {
    /* ignore */
  }
};

/**
 * @param {string} url
 * @param {RequestInit & { silent?: boolean, offline?: any, requestId?: string }} [options]
 */
export const apiFetch = async (url, options = {}) => {
  const token = getToken();
  // 不修改调用方传入的 options（复用的配置对象不会因 silent/offline/requestId 被删掉）
  const { silent: silentOpt, offline: offlineOpt, requestId, ...fetchOptions } = options;

  // 新增：支持 silent 模式，例如后台轮询、心跳请求不需要全局弹窗
  const silent = silentOpt || false;
  const offline = offlineOpt || null;

  // FormData 必须让浏览器自动带 multipart boundary，不能手动指定 Content-Type
  const isFormData =
    typeof FormData !== "undefined" && fetchOptions.body instanceof FormData;

  const headers = {
    ...(isFormData ? {} : { "Content-Type": "application/json" }),
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    // 自动注入当前语言（后端 detail 按此选择三语文本）
    "Accept-Language": getLanguage(),
    // 钱箱按终端隔离：告诉后端这台机器是哪台收银机
    "X-Terminal-Id": getTerminalId(),
    // 多店多仓：当前操作门店（id 或 code）；收银终端绑定门店时后端优先用终端门店
    "X-Store-Id": getActiveStoreId(),
    // 只有 URL 显式带 ?t= 才算“临时覆盖”；localStorage 里的旧终端号
    // 不能覆盖设备绑定，否则绑定到 caja1 的机器会被随机号带走。
    "X-Terminal-Override": getTerminalOverride() ? "1" : "",
    // 设备身份：设备号由服务端签发，安装实例值用于指纹校验。
    // 移动端只读壳不参与收银机设备绑定，否则 /api/pos/* 会被
    // DEVICE_NOT_BOUND 拦截，导致首页/流水/客户账单加载失败。
    ...(isMobileLayout()
      ? {}
      : {
          "X-Device-Id": getDeviceId(),
          "X-Install-Id": getInstallId(),
        }),
    ...(fetchOptions.headers || {}),
  };

  // 新增：自动生成并注入 X-Request-Id（防重复提交幂等）
  if (requestId) headers["X-Request-Id"] = requestId;
  if (!headers["X-Request-Id"]) {
    headers["X-Request-Id"] =
      typeof crypto !== "undefined" && crypto.randomUUID
        ? crypto.randomUUID()
        : Date.now().toString(36) + Math.random().toString(36).substring(2);
  }

  let response;
  try {
    response = await fetch(apiUrl(url), {
      ...fetchOptions,
      headers,
    });
  } catch (error) {
    // 🌟 4.3.3：显式要求离线入队 + 网络失败 → 入队 + 返回合成 202
    if (offline && offline.queueOnFail && _offlineEnqueue) {
      try {
        let payload = {};
        try {
          payload =
            typeof fetchOptions.body === "string" ? JSON.parse(fetchOptions.body) : {};
        } catch (_) {
          payload = {};
        }
        const queued = await _offlineEnqueue({
          ...payload,
          _url: url,
          _method: fetchOptions.method || "GET",
        });
        return new Response(
          JSON.stringify({
            status: "QUEUED",
            local_id: queued.local_id,
            request_id: queued.request_id,
            order_no: `LOCAL-${String(queued.local_id).slice(0, 8)}`,
          }),
          { status: 202, headers: { "Content-Type": "application/json" } },
        );
      } catch (enqErr) {
        // 入队本身失败：放行到下面的原始错误处理
      }
    }
    // 新增：网络断开或跨域失败
    if (!silent && !(offline && offline.queueOnFail)) {
      window.dispatchEvent(
        new CustomEvent("api:global-error", {
          detail: { message: t("common_ext.networkError"), status: 0 },
        }),
      );
    }
    throw error; // 必须抛出，因为根本没有 response 对象
  }

  // 登录/重置接口的 401 属于“凭证错误”，不能影响现有登录态
  // 403：权限不足才弹“权限不足”。设备未绑定（DEVICE_*）由 DeviceSetupGate 接管，
  // 这里再弹一条红色提示只会把“去分配收银台”淹没掉。
  if (response.status === 403) {
    let deviceCode = "";
    try {
      const detail = (await response.clone().json())?.detail;
      const code = typeof detail === "object" ? detail?.code : "";
      if (typeof code === "string" && code.startsWith("DEVICE_")) deviceCode = code;
    } catch (_) {
      // 非 JSON 响应按普通 403 处理
    }
    if (!silent && !deviceCode) {
      window.dispatchEvent(
        new CustomEvent("auth:forbidden", {
          detail: { url, message: t("common_ext.permissionDenied") },
        }),
      );
    }
  }

  // License 到期：后端统一返回 423。广播给全局 License 状态条处理。
  if (response.status === 423 && !isAuthPublicPath(url)) {
    let message = t("common_ext.licenseReadOnly");
    try {
      const data = await response.clone().json();
      if (data?.message) message = data.message;
    } catch {
      // 后端没有 JSON body 时用本地兜底文案
    }
    window.dispatchEvent(
      new CustomEvent("license:read-only", {
        detail: { url, message },
      }),
    );
  }

  if (response.status === 401 && !isAuthPublicPath(url)) {
    if (!token) {
      if (authStorage.getItem(AUTH_LOGGED_IN_KEY) === "true") {
        notifyAuthExpired();
      }
    } else {
      const valid = await verifySessionToken(token);
      if (valid === false && getToken() === token) {
        notifyAuthExpired();
      }
    }
  }


  // 拦截 422 报错，强制打印细节
  if (response.status === 422) {
    try {
      const clone = response.clone();
      const errData = await clone.json();
      console.error("🚨 422 详细校验报错:", errData.detail || errData);
    } catch (e) {}
  }

  return response;
};

/**
 * 把后端的错误体转成一句人能读的话。
 * FastAPI 的 422 是 { detail: [ { loc, msg, type } ] }，400 是 { detail: "..." }。
 * 之前组件里直接 String(err.detail) 会把数组渲染成 "[object Object]"。
 */
// 后端文案里的金额是 Python 直出的 "$600.00"（美式），与界面 es-VE 的
// "$600,00" 不一致；另外部分文案带 ⚠️/❌ 前缀，和全站提示风格不统一。
// 统一在错误文案出口做一次归一：去前缀符号、金额按当前语言重排。
const LEADING_SYMBOLS = /^[\s\u26A0\u274C\u2705\u2757\u{1F300}-\u{1FAFF}\uFE0F]+/u;
// 必须以数字收尾，避免把句末的逗号一起吞掉（"$600.00, este pedido"）
const AMOUNT_TOKEN = /\$\s?(-?\d[\d.,]*\d|-?\d)/g;

export function normalizeMessageText(text) {
  if (typeof text !== "string" || !text) return text;
  // 只压缩空格/制表，保留后端有意给出的换行（"标题\n明细" 两段式提示）
  const stripped = text
    .replace(LEADING_SYMBOLS, "")
    .replace(/[ \t]{2,}/g, " ")
    .replace(/[ \t]+\n/g, "\n")
    .trim();
  return stripped.replace(AMOUNT_TOKEN, (_m, raw) => {
    const value = parseMoneyInput(raw);
    return formatMoney(String(raw).trim().startsWith("-") ? -value : value);
  });
}

export function formatApiError(payload, status = 0) {
  const detail =
    payload && typeof payload === "object" && "detail" in payload
      ? payload.detail
      : payload;

  if (Array.isArray(detail)) {
    const lines = detail.map((item) => {
      const loc = Array.isArray(item && item.loc)
        ? item.loc.filter(
            (k) => !["body", "query", "path", "header"].includes(k),
          )
        : [];
      const field = loc.join(".");
      const msg = (item && (item.msg || item.message)) || localize("valor inválido");
      return field ? field + ": " + msg : msg;
    });
    return lines.filter(Boolean).join("；") || "HTTP " + status;
  }
  if (typeof detail === "string") return detail ? normalizeMessageText(detail) : "HTTP " + status;
  if (detail && typeof detail === "object") {
    return normalizeMessageText(detail.message || detail.error) || JSON.stringify(detail);
  }
  return "HTTP " + status;
}

/** 读取失败响应；响应体不是 JSON（网关 502 返回 HTML 等）也不抛错 */
export async function readApiError(res) {
  let payload = null;
  try {
    payload = await res.json();
  } catch (e) {
    payload = null;
  }
  return formatApiError(payload, res.status);
}

