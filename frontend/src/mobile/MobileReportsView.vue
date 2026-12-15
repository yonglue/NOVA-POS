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
      <p v-if="activePreset !== 'today' && rangeLabel" class="mt-1.5 font-mono text-[10px] text-muted">{{ rangeLabel }}</p>
    </section>

    <div v-if="isLoading" class="space-y-3 px-5 py-4">
      <div class="h-24 animate-pulse rounded-xl bg-surface-muted"></div>
      <div class="h-24 animate-pulse rounded-xl bg-surface-muted"></div>
      <div class="grid grid-cols-2 gap-3">
        <div class="h-16 animate-pulse rounded-xl bg-surface-muted"></div>
        <div class="h-16 animate-pulse rounded-xl bg-surface-muted"></div>
      </div>
    </div>

    <template v-else>
      <section class="px-5 pt-4">
        <div class="relative overflow-hidden rounded-xl bg-hero p-4 shadow-lg border border-white/10">
          <div class="absolute -right-8 -top-10 h-32 w-32 rounded-full bg-accent/20 blur-3xl"></div>
          <div v-if="summary.bcv_rate" class="absolute right-4 top-4 z-10 rounded-lg border border-white/10 bg-white/10 px-2 py-1 text-[10px] font-semibold text-white/75 backdrop-blur">
            BCV <span class="ml-1 font-mono font-bold text-white">{{ formatNumber(summary.bcv_rate) }}</span>
          </div>
          <div class="relative">
            <p class="text-[10px] font-bold uppercase tracking-widest text-sky-300">{{ labels.netSales }}</p>
            <p class="mt-1 font-mono text-[32px] font-black leading-none tracking-tight text-white" :title="formatMoney(summary.revenue_net)">
              {{ compactMoney(summary.revenue_net) }}
            </p>
            <div class="mt-3 grid gap-2 border-t border-white/10 pt-2" :class="canViewFinancial ? 'grid-cols-3' : 'grid-cols-2'">
              <div v-if="canViewFinancial" class="min-w-0">
                <p class="text-[10px] text-white/60">{{ labels.collected }}</p>
                <p class="truncate font-mono text-sm font-bold text-white" :title="formatMoney(summary.collected)">{{ compactMoney(summary.collected) }}</p>
              </div>
              <div class="min-w-0">
                <p class="text-[10px] text-white/60">{{ labels.orders }}</p>
                <p class="truncate font-mono text-sm font-bold text-white">{{ formatNumber(summary.orders, 0) }}</p>
              </div>
              <div class="min-w-0">
                <p class="text-[10px] text-white/60">{{ labels.avgTicket }}</p>
                <p class="truncate font-mono text-sm font-bold text-white">{{ formatMoney(summary.avg_ticket) }}</p>
              </div>
            </div>
          </div>
        </div>
      </section>

      <!-- 快捷卡 2×2：应收、低库存、净利、库存价值，一眼看完老板最关心的 4 个数字 -->
      <section class="grid gap-3 px-5 pt-3" :class="canViewFinancial ? 'grid-cols-2' : 'grid-cols-1'">
        <div
          v-if="canViewFinancial"
          @click="openClients"
          role="button"
          class="rounded-xl border border-line bg-surface p-3 text-left transition-transform"
          :class="hasPermission('clients:view') ? 'cursor-pointer active:scale-95' : ''"
        >
          <p class="flex items-center justify-between gap-1 text-[10px] font-bold uppercase tracking-wider text-muted">
            <span class="truncate">{{ labels.receivable }}</span>
            <ChevronRight v-if="hasPermission('clients:view')" :size="12" class="shrink-0 text-muted" />
          </p>
          <p class="mt-1 truncate font-mono text-xl font-black leading-tight text-danger" :title="formatMoney(summary.ar)">
            {{ compactMoney(summary.ar) }}
          </p>
          <p class="mt-0.5 truncate text-[10px] text-muted">{{ labels.receivableHint }}</p>
        </div>

        <div
          @click="openInventory"
          role="button"
          class="rounded-xl border border-warning/30 bg-warning/5 p-3 text-left transition-transform"
          :class="canViewInventory ? 'cursor-pointer active:scale-95' : ''"
        >
          <p class="flex items-center justify-between gap-1 text-[10px] font-bold uppercase tracking-wider text-warning">
            <span class="truncate">{{ labels.lowStock }}</span>
            <ChevronRight v-if="canViewInventory" :size="12" class="shrink-0 text-warning/80" />
          </p>
          <p class="mt-1 font-mono text-xl font-black leading-tight text-warning">{{ formatNumber(summary.low_stock, 0) }}</p>
          <p class="mt-0.5 truncate text-[10px] text-muted">{{ labels.lowStockHint }}</p>
        </div>

        <div v-if="canViewFinancial && hasPermission('data:profit_view')" class="rounded-xl border border-line bg-surface p-3">
          <p class="truncate text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.netProfit }}</p>
          <p class="mt-1 flex items-center gap-1.5">
            <span class="truncate font-mono text-xl font-black leading-tight" :class="netProfitTone" :title="formatMoney(summary.net_profit)">{{ compactMoney(summary.net_profit) }}</span>
            <span
              v-if="hasPermission('data:cost_view')"
              :title="labels.margin"
              class="shrink-0 rounded bg-info/10 px-1.5 py-0.5 font-mono text-[9px] font-black leading-none text-info"
            >{{ formatMarkupPct(summary.margin) }}</span>
          </p>
          <div class="mt-1.5 grid grid-cols-2 gap-2 border-t border-line/60 pt-1.5">
            <div class="min-w-0">
              <p class="truncate text-[9px] text-muted">{{ labels.grossProfit }}</p>
              <p class="truncate font-mono text-[10px] font-bold" :class="netProfitTone" :title="formatMoney(summary.gross_profit)">{{ compactMoney(summary.gross_profit) }}</p>
            </div>
            <div class="min-w-0">
              <p class="truncate text-[9px] text-muted">{{ labels.expenses }}</p>
              <p class="truncate font-mono text-[10px] font-bold text-warning" :title="formatMoney(summary.expenses)">{{ compactMoney(summary.expenses) }}</p>
            </div>
          </div>
        </div>

        <button
          v-if="canViewFinancial && hasPermission('data:cost_view')"
          type="button"
          @click="openInventory"
          class="rounded-xl border border-success/30 bg-success/5 p-3 text-left transition-transform"
          :class="canViewInventory ? 'active:scale-95' : 'cursor-default'"
        >
          <span class="flex items-center justify-between gap-1 text-[10px] font-bold uppercase tracking-wider text-success">
            <span class="truncate">{{ labels.inventory }}</span>
            <ChevronRight v-if="canViewInventory" :size="12" class="shrink-0 text-success" />
          </span>
          <span class="mt-1 block truncate font-mono text-xl font-black leading-tight text-success" :title="formatMoney(summary.inventory_cost)">
            {{ compactMoney(summary.inventory_cost) }}
          </span>
          <span class="mt-0.5 block truncate text-[10px] text-muted">{{ labels.currentValue }}</span>
        </button>
      </section>

      <div v-if="canViewFinancial && summary.cost_missing_count > 0" class="mx-5 mt-2 flex items-center gap-1.5 rounded-lg border border-warning/30 bg-warning/5 px-3 py-1.5 text-[10px] leading-snug text-warning">
        <AlertTriangle :size="12" class="shrink-0" />
        <span class="leading-snug">{{ labels.costMissing.replace("{n}", String(summary.cost_missing_count)) }}</span>
      </div>

      <section v-if="canViewFinancial" class="px-5 pt-4">
        <div class="mb-2 flex items-center justify-between">
          <h2 class="text-sm font-black text-primary">{{ labels.topProducts }}</h2>
          <span class="text-[10px] text-muted">{{ labels.topProductsHint }}</span>
        </div>
        <div class="overflow-hidden rounded-xl border border-line bg-surface shadow-xs">
          <div v-if="!topProducts.length" class="px-4 py-5 text-center text-xs text-muted">
            {{ labels.noSales }}
          </div>
          <div
            v-for="(row, index) in visibleTopProducts"
            :key="row.oem || row.name || index"
            class="flex items-center gap-3 border-b border-line/60 px-4 py-2.5 last:border-0"
          >
            <span class="flex h-6 w-6 shrink-0 items-center justify-center rounded-md bg-accent/10 font-mono text-[10px] font-black text-accent">
              {{ index + 1 }}
            </span>
            <div class="min-w-0 flex-1">
              <p class="truncate text-[11px] font-bold text-primary">{{ row.name || row.oem || "—" }}</p>
              <div class="mt-0.5 flex items-center justify-between gap-2">
                <p class="truncate font-mono text-[10px] text-muted">
                  {{ row.oem || "—" }} · {{ formatNumber(row.qty, 0) }} {{ labels.units }}
                </p>
                <p class="shrink-0 font-mono text-[11px] font-black text-primary">{{ formatMoney(row.amount) }}</p>
              </div>
            </div>
          </div>
          <button
            v-if="hasMoreTopProducts"
            type="button"
            @click="showAllTop = !showAllTop"
            class="w-full border-t border-line/60 px-4 py-2.5 text-[10px] font-bold text-accent active:bg-surface-muted"
          >
            {{ showAllTop ? labels.viewLess : labels.viewAll }}
          </button>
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
import { formatCompactMoney, formatMoney, formatNumber } from "../utils/money";
import { formatMarkupPct } from "../utils/margin";
import { localizeReactive, useI18n } from "../composables/useI18n";
import { usePermissions } from "../composables/usePermissions";
import {
  veAddDays,
  veDateKey,
  veMonthStart,
  vePreviousMonthRange,
} from "../utils/veDate";

