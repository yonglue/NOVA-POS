/**
 * 移动端离线能力：
 * - 读：GET 请求成功时按账号写入 IndexedDB 快照；断网/超时/5xx 时回退到最近一次快照。
 * - 写：回款提交遇到网络异常时进入本地队列；使用同一个 request_id 自动补传，
 *   后端按 request_id 幂等，避免“请求已落库但响应丢失”造成重复收款。
 * - 不缓存 4xx 响应，也不把 API 响应交给 Service Worker 缓存，避免跨账号数据泄露。
 */
import { computed, reactive } from "vue";
import { apiFetch, getActiveStoreSelection, readApiError } from "../utils/api";
import { localize } from "../composables/useI18n";
import { notifyClientsChanged } from "../composables/useClientsSync";
import {
  putMeta,
  getMeta,
  putMobileSnapshot,
  getMobileSnapshot,
  putMobilePayment,
  getAllMobilePayments,
  deleteMobilePayment,
  getOfflineScope,
} from "../offline/db";

export const MOBILE_QUEUE_CHANGED_EVENT = "mobile-offline-queue-changed";
export const MOBILE_PAYMENT_SYNCED_EVENT = "mobile-offline-payment-synced";

const MOBILE_PAYMENT_ENDPOINT = "/api/mobile/payments";
const LAST_SYNC_META_KEY = "mobile_last_sync_at";

export const mobileOfflineState = reactive({
  browserOnline: typeof navigator === "undefined" ? true : navigator.onLine !== false,
  // 最近一次读取接口没有拿到有效响应（超时/断网/5xx）并已回退快照。
  // 只表示“数据可能陈旧”，不用于判断设备是否在线或禁用写操作。
  networkDown: false,
  syncing: false,
  pendingCount: 0,
  failedCount: 0,
  lastSyncAt: "",
});

/** 设备级在线状态：只跟随浏览器网络事件，不因单次慢请求变 false。 */
export const isMobileOnline = computed(() => mobileOfflineState.browserOnline);

/** 当前展示的数据是否来自缓存/可能过期（设备离线，或最近一次读取回退快照）。 */
export const isMobileDataStale = computed(
  () => !mobileOfflineState.browserOnline || mobileOfflineState.networkDown,
);

let initialized = false;
let lastOnlineHandler = null;
let lastOfflineHandler = null;
let lastVisibilityHandler = null;

function dispatchWindowEvent(name, detail) {
  if (typeof window === "undefined") return;
  window.dispatchEvent(new CustomEvent(name, { detail }));
}

// 记录最近一次发生“回退快照”的接口路径（去掉 query，避免搜索词变化残留）。
// 其他接口成功不能清除它，否则并行请求成功会把刚出现的“数据可能过期”提示冲掉；
// 只有同一接口重新请求成功、浏览器恢复在线或重新初始化时才清除。
const staleReadPaths = new Set();

function readPathOf(url) {
  return String(url || "").split("?")[0];
}

function markReadPathStale(url) {
  const path = readPathOf(url);
  if (path) staleReadPaths.add(path);
  mobileOfflineState.networkDown = true;
}

function markReadPathFresh(url) {
  // 测试或外部直接重置 networkDown=false 时，顺手清空旧路径。
  if (!mobileOfflineState.networkDown) staleReadPaths.clear();
  const path = readPathOf(url);
  if (path) staleReadPaths.delete(path);
  if (staleReadPaths.size === 0) mobileOfflineState.networkDown = false;
}

export function markMobileNetworkDown() {
  mobileOfflineState.networkDown = true;
}

export function markMobileNetworkUp() {
  staleReadPaths.clear();
  mobileOfflineState.networkDown = false;
}

let lastSyncPersistTimer = null;
function persistLastSyncDebounced(now) {
  if (lastSyncPersistTimer) return;
  lastSyncPersistTimer = setTimeout(() => {
    lastSyncPersistTimer = null;
    void putMeta(LAST_SYNC_META_KEY, mobileOfflineState.lastSyncAt || now).catch(() => {});
  }, 1500);
}

export function markMobileSyncedNow() {
  const now = new Date().toISOString();
  mobileOfflineState.lastSyncAt = now;
  persistLastSyncDebounced(now);
  return now;
}

/** 移动端只读接口统一入口：网络成功写快照，网络失败/超时读快照。 */
function activeStoreCacheScope() {
  try {
    return getActiveStoreSelection() || "default";
  } catch {
    return "default";
  }
}

function mobileCacheKey(url) {
  const raw = String(url || "").trim();
  return `${raw}::store=${activeStoreCacheScope()}`;
}

