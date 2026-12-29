// @ts-check
// 离线快照缓存（localStorage，按账号+源站隔离）。
// 断网或门店服务器不可达时，收银台仍能拿到上次成功同步的商品/客户/汇率/分类规则，
// 恢复联网后由 useOfflineQueue.flush 补传离线订单。

import { getOfflineScope } from "./db";

const PREFIX = "novapos_offline_cache_v1";

const keyFor = (key) => `${PREFIX}:${getOfflineScope()}:${key}`;

/** 写入一份离线快照；存储不可用（隐私模式/配额满）时静默忽略。 */
export function saveOfflineCache(key, value) {
  try {
    if (typeof localStorage === "undefined") return false;
    localStorage.setItem(keyFor(key), JSON.stringify({ at: Date.now(), value }));
    return true;
  } catch (e) {
    return false;
  }
}

/** 读取离线快照；不存在或损坏返回 null。 */
export function loadOfflineCache(key) {
  try {
    if (typeof localStorage === "undefined") return null;
    const raw = localStorage.getItem(keyFor(key));
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    if (!parsed || !Object.prototype.hasOwnProperty.call(parsed, "value")) return null;
    return parsed.value;
  } catch (e) {
    return null;
  }
}

/** 快照写入时间（毫秒时间戳）；不存在返回 null。 */
export function getOfflineCacheAt(key) {
  try {
    if (typeof localStorage === "undefined") return null;
    const raw = localStorage.getItem(keyFor(key));
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    return parsed && typeof parsed.at === "number" ? parsed.at : null;
  } catch (e) {
    return null;
  }
}

/** 优先联网取 JSON 并写入快照；网络失败或非 2xx 时回退上次快照。 */
export async function fetchJsonWithCache(apiFetch, url, cacheKey) {
  try {
    const res = await apiFetch(url);
    if (res && res.ok) {
      const data = await res.json();
      saveOfflineCache(cacheKey, data);
      return data;
    }
  } catch (e) {
    // 离线/网络异常：走快照兜底
  }
  return loadOfflineCache(cacheKey);
}

/** 清除当前账号的快照前缀（供测试或账号清理使用）。 */
export function clearOfflineCache(keys = null) {
  try {
    if (typeof localStorage === "undefined") return;
    const prefix = `${PREFIX}:${getOfflineScope()}:`;
    if (keys && keys.length) {
      keys.forEach((k) => localStorage.removeItem(prefix + k));
      return;
    }
    const doomed = [];
    for (let i = 0; i < localStorage.length; i++) {
      const k = localStorage.key(i);
      if (k && k.startsWith(prefix)) doomed.push(k);
    }
    doomed.forEach((k) => localStorage.removeItem(k));
  } catch (e) {
    // ignore
  }
}