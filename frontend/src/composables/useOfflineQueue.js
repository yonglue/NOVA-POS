/**
 * 离线队列 composable。
 *
 * 4.3.1 阶段仅暴露 API，不自动挂载 online/offline 监听，不影响现有主流程。
 * 4.3.2 的 OfflineIndicator.vue 会在 onMounted 里调 init()，onUnmounted 里调 destroy()。
 */
import { ref } from "vue";
import {
  putOrder,
  getAllOrders,
  deleteOrder,
  putMeta,
  getMeta,
  getOfflineScope,
} from "../offline/db";
import { apiFetch, readApiError } from "../utils/api";
import { notifyInventoryChanged } from "./useInventorySync";
import { notifyClientsChanged } from "./useClientsSync";

function _newLocalId() {
  if (typeof crypto !== "undefined" && crypto.randomUUID) {
    return crypto.randomUUID();
  }
  return `local-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
}

/**
 * 模块级 enqueue：不依赖 composable 实例，可被 apiFetch 直接注入。
 * 与 useOfflineQueue().enqueue 逻辑一致，后者只是加了 refreshCount。
 */
export async function enqueueToOffline(payload) {
  const localId = payload.local_id || _newLocalId();
  const item = {
    ...payload,
    local_id: localId,
    request_id: payload.request_id || localId,
    enqueued_at: payload.enqueued_at || new Date().toISOString(),
  };
  await putOrder(item);
  return item;
}

export function useOfflineQueue() {
  const isOnline = ref(
    typeof navigator === "undefined" ? true : navigator.onLine,
  );
  const pendingCount = ref(0);
  const failedCount = ref(0);
  const syncing = ref(false);
  const lastSyncAt = ref(null);
  const lastError = ref("");

  let _onlineHandler = null;
  let _offlineHandler = null;
  let _retryTimer = null;

  async function refreshCount() {
    try {
      const scope = getOfflineScope();
      const orders = await getAllOrders();
      // 请求期间账号已切换：不要把上一个账号的数量写到当前 UI。
      if (getOfflineScope() !== scope) return;
      pendingCount.value = orders.length;
      failedCount.value = orders.filter((order) => order.sync_error).length;
      const last = await getMeta("last_sync_at");
      if (getOfflineScope() !== scope) return;
      if (last && !lastSyncAt.value) lastSyncAt.value = last;
    } catch (e) {
      // 无 IndexedDB 环境（如极端权限）静默失败
    }
  }

  async function clearFailedOrders() {
    const scope = getOfflineScope();
    const failedOrders = (await getAllOrders()).filter(
      (order) => order.sync_error,
    );
    // 账号已切换：不能替另一个账号删除失败单。
    if (getOfflineScope() !== scope) return 0;
    await Promise.all(
      failedOrders.map((order) => deleteOrder(order.local_id)),
    );
    lastError.value = "";
    await refreshCount();
    return failedOrders.length;
  }

  // 审计批次5 W4：4xx 失败单不再「永久跳过且只能删除」——
  // 收银员可显式重试（清掉错误标记后重新 flush），也可导出 JSON 追索。
  async function retryFailedOrders() {
    const scope = getOfflineScope();
    const orders = await getAllOrders();
    if (getOfflineScope() !== scope) return 0;
    const failed = orders.filter((order) => order.sync_error);
    await Promise.all(
      failed.map((order) =>
        putOrder({ ...order, sync_error: "" }).catch(() => {}),
      ),
    );
    await refreshCount();
    return failed.length;
  }

  function exportFailedOrders() {
    return getAllOrders().then(async (orders) => {
      const failed = orders.filter((order) => order.sync_error);
      if (!failed.length) return 0;
      const blob = new Blob([JSON.stringify(failed, null, 2)], {
        type: "application/json",
      });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "pedidos_fallidos_" + new Date().toISOString().slice(0, 10) + ".json";
      document.body.appendChild(a);
      a.click();
      setTimeout(() => {
        a.remove();
        URL.revokeObjectURL(url);
      }, 1000);
      return failed.length;
    });
  }

  async function enqueue(payload) {
    const item = await enqueueToOffline(payload);
    await refreshCount();
    return item;
  }

  async function flush() {
    if (syncing.value)
      return { attempted: 0, synced: 0, failed: 0, aborted: true };
    const scope = getOfflineScope();
    syncing.value = true;
    lastError.value = "";
    let attempted = 0,
      synced = 0,
      failed = 0,
      aborted = false;
    try {
      const all = await getAllOrders();
      // 队列读取完成前账号已切换：不要用新账号的 token 发送旧账号的队列。
      if (getOfflineScope() !== scope) {
        return { attempted: 0, synced: 0, failed: 0, aborted: true };
      }
      all.sort((a, b) =>
        String(a.enqueued_at || "").localeCompare(String(b.enqueued_at || "")),
      );
      for (const order of all) {
        if (getOfflineScope() !== scope) {
          aborted = true;
          lastError.value = "ACCOUNT_CHANGED";
          break;
        }
        if (order.sync_error) continue; // 🌟 跳过已标记失败的坏单
        attempted++;
        try {
          const res = await apiFetch("/api/pos/orders", {
            method: "POST",
            body: JSON.stringify(order),
          });
          // 请求期间账号切换：保留该单，等原账号回来再按同一 request_id 重放。
          if (getOfflineScope() !== scope) {
            aborted = true;
            lastError.value = "ACCOUNT_CHANGED";
            break;
          }
          if (res.ok) {
            await deleteOrder(order.local_id);
            synced++;
          } else if (res.status >= 400 && res.status < 500) {
            // 4xx：业务校验失败，禁止重试（否则每次都 4xx）
            failed++;
            const errMsg = await readApiError(res);
            
            // 给这个坏单打上错误标记
            order.sync_error = errMsg;
            if (typeof putOrder === "function") {
              await putOrder(order).catch(() => {});
            }
            
            lastError.value = `Order ${order.local_id || ''} error: ${errMsg}`;
            continue; // 🌟 核心修改：不中止，继续跑后面的正常单子！
          } else {
            // 5xx：服务端临时错误，中止本轮，下轮重试
            failed++;
            aborted = true;
            lastError.value = `HTTP ${res.status}`;
            break;
          }
        } catch (e) {
          // 网络错误，中止本轮
          failed++;
          aborted = true;
          lastError.value = String(e);
          break;
        }
      }
      if (synced > 0 && getOfflineScope() === scope) {
        lastSyncAt.value = new Date().toISOString();
        try {
          await putMeta("last_sync_at", lastSyncAt.value);
        } catch (e) {}
        notifyInventoryChanged({ source: "offline-order-sync" });
        notifyClientsChanged({ source: "offline-order-sync" });
      }
      return { attempted, synced, failed, aborted };
    } finally {
      syncing.value = false;
      await refreshCount();
    }
  }

  function init() {
    refreshCount().then(() => {
      // 启动/刷新页面时先把上次没传完的单补传掉（如浏览器崩溃后重开）。
      if (isOnline.value && pendingCount.value > 0) flush();
    });
    if (typeof window !== "undefined") {
      _onlineHandler = () => {
        isOnline.value = true;
        flush();
      };
      _offlineHandler = () => {
        isOnline.value = false;
      };
      window.addEventListener("online", _onlineHandler);
      window.addEventListener("offline", _offlineHandler);
      // 门店服务器断网时浏览器 navigator.onLine 往往仍为 true，不会触发 online 事件；
      // 每 30 秒兜底重试一次待补传队列，恢复后自动补传。
      if (!_retryTimer) {
        _retryTimer = window.setInterval(() => {
          if (!isOnline.value || syncing.value) return;
          if (pendingCount.value > 0) flush();
          else refreshCount();
        }, 30000);
      }
    }
  }

  function destroy() {
    if (typeof window !== "undefined") {
      if (_onlineHandler) window.removeEventListener("online", _onlineHandler);
      if (_offlineHandler)
        window.removeEventListener("offline", _offlineHandler);
      if (_retryTimer) {
        window.clearInterval(_retryTimer);
        _retryTimer = null;
      }
      _onlineHandler = null;
      _offlineHandler = null;
    }
  }

  return {
    isOnline,
    pendingCount,
    failedCount,
    syncing,
    lastSyncAt,
    lastError,
    enqueue,
    flush,
    refreshCount,
    clearFailedOrders,
    retryFailedOrders,
    exportFailedOrders,
    init,
    destroy,
  };
}
