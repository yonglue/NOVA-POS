<template>
  <div class="pb-2">
    <section v-if="canViewFinancial" class="px-4 pt-4">
      <div class="flex items-center gap-1.5 overflow-x-auto [&::-webkit-scrollbar]:hidden">
        <MobileChip
          v-for="preset in presets"
          :key="preset.key"
          :active="activePreset === preset.key"
          @click="applyPreset(preset.key)"
        >
          {{ preset.label }}
        </MobileChip>
      </div>
      <p v-if="activePreset !== 'today' && rangeLabel" class="mt-1.5 font-mono text-[10px] text-muted">{{ rangeLabel }}</p>
    </section>

    <div v-if="isLoading" class="space-y-3 px-4 py-4">
      <div class="h-24 animate-pulse rounded-xl bg-surface-muted"></div>
      <div class="h-24 animate-pulse rounded-xl bg-surface-muted"></div>
      <div class="grid grid-cols-2 gap-3">
        <div class="h-16 animate-pulse rounded-xl bg-surface-muted"></div>
        <div class="h-16 animate-pulse rounded-xl bg-surface-muted"></div>
      </div>
    </div>

    <div v-else-if="loadError" class="px-4 py-10 text-center">
      <p class="text-xs font-semibold text-danger">{{ loadError }}</p>
      <MobileButton variant="secondary" size="sm" class="mt-3" @click="loadReport">
        {{ $tv("Reintentar") }}
      </MobileButton>
    </div>

    <template v-else>
      <section class="px-4 pt-4">
        <div class="relative overflow-hidden rounded-xl border border-white/10 bg-hero px-3.5 py-3 shadow-lg">
          <div class="pointer-events-none absolute -right-8 -top-10 h-32 w-32 rounded-full bg-accent/20 blur-3xl"></div>
          <div class="relative">
            <div class="flex items-center justify-between gap-3">
              <p class="min-w-0 truncate text-[10px] font-bold uppercase tracking-widest text-white/70">{{ labels.netSales }}</p>
              <div v-if="canViewFinancial && billingRate" class="flex shrink-0 flex-col items-end gap-1">
                <div :title="labels.appliedRateHint" class="inline-flex items-center rounded-lg border border-white/10 bg-white/10 px-2 py-1 text-[9px] font-semibold text-white/70 backdrop-blur">
                  {{ billingRateDate }}
                  <span class="ml-1 font-mono font-bold tabular-nums text-white">{{ formatNumber(billingRate) }}</span>
                </div>
                <div v-if="referenceRate" :title="labels.referenceRateHint" class="inline-flex items-center rounded-lg border border-white/10 bg-white/10 px-2 py-1 text-[9px] font-semibold text-white/70 backdrop-blur">
                  {{ referenceRateDate }}
                  <span class="ml-1 font-mono font-bold tabular-nums text-white">{{ formatNumber(referenceRate) }}</span>
                </div>
              </div>
            </div>
            <p class="mt-1.5 truncate font-mono text-[34px] font-black leading-none tracking-tight tabular-nums text-white" :title="formatMoney(summary.revenue_net)">
              {{ compactMoney(summary.revenue_net) }}
            </p>
            <div class="mt-2.5 grid divide-x divide-white/10 rounded-lg bg-white/[0.06] px-2 py-1.5" :class="canViewFinancial ? 'grid-cols-3' : 'grid-cols-2'">
              <div v-if="canViewFinancial" class="min-w-0 px-2 first:pl-0">
                <p class="truncate text-[9px] font-bold uppercase tracking-wide text-white/55">{{ labels.collected }}</p>
                <p class="mt-1 truncate font-mono text-[13px] font-black tabular-nums text-white" :title="formatMoney(summary.collected)">{{ compactMoney(summary.collected) }}</p>
              </div>
              <div class="min-w-0 px-2 last:pr-0" :class="!canViewFinancial ? 'first:pl-0' : ''">
                <p class="truncate text-[9px] font-bold uppercase tracking-wide text-white/55">{{ labels.orders }}</p>
                <p class="mt-1 truncate font-mono text-[13px] font-black tabular-nums text-white">{{ formatNumber(summary.orders, 0) }}</p>
              </div>
              <div class="min-w-0 px-2 last:pr-0">
                <p class="truncate text-[9px] font-bold uppercase tracking-wide text-white/55">{{ labels.avgTicket }}</p>
                <p class="mt-1 truncate font-mono text-[13px] font-black tabular-nums text-white" :title="formatMoney(summary.avg_ticket)">{{ formatMoney(summary.avg_ticket) }}</p>
              </div>
            </div>
          </div>
        </div>
      </section>

      <!-- 快捷卡 2×2：应收、低库存、净利、库存价值，一眼看完老板最关心的 4 个数字 -->
      <section class="grid gap-3 px-4 pt-3" :class="canViewFinancial ? 'grid-cols-2' : 'grid-cols-1'">
        <MobileStatCard
          v-if="canViewFinancial"
          :label="labels.receivable"
          :value="compactMoney(summary.ar)"
          :hint="labels.receivableHint"
          :title="formatMoney(summary.ar)"
          tone="danger"
          :clickable="hasPermission('clients:view')"
          @click="openClients"
        />

        <MobileStatCard
          :label="labels.lowStock"
          :value="formatNumber(summary.low_stock, 0)"
          :hint="labels.lowStockHint"
          tone="warning"
          :clickable="canViewInventory"
          @click="openInventory"
        />

        <MobileStatCard
          v-if="canViewFinancial && hasPermission('data:profit_view')"
          :label="labels.netProfit"
        >
          <span class="flex min-w-0 items-center gap-1.5" :title="formatMoney(summary.net_profit)">
            <span class="truncate font-mono text-xl font-black leading-tight tabular-nums" :class="netProfitTone">{{ compactMoney(summary.net_profit) }}</span>
            <span
              v-if="hasPermission('data:cost_view')"
              :title="labels.margin"
              class="shrink-0 rounded bg-info/10 px-1.5 py-0.5 font-mono text-[9px] font-black leading-none text-info"
            >{{ formatMarkupPct(summary.margin) }}</span>
          </span>
          <template #extra>
            <div class="grid grid-cols-2 gap-2">
              <div class="min-w-0">
                <p class="truncate text-[9px] text-muted">{{ labels.grossProfit }}</p>
                <p class="truncate font-mono text-[10px] font-bold tabular-nums" :class="netProfitTone" :title="formatMoney(summary.gross_profit)">{{ compactMoney(summary.gross_profit) }}</p>
              </div>
              <div class="min-w-0">
                <p class="truncate text-[9px] text-muted">{{ labels.expenses }}</p>
                <p class="truncate font-mono text-[10px] font-bold tabular-nums text-warning" :title="formatMoney(summary.expenses)">{{ compactMoney(summary.expenses) }}</p>
              </div>
            </div>
          </template>
        </MobileStatCard>

        <MobileStatCard
          v-if="canViewFinancial && hasPermission('data:cost_view')"
          :label="labels.inventory"
          :value="compactMoney(summary.inventory_cost)"
          :hint="labels.currentValue"
          :title="formatMoney(summary.inventory_cost)"
          tone="success"
          :clickable="canViewInventory"
          @click="openInventory"
        />
      </section>

      <div v-if="canViewFinancial && summary.cost_missing_count > 0" class="mx-4 mt-2 flex items-center gap-1.5 rounded-lg border border-warning/30 bg-warning/5 px-3 py-1.5 text-[10px] leading-snug text-warning">
        <AlertTriangle :size="12" class="shrink-0" />
        <span class="leading-snug">{{ labels.costMissing.replace("{n}", String(summary.cost_missing_count)) }}</span>
      </div>

      <section v-if="canViewFinancial" class="px-4 pt-4">
        <MobileSectionTitle :title="labels.topProducts" class="mb-2">
          <template #right>
            <span class="text-[10px] text-muted">{{ labels.topProductsHint }}</span>
          </template>
        </MobileSectionTitle>
        <div class="overflow-hidden rounded-xl border border-line bg-surface shadow-xs">
          <MobileEmpty v-if="!topProducts.length" :text="labels.noSales" class="!py-8" />
          <div
            v-for="(row, index) in visibleTopProducts"
            :key="row.oem || row.name || index"
            class="flex items-center gap-3 border-b border-line/60 px-3 py-2.5 last:border-0"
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
                <p class="shrink-0 font-mono text-[11px] font-black tabular-nums text-primary">{{ formatMoney(row.amount) }}</p>
              </div>
            </div>
          </div>
          <div v-if="hasMoreTopProducts" class="border-t border-line/60 p-1.5">
            <MobileButton variant="ghost" size="sm" block @click="showAllTop = !showAllTop">
              {{ showAllTop ? labels.viewLess : labels.viewAll }}
            </MobileButton>
          </div>
        </div>
      </section>
    </template>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from "vue";
