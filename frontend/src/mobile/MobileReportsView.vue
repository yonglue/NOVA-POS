<template>
  <div class="relative pb-2">
    <MobileLoadingIndicator :active="isRefreshing" :label="$tv('Cargando')" class="top-0" />
    <Transition name="cost-toast">
      <div
        v-if="showCostToast && costIncomplete"
        data-testid="cost-incomplete-banner"
        role="status"
        aria-live="polite"
        class="fixed left-4 right-4 z-[60] flex items-start gap-2 rounded-xl border-2 border-warning/40 bg-warning/10 px-3 py-2.5 text-[11px] font-semibold leading-relaxed text-warning shadow-2xl backdrop-blur-xl"
        :style="{ top: 'calc(env(safe-area-inset-top) + 10px)' }"
      >
        <TriangleAlert :size="15" class="mt-0.5 shrink-0" />
        <span class="min-w-0 flex-1">
          {{ labels.costMissing.replace("{n}", String(summary.cost_missing_count || 0)) }}
        </span>
        <button
          type="button"
          :aria-label="$tv('Cerrar')"
          class="flex h-6 w-6 shrink-0 items-center justify-center rounded-md text-warning/80 transition-colors active:bg-warning/15"
          @click="hideCostToast"
        >
          <X :size="14" />
        </button>
      </div>
    </Transition>

    <section v-if="canViewFinancial" class="px-4 pt-4">
      <MobilePeriodPicker
        :preset="activePreset"
        :start-date="startDate"
        :end-date="endDate"
        @change="onPeriodChange"
      />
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
      <div
        class="transition-opacity duration-150"
        :class="isRefreshing ? 'opacity-60' : 'opacity-100'"
        :aria-busy="isRefreshing"
      >
      <section class="px-4 pt-4">
        <div class="relative overflow-hidden rounded-xl border border-white/10 bg-hero px-3.5 py-3 shadow-lg">
          <div class="pointer-events-none absolute -right-8 -top-10 h-32 w-32 rounded-full bg-accent/20 blur-3xl"></div>
          <div class="relative">
            <div
              class="grid gap-2"
              :class="
                showRateColumn
                  ? 'grid-cols-[minmax(0,1fr)_minmax(0,1fr)_auto]'
                  : 'grid-cols-2'
              "
            >
              <div class="min-w-0">
                <p class="text-[10px] font-bold uppercase tracking-wider text-white/75">{{ labels.salesWithoutTax }}</p>
                <p
                  data-testid="sales-without-tax"
                  class="mt-1.5 truncate font-mono text-[18px] font-black leading-none tracking-tight tabular-nums text-white"
                  :title="formatMoney(summary.revenue_net)"
                >{{ compactMoney(summary.revenue_net) }}</p>
              </div>
              <div class="min-w-0 border-l border-white/15 pl-2.5">
                <p class="text-[10px] font-bold uppercase tracking-wider text-white/75">{{ labels.salesWithTax }}</p>
                <p
                  data-testid="sales-with-tax"
                  class="mt-1.5 truncate font-mono text-[18px] font-black leading-none tracking-tight tabular-nums text-white"
                  :title="formatMoney(summary.revenue_total)"
                >{{ compactMoney(summary.revenue_total) }}</p>
              </div>
              <div
                v-if="showRateColumn"
                data-testid="rate-column"
                class="min-w-0 border-l border-white/15 pl-2.5"
              >
                <p class="text-[10px] font-bold uppercase tracking-wider text-white/75">{{ labels.rate }}</p>
                <!-- 汇率未返回时只占位，不阻塞销售数字；返回且有效才显示芯片，未更新则收起 -->
                <div v-if="!ratesSettled" data-testid="rate-placeholder" class="mt-1" aria-hidden="true">
                  <span class="block h-[17px] w-16 animate-pulse rounded-md border border-white/10 bg-white/10"></span>
                </div>
                <div v-else class="mt-1 flex flex-col gap-1">
                  <div
                    v-if="showBillingRate"
                    data-testid="billing-rate-chip"
                    :title="labels.appliedRateHint"
                    class="whitespace-nowrap rounded-md border border-white/10 bg-white/10 px-1.5 py-0.5 font-mono text-[10px] font-semibold leading-tight tabular-nums text-white/75 backdrop-blur"
                  >
                    {{ labels.today }} <span class="font-bold text-white">{{ formatNumber(billingRate) }}</span>
                  </div>
                  <div
                    v-if="showReferenceRate"
                    data-testid="reference-rate-chip"
                    :title="labels.referenceRateHint"
                    class="whitespace-nowrap rounded-md border border-white/10 bg-white/10 px-1.5 py-0.5 font-mono text-[10px] font-semibold leading-tight tabular-nums text-white/75 backdrop-blur"
                  >
                    {{ referenceRateLabel }} <span class="font-bold text-white">{{ formatNumber(referenceRate) }}</span>
                  </div>
                </div>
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
          :title="formatMoney(summary.ar)"
          tone="danger"
          :clickable="hasPermission('clients:view')"
          @click="openClients"
        />

        <MobileStatCard
          :label="labels.lowStock"
          :value="formatNumber(summary.low_stock, 0)"
          tone="warning"
          :clickable="canViewInventory"
          @click="openInventory"
        />

        <MobileStatCard
          v-if="canViewFinancial && hasPermission('data:profit_view')"
          :label="labels.netProfit"
        >
          <span class="flex min-w-0 items-center gap-1.5" :title="summary.net_profit == null ? 'N/D' : formatMoney(summary.net_profit)">
            <span class="truncate font-mono text-xl font-black leading-tight tabular-nums" :class="netProfitTone">{{ summary.net_profit == null ? 'N/D' : compactMoney(summary.net_profit) }}</span>
            <span
              v-if="hasPermission('data:cost_view')"
              :title="labels.margin"
              class="shrink-0 rounded bg-info/10 px-1.5 py-0.5 font-mono text-[9px] font-black leading-none text-info"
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
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onDeactivated, onMounted, ref } from "vue";
import { TriangleAlert, X } from "lucide-vue-next";
import { apiFetch } from "../utils/api";
import { formatCompactMoney, formatMoney, formatNumber } from "../utils/money";
import { formatMarkupPct } from "../utils/margin";
import { localize, localizeReactive, useI18n } from "../composables/useI18n";
import { usePermissions } from "../composables/usePermissions";
import MobileButton from "./ui/MobileButton.vue";
import MobileLoadingIndicator from "./ui/MobileLoadingIndicator.vue";
import MobilePeriodPicker from "./ui/MobilePeriodPicker.vue";
import MobileEmpty from "./ui/MobileEmpty.vue";
import MobileStatCard from "./ui/MobileStatCard.vue";
import {
  veAddDays,
  veDateKey,
  veMonthStart,
} from "../utils/veDate";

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
const canViewFinancial = computed(() => hasPermission("financial:view"));
const canViewInventory = computed(() => hasPermission("parts:view"));

