<template>
  <div class="min-h-full bg-surface-raised">
    <!-- 顶部固定区：仅标题栏固定；日期、销售卡随内容滚动，状态筛选 + 搜索吸顶 -->
    <Teleport defer :to="headerTarget" :disabled="headerTeleportDisabled">
      <header class="flex flex-col gap-2 border-b border-line bg-surface-raised px-3 pb-2 pt-2.5">
        <MobilePageHeader :title="labels.title" :icon="FileText" />
        <MobileLoadingIndicator :active="isRefreshing" :label="$tv('Cargando')" />
      </header>
    </Teleport>

    <div class="relative z-10">
      <!-- 标题栏下方放日期周期，再放本期销售卡 -->
      <div class="px-3 pt-2.5">
        <MobilePeriodPicker
          :preset="activePreset"
          :start-date="historyStart"
          :end-date="historyEnd"
          :show-range-label="false"
          @change="onPeriodChange"
        />
      </div>

      <section class="px-3 pt-2.5">
        <MobileSummaryBanner>
          <template v-if="periodBannerLabel" #header>
            <span
              data-testid="orders-period-badge"
              class="inline-flex items-center gap-1 whitespace-nowrap font-mono text-[10px] font-semibold leading-none tabular-nums text-white/65"
            >
              <CalendarDays :size="11" class="shrink-0 opacity-80" aria-hidden="true" />
              <span>{{ periodBannerLabel }}</span>
            </span>
          </template>
          <div class="min-w-0">
            <p class="truncate text-[10px] font-bold uppercase tracking-wider text-white/75">{{ bannerSalesLabel }}</p>
            <p class="mt-1.5 truncate font-mono text-2xl font-black leading-none tabular-nums text-white" :title="formatMoney(todayStats.sales)">{{ compactMoney(todayStats.sales) }}</p>
          </div>
          <template #meta>
            <div class="min-w-0 text-right">
              <p class="truncate text-[10px] font-bold uppercase tracking-wider text-white/65">{{ labels.avgTicket }}</p>
              <p class="mt-1.5 truncate font-mono text-base font-black leading-none tabular-nums text-white/95" :title="formatMoney(avgTicket)">{{ formatMoney(avgTicket) }}</p>
            </div>
          </template>
        </MobileSummaryBanner>
      </section>

      <div class="sticky top-0 z-10 flex flex-col gap-2 border-b border-line/60 bg-surface-raised px-3 pb-2 pt-2 shadow-xs">
        <MobileSegment
          stacked
          v-model="statusFilter"
          :options="statusOptions"
          test-id-prefix="orders-status-"
        />

        <MobileSearchInput
          v-model="searchQuery"
          :placeholder="labels.searchPlaceholder"
          :clear-label="$tv('Limpiar')"
          @input="handleSearchInput"
          @clear="clearSearch"
        />
      </div>

      <!-- 仅首次加载显示骨架屏；筛选/周期/搜索变更保留旧列表 -->
      <div v-if="isLoading && orders.length === 0" class="mt-2.5 px-3">
        <div class="overflow-hidden rounded-xl border border-line bg-surface shadow-sm">
          <div v-for="i in 6" :key="i" class="animate-pulse border-b border-line/60 px-3 py-2.5 last:border-0">
            <div class="flex items-start justify-between gap-3">
              <div class="min-w-0 flex-1">
                <div class="h-4 w-1/2 rounded bg-surface-muted"></div>
                <div class="mt-2 h-3 w-4/5 rounded bg-surface-muted"></div>
              </div>
              <div class="shrink-0">
                <div class="ml-auto h-4 w-16 rounded bg-surface-muted"></div>
                <div class="ml-auto mt-2 h-3 w-12 rounded bg-surface-muted"></div>
              </div>
            </div>
          </div>
        </div>
      </div>

      <div v-else-if="loadError && orders.length === 0" class="mx-3 mt-4 rounded-xl border border-line bg-surface px-4 py-10 text-center">
        <p class="text-xs font-semibold text-danger">{{ $tv("No se pudieron cargar los datos.") }}</p>
        <MobileButton variant="secondary" size="sm" class="mt-3" @click="fetchOrders(true)">
          {{ $tv("Reintentar") }}
        </MobileButton>
      </div>

      <!-- 订单列表：单卡片分组列表，去掉重复卡片边框，信息更紧凑 -->
      <div
        v-else
        class="mt-2.5 px-3 pb-1 transition-opacity duration-150"
        :class="isRefreshing ? 'opacity-60' : 'opacity-100'"
        :aria-busy="isRefreshing"
      >
        <MobileEmpty v-if="orders.length === 0" :text="hasActiveFilters ? $tv('No hay pedidos en este filtro.') : labels.empty" />

        <template v-else>
          <div class="overflow-hidden rounded-xl border border-line bg-surface shadow-sm">
            <MobileOrderCard
              v-for="order in orders"
              :key="order.orderId"
              :order="order"
              :general-client-label="labels.generalClient"
              :owed-label="labels.owed"
              :items-label="labels.items"
              @select="openDetail"
            />
          </div>

          <!-- 加载更多 loading -->
          <div v-if="isLoadingMore" class="py-4 text-center">
            <div class="inline-block h-6 w-6 animate-spin rounded-full border-2 border-accent/30 border-t-accent"></div>
          </div>

          <div ref="ordersSentinel" data-testid="list-end-sentinel" class="h-10 w-full"></div>
          <MobileButton
            v-if="loadError && orders.length > 0"
            variant="secondary"
            size="sm"
            block
            class="mb-2"
            :disabled="isLoadingMore || isRefreshing"
            data-testid="orders-load-retry"
            @click="retryOrders"
          >
            {{ $tv("Reintentar") }}
          </MobileButton>
          <ListEndHint :has-data="true" :has-more="orderHasMore" :loading="isLoadingMore" />
        </template>
      </div>
    </div>

    <!-- 详情弹窗（懒加载，按需拉取 html-to-image 与打印模板） -->
    <MobileOrderDetailSheet
      v-if="selectedOrder"
      :order="selectedOrder"
      :detail-title="labels.detailTitle"
      :processing-label="labels.processing"
      @close="closeOrderDetail"
      @refunded="handleOrderRefunded"
    />
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, onActivated, onDeactivated, watch, nextTick } from "vue";
import { keepPreviousData, useInfiniteQuery, useQueryClient } from "@tanstack/vue-query";
import { CalendarDays, FileText } from "lucide-vue-next";
import { fetchMobileCached } from "./offline";
import { mergeRefreshedFirstPage } from "./refreshInfinite";
import { formatMoney, formatCompactMoney } from "../utils/money";
import { useI18n, localizeReactive, localize } from "../composables/useI18n";
import { useNotifications } from "../composables/useNotifications";
import ListEndHint from "../components/ui/ListEndHint.vue";
import MobilePageHeader from "./ui/MobilePageHeader.vue";
import { useMobileHeaderSlot } from "./ui/useMobileHeaderSlot.js";
// 顶栏交给布局的固定槽位，页面内不再各写 sticky
const { target: headerTarget, disabled: headerTeleportDisabled } = useMobileHeaderSlot();
import MobileButton from "./ui/MobileButton.vue";
import MobileSearchInput from "./ui/MobileSearchInput.vue";
import MobileSegment from "./ui/MobileSegment.vue";
import MobileEmpty from "./ui/MobileEmpty.vue";
import MobilePeriodPicker from "./ui/MobilePeriodPicker.vue";
import MobileLoadingIndicator from "./ui/MobileLoadingIndicator.vue";
import MobileSummaryBanner from "./ui/MobileSummaryBanner.vue";
import { resetMobileScrollTop } from "./ui/mobileScroll";
import MobileOrderCard from "./MobileOrderCard.vue";
import { defineMobileAsyncSheet } from "./ui/asyncSheet";

