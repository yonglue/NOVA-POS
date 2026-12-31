<template>
  <div class="relative">
    <Transition name="cost-toast">
      <div
        v-if="showCostToast && costIncomplete"
        data-testid="cost-incomplete-banner"
        role="status"
        aria-live="polite"
        class="fixed left-4 right-4 z-[var(--mobile-z-toast)] flex items-start gap-2 rounded-xl border border-warning/50 bg-surface px-3 py-2.5 text-[11px] font-semibold leading-relaxed text-warning shadow-2xl"
        :style="{ top: 'calc(env(safe-area-inset-top) + 10px)' }"
      >
        <TriangleAlert :size="15" class="mt-0.5 shrink-0" />
        <span class="min-w-0 flex-1">
          {{ labels.costMissing.replace("{n}", String(summary.cost_missing_count || 0)) }}
        </span>
        <button
          type="button"
          :aria-label="$tv('Cerrar')"
          class="-my-1.5 -mr-1.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-full text-warning/80 transition-colors active:bg-warning/15"
          @click="hideCostToast"
        >
          <X :size="14" />
        </button>
      </div>
    </Transition>

    <section v-if="canViewFinancial" class="flex items-center gap-1.5 px-3 pt-2.5">
      <div class="min-w-0 flex-1">
        <MobilePeriodPicker
          :preset="activePreset"
          :start-date="startDate"
          :end-date="endDate"
          :show-range-label="false"
          @change="onPeriodChange"
        />
      </div>
      <MobileIconButton
        v-if="canViewReportCenter"
        :aria-label="$tv('Centro de reportes')"
        :title="$tv('Centro de reportes')"
        data-testid="btn-mobile-report-center"
        tone="outline"
        class="!h-9 !w-9"
        @click="reportCenterOpen = true"
      >
        <BarChart3 :size="18" />
      </MobileIconButton>
      <MobileIconButton
        v-if="canExportSummary"
        :aria-label="$tv('Exportar Reporte')"
        :title="$tv('Exportar Reporte')"
        :disabled="isLoading || isRefreshing"
        data-testid="btn-mobile-report-export"
        tone="outline"
        class="!h-9 !w-9"
        @click="exportSheetOpen = true"
      >
        <Download :size="18" />
      </MobileIconButton>
    </section>

    <div
      v-if="staleError"
      data-testid="report-stale-error"
      role="status"
      class="mx-3 mt-2 flex items-center justify-between gap-2 rounded-xl border border-danger/30 bg-danger/10 px-3 py-2 text-[11px] font-semibold text-danger"
    >
      <span class="min-w-0 flex-1">{{ staleError }}</span>
      <button
        type="button"
        class="shrink-0 rounded-lg px-2 py-1 font-bold underline underline-offset-2 active:opacity-70"
        @click="loadReport()"
      >
        {{ $tv("Reintentar") }}
      </button>
    </div>

    <div v-if="isLoading" class="space-y-2 px-3 py-2.5">
      <div class="h-24 animate-pulse rounded-xl bg-surface-muted"></div>
      <div class="h-24 animate-pulse rounded-xl bg-surface-muted"></div>
      <div class="grid grid-cols-2 gap-3">
        <div class="h-16 animate-pulse rounded-xl bg-surface-muted"></div>
        <div class="h-16 animate-pulse rounded-xl bg-surface-muted"></div>
      </div>
    </div>

    <div v-else-if="loadError" class="px-3 py-10 text-center">
      <p class="text-xs font-semibold text-danger">{{ loadError }}</p>
      <MobileButton variant="secondary" size="sm" class="mt-3" @click="loadReport">
        {{ $tv("Reintentar") }}
      </MobileButton>
    </div>

    <template v-else>
      <div
        class="transition-opacity duration-150"
        :class="isRefreshing ? 'opacity-60' : 'opacity-100'"
        :aria-busy="isRefreshing"
      >
      <section class="px-3 pt-2.5">
        <MobileSummaryBanner :show-meta="showRateColumn">
          <template v-if="periodBannerLabel" #header>
            <span
              data-testid="report-period-badge"
              class="inline-flex items-center gap-1 whitespace-nowrap font-mono text-[10px] font-semibold leading-none tabular-nums text-white/65"
            >
              <CalendarDays :size="11" class="shrink-0 opacity-80" aria-hidden="true" />
              <span>{{ periodBannerLabel }}</span>
            </span>
          </template>
          <div class="grid grid-cols-2 gap-2">
            <div class="min-w-0">
              <p class="truncate text-[10px] font-bold uppercase tracking-wider text-white/75">{{ labels.salesWithoutTax }}</p>
              <p
                data-testid="sales-without-tax"
                class="mt-1.5 truncate font-mono text-[19px] font-black leading-none tracking-tight tabular-nums text-white min-[380px]:text-[21px]"
                :title="formatMoney(summary.revenue_net)"
              >{{ compactMoney(summary.revenue_net) }}</p>
            </div>
            <div class="min-w-0 border-l border-white/15 pl-2.5">
              <p class="truncate text-[10px] font-bold uppercase tracking-wider text-white/75">{{ labels.salesWithTax }}</p>
              <p
                data-testid="sales-with-tax"
                class="mt-1.5 truncate font-mono text-[19px] font-black leading-none tracking-tight tabular-nums text-white min-[380px]:text-[21px]"
                :title="formatMoney(summary.revenue_total)"
              >{{ compactMoney(summary.revenue_total) }}</p>
            </div>
          </div>
          <template #meta>
            <div data-testid="rate-column" class="min-w-0">
              <p class="truncate text-[10px] font-bold uppercase leading-none tracking-wider text-white/65">{{ labels.rate }}</p>
              <!-- 汇率未返回时只占位，不阻塞销售数字；返回且有效才显示芯片，未更新则收起 -->
              <div v-if="!ratesSettled" data-testid="rate-placeholder" class="mt-1" aria-hidden="true">
                <span class="block h-[17px] w-16 animate-pulse rounded-md border border-white/10 bg-white/10"></span>
              </div>
              <div v-else class="mt-0.5 flex flex-col gap-0.5">
                <div
                  v-if="showBillingRate"
                  data-testid="billing-rate-chip"
                  :title="labels.appliedRateHint"
                  class="whitespace-nowrap rounded-md border border-white/10 bg-white/10 px-1.5 py-0.5 font-mono text-[10px] font-semibold leading-none tabular-nums text-white/75"
                >
                  {{ labels.today }} <span class="font-bold text-white">{{ formatNumber(billingRate) }}</span>
                </div>
                <div
                  v-if="showReferenceRate"
                  data-testid="reference-rate-chip"
                  :title="labels.referenceRateHint"
                  class="whitespace-nowrap rounded-md border border-white/10 bg-white/10 px-1.5 py-0.5 font-mono text-[10px] font-semibold leading-none tabular-nums text-white/75"
                >
                  {{ referenceRateLabel }} <span class="font-bold text-white">{{ formatNumber(referenceRate) }}</span>
                </div>
              </div>
            </div>
          </template>
        </MobileSummaryBanner>
      </section>

      <!-- 快捷卡 2×2：应收、低库存、净利、库存价值，一眼看完老板最关心的 4 个数字 -->
      <section class="grid gap-2 px-3 pt-3" :class="canViewFinancial ? 'grid-cols-2' : 'grid-cols-1'">
        <MobileStatCard
          v-if="canViewFinancial"
          :label="labels.receivable"
          :value="compactMoney(summary.ar)"
          :title="formatMoney(summary.ar)"
          tone="danger"
          :clickable="hasPermission('clients:view')"
          @click="openCollections"
        />

        <MobileStatCard
          :label="labels.lowStock"
          :value="formatNumber(summary.low_stock, 0)"
          tone="warning"
          :clickable="canViewInventory"
          @click="openLowStock"
        />

        <MobileStatCard
          v-if="canViewFinancial && hasPermission('data:profit_view')"
          :label="labels.netProfit"
        >
          <span class="flex min-w-0 items-center gap-1" :title="summary.net_profit == null ? 'N/D' : formatMoney(summary.net_profit)">
            <span class="truncate font-mono text-xl font-black leading-tight tabular-nums" :class="netProfitTone">{{ summary.net_profit == null ? 'N/D' : compactMoney(summary.net_profit) }}</span>
            <span
              v-if="hasPermission('data:cost_view')"
              :title="labels.margin"
              class="shrink-0 rounded bg-info/10 px-1 py-0.5 font-mono text-[10px] font-black leading-none text-info"
            >{{ formatMarkupPct(summary.margin) }}</span>
          </span>
        </MobileStatCard>

        <MobileStatCard
          v-if="canViewFinancial && hasPermission('data:cost_view')"
          :label="labels.inventory"
          :value="compactMoney(summary.inventory_cost)"
          :title="formatMoney(summary.inventory_cost)"
          tone="success"
          :clickable="canViewInventory"
          @click="openInventory"
        />
      </section>
      </div>
    </template>

    <MobileCollectionsSheet
      v-if="openedSheets.collections"
      :open="collectionsOpen"
      @close="collectionsOpen = false"
    />

    <MobileReportCenterSheet
      v-if="openedSheets.reportCenter"
      :open="reportCenterOpen"
      :start-date="startDate"
      :end-date="endDate"
      :active-preset="activePreset"
      @close="reportCenterOpen = false"
    />

    <MobileExportSheet
      v-if="openedSheets.export"
      :open="exportSheetOpen"
      :title="$tv('Exportar Reporte')"
      :default-lang="currentLang"
      :allowed-formats="['xlsx', 'csv', 'pdf']"
      @cancel="exportSheetOpen = false"
      @confirm="handleReportExportConfirm"
    />
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onDeactivated, reactive, ref, watch } from "vue";
import { keepPreviousData, useQuery } from "@tanstack/vue-query";
import { BarChart3, CalendarDays, Download, TriangleAlert, X } from "lucide-vue-next";
import { fetchMobileCached } from "./offline";
import { formatCompactMoney, formatMoney, formatNumber } from "../utils/money";
import { formatMarkupPct } from "../utils/margin";
import { localize, localizeReactive, useI18n } from "../composables/useI18n";
import { usePermissions } from "../composables/usePermissions";
import { useNotifications } from "../composables/useNotifications";
import { useExports } from "../composables/useExports";
import { useClientsChanged } from "../composables/useClientsSync";
import MobileButton from "./ui/MobileButton.vue";
import MobileIconButton from "./ui/MobileIconButton.vue";
import MobilePeriodPicker from "./ui/MobilePeriodPicker.vue";