const labels = localizeReactive({
  netSales: "Ventas netas",
  collected: "Cobrado",
  orders: "Pedidos",
  avgTicket: "Ticket prom.",
  grossProfit: "Utilidad bruta",
  netProfit: "Utilidad neta",
  afterExpenses: "después de gastos",
  margin: "Margen s/ costo",
  expenses: "Gastos",
  inventory: "Inventario",
  inventoryCost: "Inventario a costo",
  currentValue: "Valor actual",
  lowStock: "Bajo stock",
  lowStockHint: "productos ≤ 5",
  receivable: "Por cobrar",
  receivableHint: "saldo actual",
  topProducts: "Productos con más venta",
  topProductsHint: "por monto vendido",
  units: "unidades",
  noSales: "No hay ventas en este período",
  viewAll: "Ver todos",
  viewLess: "Ver menos",
  costMissing: "Hay {n} líneas sin costo registrado; la utilidad puede estar sobreestimada.",
  loadFailed: "No se pudo cargar el resumen.",
  today: "Hoy",
  sevenDays: "7 días",
  month: "Este mes",
  previousMonth: "Mes anterior",
});

const { currentLang } = useI18n();
const { hasPermission } = usePermissions();
const canViewFinancial = computed(() => hasPermission("financial:view"));
const canViewInventory = computed(() => hasPermission("parts:view"));

const isLoading = ref(true);
const loadError = ref("");
const summary = ref({});
const topProducts = ref([]);
const activePreset = ref("today");
const startDate = ref("");
const endDate = ref("");
const showAllTop = ref(false);

const compactMoney = (value) => formatCompactMoney(value);
const netProfitTone = computed(() =>
  Number(summary.value.net_profit) < 0 ? "text-danger" : "text-success",
);
const visibleTopProducts = computed(() =>
  showAllTop.value ? topProducts.value : topProducts.value.slice(0, 3),
);
const hasMoreTopProducts = computed(() => topProducts.value.length > 3);

const presetRange = (key) => {
  const today = veDateKey();
  if (key === "today") return { start: today, end: today };
  if (key === "7d") {
    return { start: veAddDays(today, -6), end: today };
  }
  if (key === "month") {
    return {
      start: veMonthStart(today),
      end: today,
    };
  }
  return vePreviousMonthRange(today);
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
    if (!canViewFinancial.value) {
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

const openInventory = () => {
  if (!hasPermission("parts:view")) return;
  window.dispatchEvent(new CustomEvent("switch-mobile-tab", { detail: "products" }));
};

const applyPreset = (key) => {
  activePreset.value = key;
  showAllTop.value = false;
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
