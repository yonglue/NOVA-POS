<!-- src/components/reports/WarehouseLowStockView.vue -->
<template>
  <div class="w-full min-w-0 space-y-4">
    <section class="rounded-xl border border-line bg-surface p-4 shadow-xs sm:p-5">
      <div class="flex flex-wrap items-center justify-between gap-3 border-b border-line pb-4">
        <h2 class="text-sm font-bold text-primary">{{ $tv("Stock bajo por almacén") }}</h2>
        <div class="flex flex-wrap items-center gap-2">
          <div class="w-56">
            <BaseSelect
              v-model="warehouseId"
              :options="warehouseOptions"
              :placeholder="$tv('Todos los almacenes')"
              size="sm"
              clearable
              searchable
              @update:model-value="load"
            />
          </div>
          <AppButton variant="secondary" size="sm" :icon="RefreshCw" :loading="loading" @click="load">
            {{ $tv("Actualizar") }}
          </AppButton>
        </div>
      </div>

      <div class="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-3">
        <div class="rounded-xl border border-line/80 bg-surface-raised/40 px-4 py-3">
          <p class="text-[11px] uppercase text-muted">{{ $tv("Productos bajo stock") }}</p>
          <p class="mt-1 text-xl font-black tabular-nums text-warning">{{ summary.low_count }}</p>
        </div>
        <div class="rounded-xl border border-line/80 bg-surface-raised/40 px-4 py-3">
          <p class="text-[11px] uppercase text-muted">{{ $tv("Agotados") }}</p>
          <p class="mt-1 text-xl font-black tabular-nums text-danger">{{ summary.out_count }}</p>
        </div>
        <div class="rounded-xl border border-line/80 bg-surface-raised/40 px-4 py-3">
          <p class="text-[11px] uppercase text-muted">{{ $tv("Almacenes") }}</p>
          <p class="mt-1 text-xl font-black tabular-nums">{{ summary.warehouse_count }}</p>
        </div>
      </div>

      <div v-if="error" class="mt-4 flex items-center justify-between gap-4 rounded-xl border border-danger/30 bg-danger/5 px-4 py-3 text-sm text-danger">
        <span>{{ error }}</span>
        <AppButton variant="secondary" size="sm" @click="load">{{ $tv("Reintentar") }}</AppButton>
      </div>

      <div class="mt-4 overflow-x-auto rounded-xl border border-line/80">
        <table class="w-full min-w-[760px] text-sm">
          <thead class="bg-surface-raised/60 text-[11px] uppercase text-muted">
            <tr>
              <th class="px-3 py-2 text-left">{{ $tv("Código") }}</th>
              <th class="px-3 py-2 text-left">{{ $tv("Producto") }}</th>
              <th class="px-3 py-2 text-left">{{ $tv("Almacén") }}</th>
              <th class="px-3 py-2 text-right">{{ $tv("Cantidad") }}</th>
              <th class="px-3 py-2 text-right">{{ $tv("Reservado") }}</th>
              <th class="px-3 py-2 text-right">{{ $tv("Mínimo") }}</th>
              <th class="px-3 py-2 text-right">{{ $tv("Faltante") }}</th>
              <th class="px-3 py-2 text-left">{{ $tv("Estado") }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in items" :key="`${row.warehouse_id}-${row.product_id}`" class="border-t border-line/50">
              <td class="px-3 py-2 font-mono text-xs">{{ row.code }}</td>
              <td class="px-3 py-2">{{ row.name }}</td>
              <td class="px-3 py-2 text-xs">{{ row.warehouse_code }} · {{ row.warehouse_name }}</td>
              <td class="px-3 py-2 text-right tabular-nums">{{ formatQty(row.qty) }}</td>
              <td class="px-3 py-2 text-right tabular-nums">{{ formatQty(row.reserved_qty) }}</td>
              <td class="px-3 py-2 text-right tabular-nums">{{ formatQty(row.threshold) }}</td>
              <td class="px-3 py-2 text-right font-semibold tabular-nums">{{ formatQty(row.shortage) }}</td>
              <td class="px-3 py-2">
                <span
                  class="rounded-full px-2 py-0.5 text-[11px] font-semibold"
                  :class="row.status === 'OUT' ? 'bg-danger/10 text-danger' : 'bg-warning/10 text-warning'"
                >
                  {{ row.status === 'OUT' ? $tv("Agotado") : $tv("Bajo stock") }}
                </span>
              </td>
            </tr>
            <tr v-if="!loading && !items.length">
              <td colspan="8" class="px-3 py-10 text-center text-xs text-muted">{{ $tv("Sin alertas de inventario") }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from "vue";
import { RefreshCw } from "lucide-vue-next";
import AppButton from "../ui/AppButton.vue";
import BaseSelect from "../ui/BaseSelect.vue";
import { apiFetch, readApiError } from "../../utils/api";
import { formatNumber } from "../../utils/money";
import { t } from "../../composables/useI18n";

const warehouseId = ref("");
const warehouses = ref([]);
const items = ref([]);
const summary = ref({ low_count: 0, out_count: 0, warehouse_count: 0 });
const loading = ref(false);
const error = ref("");

const warehouseOptions = computed(() =>
  warehouses.value.map((w) => ({ value: String(w.id), label: `${w.code} · ${w.name}` })),
);

function formatQty(value) {
  const n = Number(value || 0);
  return Number.isInteger(n) ? formatNumber(n, 0) : formatNumber(n, 3);
}

async function loadWarehouses() {
  try {
    const res = await apiFetch("/api/warehouses", { silent: true });
    if (!res.ok) return;
    const data = await res.json();
    warehouses.value = Array.isArray(data) ? data : (data.items || []);
  } catch {
    warehouses.value = [];
  }
}

async function load() {
  loading.value = true;
  error.value = "";
  try {
    const params = new URLSearchParams();
    if (warehouseId.value) params.set("warehouse_id", warehouseId.value);
    const suffix = params.toString() ? `?${params.toString()}` : "";
    const res = await apiFetch(`/api/inventory/low-stock-by-warehouse${suffix}`);
    if (!res.ok) {
      error.value = (await readApiError(res)) || t("No se pudieron cargar las alertas de inventario");
      return;
    }
    const data = await res.json();
    items.value = data.items || [];
    summary.value = data.summary || { low_count: 0, out_count: 0, warehouse_count: 0 };
  } catch (err) {
    error.value = err?.message || t("No se pudieron cargar las alertas de inventario");
  } finally {
    loading.value = false;
  }
}

onMounted(async () => {
  await loadWarehouses();
  await load();
});
</script>