import MobileStatCard from "./ui/MobileStatCard.vue";
import MobileSummaryBanner from "./ui/MobileSummaryBanner.vue";
import { defineMobileAsyncSheet } from "./ui/asyncSheet";

const MobileCollectionsSheet = defineMobileAsyncSheet(() => import("./MobileCollectionsSheet.vue"));
const MobileReportCenterSheet = defineMobileAsyncSheet(() => import("./MobileReportCenterSheet.vue"));
const MobileExportSheet = defineMobileAsyncSheet(() => import("./ui/MobileExportSheet.vue"));
import {
  veAddDays,
  veDateKey,
  veMonthStart,
} from "../utils/veDate";
import { formatCompactPeriodRange } from "./dateFormat";

const labels = localizeReactive({
  sales: "Ventas",
  salesWithTax: "Con IVA",
  salesWithoutTax: "Sin IVA",
  rate: "Tasa",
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
  lowStockHint: "bajo stock (sin agotados)",
  receivable: "Por cobrar",
  receivableHint: "saldo actual",
  topProducts: "Productos con más venta",
  topProductsHint: "por monto vendido",
  units: "unidades",
  noSales: "No hay ventas en este período",
  viewAll: "Ver todos",
  viewLess: "Ver menos",
  costMissing: "Hay {n} línea(s) sin costo registrado; la ganancia se muestra N/D hasta registrar el costo.",
  loadFailed: "No se pudo cargar el resumen.",
  today: "Hoy",
  tomorrow: "Mañana",
  sevenDays: "7 días",
  month: "Este mes",
  allTime: "Todo",
  appliedRateHint: "Se usa para facturar hoy.",
  referenceRateHint: "Solo referencia; entra en vigor mañana.",
});