import { formatCompactPeriodRange } from "./dateFormat";
import { useClientsChanged } from "../composables/useClientsSync";
import { veAddDays, veDateKey, veMonthStart } from "../utils/veDate";

const MobileOrderDetailSheet = defineMobileAsyncSheet(() => import("./MobileOrderDetailSheet.vue"));

const { showToast } = useNotifications();
const { currentLang } = useI18n();
const queryClient = useQueryClient();

const labels = localizeReactive({
  title: "Pedidos", todaySales: "Ventas de Hoy", periodSales: "Ventas del período", totalSales: "Ventas totales", ordersToday: "Ventas hoy", orders: "Pedidos", pending: "por cobrar",
  avgTicket: "Ticket prom.", receivable: "Por cobrar",
  searchPlaceholder: "Buscar pedido o cliente...", tabAll: "Todos", tabUnpaid: "Sin pago", tabPartial: "Parcial", tabPaid: "Pagados", tabRefunded: "Devueltos",
  period: "Período", presetToday: "Hoy", presetYesterday: "Ayer", preset7Days: "7 días", presetMonth: "Este mes", presetAll: "Todos",
  from: "Desde", to: "Hasta", empty: "No se encontraron pedidos", generalClient: "Cliente general",
  owed: "Debe", items: "artículos", detailTitle: "Detalle del Pedido", collectBtn: "Cobrar Pedido",
  payTitle: "Registrar Cobro", pendingDebt: "Deuda pendiente", amountLabel: "Monto a cobrar (USD)",
  payMethod: "Método de Pago", cancel: "Cancelar", confirm: "Confirmar", processing: "Procesando...",
});