export async function fetchMobileCached(url, options = {}) {
  const { timeoutMs = 8000, signal, ...fetchOptions } = options;
  const key = mobileCacheKey(url);
  const controller = new AbortController();
  let timedOut = false;
  let abortedByCaller = false;
  const timer = setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, timeoutMs);
  const abortFromCaller = () => {
    abortedByCaller = true;
    controller.abort();
  };
  if (signal) {
    if (signal.aborted) abortFromCaller();
    else signal.addEventListener("abort", abortFromCaller, { once: true });
  }

  if (!mobileOfflineState.networkDown) staleReadPaths.clear();

  const fallbackSnapshot = async () => {
    const snapshot = await getMobileSnapshot(key).catch(() => null);
    if (!snapshot) return null;
    markReadPathStale(key);
    return {
      ok: true,
      data: snapshot.data,
      fromCache: true,
      cachedAt: snapshot.updated_at || "",
      status: 200,
    };
  };

  try {
    const res = await apiFetch(String(url || "").trim(), {
      ...fetchOptions,
      signal: controller.signal,
      silent: true,
    });
    if (!res.ok) {
      // 5xx 属于服务端临时异常：有快照时继续展示缓存数据，4xx 不缓存也不回退。
      if (res.status >= 500) {
        const fallback = await fallbackSnapshot();
        if (fallback) return { ...fallback, serverStatus: res.status };
      }
      return { ok: false, status: res.status, response: res };
    }
    const data = await res.json();
    const now = markMobileSyncedNow();
    markReadPathFresh(key);
    // 快照写入 IndexedDB 不阻塞界面更新：Safari 的 IDB 事务可能排队数百毫秒，
    // 若 await 再返回，切回页面会先卡在请求里，列表和数字迟迟不渲染。
    void putMobileSnapshot(key, data).catch(() => {});
    return { ok: true, data, fromCache: false, cachedAt: now, status: res.status };
  } catch (error) {
    if (abortedByCaller) throw error;
    const fallback = await fallbackSnapshot();
    if (fallback) return fallback;
    if (timedOut || error?.name === "AbortError" || error?.name === "TypeError") {
      mobileOfflineState.networkDown = true;
    }
    throw error;
  } finally {
    clearTimeout(timer);
    if (signal) signal.removeEventListener("abort", abortFromCaller);
  }
}

export async function getCachedMobileData(url) {
  const row = await getMobileSnapshot(mobileCacheKey(url)).catch(() => null);
  if (!row) return null;
  return { data: row.data, cachedAt: row.updated_at || "" };
}

export async function listPendingMobilePayments() {
  try {
    const items = await getAllMobilePayments();
    return (Array.isArray(items) ? items : []).sort((a, b) =>
      String(a.created_at || "").localeCompare(String(b.created_at || "")),
    );
  } catch (error) {
    return [];
  }
}

export async function refreshPendingMobileState() {
  const items = await listPendingMobilePayments();
  mobileOfflineState.pendingCount = items.length;
  mobileOfflineState.failedCount = items.filter((item) => item.sync_error).length;
  return items;
}

export async function queueMobilePayment(payload, { clientName = "" } = {}) {
  if (!payload?.request_id) throw new Error("request_id_required");
  const item = {
    request_id: payload.request_id,
    payload,
    client_name: clientName || "",
    created_at: new Date().toISOString(),
    sync_error: "",
  };
  await putMobilePayment(item);
  await refreshPendingMobileState();
  dispatchWindowEvent(MOBILE_QUEUE_CHANGED_EVENT, { requestId: item.request_id });
  return item;
}

export async function discardQueuedMobilePayment(requestId) {
  if (!requestId) return;
  await deleteMobilePayment(requestId);
  await refreshPendingMobileState();
  dispatchWindowEvent(MOBILE_QUEUE_CHANGED_EVENT, { requestId });
}

export async function getPendingMobilePaymentsForClient(clientId) {
  const items = await listPendingMobilePayments();
  return items.filter((item) => Number(item?.payload?.client_id) === Number(clientId));
}

