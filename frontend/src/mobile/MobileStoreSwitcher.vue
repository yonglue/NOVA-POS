<template>
  <div v-if="visible" class="shrink-0 border-b border-line bg-surface px-4 py-1.5" data-testid="mobile-store-switcher">
    <button
      type="button"
      class="flex h-9 w-full items-center justify-between gap-2 rounded-xl border border-line bg-surface-raised px-3 text-left active:bg-surface-muted"
      :aria-label="$tv('Cambiar tienda')"
      data-testid="mobile-store-switcher-btn"
      @click="sheetOpen = true"
    >
      <span class="flex min-w-0 items-center gap-2">
        <StoreIcon :size="15" class="shrink-0 text-accent" />
        <span class="min-w-0 truncate text-xs font-bold text-primary">
          <template v-if="allStoresMode">
            <span>{{ $tv("Todas las tiendas") }}</span>
          </template>
          <template v-else>
            <span class="font-mono text-accent">{{ currentStore?.code }}</span>
            <span v-if="currentStore?.name"> · {{ currentStore.name }}</span>
            <span v-else-if="!loading">{{ $tv("Seleccionar tienda") }}</span>
          </template>
        </span>
      </span>
      <ChevronDown :size="15" class="shrink-0 text-muted" />
    </button>

    <MobileBottomSheet
      :open="sheetOpen"
      :title="$tv('Cambiar tienda')"
      body-class="px-4 py-3"
      @close="sheetOpen = false"
    >
      <div class="space-y-2">
        <p class="px-1 text-[11px] font-bold text-muted">{{ $tv("Tienda actual") }}</p>
        <div class="overflow-hidden rounded-xl border border-line bg-surface shadow-sm">
          <button
            v-if="allStoresAllowed"
            type="button"
            class="flex min-h-14 w-full items-center gap-3 px-3 py-2.5 text-left transition-colors active:bg-surface-muted"
            data-testid="mobile-store-option-all"
            @click="chooseAll"
          >
            <span
              class="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl"
              :class="allStoresMode ? 'bg-accent text-white' : 'bg-accent/10 text-accent'"
            >
              <Building2 :size="17" />
            </span>
            <span class="min-w-0 flex-1">
              <span class="block truncate text-sm font-bold text-primary">{{ $tv("Todas las tiendas") }}</span>
              <span class="mt-0.5 block truncate text-[11px] text-muted">{{ $tv("Vista consolidada de casa matriz") }}</span>
            </span>
            <Check v-if="allStoresMode" :size="18" class="shrink-0 text-accent" />
          </button>
          <button
            v-for="(store, index) in stores"
            :key="store.id"
            type="button"
            class="flex min-h-14 w-full items-center gap-3 px-3 py-2.5 text-left transition-colors active:bg-surface-muted"
            :class="(index > 0 || allStoresAllowed) ? 'border-t border-line/70' : ''"
            :data-testid="`mobile-store-option-${store.code}`"
            @click="choose(store)"
          >
            <span
              class="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl text-xs font-black"
              :class="String(store.id) === String(activeStoreId) ? 'bg-accent text-white' : 'bg-accent/10 text-accent'"
            >
              {{ (store.code || "").slice(0, 4) }}
            </span>
            <span class="min-w-0 flex-1">
              <span class="block truncate text-sm font-bold text-primary">{{ store.name }}</span>
              <span class="mt-0.5 block truncate text-[11px] text-muted">
                {{ store.code }}<template v-if="store.rif"> · RIF {{ store.rif }}</template>
              </span>
            </span>
            <Check v-if="String(store.id) === String(activeStoreId)" :size="18" class="shrink-0 text-accent" />
          </button>
        </div>
        <p v-if="error" class="px-1 pt-1 text-[11px] text-danger">{{ error }}</p>
      </div>
    </MobileBottomSheet>
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref } from "vue";
import { Building2, Check, ChevronDown, Store as StoreIcon } from "lucide-vue-next";
import MobileBottomSheet from "./ui/MobileBottomSheet.vue";
import { apiFetch, getActiveStoreId, setActiveStoreId } from "../utils/api";
import { t } from "../composables/useI18n";

const stores = ref([]);
const allStoresAllowed = ref(false);
const loading = ref(true);
const error = ref("");
const sheetOpen = ref(false);
const activeStoreId = ref(getActiveStoreId());

const currentStore = computed(() =>
  stores.value.find((store) => String(store.id) === String(activeStoreId.value)) || null,
);
const allStoresMode = computed(() => String(activeStoreId.value) === "ALL");
const visible = computed(() => loading.value || allStoresAllowed.value || stores.value.length > 1);

async function loadStores() {
  loading.value = true;
  error.value = "";
  try {
    const res = await apiFetch("/api/stores/available", { silent: true });
    if (!res.ok) return;
    const data = await res.json();
    stores.value = Array.isArray(data.items) ? data.items : [];
    allStoresAllowed.value = Boolean(data.all_stores_allowed);
    const exists = allStoresMode.value || stores.value.some((store) => String(store.id) === String(activeStoreId.value));
    if (!exists && stores.value.length) {
      const preferred =
        stores.value.find((store) => (store.code || "").toUpperCase() === "S01") || stores.value[0];
      setActiveStoreId(preferred.id);
      activeStoreId.value = String(preferred.id);
      window.dispatchEvent(new CustomEvent("mobile-store-changed", { detail: { storeId: String(preferred.id) } }));
    }
  } catch (err) {
    error.value = err?.message || t("No se pudieron cargar las tiendas");
  } finally {
    loading.value = false;
  }
}

function chooseAll() {
  const changed = !allStoresMode.value;
  setActiveStoreId("ALL");
  activeStoreId.value = "ALL";
  sheetOpen.value = false;
  if (changed) {
    window.dispatchEvent(new CustomEvent("mobile-store-changed", { detail: { storeId: "ALL" } }));
  }
}

function openSheet() {
  sheetOpen.value = true;
}

function choose(store) {
  const changed = String(store.id) !== String(activeStoreId.value);
  setActiveStoreId(store.id);
  activeStoreId.value = String(store.id);
  sheetOpen.value = false;
  if (changed) {
    window.dispatchEvent(new CustomEvent("mobile-store-changed", { detail: { storeId: String(store.id) } }));
  }
}

onMounted(() => {
  window.addEventListener("mobile-store-open", openSheet);
  loadStores();
});
onUnmounted(() => {
  window.removeEventListener("mobile-store-open", openSheet);
});
</script>