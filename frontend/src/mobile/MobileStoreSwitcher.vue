<template>
  <div v-if="visible" class="flex min-w-0 justify-center" data-testid="mobile-store-switcher">
    <button
      type="button"
      class="flex min-w-0 max-w-full items-center justify-center gap-1 rounded-full px-2 py-1 text-left active:bg-surface-muted/80"
      :aria-label="$tv('Cambiar tienda')"
      data-testid="mobile-store-switcher-btn"
      @click="sheetOpen = true"
    >
      <span class="min-w-0 truncate text-base font-black leading-tight text-primary">
        <template v-if="allStoresMode">
          {{ $tv("Todas las tiendas") }}
        </template>
        <template v-else-if="currentStore">
          {{ currentStore.name }}
        </template>
        <template v-else>
          {{ fallbackName || $tv("Seleccionar tienda") }}
        </template>
      </span>
      <ChevronDown :size="16" class="shrink-0 text-accent" />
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
import { computed, onMounted, ref } from "vue";
import { Building2, Check, ChevronDown } from "lucide-vue-next";
import MobileBottomSheet from "./ui/MobileBottomSheet.vue";
import { applyStoreSelection, useStoreContext } from "../composables/useStoreContext";

const props = defineProps({ fallbackName: { type: String, default: "" } });
const {
  stores,
  allStoresAllowed,
  activeStoreId,
  allStoresMode,
  currentStore,
  loading,
  error,
  refreshStoreContext,
} = useStoreContext();
const sheetOpen = ref(false);
const visible = computed(() => loading.value || allStoresAllowed.value || stores.value.length > 0 || Boolean(props.fallbackName));

onMounted(() => {
  refreshStoreContext();
});

function chooseAll() {
  applyStoreSelection("ALL");
  sheetOpen.value = false;
}

function choose(store) {
  applyStoreSelection(store.id);
  sheetOpen.value = false;
}
</script>
