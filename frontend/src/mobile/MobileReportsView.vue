<template>
  <div class="pb-2">
    <section v-if="canViewFinancial" class="px-5 pt-4">
      <div class="flex items-center gap-1.5 overflow-x-auto [&::-webkit-scrollbar]:hidden">
        <button
          v-for="preset in presets"
          :key="preset.key"
          type="button"
          class="shrink-0 rounded-lg border px-3 py-1.5 text-[10px] font-bold transition-colors active:scale-95"
          :class="activePreset === preset.key ? 'border-accent bg-accent text-white' : 'border-line bg-surface text-muted'"
          @click="applyPreset(preset.key)"
        >
          {{ preset.label }}
        </button>
      </div>
      <p class="mt-2 font-mono text-[10px] text-muted">{{ rangeLabel }}</p>
    </section>

    <div v-if="isLoading" class="space-y-3 px-5 py-4">
      <div class="h-24 animate-pulse rounded-xl bg-surface-muted"></div>
      <div class="grid grid-cols-2 gap-3">
        <div class="h-20 animate-pulse rounded-xl bg-surface-muted"></div>
        <div class="h-20 animate-pulse rounded-xl bg-surface-muted"></div>
        <div class="h-20 animate-pulse rounded-xl bg-surface-muted"></div>
        <div class="h-20 animate-pulse rounded-xl bg-surface-muted"></div>
      </div>
    </div>

    <template v-else>
      <section class="px-5 pt-4">
        <div class="relative overflow-hidden rounded-xl bg-hero p-4 shadow-lg border border-white/10">
          <div class="absolute -right-8 -top-10 h-32 w-32 rounded-full bg-accent/20 blur-3xl"></div>
          <div v-if="summary.bcv_rate" class="absolute right-4 top-4 z-10 rounded-lg border border-white/10 bg-white/10 px-2 py-1 text-[9px] font-semibold text-white/75 backdrop-blur">
            BCV <span class="ml-1 font-mono font-bold text-white">{{ formatNumber(summary.bcv_rate) }}</span>
          </div>
          <div class="relative">
            <p class="text-[9px] font-bold uppercase tracking-widest text-sky-300">{{ labels.netSales }}</p>
            <p class="mt-1 font-mono text-3xl font-black tracking-tight text-white">{{ formatMoney(summary.revenue_net) }}</p>
            <div class="mt-3 grid gap-2 border-t border-white/10 pt-2" :class="canViewFinancial ? 'grid-cols-3' : 'grid-cols-2'">
              <div v-if="canViewFinancial">
                <p class="text-[9px] text-white/60">{{ labels.collected }}</p>
                <p class="font-mono text-sm font-bold text-white">{{ formatMoney(summary.collected) }}</p>
              </div>
              <div>
                <p class="text-[9px] text-white/60">{{ labels.orders }}</p>
                <p class="font-mono text-sm font-bold text-white">{{ formatNumber(summary.orders, 0) }}</p>
              </div>
              <div>
                <p class="text-[9px] text-white/60">{{ labels.avgTicket }}</p>
                <p class="font-mono text-sm font-bold text-white">{{ formatMoney(summary.avg_ticket) }}</p>
              </div>
            </div>
          </div>
        </div>
      </section>

      <section v-if="canViewFinancial && hasPermission('data:profit_view')" class="grid grid-cols-2 gap-3 px-5 pt-3">
        <div class="rounded-xl border border-line bg-surface p-3.5 shadow-xs">
          <p class="text-[9px] font-bold uppercase tracking-wider text-muted">{{ labels.grossProfit }}</p>
          <p class="mt-1 font-mono text-xl font-black text-success">{{ formatMoney(summary.gross_profit) }}</p>
          <p class="mt-0.5 text-[9px] text-muted">{{ labels.beforeExpenses }}</p>
        </div>
        <div class="rounded-xl border border-line bg-surface p-3.5 shadow-xs">
          <p class="text-[9px] font-bold uppercase tracking-wider text-muted">{{ labels.netProfit }}</p>
          <p class="mt-1 font-mono text-xl font-black text-success">{{ formatMoney(summary.net_profit) }}</p>
          <p class="mt-0.5 text-[9px] text-muted">{{ labels.afterExpenses }}</p>
        </div>
        <div v-if="hasPermission('data:cost_view')" class="rounded-xl border border-line bg-surface p-3.5 shadow-xs">
          <p class="text-[9px] font-bold uppercase tracking-wider text-muted">{{ labels.margin }}</p>
          <p class="mt-1 font-mono text-xl font-black text-info">{{ formatMarkupPct(summary.margin) }}</p>
          <p class="mt-0.5 text-[9px] text-muted">{{ labels.markupHint }}</p>
        </div>
        <div class="rounded-xl border border-line bg-surface p-3.5 shadow-xs">
          <p class="text-[9px] font-bold uppercase tracking-wider text-muted">{{ labels.expenses }}</p>
          <p class="mt-1 font-mono text-xl font-black text-warning">{{ formatMoney(summary.expenses) }}</p>
          <p class="mt-0.5 text-[9px] text-muted">{{ labels.periodExpenses }}</p>
        </div>
      </section>

      <section v-if="canViewFinancial && hasPermission('data:cost_view')" class="grid grid-cols-2 gap-3 px-5 pt-3">
        <div class="rounded-xl border border-success/30 bg-success/5 p-3.5">
          <p class="text-[9px] font-bold uppercase tracking-wider text-success">{{ labels.inventoryCost }}</p>
          <p class="mt-1 font-mono text-xl font-black text-success">{{ formatMoney(summary.inventory_cost) }}</p>
        </div>
        <div class="rounded-xl border border-line bg-surface p-3.5">
          <p class="text-[9px] font-bold uppercase tracking-wider text-muted">{{ labels.inventoryRetail }}</p>
          <p class="mt-1 font-mono text-xl font-black text-primary">{{ formatMoney(summary.inventory_retail) }}</p>
        </div>
      </section>

      <section class="grid gap-3 px-5 pt-3" :class="canViewFinancial ? 'grid-cols-2' : 'grid-cols-1'">
        <div class="rounded-xl border border-warning/30 bg-warning/5 p-3.5">
          <p class="text-[9px] font-bold uppercase tracking-wider text-warning">{{ labels.lowStock }}</p>
          <p class="mt-1 font-mono text-xl font-black text-warning">{{ formatNumber(summary.low_stock, 0) }}</p>
          <p class="mt-0.5 text-[9px] text-muted">{{ labels.lowStockHint }}</p>
        </div>
        <div v-if="canViewFinancial" @click="openClients" role="button" class="rounded-xl border border-line bg-surface p-3.5 transition-transform" :class="hasPermission('clients:view') ? 'cursor-pointer active:scale-95' : ''">
          <p class="flex items-center justify-between text-[9px] font-bold uppercase tracking-wider text-muted">
            <span>{{ labels.receivable }}</span>
            <ChevronRight :size="12" class="text-muted" />
          </p>
          <p class="mt-1 font-mono text-xl font-black text-danger">{{ formatMoney(summary.ar) }}</p>
          <p class="mt-0.5 text-[9px] text-muted">{{ labels.receivableHint }}</p>
        </div>
      </section>

      <div v-if="canViewFinancial && summary.cost_missing_count > 0" class="mx-5 mt-3 flex items-start gap-2 rounded-xl border border-warning/30 bg-warning/5 px-4 py-2.5 text-[11px] leading-relaxed text-warning">
        <AlertTriangle :size="13" class="mt-0.5 shrink-0" />
        <span>{{ labels.costMissing.replace("{n}", String(summary.cost_missing_count)) }}</span>
      </div>

      <section v-if="canViewFinancial" class="px-5 pt-5">
        <div class="mb-2 flex items-center justify-between">
          <h2 class="text-sm font-black text-primary">{{ labels.topProducts }}</h2>
          <span class="text-[10px] text-muted">{{ labels.topProductsHint }}</span>
        </div>
        <div class="overflow-hidden rounded-xl border border-line bg-surface shadow-xs">
          <div v-if="!topProducts.length" class="px-4 py-5 text-center text-xs text-muted">
            {{ labels.noSales }}
          </div>
          <div
            v-for="(row, index) in topProducts"
            :key="row.oem || row.name || index"
            class="flex items-center gap-3 border-b border-line/60 px-4 py-3 last:border-0"
          >
            <span class="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-accent/10 font-mono text-[10px] font-black text-accent">
              {{ index + 1 }}
            </span>
            <div class="min-w-0 flex-1">
              <p class="truncate text-xs font-bold text-primary">{{ row.name || row.oem || "—" }}</p>
              <p class="mt-0.5 font-mono text-[10px] text-muted">
                {{ row.oem || "—" }} · {{ formatNumber(row.qty, 0) }} {{ labels.units }}
              </p>
            </div>
            <p class="shrink-0 font-mono text-sm font-black text-primary">{{ formatMoney(row.amount) }}</p>
          </div>
        </div>
      </section>

      <p v-if="loadError" class="px-5 pt-4 text-center text-[11px] text-danger">{{ loadError }}</p>
    </template>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from "vue";