import { AlertTriangle } from "lucide-vue-next";
import { apiFetch } from "../utils/api";
import { formatCompactMoney, formatMoney, formatNumber } from "../utils/money";
import { formatMarkupPct } from "../utils/margin";
import { localize, localizeReactive, useI18n } from "../composables/useI18n";
import { usePermissions } from "../composables/usePermissions";
import MobileButton from "./ui/MobileButton.vue";
import MobileChip from "./ui/MobileChip.vue";
import MobileEmpty from "./ui/MobileEmpty.vue";
import MobileSectionTitle from "./ui/MobileSectionTitle.vue";
import MobileStatCard from "./ui/MobileStatCard.vue";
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
  month: "Mes",
  previousMonth: "Mes anterior",
  appliedRateHint: "Se usa para facturar hoy.",
  referenceRateHint: "Solo referencia; entra en vigor mañana.",
});

const { currentLang } = useI18n();
const { hasPermission } = usePermissions();
const canViewFinancial = computed(() => hasPermission("financial:view"));
const canViewInventory = computed(() => hasPermission("parts:view"));

const isLoading = ref(true);
const loadError = ref("");
const summary = ref({});
const topProducts = ref([]);
const rates = ref({ billing: 0, reference: 0, lockDate: "" });
const activePreset = ref("today");
const startDate = ref("");
const endDate = ref("");
const showAllTop = ref(false);
let reportRequestId = 0;