const isLoading = ref(true);
const isRefreshing = ref(false);
const hasLoadedReport = ref(false);
const ratesSettled = ref(false);
const loadError = ref("");
const summary = ref({});
const topProducts = ref([]);
const rates = ref({
  billing: 0,
  reference: 0,
  lockDate: "",
  referenceDate: "",
  stale: true,
  locked: false,
  source: "",
  updatedAt: "",
});
const activePreset = ref("today");
const startDate = ref("");
const endDate = ref("");
let reportRequestId = 0;

const billingRate = computed(() => Number(rates.value.billing) || 0);
const referenceRate = computed(() => Number(rates.value.reference) || 0);
const rateLocale = computed(() => {
  const map = { es: "es-VE", zh: "zh-CN", en: "en-US" };
  return map[currentLang.value] || "es-VE";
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

// 黄色成本提醒：每次进入/回到首页后从顶部滑入，展示 4 秒后自动收起；
// 同一次停留期间翻周期、保存收款触发刷新时不重复打扰。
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

const loadFallback = async () => {
  const res = await apiFetch("/api/dashboard/stats", { silent: true });
  if (!res.ok) throw new Error("dashboard_load_failed");
  const raw = await res.json();
  summary.value = {
    revenue_net: raw.todayNetSalesUSD ?? raw.todaySalesUSD ?? raw.today_sales_usd ?? 0,
    revenue_total: raw.todaySalesUSD ?? raw.todaySalesGrossUSD ?? raw.today_sales_gross_usd ?? raw.todayNetSalesUSD ?? 0,
    gross_profit: raw.todayProfitUSD ?? raw.today_profit_usd ?? null,
    cost_incomplete: Boolean(raw.today_cost_incomplete),
    cost_missing_count: Number(raw.today_cost_missing_count || 0),
    orders: raw.todayOrderCount ?? raw.today_order_count ?? 0,
    avg_ticket: raw.todayAvgTicketUSD ?? raw.today_avg_ticket_usd ?? 0,
    low_stock: raw.lowStockCount ?? raw.low_stock_count ?? 0,
  };
  topProducts.value = [];
  emit("top-products", { items: [], loading: false });
  maybeShowCostToast();
};

const loadReport = async () => {
  const requestId = ++reportRequestId;
  const initialLoad = !hasLoadedReport.value;
  // 首次进入才显示整块骨架屏；切换周期/日期或后台刷新时保留旧数据，
  // 只做轻微变淡 + 顶部细进度条，避免内容先消失再出现造成闪屏。
  if (initialLoad) {
    isLoading.value = true;
    emit("top-products", { items: topProducts.value, loading: true });
  } else {
    isRefreshing.value = true;
    emit("top-products", { items: topProducts.value, loading: false });
  }
  loadError.value = "";
  try {
    if (!canViewFinancial.value) {
      await loadFallback();
      hasLoadedReport.value = true;
      return;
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
    const res = await apiFetch(`/api/reports/center/summary?${params.toString()}`, { silent: true });
    if (!res.ok) throw new Error("report_load_failed");
    const data = await res.json();
    if (requestId !== reportRequestId) return;
    summary.value = data.summary || {};
    topProducts.value = Array.isArray(data.top_products) ? data.top_products : [];
    hasLoadedReport.value = true;
    emit("top-products", { items: topProducts.value, loading: false });
    maybeShowCostToast();
  } catch (error) {
    if (requestId !== reportRequestId) return;
    if (!hasLoadedReport.value) {
      loadError.value = localize("No se pudo cargar el resumen.");
      summary.value = {};
      topProducts.value = [];
      emit("top-products", { items: [], loading: false });
    }
  } finally {
    if (requestId === reportRequestId) {
      isLoading.value = false;
      isRefreshing.value = false;
    }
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

const onPeriodChange = ({ preset, start, end }) => {
  activePreset.value = preset;
  startDate.value = start;
  endDate.value = end;
  loadReport();
};

// 汇率接口在 BCV 官网不可达时后端最多会等 10+2 秒；前端加一个短超时兜底，
// 超时后收起占位，不让“Tasa”一直转圈；报表本体完全不依赖它。
const RATE_REQUEST_TIMEOUT_MS = 6000;
let ratesRequestId = 0;
let ratesAbortController = null;

const loadRates = async () => {
  if (!canViewFinancial.value) {
    ratesSettled.value = true;
    return;
  }
  if (!hasRates.value) ratesSettled.value = false;
  const requestId = ++ratesRequestId;
  if (ratesAbortController) ratesAbortController.abort();
  const controller = new AbortController();
  ratesAbortController = controller;
  const timeoutId = setTimeout(() => controller.abort(), RATE_REQUEST_TIMEOUT_MS);
  try {
    const res = await apiFetch("/api/settings/bcv-rate?force_refresh=true", {
      silent: true,
      signal: controller.signal,
    });
    if (!res.ok || requestId !== ratesRequestId) return;
    const data = await res.json();
    if (requestId !== ratesRequestId) return;
    rates.value = {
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
  } catch {
    // 汇率参考不影响报表加载；失败/超时沿用已有值，不阻塞销售数字
  } finally {
    clearTimeout(timeoutId);
    if (ratesAbortController === controller) ratesAbortController = null;
    if (requestId === ratesRequestId) ratesSettled.value = true;
  }
};

const refreshReport = () => loadReport();
const refresh = () => Promise.allSettled([loadReport(), loadRates()]);
defineExpose({ refresh, refreshReport });

onMounted(() => {
  const range = presetRange(activePreset.value);
  startDate.value = range.start;
  endDate.value = range.end;
  loadReport();
  loadRates();
});

// 离开首页时收起并重置提醒标记，下次回到首页（KeepAlive 重新激活并刷新报表）时再次滑出提示。
onDeactivated(() => {
  hideCostToast();
  costToastShown = false;
});

onBeforeUnmount(() => {
  clearCostToastTimer();
  ratesRequestId += 1;
  if (ratesAbortController) {
    ratesAbortController.abort();
    ratesAbortController = null;
  }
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
