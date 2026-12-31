/**
 * IndexedDB 封装（离线队列底层）。
 *
 * 设计：
 * - 不引第三方库（dexie 等），纯原生 API，减少依赖。
 * - 五个 store：
 *   * pending_orders: 离线开单队列（key: local_id）
 *   * cached_parts:  商品缓存（key: id）
 *   * meta:          杂项（key-value，key: key）
 *   * mobile_snapshots: 移动端只读数据快照（key: key，按账号隔离）
 *   * pending_mobile_payments: 移动端离线收款队列（key: request_id）
 * - 按登录账号隔离数据库：不同账号使用不同 DB 名，避免 A 的离线单在 B 登录后
 *   被 flush，或 B 看到 A 的商品缓存。账号切换时自动关闭旧连接。
 * - 单例连接：openDB() 首次打开后缓存 promise，避免重复 open。
 * - 所有写操作在独立事务里执行，失败向上抛。
 */
import { API_BASE, authStorage, AUTH_CURRENT_USER_KEY } from "../utils/api";

// 旧版本全局库名。升级后不再使用，首次打开离线库时自动删除。
export const LEGACY_DB_NAME = "tostiyk_offline";
export const DB_NAME = LEGACY_DB_NAME;
export const DB_NAME_PREFIX = "tos_erp_offline_v1";
export const DB_VERSION = 5; // v5: mobile_snapshots 增加 updated_at 索引，便于裁剪旧快照
export const STORE_ORDERS = "pending_orders";
export const STORE_PARTS = "cached_parts";
export const STORE_META = "meta";
export const STORE_MOBILE_SNAPSHOTS = "mobile_snapshots";
export const STORE_MOBILE_PAYMENTS = "pending_mobile_payments";

let _dbPromise = null;
let _dbKey = null;
let _legacyPurgeStarted = false;

/** 删除旧版全局库；数据可清空，避免旧队列/缓存长期残留。 */
export function purgeLegacyDB() {
  if (typeof indexedDB === "undefined") return Promise.resolve(false);
  return new Promise((resolve) => {
    try {
      const req = indexedDB.deleteDatabase(LEGACY_DB_NAME);
      req.onsuccess = () => resolve(true);
      req.onerror = () => resolve(false);
      // 其他标签页仍连着旧库：请求会保留，等旧连接关闭后继续删除。
      req.onblocked = () => resolve(false);
    } catch (e) {
      resolve(false);
    }
  });
}

function _purgeLegacyOnce() {
  if (_legacyPurgeStarted) return;
  _legacyPurgeStarted = true;
  void purgeLegacyDB();
}

function _migrateQueuedKeys(value) {
  if (Array.isArray(value)) return value.map(_migrateQueuedKeys);
  if (!value || typeof value !== "object" || value instanceof Date) return value;
  const out = {};
  for (const [k, v] of Object.entries(value)) {
    const nextKey = k === "oem" && !Object.prototype.hasOwnProperty.call(value, "code") ? "code" : k;
    out[nextKey] = _migrateQueuedKeys(v);
  }
  return out;
}

function _hashScope(value) {
  let h = 0x811c9dc5;
  for (let i = 0; i < value.length; i++) {
    h ^= value.charCodeAt(i);
    h = Math.imul(h, 0x01000193);
  }
  return (h >>> 0).toString(16).padStart(8, "0");
}

/**
 * 当前账号的离线作用域：源站 + API 基址 + 用户名。
 * 用户名来自登录后写入的 current_user，不依赖全局 token；角色权限变化不换库，
 * 避免同一账号升级角色后看不到自己的离线单。
 */
export function getOfflineScope() {
  let username = "";
  try {
    const raw = authStorage?.getItem?.(AUTH_CURRENT_USER_KEY);
    if (raw) {
      const user = JSON.parse(raw);
      username = String(user?.username || "").trim();
    }
  } catch (e) {}
  const origin =
    typeof window !== "undefined" && window.location
      ? window.location.origin
      : "no-origin";
  return `${origin}|${API_BASE}|${username}`;
}