import { AlertTriangle, ChevronRight } from "lucide-vue-next";
import { apiFetch } from "../utils/api";
import { formatMoney, formatNumber } from "../utils/money";
import { formatMarkupPct } from "../utils/margin";
import { localizeReactive, useI18n } from "../composables/useI18n";
import { usePermissions } from "../composables/usePermissions";

const labels = localizeReactive({
  netSales: "Ventas netas",
  collected: "Cobrado",
  orders: "Pedidos",
  avgTicket: "Ticket prom.",
  grossProfit: "Utilidad bruta",
  beforeExpenses: "antes de gastos",
  netProfit: "Utilidad neta",
  afterExpenses: "después de gastos",
  margin: "Margen s/ costo",
  markupHint: "Markup sobre costo",
  expenses: "Gastos",
  periodExpenses: "del período",
  inventoryCost: "Inventario a costo",
  inventoryRetail: "Inventario a venta",
  lowStock: "Bajo stock",
  lowStockHint: "productos ≤ 5",
  receivable: "Por cobrar",
  receivableHint: "saldo actual",
  topProducts: "Productos con más venta",
  topProductsHint: "por monto vendido",
  units: "unidades",
  noSales: "No hay ventas en este período",
  costMissing: "Hay {n} líneas sin costo registrado; la utilidad puede estar sobreestimada.",
  loadFailed: "No se pudo cargar el resumen.",
  today: "Hoy",
  sevenDays: "7 días",
  month: "Este mes",
  previousMonth: "Mes anterior",
});

