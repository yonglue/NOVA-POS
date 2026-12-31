<!-- src/components/reports/HqConsolidatedReport.vue -->
<template>
  <div class="space-y-4">
    <div class="flex flex-wrap items-end justify-between gap-3 rounded-xl border border-line/80 bg-surface p-3 shadow-xs md:p-4">
      <div class="flex flex-wrap items-end gap-3">
        <div>
          <label class="mb-1 block text-xs font-semibold text-secondary">{{ $tv("Desde") }}</label>
          <input
            v-model="dateFrom"
            type="date"
            class="h-9 rounded-lg border border-line bg-surface px-3 text-sm text-primary"
            @change="load"
          />
        </div>
        <div>
          <label class="mb-1 block text-xs font-semibold text-secondary">{{ $tv("Hasta") }}</label>
          <input
            v-model="dateTo"
            type="date"
            class="h-9 rounded-lg border border-line bg-surface px-3 text-sm text-primary"
            @change="load"
          />
        </div>
      </div>
      <AppButton variant="secondary" size="sm" :icon="RefreshCw" :loading="loading" @click="load">
        {{ $tv("Actualizar") }}
      </AppButton>
    </div>

    <div v-if="error" class="flex items-center justify-between gap-4 rounded-xl border border-danger/30 bg-danger/5 px-4 py-3 text-sm text-danger">
      <span>{{ error }}</span>
      <AppButton variant="secondary" size="sm" @click="load">{{ $tv("Reintentar") }}</AppButton>
    </div>

    <div v-if="loading && !report" class="grid grid-cols-2 gap-3 xl:grid-cols-4">
      <div v-for="n in 4" :key="n" class="h-24 animate-pulse rounded-xl bg-surface-raised" />
    </div>

    <template v-else-if="report">
      <div class="grid grid-cols-2 gap-3 xl:grid-cols-4">
        <div v-for="card in cards" :key="card.key" class="rounded-xl border border-line/80 bg-surface px-4 py-3 shadow-xs">
          <p class="text-[11px] font-semibold uppercase tracking-wide text-muted">{{ card.label }}</p>
          <p class="mt-1 text-xl font-black tabular-nums" :class="card.tone">{{ card.value }}</p>
        </div>
      </div>

      <div class="flex flex-wrap items-center gap-2 rounded-xl border border-line/60 bg-surface-raised/40 px-4 py-2.5 text-[11px] text-muted">
        <span>{{ $tv("Solo casa matriz") }}:</span>
        <span class="tabular-nums" v-for="item in hqItems" :key="item.label">{{ item.label }} {{ item.value }}</span>
      </div>

      <section class="overflow-hidden rounded-xl border border-line/80 bg-surface shadow-xs">
        <div class="border-b border-line/60 px-4 py-3">
          <h2 class="text-sm font-bold text-primary">{{ $tv("Por tienda") }}</h2>
        </div>
        <div class="overflow-x-auto">
          <table class="w-full min-w-[720px] text-sm">
            <thead class="bg-surface-raised/60 text-[11px] uppercase text-muted">
              <tr>
                <th class="px-3 py-2 text-left">{{ $tv("Código") }}</th>
                <th class="px-3 py-2 text-left">{{ $tv("Tienda") }}</th>
                <th class="px-3 py-2 text-right">{{ $tv("Ventas") }}</th>
                <th class="px-3 py-2 text-right">{{ $tv("Gastos") }}</th>
                <th class="px-3 py-2 text-right">{{ $tv("Compras") }}</th>
                <th class="px-3 py-2 text-right">{{ $tv("Resultado neto") }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="row in report.by_store || []" :key="row.store_id ?? 'none'" class="border-t border-line/50">
                <td class="px-3 py-2 font-mono text-xs">{{ row.code }}</td>
                <td class="px-3 py-2">{{ row.name }}</td>
                <td class="px-3 py-2 text-right tabular-nums">{{ formatMoney(row.sales_usd) }}</td>
                <td class="px-3 py-2 text-right tabular-nums">{{ formatMoney(row.expenses_usd) }}</td>
                <td class="px-3 py-2 text-right tabular-nums">{{ formatMoney(row.purchases_usd) }}</td>
                <td class="px-3 py-2 text-right font-semibold tabular-nums">{{ formatMoney(row.net_usd) }}</td>
              </tr>
              <tr v-if="!(report.by_store || []).length">
                <td colspan="6" class="px-3 py-8 text-center text-xs text-muted">{{ $tv("Sin datos") }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <section class="overflow-hidden rounded-xl border border-line/80 bg-surface shadow-xs">
        <div class="border-b border-line/60 px-4 py-3">
          <h2 class="text-sm font-bold text-primary">{{ $tv("Por libro contable") }}</h2>
        </div>
        <div class="overflow-x-auto">
          <table class="w-full min-w-[720px] text-sm">
            <thead class="bg-surface-raised/60 text-[11px] uppercase text-muted">
              <tr>
                <th class="px-3 py-2 text-left">{{ $tv("Código") }}</th>
                <th class="px-3 py-2 text-left">{{ $tv("Libro") }}</th>
                <th class="px-3 py-2 text-left">{{ $tv("Tipo") }}</th>
                <th class="px-3 py-2 text-right">{{ $tv("Ventas") }}</th>
                <th class="px-3 py-2 text-right">{{ $tv("Gastos") }}</th>
                <th class="px-3 py-2 text-right">{{ $tv("Compras") }}</th>
                <th class="px-3 py-2 text-right">{{ $tv("Resultado neto") }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="row in report.by_ledger || []" :key="row.ledger_id ?? row.code" class="border-t border-line/50">
                <td class="px-3 py-2 font-mono text-xs">{{ row.code }}</td>
                <td class="px-3 py-2">{{ row.name }}</td>
                <td class="px-3 py-2 text-xs text-muted">{{ kindLabel(row.kind) }}</td>
                <td class="px-3 py-2 text-right tabular-nums">{{ formatMoney(row.sales_usd) }}</td>
                <td class="px-3 py-2 text-right tabular-nums">{{ formatMoney(row.expenses_usd) }}</td>
                <td class="px-3 py-2 text-right tabular-nums">{{ formatMoney(row.purchases_usd) }}</td>
                <td class="px-3 py-2 text-right font-semibold tabular-nums">{{ formatMoney(row.net_usd) }}</td>
              </tr>
              <tr v-if="!(report.by_ledger || []).length">
                <td colspan="7" class="px-3 py-8 text-center text-xs text-muted">{{ $tv("Sin datos") }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <section v-if="report.ar_aging" class="overflow-hidden rounded-xl border border-line/80 bg-surface shadow-xs">
        <div class="flex flex-wrap items-center justify-between border-b border-line/60 px-4 py-3">
          <h2 class="text-sm font-bold text-primary">{{ $tv("Cuentas por cobrar") }}</h2>
          <span class="text-[11px] text-muted">{{ $tv("Total") }}: {{ formatMoney(report.ar_aging.total_debt) }}</span>
        </div>
        <div class="overflow-x-auto">
          <table class="w-full min-w-[760px] text-sm">
            <thead class="bg-surface-raised/60 text-[11px] uppercase text-muted">
              <tr>
                <th class="px-3 py-2 text-left">{{ $tv("Código") }}</th>
                <th class="px-3 py-2 text-left">{{ $tv("Tienda") }}</th>
                <th class="px-3 py-2 text-right">{{ $tv("Por vencer") }}</th>
                <th class="px-3 py-2 text-right">{{ $tv("Vencido 1-30 días") }}</th>
                <th class="px-3 py-2 text-right">{{ $tv("Vencido 31-60 días") }}</th>
                <th class="px-3 py-2 text-right">{{ $tv("Vencido 60+ días") }}</th>
                <th class="px-3 py-2 text-right">{{ $tv("Total") }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="row in report.ar_aging.by_store || []" :key="row.store_id ?? 'none'" class="border-t border-line/50">
                <td class="px-3 py-2 font-mono text-xs">{{ row.code }}</td>
                <td class="px-3 py-2">{{ row.name }}</td>
                <td class="px-3 py-2 text-right tabular-nums">{{ formatMoney(row.current) }}</td>
                <td class="px-3 py-2 text-right tabular-nums">{{ formatMoney(row.overdue_1_30) }}</td>
                <td class="px-3 py-2 text-right tabular-nums">{{ formatMoney(row.overdue_31_60) }}</td>
                <td class="px-3 py-2 text-right tabular-nums text-danger">{{ formatMoney(row.overdue_60_plus) }}</td>
                <td class="px-3 py-2 text-right font-semibold tabular-nums">{{ formatMoney(row.total_debt) }}</td>
              </tr>
              <tr v-if="!(report.ar_aging.by_store || []).length">
                <td colspan="7" class="px-3 py-8 text-center text-xs text-muted">{{ $tv("Sin datos") }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <section class="overflow-hidden rounded-xl border border-line/80 bg-surface shadow-xs">
        <div class="border-b border-line/60 px-4 py-3">
          <h2 class="text-sm font-bold text-primary">{{ $tv("Por almacén") }}</h2>
        </div>
        <div class="overflow-x-auto">
          <table class="w-full min-w-[720px] text-sm">
            <thead class="bg-surface-raised/60 text-[11px] uppercase text-muted">
              <tr>
                <th class="px-3 py-2 text-left">{{ $tv("Código") }}</th>
                <th class="px-3 py-2 text-left">{{ $tv("Almacén") }}</th>
                <th class="px-3 py-2 text-left">{{ $tv("Tipo") }}</th>
                <th class="px-3 py-2 text-right">SKU</th>
                <th class="px-3 py-2 text-right">{{ $tv("Unidades") }}</th>
                <th class="px-3 py-2 text-right">{{ $tv("Valor de inventario") }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="row in report.by_warehouse || []" :key="row.warehouse_id ?? row.code" class="border-t border-line/50">
                <td class="px-3 py-2 font-mono text-xs">{{ row.code }}</td>
                <td class="px-3 py-2">{{ row.name }}</td>
                <td class="px-3 py-2 text-xs text-muted">{{ kindLabel(row.kind) }}</td>
                <td class="px-3 py-2 text-right tabular-nums">{{ row.sku_count }}</td>
                <td class="px-3 py-2 text-right tabular-nums">{{ formatNumber(row.units) }}</td>
                <td class="px-3 py-2 text-right font-semibold tabular-nums">{{ formatMoney(row.stock_value_usd) }}</td>
              </tr>
              <tr v-if="!(report.by_warehouse || []).length">
                <td colspan="6" class="px-3 py-8 text-center text-xs text-muted">{{ $tv("Sin datos") }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>
    </template>
  </div>
</template>

<script setup>
import { localize } from "../../composables/useI18n";
import { computed, onMounted, ref } from "vue";
import { RefreshCw } from "lucide-vue-next";
import AppButton from "../ui/AppButton.vue";
import { apiFetch, readApiError } from "../../utils/api";
import { formatMoney, formatNumber } from "../../utils/money";
import { t } from "../../composables/useI18n";

function isoDate(d) {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${y}-${m}-${day}`;
}

function kindLabel(kind) {
  const map = { HQ: "Casa matriz", REGION: "Región", STORE: "Tienda", TRANSIT: "En tránsito", LEDGER: "Libro" };
  return localize(map[kind] || kind || "—");
}

const now = new Date();
const dateFrom = ref(isoDate(new Date(now.getFullYear(), now.getMonth(), 1)));
const dateTo = ref(isoDate(now));
const loading = ref(false);
const error = ref("");
const report = ref(null);

const cards = computed(() => {
  const totals = report.value?.totals || {};
  return [
    { key: "sales", label: t("Ventas"), value: formatMoney(totals.sales_usd), tone: "text-primary" },
    { key: "expenses", label: t("Gastos"), value: formatMoney(totals.expenses_usd), tone: "text-warning" },
    { key: "purchases", label: t("Compras"), value: formatMoney(totals.purchases_usd), tone: "text-primary" },
    { key: "net", label: t("Resultado neto"), value: formatMoney(totals.net_usd), tone: Number(totals.net_usd) < 0 ? "text-danger" : "text-success" },
  ];
});

const hqItems = computed(() => {
  const h = report.value?.hq || {};
  return [
    { label: t("Ventas"), value: formatMoney(h.sales_usd) },
    { label: t("Gastos"), value: formatMoney(h.expenses_usd) },
    { label: t("Compras"), value: formatMoney(h.purchases_usd) },
    { label: t("Resultado neto"), value: formatMoney(h.net_usd) },
  ];
});

async function load() {
  if (dateFrom.value && dateTo.value && dateFrom.value > dateTo.value) {
    error.value = t("La fecha inicial no puede ser mayor que la final");
    return;
  }
  loading.value = true;
  error.value = "";
  try {
    const params = new URLSearchParams();
    if (dateFrom.value) params.set("date_from", dateFrom.value);
    if (dateTo.value) params.set("date_to", dateTo.value);
    const res = await apiFetch(`/api/reports/consolidated?${params.toString()}`);
    if (!res.ok) {
      error.value = (await readApiError(res)) || t("No se pudo cargar el reporte consolidado");
      return;
    }
    report.value = await res.json();
  } catch (err) {
    error.value = err?.message || t("No se pudo cargar el reporte consolidado");
  } finally {
    loading.value = false;
  }
}

onMounted(load);
</script>