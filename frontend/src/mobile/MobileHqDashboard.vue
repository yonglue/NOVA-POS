<template>
  <div class="space-y-3 px-4 py-3" data-testid="mobile-hq-dashboard">
    <div class="grid grid-cols-3 gap-2">
      <MobileChip
        v-for="preset in presets"
        :key="preset.key"
        :active="periodKey === preset.key"
        block
        @click="selectPreset(preset.key)"
      >
        {{ preset.label }}
      </MobileChip>
    </div>

    <MobileSummaryBanner tone="hero" :show-meta="true">
      <div class="text-[10px] font-bold uppercase tracking-wider text-white/75">{{ $tv("Ventas consolidadas") }}</div>
      <div class="font-mono font-black tabular-nums text-white" data-testid="hq-total-sales">
        {{ loading && !report ? "—" : formatMoney(totals.sales_usd) }}
      </div>
      <template #meta>
        <div class="text-[10px] font-bold uppercase tracking-wider text-white/75">{{ $tv("Resultado neto") }}</div>
        <div class="font-mono text-lg font-black tabular-nums" :class="Number(totals.net_usd) < 0 ? 'text-rose-200' : 'text-emerald-200'">
          {{ loading && !report ? "—" : formatMoney(totals.net_usd) }}
        </div>
      </template>
    </MobileSummaryBanner>

    <div v-if="error" class="rounded-xl border border-danger/30 bg-danger/5 p-3 text-xs font-semibold text-danger">
      {{ error }}
      <MobileButton variant="ghost" size="sm" class="mt-1" @click="load">{{ $tv("Reintentar") }}</MobileButton>
    </div>

    <div v-else-if="loading && !report" class="space-y-2">
      <div class="h-20 animate-pulse rounded-xl bg-surface-muted" />
      <div class="h-20 animate-pulse rounded-xl bg-surface-muted" />
    </div>

    <template v-else-if="report">
      <div class="grid grid-cols-2 gap-2">
        <div class="rounded-xl border border-line bg-surface p-3 shadow-sm">
          <p class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ $tv("Gastos") }}</p>
          <p class="mt-1 font-mono text-lg font-black tabular-nums text-warning">{{ formatMoney(totals.expenses_usd) }}</p>
        </div>
        <div class="rounded-xl border border-line bg-surface p-3 shadow-sm">
          <p class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ $tv("Compras") }}</p>
          <p class="mt-1 font-mono text-lg font-black tabular-nums text-primary">{{ formatMoney(totals.purchases_usd) }}</p>
        </div>
      </div>

      <section class="overflow-hidden rounded-xl border border-line bg-surface shadow-sm">
        <div class="flex items-center justify-between border-b border-line/60 px-3 py-2.5">
          <h3 class="text-[13px] font-black tracking-wide text-primary">{{ $tv("Por tienda") }}</h3>
          <span class="text-[10px] font-bold text-muted">{{ $tv("Vista consolidada de casa matriz") }}</span>
        </div>
        <div v-if="!(report.by_store || []).length" class="px-3 py-6 text-center text-xs text-muted">{{ $tv("Sin datos") }}</div>
        <button
          v-for="row in storeRows"
          :key="row.store_id ?? 'none'"
          type="button"
          class="flex w-full items-center justify-between gap-2 border-b border-line/50 px-3 py-2.5 text-left last:border-0 active:bg-surface-muted"
          @click="openStore(row)"
        >
          <div class="min-w-0 flex-1">
            <p class="truncate text-xs font-bold text-primary">
              <span class="font-mono text-accent">{{ row.code }}</span>
              <span v-if="row.store_id"> · {{ row.name }}</span>
            </p>
            <p class="mt-0.5 font-mono text-[10px] text-muted">
              {{ $tv("Ventas") }} {{ formatMoney(row.sales_usd) }} · {{ $tv("Gastos") }} {{ formatMoney(row.expenses_usd) }}
            </p>
          </div>
          <div class="shrink-0 text-right">
            <p class="font-mono text-sm font-black tabular-nums" :class="Number(row.net_usd) < 0 ? 'text-danger' : 'text-success'">
              {{ formatMoney(row.net_usd) }}
            </p>
            <p class="text-[10px] text-muted">{{ $tv("Resultado neto") }}</p>
          </div>
        </button>
      </section>

      <section v-if="report.ar_aging" class="overflow-hidden rounded-xl border border-line bg-surface shadow-sm">
        <div class="flex items-center justify-between border-b border-line/60 px-3 py-2.5">
          <h3 class="text-[13px] font-black tracking-wide text-primary">{{ $tv("Cuentas por cobrar") }}</h3>
          <span class="font-mono text-xs font-black tabular-nums text-danger">{{ formatMoney(report.ar_aging.total_debt) }}</span>
        </div>
        <div class="grid grid-cols-4 gap-1 px-3 py-2.5 text-center">
          <div>
            <p class="text-[10px] text-muted">{{ $tv("Por vencer") }}</p>
            <p class="font-mono text-[11px] font-bold tabular-nums">{{ formatMoney(report.ar_aging.current) }}</p>
          </div>
          <div>
            <p class="text-[10px] text-muted">1-30</p>
            <p class="font-mono text-[11px] font-bold tabular-nums">{{ formatMoney(report.ar_aging.overdue_1_30) }}</p>
          </div>
          <div>
            <p class="text-[10px] text-muted">31-60</p>
            <p class="font-mono text-[11px] font-bold tabular-nums">{{ formatMoney(report.ar_aging.overdue_31_60) }}</p>
          </div>
          <div>
            <p class="text-[10px] text-muted">60+</p>
            <p class="font-mono text-[11px] font-bold tabular-nums text-danger">{{ formatMoney(report.ar_aging.overdue_60_plus) }}</p>
          </div>
        </div>
      </section>

      <section class="overflow-hidden rounded-xl border border-line bg-surface shadow-sm">
        <div class="border-b border-line/60 px-3 py-2.5">
          <h3 class="text-[13px] font-black tracking-wide text-primary">{{ $tv("Por almacén") }}</h3>
        </div>
        <div v-if="!(report.by_warehouse || []).length" class="px-3 py-5 text-center text-xs text-muted">{{ $tv("Sin datos") }}</div>
        <div
          v-for="row in report.by_warehouse || []"
          :key="row.warehouse_id ?? row.code"
          class="flex items-center justify-between gap-2 border-b border-line/50 px-3 py-2 last:border-0"
        >
          <div class="min-w-0">
            <p class="truncate text-xs font-bold text-primary"><span class="font-mono text-accent">{{ row.code }}</span> · {{ row.name }}</p>
            <p class="text-[10px] text-muted">{{ kindLabel(row.kind) }} · {{ formatNumber(row.units, 0) }} {{ $tv("Unidades") }}</p>
          </div>
          <p class="shrink-0 font-mono text-xs font-black tabular-nums">{{ formatMoney(row.stock_value_usd) }}</p>
        </div>
      </section>
    </template>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from "vue";