const emit = defineEmits(["top-products"]);

const { currentLang } = useI18n();
const { hasPermission } = usePermissions();
const { showToast } = useNotifications();
const { exportReportes } = useExports();
const canViewFinancial = computed(() => hasPermission("financial:view"));
const canViewInventory = computed(() => hasPermission("parts:view"));
const canExportSummary = computed(
  () =>
    canViewFinancial.value &&
    hasPermission("data:cost_view") &&
    hasPermission("data:profit_view"),
);
const canViewReportCenter = computed(() =>
  ["financial:view", "procurement:view", "clients:view"].some((permission) => hasPermission(permission)),
);
const exportSheetOpen = ref(false);
const collectionsOpen = ref(false);
const reportCenterOpen = ref(false);

const openedSheets = reactive({});
const lazySheetMap = [
  ["collections", collectionsOpen],
  ["export", exportSheetOpen],
  ["reportCenter", reportCenterOpen],
];
for (const [key, stateRef] of lazySheetMap) {
  watch(stateRef, (isOpen) => {
    if (isOpen && !openedSheets[key]) openedSheets[key] = true;
  });
}

const handleReportExportConfirm = async ({ lang, format }) => {
  exportSheetOpen.value = false;
  try {
    const ok = await exportReportes({
      section: "summary",
      lang,
      format,
      allTime: activePreset.value === "all",
      startDate: startDate.value,
      endDate: endDate.value,
    });
    if (ok) showToast(localize("Lista descargada"), "success");
    else showToast(localize("Error de descarga"), "error");
  } catch (error) {
    showToast(localize("Error de descarga"), "error");
  }
};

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
  if (key === "all") return { start: "", end: "" };
  return { start: today, end: today };
};