export function getOfflineDBName() {
  return `${DB_NAME_PREFIX}_${_hashScope(getOfflineScope())}`;
}

export function openDB() {
  _purgeLegacyOnce();
  const dbName = getOfflineDBName();
  if (_dbKey !== dbName) {
    const previous = _dbPromise;
    _dbPromise = null;
    _dbKey = dbName;
    // 旧连接异步关闭；新账号使用独立库名，不会互相阻塞。
    if (previous) previous.then((db) => db.close()).catch(() => {});
  }
  if (_dbPromise) return _dbPromise;
  _dbPromise = new Promise((resolve, reject) => {
    const req = indexedDB.open(dbName, DB_VERSION);
    req.onupgradeneeded = (evt) => {
      const db = evt.target.result;
      if (!db.objectStoreNames.contains(STORE_ORDERS)) {
        db.createObjectStore(STORE_ORDERS, { keyPath: "local_id" });
      }
      // v2: 若存在 v1 的 cached_parts（keyPath='code'），删掉重建（keyPath='id'）
      // 数据是缓存，重建不影响业务（下次 fetch 会重新填充）
      if (db.objectStoreNames.contains(STORE_PARTS) && evt.oldVersion < 2) {
        db.deleteObjectStore(STORE_PARTS);
      }
      if (!db.objectStoreNames.contains(STORE_PARTS)) {
        db.createObjectStore(STORE_PARTS, { keyPath: "id" });
      }
      if (!db.objectStoreNames.contains(STORE_META)) {
        db.createObjectStore(STORE_META, { keyPath: "key" });
      }
      if (!db.objectStoreNames.contains(STORE_MOBILE_SNAPSHOTS)) {
        db.createObjectStore(STORE_MOBILE_SNAPSHOTS, { keyPath: "key" });
      }
      if (!db.objectStoreNames.contains(STORE_MOBILE_PAYMENTS)) {
        db.createObjectStore(STORE_MOBILE_PAYMENTS, { keyPath: "request_id" });
      }
      if (evt.oldVersion > 0 && evt.oldVersion < 4) {
        // v4: 商品字段改成 code / mayor2_price，旧缓存直接丢弃重建（只读缓存）。
        if (db.objectStoreNames.contains(STORE_PARTS)) {
          db.deleteObjectStore(STORE_PARTS);
        }
        db.createObjectStore(STORE_PARTS, { keyPath: "id" });
        if (db.objectStoreNames.contains(STORE_MOBILE_SNAPSHOTS)) {
          db.deleteObjectStore(STORE_MOBILE_SNAPSHOTS);
        }
        db.createObjectStore(STORE_MOBILE_SNAPSHOTS, { keyPath: "key" });
        // 待同步离线单不能丢：保留记录，只把其中的商品字段键改成新名称。
        const tx = req.transaction;
        if (tx && db.objectStoreNames.contains(STORE_ORDERS)) {
          const orders = tx.objectStore(STORE_ORDERS);
          const cursorReq = orders.openCursor();
          cursorReq.onsuccess = () => {
            const cursor = cursorReq.result;
            if (!cursor) return;
            const migrated = _migrateQueuedKeys(cursor.value);
            if (JSON.stringify(migrated) !== JSON.stringify(cursor.value)) {
              cursor.update(migrated);
            }
            cursor.continue();
          };
        }
      }
      // v5: 快照按 updated_at 建立索引（旧的 v4 库不会重建快照 store，需补建）。
      if (req.transaction && db.objectStoreNames.contains(STORE_MOBILE_SNAPSHOTS)) {
        const snapshots = req.transaction.objectStore(STORE_MOBILE_SNAPSHOTS);
        if (!snapshots.indexNames.contains("updated_at")) {
          snapshots.createIndex("updated_at", "updated_at", { unique: false });
        }
      }
    };
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => {
      if (_dbKey === dbName) {
        _dbPromise = null;
        _dbKey = null;
      }
      reject(req.error);
    };
    req.onblocked = () => {
      if (_dbKey === dbName) {
        _dbPromise = null;
        _dbKey = null;
      }
      reject(new Error("IndexedDB blocked"));
    };
  });
  return _dbPromise;
}

