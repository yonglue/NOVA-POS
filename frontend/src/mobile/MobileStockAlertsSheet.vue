<template>
  <MobileBottomSheet :open="open" :title="$tv('Alertas de stock')" body-class="px-4 py-3" @close="$emit('close')">
    <div class="space-y-3" data-testid="mobile-stock-alerts-sheet">
      <div class="flex gap-2 overflow-x-auto pb-1">
        <MobileChip :active="!warehouseId" @click="selectWarehouse('')">{{ $tv("Todos los almacenes") }}</MobileChip>
        <MobileChip
          v-for="w in warehouses"
          :key="w.id"
          :active="String(warehouseId) === String(w.id)"
          @click="selectWarehouse(String(w.id))"
        >
          {{ w.code }}
        </MobileChip>
      </div>

      <div class="grid grid-cols-2 gap-2">
        <div class="rounded-xl border border-line bg-surface p-3 shadow-sm">
          <p class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ $tv("Productos bajo stock") }}</p>
          <p class="mt-1 font-mono text-xl font-black tabular-nums text-warning">{{ summary.low_count }}</p>
        </div>
        <div class="rounded-xl border border-line bg-surface p-3 shadow-sm">
          <p class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ $tv("Agotados") }}</p>
          <p class="mt-1 font-mono text-xl font-black tabular-nums text-danger">{{ summary.out_count }}</p>
        </div>
      </div>

      <div v-if="error" class="rounded-xl border border-danger/30 bg-danger/5 p-3 text-xs font-semibold text-danger">
        {{ error }}
        <MobileButton variant="ghost" size="sm" class="mt-1" @click="load">{{ $tv("Reintentar") }}</MobileButton>
      </div>
      <div v-else-if="loading && !items.length" class="space-y-2">
        <div class="h-16 animate-pulse rounded-xl bg-surface-muted" />
        <div class="h-16 animate-pulse rounded-xl bg-surface-muted" />
      </div>
      <MobileEmpty v-else-if="!items.length" :text="$tv('Sin alertas de inventario')" />
      <div v-else class="overflow-hidden rounded-xl border border-line bg-surface shadow-sm">
        <div
          v-for="row in items"
          :key="`${row.warehouse_id}-${row.product_id}`"
          class="border-b border-line/50 px-3 py-2.5 last:border-0"
        >
          <div class="flex items-start justify-between gap-2">
            <div class="min-w-0 flex-1">
              <p class="truncate text-xs font-bold text-primary">{{ row.name }}</p>
              <p class="mt-0.5 truncate font-mono text-[10px] text-muted">
                {{ row.code }} · {{ row.warehouse_code }} · {{ row.warehouse_name }}
              </p>
            </div>
            <MobileBadge :tone="row.status === 'OUT' ? 'danger' : 'warning'">
              {{ row.status === "OUT" ? $tv("Agotado") : $tv("Bajo stock") }}
            </MobileBadge>
          </div>
          <div class="mt-1.5 flex flex-wrap gap-x-4 gap-y-0.5 font-mono text-[11px] text-secondary">
            <span>{{ $tv("Cantidad") }}: <b class="tabular-nums">{{ fmtQty(row.qty) }}</b></span>
            <span>{{ $tv("Mínimo") }}: <b class="tabular-nums">{{ fmtQty(row.threshold) }}</b></span>
            <span class="text-danger">{{ $tv("Faltante") }}: <b class="tabular-nums">{{ fmtQty(row.shortage) }}</b></span>
          </div>
        </div>
      </div>
    </div>
  </MobileBottomSheet>
</template>

<script setup>
import { onMounted, ref, watch } from "vue";
import MobileBottomSheet from "./ui/MobileBottomSheet.vue";
import MobileChip from "./ui/MobileChip.vue";
import MobileBadge from "./ui/MobileBadge.vue";
import MobileEmpty from "./ui/MobileEmpty.vue";
import MobileButton from "./ui/MobileButton.vue";
import { apiFetch, readApiError } from "../utils/api";
import { formatNumber } from "../utils/money";
import { localize } from "../composables/useI18n";

const props = defineProps({ open: { type: Boolean, default: false } });
defineEmits(["close"]);

const warehouses = ref([]);
const warehouseId = ref("");
const items = ref([]);
const summary = ref({ low_count: 0, out_count: 0, warehouse_count: 0 });
const loading = ref(false);
const error = ref("");

function fmtQty(v) {
  const n = Number(v || 0);
  return Number.isInteger(n) ? formatNumber(n, 0) : formatNumber(n, 3);
}

async function loadWarehouses() {
  if (warehouses.value.length) return;
  try {
    const res = await apiFetch("/api/warehouses", { silent: true });
    if (!res.ok) return;
    const data = await res.json();
    warehouses.value = data.items || data || [];
  } catch {
    warehouses.value = [];
  }
}

async function load() {
  loading.value = true;
  error.value = "";
  try {
    const q = warehouseId.value ? `?warehouse_id=${encodeURIComponent(warehouseId.value)}` : "";
    const res = await apiFetch(`/api/inventory/low-stock-by-warehouse${q}`);
    if (!res.ok) {
      error.value = (await readApiError(res)) || localize("No se pudieron cargar las alertas de inventario");
      return;
    }
    const data = await res.json();
    items.value = data.items || [];
    summary.value = data.summary || { low_count: 0, out_count: 0, warehouse_count: 0 };
  } catch (e) {
    error.value = e?.message || localize("No se pudieron cargar las alertas de inventario");
  } finally {
    loading.value = false;
  }
}

function selectWarehouse(id) {
  if (warehouseId.value === id) return;
  warehouseId.value = id;
  load();
}

async function init() {
  await loadWarehouses();
  await load();
}

watch(
  () => props.open,
  (open) => {
    if (open) init();
  },
);
onMounted(() => {
  if (props.open) init();
});
</script>