const localeMap = { es: "es-VE", zh: "zh-CN", en: "en-US" };
const formatRangeDate = (iso) => {
  if (!iso) return "";
  const [year, month, day] = iso.split("-").map(Number);
  if (!year || !month || !day) return iso;
  try {
    return new Date(year, month - 1, day).toLocaleDateString(localeMap[currentLang.value] || "es-VE", {
      day: "numeric",
      month: "short",
      year: "numeric",
    });
  } catch {
    return iso;
  }
};

const formatRateDate = (iso) => {
  const [, month, day] = String(iso || "").split("-");
  return month && day ? `${day}/${month}` : iso;
};
const billingRateDate = computed(() => formatRateDate(rates.value.lockDate || veDateKey()));
const referenceRateDate = computed(() => formatRateDate(veAddDays(rates.value.lockDate || veDateKey(), 1)));
const billingRate = computed(() => Number(rates.value.billing) || Number(summary.value.bcv_rate) || 0);
const referenceRate = computed(() => Number(rates.value.reference) || billingRate.value);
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
  startDate.value && endDate.value
    ? `${formatRangeDate(startDate.value)} → ${formatRangeDate(endDate.value)}`
    : "",
);

const loadFallback = async () => {
  const res = await apiFetch("/api/dashboard/stats", { silent: true });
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
  const requestId = ++reportRequestId;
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
    const res = await apiFetch(`/api/reports/center/summary?${params.toString()}`, { silent: true });
    if (!res.ok) throw new Error("report_load_failed");
    const data = await res.json();
    if (requestId !== reportRequestId) return;
    summary.value = data.summary || {};
    topProducts.value = Array.isArray(data.top_products) ? data.top_products : [];
  } catch (error) {
    if (requestId !== reportRequestId) return;
    loadError.value = localize("No se pudo cargar el resumen.");
    summary.value = {};
    topProducts.value = [];
  } finally {
    if (requestId === reportRequestId) isLoading.value = false;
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

const loadRates = async () => {
  if (!canViewFinancial.value) return;
  try {
    const res = await apiFetch("/api/settings/bcv-rate?force_refresh=true", { silent: true });
    if (!res.ok) return;
    const data = await res.json();
    rates.value = {
      billing: Number(data.rate) || 0,
      reference: Number(data.reference_rate) || 0,
      lockDate: data.lock_date || "",
    };
  } catch {
    // 汇率参考不影响报表加载；失败时沿用已有值
  }
};

const refresh = () => Promise.allSettled([loadReport(), loadRates()]);
defineExpose({ refresh });

onMounted(() => {
  const range = presetRange(activePreset.value);
  startDate.value = range.start;
  endDate.value = range.end;
  loadReport();
  loadRates();
});
</script>