function _store(db, name, mode) {
  return db.transaction(name, mode).objectStore(name);
}

function _req(req) {
  return new Promise((res, rej) => {
    req.onsuccess = () => res(req.result);
    req.onerror = () => rej(req.error);
  });
}

// ═══════ pending_orders ═══════
export async function putOrder(order) {
  const db = await openDB();
  await _req(_store(db, STORE_ORDERS, "readwrite").put(order));
  return order.local_id;
}

export async function getAllOrders() {
  const db = await openDB();
  return await _req(_store(db, STORE_ORDERS, "readonly").getAll());
}

export async function deleteOrder(local_id) {
  const db = await openDB();
  await _req(_store(db, STORE_ORDERS, "readwrite").delete(local_id));
}

export async function getOrderCount() {
  const db = await openDB();
  return await _req(_store(db, STORE_ORDERS, "readonly").count());
}

export async function clearOrders() {
  const db = await openDB();
  await _req(_store(db, STORE_ORDERS, "readwrite").clear());
}

// ═══════ cached_parts ═══════
export async function putParts(items) {
  if (!Array.isArray(items) || items.length === 0) return;
  const db = await openDB();
  const tx = db.transaction(STORE_PARTS, "readwrite");
  const store = tx.objectStore(STORE_PARTS);
  await Promise.all(items.map((it) => _req(store.put(it))));
}

export async function getAllParts() {
  const db = await openDB();
  return await _req(_store(db, STORE_PARTS, "readonly").getAll());
}

export async function clearParts() {
  const db = await openDB();
  await _req(_store(db, STORE_PARTS, "readwrite").clear());
}

// ═══════ meta ═══════
export async function putMeta(key, value) {
  const db = await openDB();
  await _req(_store(db, STORE_META, "readwrite").put({ key, value }));
}

export async function getMeta(key) {
  const db = await openDB();
  const row = await _req(_store(db, STORE_META, "readonly").get(key));
  return row ? row.value : undefined;
}

// ═══════ mobile_snapshots ═══════
// 只读快照按 URL 累积（搜索词、客户详情 ID 都会生成 key），限制数量与过期时间，
// 避免 IndexedDB 无限增长；快照只是缓存，被裁掉后下次联网会重新写入。
export const MOBILE_SNAPSHOT_MAX_ENTRIES = 120;
export const MOBILE_SNAPSHOT_MAX_AGE_MS = 7 * 24 * 60 * 60 * 1000;
let snapshotWritesSincePrune = 0;

export async function pruneMobileSnapshots({
  maxEntries = MOBILE_SNAPSHOT_MAX_ENTRIES,
  maxAgeMs = MOBILE_SNAPSHOT_MAX_AGE_MS,
} = {}) {
  if (typeof indexedDB === "undefined" || typeof IDBKeyRange === "undefined") return 0;
  const db = await openDB();
  return await new Promise((resolve, reject) => {
    let removed = 0;
    const tx = db.transaction(STORE_MOBILE_SNAPSHOTS, "readwrite");
    const store = tx.objectStore(STORE_MOBILE_SNAPSHOTS);
    const index = store.index("updated_at");
    const cutoff = new Date(Date.now() - Math.max(0, maxAgeMs)).toISOString();
    const deleteOld = index.openCursor(IDBKeyRange.upperBound(cutoff));
    deleteOld.onsuccess = () => {
      const cursor = deleteOld.result;
      if (cursor) {
        removed += 1;
        cursor.delete();
        cursor.continue();
        return;
      }
      const countReq = store.count();
      countReq.onsuccess = () => {
        let extra = countReq.result - Math.max(0, maxEntries);
        if (extra <= 0) return;
        const deleteNewestOverflow = index.openCursor();
        deleteNewestOverflow.onsuccess = () => {
          const oldest = deleteNewestOverflow.result;
          if (!oldest || extra <= 0) return;
          removed += 1;
          extra -= 1;
          oldest.delete();
          if (extra > 0) oldest.continue();
        };
      };
    };
    tx.oncomplete = () => resolve(removed);
    tx.onerror = () => reject(tx.error || new Error("IndexedDB prune failed"));
    tx.onabort = () => reject(tx.error || new Error("IndexedDB prune aborted"));
  });
}