const activePreset = ref("today");
const initialRange = presetRange(activePreset.value);
const startDate = ref(initialRange.start);
const endDate = ref(initialRange.end);
const silentRefresh = ref(false);

const normalizeFallbackSummary = (raw = {}) => ({
  revenue_net: raw.todayNetSalesUSD ?? raw.todaySalesUSD ?? raw.today_sales_usd ?? 0,
  revenue_total: raw.todaySalesUSD ?? raw.todaySalesGrossUSD ?? raw.today_sales_gross_usd ?? raw.todayNetSalesUSD ?? 0,
  gross_profit: raw.todayProfitUSD ?? raw.today_profit_usd ?? null,
  cost_incomplete: Boolean(raw.today_cost_incomplete),
  cost_missing_count: Number(raw.today_cost_missing_count || 0),
  orders: raw.todayOrderCount ?? raw.today_order_count ?? 0,
  avg_ticket: raw.todayAvgTicketUSD ?? raw.today_avg_ticket_usd ?? 0,
  low_stock: raw.lowStockCount ?? raw.low_stock_count ?? 0,
});

const reportQuery = useQuery({
  queryKey: computed(() => [
    "mobile",
    "report",
    canViewFinancial.value ? "center" : "dashboard",
    activePreset.value,
    startDate.value,
    endDate.value,
    currentLang.value || "es",
  ]),
  placeholderData: keepPreviousData,
  queryFn: async () => {
    if (!canViewFinancial.value) {
      const res = await fetchMobileCached("/api/dashboard/stats");
      if (!res.ok) throw new Error("dashboard_load_failed");
      return { summary: normalizeFallbackSummary(res.data || {}), top_products: [] };
    }
    const params = new URLSearchParams({
      lang: currentLang.value || "es",
    });
    if (activePreset.value === "all") {
      params.set("all_time", "true");
    } else {
      params.set("start_date", startDate.value);
      params.set("end_date", endDate.value);
    }
    const res = await fetchMobileCached(`/api/reports/center/summary?${params.toString()}`);
    if (!res.ok) throw new Error("report_load_failed");
    const data = res.data || {};
    return {
      summary: data.summary || {},
      top_products: Array.isArray(data.top_products) ? data.top_products : [],
    };
  },
});