const searchQuery = ref("");
const debouncedSearchQuery = ref("");
const statusFilter = ref("ALL");
const selectedOrder = ref(null);
const isViewActive = ref(true);

// ====== 周期 ======
const presetRange = (key) => {
  const today = veDateKey();
  if (key === "today") return { start: today, end: today };
  if (key === "7d") return { start: veAddDays(today, -6), end: today };
  if (key === "month") return { start: veMonthStart(today), end: today };
  if (key === "all") return { start: "", end: "" };
  return { start: today, end: today };
};
const initialRange = presetRange("7d");
const historyStart = ref(initialRange.start);
const historyEnd = ref(initialRange.end);
const activePreset = ref("7d");

const bannerSalesLabel = computed(() => {
  if (activePreset.value === "today") return labels.todaySales;
  return labels.periodSales;
});
const periodBannerLabel = computed(() => {
  if (activePreset.value === "all") return labels.presetAll;
  return formatCompactPeriodRange(historyStart.value, historyEnd.value, currentLang.value);
});
const hasActiveFilters = computed(
  () =>
    statusFilter.value !== "ALL" ||
    Boolean(searchQuery.value.trim()) ||
    activePreset.value !== "7d",
);

const onPeriodChange = ({ preset, start, end }) => {
  activePreset.value = preset;
  historyStart.value = start;
  historyEnd.value = end;
  if (isViewActive.value) resetMobileScrollTop();
};

// ====== 分页查询 (vue-query) ======
const PAGE_SIZE = 20;
const orderKey = (order) => order?.orderId ?? order?.id;

const ordersQueryKey = computed(() => [
  "mobile",
  "orders",
  debouncedSearchQuery.value.trim(),
  statusFilter.value,
  historyStart.value,
  historyEnd.value,
]);

const fetchOrdersPage = async (pageParam) => {
  const params = new URLSearchParams({ page: String(pageParam), page_size: String(PAGE_SIZE) });
  const q = debouncedSearchQuery.value.trim();
  if (q) params.set("q", q);
  if (statusFilter.value !== "ALL") params.set("status", statusFilter.value);
  if (historyStart.value) params.set("start_date", historyStart.value);
  if (historyEnd.value) params.set("end_date", historyEnd.value);

  const res = await fetchMobileCached(`/api/pos/orders/paginated?${params.toString()}`);
  if (!res.ok) throw new Error("orders_load_failed");
  const data = res.data || {};
  return {
    items: Array.isArray(data.items) ? data.items : [],
    total: Number(data.total || 0),
    todayStats: data.today_stats || null,
    statusCounts: data.status_counts || null,
  };
};