import MobileChip from "./ui/MobileChip.vue";
import MobileSummaryBanner from "./ui/MobileSummaryBanner.vue";
import MobileButton from "./ui/MobileButton.vue";
import { formatMoney, formatNumber } from "../utils/money";
import { localize } from "../composables/useI18n";
import { readApiError } from "../utils/api";
import { fetchMobileCached } from "./offline";
import { applyStoreSelection } from "../composables/useStoreContext";

function iso(d) {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${y}-${m}-${day}`;
}
function rangeFor(key) {
  const now = new Date();
  const to = iso(now);
  if (key === "today") return { from: to, to };
  if (key === "7d") {
    const from = new Date(now);
    from.setDate(from.getDate() - 6);
    return { from: iso(from), to };
  }
  return { from: iso(new Date(now.getFullYear(), now.getMonth(), 1)), to };
}

const presets = computed(() => [
  { key: "today", label: localize("Hoy") },
  { key: "7d", label: localize("7 días") },
  { key: "month", label: localize("Este mes") },
]);
function kindLabel(kind) {
  const map = { HQ: "Casa matriz", REGION: "Región", REGION_WAREHOUSE: "Región", STORE: "Tienda", TRANSIT: "En tránsito", MAIN: "Casa matriz" };
  return localize(map[kind] || kind || "—");
}
const periodKey = ref("month");
const report = ref(null);
const loading = ref(false);
const error = ref("");
const totals = computed(() => report.value?.totals || {});
const storeRows = computed(() => report.value?.by_store || []);

async function load() {
  const { from, to } = rangeFor(periodKey.value);
  loading.value = true;
  error.value = "";
  try {
    const res = await fetchMobileCached(`/api/reports/consolidated?date_from=${from}&date_to=${to}`);
    if (!res.ok) {
      error.value = (res.response ? await readApiError(res.response) : "") || localize("No se pudo cargar el reporte consolidado");
      return;
    }
    report.value = res.data || null;
  } catch (e) {
    error.value = e?.message || localize("No se pudo cargar el reporte consolidado");
  } finally {
    loading.value = false;
  }
}

function selectPreset(key) {
  if (periodKey.value === key) return;
  periodKey.value = key;
  load();
}

function openStore(row) {
  if (!row?.store_id) return;
  applyStoreSelection(row.store_id);
}

onMounted(load);
</script>