const hasLoadedReport = computed(() => reportQuery.data.value !== undefined);
const isLoading = computed(() => reportQuery.isPending.value && !hasLoadedReport.value);
const isRefreshing = computed(
  () => reportQuery.isFetching.value && hasLoadedReport.value && !silentRefresh.value,
);
const loadError = computed(() =>
  reportQuery.isError.value && !hasLoadedReport.value ? localize("No se pudo cargar el resumen.") : "",
);
const staleError = computed(() =>
  reportQuery.isError.value && hasLoadedReport.value
    ? localize("No se pudo actualizar. Mostrando datos anteriores.")
    : "",
);
const summary = computed(() => reportQuery.data.value?.summary || {});
const topProducts = computed(() => reportQuery.data.value?.top_products || []);

// 汇率接口在 BCV 官网不可达时后端最多会等 10+2 秒；前端加一个短超时兜底，
// 超时后收起占位，不让“Tasa”一直转圈；报表本体完全不依赖它。
const RATE_REQUEST_TIMEOUT_MS = 6000;
const ratesQuery = useQuery({
  queryKey: ["mobile", "bcv-rate"],
  enabled: canViewFinancial,
  queryFn: async ({ signal }) => {
    const res = await fetchMobileCached("/api/settings/bcv-rate?force_refresh=true", {
      timeoutMs: RATE_REQUEST_TIMEOUT_MS,
      signal,
    });
    if (!res.ok) throw new Error("rates_load_failed");
    const data = res.data || {};
    return {
      billing: Number(data.rate) || 0,
      reference: Number(data.reference_rate) || 0,
      lockDate: data.lock_date || "",
      referenceDate:
        data.reference_effective_date ||
        (data.reference_at ? String(data.reference_at).slice(0, 10) : ""),
      stale: data.stale !== false,
      locked: data.locked === true,
      source: data.source || "",
      updatedAt: data.updated_at ? String(data.updated_at).slice(0, 10) : "",
    };
  },
});
const EMPTY_RATES = {
  billing: 0,
  reference: 0,
  lockDate: "",
  referenceDate: "",
  stale: true,
  locked: false,
  source: "",
  updatedAt: "",
};
const rates = computed(() => ratesQuery.data.value || EMPTY_RATES);
const ratesSettled = computed(() => !canViewFinancial.value || !ratesQuery.isPending.value);

const billingRate = computed(() => Number(rates.value.billing) || 0);
const referenceRate = computed(() => Number(rates.value.reference) || 0);
const rateLocale = computed(() => {
  const map = { es: "es-VE", zh: "zh-CN", en: "en-US" };
  return map[currentLang.value] || "es-VE";
});
const periodBannerLabel = computed(() => {
  if (!canViewFinancial.value) return "";
  if (activePreset.value === "all") return labels.allTime;
  return formatCompactPeriodRange(startDate.value, endDate.value, currentLang.value);
});
const referenceRateLabel = computed(() => {
  void currentLang.value;
  const iso = rates.value.referenceDate;
  if (!iso) return labels.tomorrow;
  if (iso === veAddDays(veDateKey(), 1)) return labels.tomorrow;
  const [year, month, day] = iso.split("-").map(Number);
  if (!year || !month || !day) return labels.tomorrow;
  try {
    const text = new Date(year, month - 1, day).toLocaleDateString(rateLocale.value, {
      weekday: "long",
    });
    return text.charAt(0).toUpperCase() + text.slice(1);
  } catch {
    return labels.tomorrow;
  }
});
// 只有当日汇率已锁定且未过期才显示；手动覆盖按保存时间判断当天。
const showBillingRate = computed(
  () =>
    rates.value.billing > 0 &&
    !rates.value.stale &&
    rates.value.locked &&
    (rates.value.lockDate ? rates.value.lockDate === veDateKey() : rates.value.source === "manual_override"),
);
// 参考汇率仅在本次查询真的拿到不同的官方新值时才显示：未更新（与当天值相同）时不重复占一行。
const showReferenceRate = computed(
  () =>
    rates.value.reference > 0 &&
    Boolean(rates.value.referenceDate) &&
    (!showBillingRate.value || Math.abs(rates.value.reference - rates.value.billing) > 1e-9),
);
const hasRates = computed(
  () => canViewFinancial.value && (showBillingRate.value || showReferenceRate.value),
);
// 首次加载汇率时先保留第三列占位，避免汇率回来后从两列跳到三列；
// 汇率已结算且没有有效值时收起，遵守“未更新不显示汇率”。
const showRateColumn = computed(
  () => canViewFinancial.value && (!ratesSettled.value || hasRates.value),
);
const compactMoney = (value) => formatCompactMoney(value);
const netProfitTone = computed(() =>
  summary.value.net_profit == null
    ? "text-muted"
    : Number(summary.value.net_profit) < 0
      ? "text-danger"
      : "text-success",
);
const costIncomplete = computed(
  () => summary.value.cost_incomplete === true || Number(summary.value.cost_missing_count || 0) > 0,
);