const ordersQuery = useInfiniteQuery({
  queryKey: ordersQueryKey,
  initialPageParam: 1,
  staleTime: 30_000,
  placeholderData: keepPreviousData,
  queryFn: ({ pageParam }) => fetchOrdersPage(pageParam),
  getNextPageParam: (lastPage, allPages) => {
    const seen = new Set();
    for (const page of allPages) {
      for (const item of page.items) seen.add(orderKey(item));
    }
    return seen.size < lastPage.total ? allPages.length + 1 : undefined;
  },
});

const orders = computed(() => {
  const pages = ordersQuery.data.value?.pages || [];
  const seen = new Set();
  const list = [];
  for (const page of pages) {
    for (const item of page.items) {
      const k = orderKey(item);
      if (seen.has(k)) continue;
      seen.add(k);
      list.push(item);
    }
  }
  return list;
});

const todayStats = computed(() => {
  const pages = ordersQuery.data.value?.pages || [];
  const latest = pages.length ? pages[0].todayStats : null;
  return latest || { sales: 0, count: 0, pending: 0, receivable: 0 };
});

const avgTicket = computed(() => {
  const count = Number(todayStats.value?.count || 0);
  if (count <= 0) return 0;
  return Number(todayStats.value?.sales || 0) / count;
});

const statusCounts = computed(() => {
  const pages = ordersQuery.data.value?.pages || [];
  const latest = pages.length ? pages[0].statusCounts : null;
  return latest || { ALL: 0, UNPAID: 0, PARTIAL: 0, PAID: 0, REFUNDED: 0 };
});

const isLoading = computed(() => ordersQuery.isPending.value);
const isLoadingMore = computed(() => ordersQuery.isFetchingNextPage.value);
const isRefreshing = computed(
  () => ordersQuery.isFetching.value && !ordersQuery.isPending.value && !ordersQuery.isFetchingNextPage.value,
);
const loadError = computed(() => ordersQuery.isError.value);
const orderHasMore = computed(() => Boolean(ordersQuery.hasNextPage.value));

const fetchOrders = async (reset = false) => {
  if (reset) {
    await ordersQuery.refetch();
  } else if (orderHasMore.value && !isLoadingMore.value && !isLoading.value && !isRefreshing.value) {
    await ordersQuery.fetchNextPage();
  }
};

const retryOrders = () => fetchOrders(!ordersQuery.isFetchNextPageError?.value);

watch(
  () => ordersQuery.error.value,
  (err) => {
    if (!err) return;
    if (orders.value.length > 0) {
      showToast(localize("No se pudieron cargar los datos."), "error");
    }
  },
);

const statusOptions = computed(() => [
  { key: "ALL", label: labels.tabAll, tone: "primary", count: statusCounts.value.ALL || 0 },
  { key: "UNPAID", label: labels.tabUnpaid, tone: "danger", count: statusCounts.value.UNPAID || 0 },
  { key: "PARTIAL", label: labels.tabPartial, tone: "warning", count: statusCounts.value.PARTIAL || 0 },
  { key: "PAID", label: labels.tabPaid, tone: "success", count: statusCounts.value.PAID || 0 },
  { key: "REFUNDED", label: labels.tabRefunded, tone: "default", count: statusCounts.value.REFUNDED || 0 },
]);

const compactMoney = (value) => formatCompactMoney(value);