export async function flushMobilePayments({ includeFailed = false } = {}) {
  if (mobileOfflineState.syncing) {
    return { synced: 0, failed: 0, skipped: true };
  }
  if (!mobileOfflineState.browserOnline) {
    return { synced: 0, failed: 0, offline: true };
  }
  const scope = getOfflineScope();
  const items = await listPendingMobilePayments();
  if (getOfflineScope() !== scope) {
    return { synced: 0, failed: 0, aborted: true };
  }
  const queue = includeFailed ? items : items.filter((item) => !item.sync_error);
  if (queue.length === 0) {
    await refreshPendingMobileState();
    return { synced: 0, failed: 0 };
  }

  mobileOfflineState.syncing = true;
  let synced = 0;
  let failed = 0;
  let stopped = false;
  try {
    for (const item of queue) {
      if (getOfflineScope() !== scope) {
        stopped = true;
        break;
      }
      if (!mobileOfflineState.browserOnline) break;
      try {
        const res = await apiFetch(MOBILE_PAYMENT_ENDPOINT, {
          method: "POST",
          body: JSON.stringify(item.payload),
          silent: true,
        });
        // 请求期间账号已切换：不要用新账号的库去删/改旧账号的回款记录。
        if (getOfflineScope() !== scope) {
          stopped = true;
          break;
        }
        if (res.ok) {
          await res.json().catch(() => null);
          if (getOfflineScope() !== scope) {
            stopped = true;
            break;
          }
          await deleteMobilePayment(item.request_id);
          synced += 1;
          continue;
        }
        if (res.status >= 500) {
          stopped = true;
          break;
        }
        const message = await readApiError(res).catch(() =>
          localize("No se pudo sincronizar el cobro."),
        );
        if (getOfflineScope() !== scope) {
          stopped = true;
          break;
        }
        await putMobilePayment({ ...item, sync_error: message || localize("No se pudo sincronizar el cobro.") });
        failed += 1;
      } catch (error) {
        mobileOfflineState.networkDown = true;
        stopped = true;
        break;
      }
    }
    if (synced > 0 && getOfflineScope() === scope) {
      markMobileSyncedNow();
      dispatchWindowEvent(MOBILE_PAYMENT_SYNCED_EVENT, { synced });
      notifyClientsChanged({ source: "mobile-offline-payment-sync" });
    }
  } finally {
    mobileOfflineState.syncing = false;
    await refreshPendingMobileState();
  }
  return { synced, failed, stopped };
}

export async function retryFailedMobilePayments() {
  const scope = getOfflineScope();
  const items = await listPendingMobilePayments();
  if (getOfflineScope() !== scope) {
    return { synced: 0, failed: 0, aborted: true };
  }
  const failedItems = items.filter((item) => item.sync_error);
  for (const item of failedItems) {
    if (getOfflineScope() !== scope) {
      return { synced: 0, failed: 0, aborted: true };
    }
    await putMobilePayment({ ...item, sync_error: "" });
  }
  if (getOfflineScope() !== scope) {
    return { synced: 0, failed: 0, aborted: true };
  }
  await refreshPendingMobileState();
  if (failedItems.length > 0) dispatchWindowEvent(MOBILE_QUEUE_CHANGED_EVENT, {});
  return flushMobilePayments({ includeFailed: true });
}

export function initMobileOffline() {
  if (initialized || typeof window === "undefined") return;
  initialized = true;
  mobileOfflineState.browserOnline = navigator.onLine !== false;
  lastOnlineHandler = () => {
    mobileOfflineState.browserOnline = true;
    markMobileNetworkUp();
    void flushMobilePayments().catch(() => {});
  };
  lastOfflineHandler = () => {
    mobileOfflineState.browserOnline = false;
  };
  lastVisibilityHandler = () => {
    if (document.visibilityState === "visible" && isMobileOnline.value) {
      void flushMobilePayments().catch(() => {});
    }
  };
  window.addEventListener("online", lastOnlineHandler);
  window.addEventListener("offline", lastOfflineHandler);
  document.addEventListener("visibilitychange", lastVisibilityHandler);

  void (async () => {
    const lastSync = await getMeta(LAST_SYNC_META_KEY).catch(() => "");
    if (typeof lastSync === "string" && lastSync) {
      mobileOfflineState.lastSyncAt = lastSync;
    }
    await refreshPendingMobileState();
    if (isMobileOnline.value) {
      void flushMobilePayments().catch(() => {});
    }
  })();
}

export function stopMobileOffline() {
  if (!initialized || typeof window === "undefined") return;
  initialized = false;
  if (lastOnlineHandler) window.removeEventListener("online", lastOnlineHandler);
  if (lastOfflineHandler) window.removeEventListener("offline", lastOfflineHandler);
  if (lastVisibilityHandler) document.removeEventListener("visibilitychange", lastVisibilityHandler);
  lastOnlineHandler = null;
  lastOfflineHandler = null;
  lastVisibilityHandler = null;
}