// 黄色成本提醒：每次打开应用进入首页后从顶部滑入，展示 4 秒后自动收起；
// 同一次登录会话内切换页面、翻周期、保存收款刷新时不重复打扰。
const COST_TOAST_VISIBLE_MS = 4000;
const showCostToast = ref(false);
let costToastTimer = null;
let costToastShown = false;

function clearCostToastTimer() {
  if (costToastTimer) {
    clearTimeout(costToastTimer);
    costToastTimer = null;
  }
}

function hideCostToast() {
  showCostToast.value = false;
  clearCostToastTimer();
}

function maybeShowCostToast() {
  if (costToastShown || !costIncomplete.value) return;
  costToastShown = true;
  showCostToast.value = true;
  clearCostToastTimer();
  costToastTimer = setTimeout(() => {
    showCostToast.value = false;
    costToastTimer = null;
  }, COST_TOAST_VISIBLE_MS);
}

watch(
  [topProducts, isLoading, () => reportQuery.isError.value],
  ([items, loading]) => {
    emit("top-products", { items, loading });
  },
  { immediate: true },
);

watch(
  costIncomplete,
  (incomplete) => {
    if (incomplete) maybeShowCostToast();
  },
  { immediate: true },
);

const loadReport = async (silent = false) => {
  silentRefresh.value = silent;
  try {
    await reportQuery.refetch();
  } finally {
    silentRefresh.value = false;
  }
};

// 应收卡直接进催收工作台：按逾期天数排好、能一键 WhatsApp 和登记回款；
// 客户档案仍从底部 Clientes tab 进。
const openCollections = () => {
  if (!hasPermission("clients:view")) return;
  collectionsOpen.value = true;
};

const openInventory = () => {
  if (!hasPermission("parts:view")) return;
  window.dispatchEvent(
    new CustomEvent("switch-mobile-tab", { detail: { tab: "products", stockFilter: "all" } }),
  );
};

const openLowStock = () => {
  if (!hasPermission("parts:view")) return;
  window.dispatchEvent(
    new CustomEvent("switch-mobile-tab", { detail: { tab: "products", stockFilter: "low" } }),
  );
};

const onPeriodChange = ({ preset, start, end }) => {
  silentRefresh.value = false;
  activePreset.value = preset;
  startDate.value = start;
  endDate.value = end;
};

const refreshReport = (silent = false) => loadReport(silent);
const refresh = () => Promise.allSettled([loadReport(true), canViewFinancial.value ? ratesQuery.refetch() : Promise.resolve()]);
defineExpose({ refresh, refreshReport, isRefreshing });

useClientsChanged(() => {
  refreshReport(true);
});

// 离开首页只收起当前正在显示的提醒，不重置标记：同一登录会话内只提示一次，避免切页反复弹。
onDeactivated(() => {
  hideCostToast();
});

onBeforeUnmount(() => {
  clearCostToastTimer();
});
</script>
<style scoped>
.cost-toast-enter-active,
.cost-toast-leave-active {
  transition: transform 0.32s cubic-bezier(0.16, 1, 0.3, 1), opacity 0.22s ease;
}
.cost-toast-enter-from,
.cost-toast-leave-to {
  opacity: 0;
  transform: translateY(-140%);
}
@media (prefers-reduced-motion: reduce) {
  .cost-toast-enter-active,
  .cost-toast-leave-active {
    transition: none;
  }
}
</style>