const { currentLang } = useI18n();
const { hasPermission } = usePermissions();
const canViewFinancial = hasPermission("financial:view");

const isLoading = ref(true);
const loadError = ref("");
const summary = ref({});
const topProducts = ref([]);
const activePreset = ref("today");
const startDate = ref("");
const endDate = ref("");

const dateKey = (date) => {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
};

const presetRange = (key) => {
  const today = new Date();
  if (key === "today") return { start: dateKey(today), end: dateKey(today) };
  if (key === "7d") {
    const start = new Date(today);
    start.setDate(start.getDate() - 6);
    return { start: dateKey(start), end: dateKey(today) };
  }
  if (key === "month") {
    return {
      start: dateKey(new Date(today.getFullYear(), today.getMonth(), 1)),
      end: dateKey(today),
    };
  }
  const previous = new Date(today.getFullYear(), today.getMonth() - 1, 1);
  const previousEnd = new Date(today.getFullYear(), today.getMonth(), 0);
  return { start: dateKey(previous), end: dateKey(previousEnd) };
};

const presets = computed(() => [
  { key: "today", label: labels.today },
  { key: "7d", label: labels.sevenDays },
  { key: "month", label: labels.month },
  { key: "previous", label: labels.previousMonth },
]);

const rangeLabel = computed(() =>
  startDate.value && endDate.value ? `${startDate.value} → ${endDate.value}` : "",
);

const loadFallback = async () => {
  const res = await apiFetch("/api/dashboard/stats");
  if (!res.ok) throw new Error("dashboard_load_failed");
  const raw = await res.json();
  summary.value = {
    revenue_net: raw.todayNetSalesUSD ?? raw.todaySalesUSD ?? raw.today_sales_usd ?? 0,
    gross_profit: raw.todayProfitUSD ?? raw.today_profit_usd ?? 0,
    orders: raw.todayOrderCount ?? raw.today_order_count ?? 0,
    avg_ticket: raw.todayAvgTicketUSD ?? raw.today_avg_ticket_usd ?? 0,
    low_stock: raw.lowStockCount ?? raw.low_stock_count ?? 0,
  };
  topProducts.value = [];
};

const loadReport = async () => {
  isLoading.value = true;
  loadError.value = "";
  try {
    if (!canViewFinancial) {
      await loadFallback();
      return;
    }
    const params = new URLSearchParams({
      start_date: startDate.value,
      end_date: endDate.value,
      lang: currentLang.value || "es",
    });
    const res = await apiFetch(`/api/reports/center/summary?${params.toString()}`);
    if (!res.ok) throw new Error("report_load_failed");
    const data = await res.json();
    summary.value = data.summary || {};
    topProducts.value = Array.isArray(data.top_products) ? data.top_products : [];
  } catch (error) {
    loadError.value = labels.loadFailed;
    summary.value = {};
    topProducts.value = [];
  } finally {
    isLoading.value = false;
  }
};

const openClients = () => {
  if (!hasPermission("clients:view")) return;
  window.dispatchEvent(new CustomEvent("switch-mobile-tab", { detail: "clients" }));
};

const applyPreset = (key) => {
  activePreset.value = key;
  const range = presetRange(key);
  startDate.value = range.start;
  endDate.value = range.end;
  loadReport();
};

const refresh = () => loadReport();
defineExpose({ refresh });

onMounted(() => {
  const range = presetRange(activePreset.value);
  startDate.value = range.start;
  endDate.value = range.end;
  loadReport();
});
</script>