export async function putMobileSnapshot(key, data) {
  if (!key) return;
  const db = await openDB();
  const row = { key, data, updated_at: new Date().toISOString() };
  await _req(_store(db, STORE_MOBILE_SNAPSHOTS, "readwrite").put(row));
  snapshotWritesSincePrune += 1;
  if (snapshotWritesSincePrune === 1 || snapshotWritesSincePrune >= 20) {
    if (snapshotWritesSincePrune >= 20) snapshotWritesSincePrune = 0;
    void pruneMobileSnapshots().catch(() => {});
  }
  return row;
}

export async function getMobileSnapshot(key) {
  if (!key) return null;
  const db = await openDB();
  const row = await _req(_store(db, STORE_MOBILE_SNAPSHOTS, "readonly").get(key));
  return row || null;
}

export async function getAllMobileSnapshots() {
  const db = await openDB();
  return await _req(_store(db, STORE_MOBILE_SNAPSHOTS, "readonly").getAll());
}

export async function clearMobileSnapshots() {
  const db = await openDB();
  await _req(_store(db, STORE_MOBILE_SNAPSHOTS, "readwrite").clear());
}

/**
 * 退出登录时清理只读缓存：快照与商品缓存可丢（下次联网重建），
 * 待同步回款队列、离线订单与 meta 保留，避免丢用户数据。
 * 必须在 clearAuthStorage 删除 current_user 之前调用，才能定位到原账号作用域。
 */
export async function clearMobileReadCache() {
  const db = await openDB();
  const tx = db.transaction([STORE_MOBILE_SNAPSHOTS, STORE_PARTS], "readwrite");
  await Promise.all([
    _req(tx.objectStore(STORE_MOBILE_SNAPSHOTS).clear()),
    _req(tx.objectStore(STORE_PARTS).clear()),
  ]);
}

// ═══════ pending_mobile_payments ═══════
export async function putMobilePayment(item) {
  if (!item?.request_id) return;
  const db = await openDB();
  await _req(_store(db, STORE_MOBILE_PAYMENTS, "readwrite").put(item));
  return item.request_id;
}

export async function getAllMobilePayments() {
  const db = await openDB();
  return await _req(_store(db, STORE_MOBILE_PAYMENTS, "readonly").getAll());
}

export async function deleteMobilePayment(requestId) {
  if (!requestId) return;
  const db = await openDB();
  await _req(_store(db, STORE_MOBILE_PAYMENTS, "readwrite").delete(requestId));
}

export async function clearMobilePayments() {
  const db = await openDB();
  await _req(_store(db, STORE_MOBILE_PAYMENTS, "readwrite").clear());
}

// ═══════ 测试/维护用 ═══════
export async function clearAll() {
  const db = await openDB();
  const stores = [
    STORE_ORDERS,
    STORE_PARTS,
    STORE_META,
    STORE_MOBILE_SNAPSHOTS,
    STORE_MOBILE_PAYMENTS,
  ];
  const tx = db.transaction(stores, "readwrite");
  await Promise.all(stores.map((name) => _req(tx.objectStore(name).clear())));
}

export async function closeDB() {
  if (_dbPromise) {
    const current = _dbPromise;
    _dbPromise = null;
    _dbKey = null;
    try {
      const db = await current;
      db.close();
    } catch (e) {}
  }
}
