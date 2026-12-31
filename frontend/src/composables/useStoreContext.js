import { computed, ref } from "vue";
import { apiFetch, getActiveStoreSelection, setActiveStoreId } from "../utils/api";

const stores = ref([]);
const warehouses = ref([]);
const allStoresAllowed = ref(false);
const selection = ref(getActiveStoreSelection());
const loading = ref(false);
const loaded = ref(false);
const error = ref("");
let inflight = null;

export function syncStoreSelection() {
  selection.value = getActiveStoreSelection();
  return selection.value;
}

export async function refreshStoreContext(force = false) {
  if (inflight) return inflight;
  if (loaded.value && !force) return;
  loading.value = true;
  error.value = "";
  inflight = (async () => {
    try {
      const [sr, wr] = await Promise.all([
        apiFetch("/api/stores/available", { silent: true }),
        apiFetch("/api/warehouses?include_inactive=true", { silent: true }),
      ]);
      if (sr.ok) {
        const data = await sr.json();
        stores.value = Array.isArray(data.items) ? data.items : [];
        allStoresAllowed.value = Boolean(data.all_stores_allowed);
        loaded.value = true;
      }
      if (wr.ok) {
        const data = await wr.json();
        warehouses.value = Array.isArray(data.items) ? data.items : (Array.isArray(data) ? data : []);
      }
      syncStoreSelection();
      const exists = isAllStores(selection.value)
        || stores.value.some((store) => String(store.id) === String(selection.value));
      if (!exists && stores.value.length) {
        const preferred = stores.value.find((store) => (store.code || "").toUpperCase() === "S01") || stores.value[0];
        setActiveStoreId(preferred.id);
        selection.value = String(preferred.id);
      }
    } catch (e) {
      error.value = e?.message || "";
    } finally {
      loading.value = false;
      inflight = null;
    }
  })();
  return inflight;
}

function isAllStores(value) {
  return String(value || "").toUpperCase() === "ALL";
}

export function applyStoreSelection(storeId) {
  const value = isAllStores(storeId) ? "ALL" : String(storeId || "");
  const changed = value !== selection.value;
  setActiveStoreId(value);
  selection.value = value;
  if (typeof window !== "undefined") {
    window.dispatchEvent(new CustomEvent("mobile-store-changed", { detail: { storeId: value } }));
  }
  return changed;
}

export function useStoreContext() {
  syncStoreSelection();
  const activeStoreId = computed(() => (isAllStores(selection.value) ? "ALL" : selection.value));
  const allStoresMode = computed(() => isAllStores(selection.value));
  const currentStore = computed(() => {
    if (allStoresMode.value) return null;
    return stores.value.find((store) => String(store.id) === String(selection.value))
      || stores.value.find((store) => (store.code || "").toUpperCase() === "S01")
      || stores.value[0]
      || null;
  });
  const defaultWarehouse = computed(() => {
    const store = currentStore.value;
    if (!store) return null;
    return warehouses.value.find((w) => String(w.id) === String(store.default_warehouse_id)) || null;
  });
  const contextLabel = computed(() => {
    if (allStoresMode.value) return "Todas las tiendas";
    const store = currentStore.value;
    if (!store) return "";
    return [store.code, store.name, defaultWarehouse.value?.code, defaultWarehouse.value?.name].filter(Boolean).join(" · ");
  });
  return {
    stores,
    warehouses,
    allStoresAllowed,
    selection,
    activeStoreId,
    allStoresMode,
    currentStore,
    defaultWarehouse,
    contextLabel,
    loading,
    loaded,
    error,
    refreshStoreContext,
    applyStoreSelection,
    syncStoreSelection,
  };
}
