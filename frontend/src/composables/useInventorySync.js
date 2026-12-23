import { onActivated, onDeactivated, onMounted, onUnmounted } from "vue";

const CHANNEL_NAME = "nova-pos-inventory-sync";
const STORAGE_KEY = "nova_pos_inventory_sync_event";

let version = 0;
let channel = null;
let storageBound = false;
const listeners = new Set();

function ensureTransport() {
  if (typeof window === "undefined") return;
  if (!channel && typeof BroadcastChannel !== "undefined") {
    try {
      channel = new BroadcastChannel(CHANNEL_NAME);
      channel.onmessage = (event) => {
        if (!event?.data) return;
        dispatchLocal(event.data);
      };
    } catch {
      channel = null;
    }
  }
  if (!storageBound && !channel) {
    storageBound = true;
    window.addEventListener("storage", (event) => {
      if (event.key !== STORAGE_KEY || !event.newValue) return;
      try {
        dispatchLocal(JSON.parse(event.newValue));
      } catch {
        // Ignore malformed cross-tab payloads.
      }
    });
  }
}

function normalizePayload(input = {}) {
  const source = String(input?.source || "unknown").trim() || "unknown";
  const partIds = Array.isArray(input?.partIds)
    ? input.partIds.filter((id) => id !== null && id !== undefined && id !== "")
    : [];
  const stockUpdates = Array.isArray(input?.stockUpdates)
    ? input.stockUpdates.filter((item) => item && item.partId != null && Number.isFinite(Number(item.newStock)))
    : [];
  return {
    source,
    partIds,
    stockUpdates,
    version: Number(input?.version || version),
    at: Number(input?.at || Date.now()),
  };
}

function dispatchLocal(payload) {
  const normalized = normalizePayload(payload);
  for (const listener of Array.from(listeners)) {
    listener(normalized);
  }
}

/**
 * Broadcast an inventory change across components and same-origin browser tabs.
 * Always pass a descriptive `source` (e.g. "desktop-audit", "mobile-void-movement")
 * so invalidations remain easy to trace during debugging.
 */
export function notifyInventoryChanged(options = {}) {
  version += 1;
  const payload = normalizePayload({
    ...options,
    version,
    at: Date.now(),
  });

  if (import.meta.env?.DEV) {
    console.debug("[inventory-sync]", payload.source, payload);
  }

  dispatchLocal(payload);

  if (typeof window === "undefined") return payload;
  ensureTransport();
  if (channel) {
    try {
      channel.postMessage(payload);
    } catch {
      // Ignore postMessage failures in restricted contexts.
    }
  } else {
    try {
      window.localStorage?.setItem(STORAGE_KEY, JSON.stringify(payload));
    } catch {
      // Ignore storage quota or privacy-mode failures.
    }
  }
  return payload;
}

function createEmptyBatch() {
  return {
    sources: new Set(),
    partIds: new Set(),
    stockUpdates: new Map(),
    version: 0,
  };
}

function appendToBatch(batch, payload) {
  batch.sources.add(payload.source);
  for (const id of payload.partIds) batch.partIds.add(id);
  for (const update of payload.stockUpdates) {
    batch.stockUpdates.set(update.partId, Number(update.newStock));
  }
  batch.version = Math.max(batch.version, payload.version);
}

/**
 * Subscribe to inventory invalidations inside a Vue component.
 * Automatically unsubscribes on unmount, coalesces rapid bursts, and defers
 * execution while a `<KeepAlive>` view is deactivated.
 */
export function useInventoryChanged(handler, { debounceMs = 120 } = {}) {
  let active = true;
  let dirty = false;
  let timer = null;
  let batch = createEmptyBatch();

  const clearTimer = () => {
    if (timer !== null) {
      clearTimeout(timer);
      timer = null;
    }
  };

  const flush = () => {
    clearTimer();
    if (!dirty) return;
    dirty = false;
    const summary = {
      sources: Array.from(batch.sources),
      partIds: Array.from(batch.partIds),
      stockUpdates: Array.from(batch.stockUpdates.entries()).map(([partId, newStock]) => ({
        partId,
        newStock,
      })),
      version: batch.version,
    };
    batch = createEmptyBatch();
    handler(summary);
  };

  const scheduleFlush = () => {
    if (timer !== null) return;
    if (debounceMs <= 0) {
      flush();
      return;
    }
    timer = setTimeout(flush, debounceMs);
  };

  const listener = (payload) => {
    appendToBatch(batch, payload);
    dirty = true;
    if (active) scheduleFlush();
  };

  onMounted(() => {
    ensureTransport();
    listeners.add(listener);
  });

  onActivated(() => {
    active = true;
    if (dirty) scheduleFlush();
  });

  onDeactivated(() => {
    active = false;
    clearTimer();
  });

  onUnmounted(() => {
    active = false;
    clearTimer();
    listeners.delete(listener);
  });
}

export function resetInventorySyncForTests() {
  version = 0;
  listeners.clear();
  if (channel) {
    try {
      channel.close();
    } catch {
      // Ignore close failures in test shims.
    }
    channel = null;
  }
}