let searchTimeout = null;
const refresh = async () => {
  if (!ordersQuery.data.value?.pages?.length) {
    await ordersQuery.refetch();
    return;
  }
  try {
    const firstPage = await fetchOrdersPage(1);
    queryClient.setQueryData(ordersQueryKey.value, (old) =>
      mergeRefreshedFirstPage(old, firstPage, orderKey),
    );
  } catch (error) {
    if (orders.value.length > 0) {
      showToast(localize("No se pudieron cargar los datos."), "error");
    }
  }
};
defineExpose({ refresh });

useClientsChanged(() => {
  refresh();
});

const handleSearchInput = () => {
  if (searchTimeout) clearTimeout(searchTimeout);
  searchTimeout = setTimeout(() => {
    searchTimeout = null;
    debouncedSearchQuery.value = searchQuery.value;
  }, 500);
};

const clearSearch = () => {
  if (searchTimeout) {
    clearTimeout(searchTimeout);
    searchTimeout = null;
  }
  debouncedSearchQuery.value = "";
};

watch(statusFilter, () => {
  if (searchTimeout) {
    clearTimeout(searchTimeout);
    searchTimeout = null;
  }
  debouncedSearchQuery.value = searchQuery.value;
  if (isViewActive.value) resetMobileScrollTop();
});

watch(debouncedSearchQuery, () => {
  if (isViewActive.value) resetMobileScrollTop();
});

// ====== 详情 ======
const openDetail = (order) => { selectedOrder.value = order; };

const closeOrderDetail = () => {
  selectedOrder.value = null;
};

const handleOrderRefunded = async (payload) => {
  const dbId = payload?.order?.dbId ?? selectedOrder.value?.dbId;
  const response = payload?.response || {};
  try {
    await refresh();
  } catch (error) {
    /* 列表会在回退路径中保留已更新的详情状态 */
  }
  const fresh = orders.value.find((item) => item?.dbId === dbId);
  if (fresh) {
    selectedOrder.value = fresh;
    return;
  }
  const current = selectedOrder.value;
  if (!current) return;
  const refundedNow = Math.max(0, Number(response.refund_amount_usd || 0));
  const status = response.order_status || (response.refund_status === "FULL" ? "REFUNDED" : current.status);
  selectedOrder.value = {
    ...current,
    status,
    refund_status: response.refund_status || current.refund_status,
    refundedAmountUsd: Math.max(0, Number(current.refundedAmountUsd || 0) + refundedNow),
  };
};

// ====== IntersectionObserver ======
const ordersSentinel = ref(null);
let ordersObserver = null;

onMounted(() => {
  ordersObserver = new IntersectionObserver((entries) => {
    if (entries[0].isIntersecting && orderHasMore.value && !isLoading.value && !isLoadingMore.value && !isRefreshing.value) {
      fetchOrders(false);
    }
  }, { rootMargin: "200px" });

  nextTick(() => {
    if (ordersSentinel.value) ordersObserver.observe(ordersSentinel.value);
  });
});

onUnmounted(() => {
  if (ordersObserver) ordersObserver.disconnect();
  if (searchTimeout) clearTimeout(searchTimeout);
  if (activateRefreshTimer) clearTimeout(activateRefreshTimer);
});

let hasActivated = false;
let activateRefreshTimer = null;
onActivated(() => {
  isViewActive.value = true;
  if (!hasActivated) {
    hasActivated = true;
    return;
  }
  if (ordersQuery.isStale.value) {
    if (activateRefreshTimer) clearTimeout(activateRefreshTimer);
    activateRefreshTimer = setTimeout(() => {
      activateRefreshTimer = null;
      if (isViewActive.value && ordersQuery.isStale.value) refresh();
    }, 200);
  }
});

onDeactivated(() => {
  if (activateRefreshTimer) {
    clearTimeout(activateRefreshTimer);
    activateRefreshTimer = null;
  }
  isViewActive.value = false;
  selectedOrder.value = null;
});

watch(ordersSentinel, (el) => {
  if (!ordersObserver) return;
  ordersObserver.disconnect();
  if (el) ordersObserver.observe(el);
});
</script>
