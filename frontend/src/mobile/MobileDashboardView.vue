<template>
  <div class="min-h-full bg-surface-raised pb-24">
    <Teleport defer :to="headerTarget" :disabled="headerTeleportDisabled">
      <header class="flex flex-col gap-2 border-b border-line bg-surface-raised px-3 pb-2 pt-2.5">
      <MobilePageHeader :title="$tv('Inicio')" :icon="Home">
        <template #center>
          <MobileStoreSwitcher :fallback-name="storeName" />
        </template>
        <template #right>
          <button
            type="button"
            @click="switchTab('mine')"
            :aria-label="$tv('Mi Perfil')"
            data-testid="btn-mobile-profile"
            class="flex shrink-0 items-center gap-1 rounded-full text-muted active:scale-95 transition-transform"
          >
            <span class="relative flex h-10 w-10 items-center justify-center rounded-full bg-gradient-to-tr from-accent to-accent-hover text-sm font-bold text-white shadow-md ring-1 ring-white/30 ring-offset-2 ring-offset-surface-raised">
              {{ userInitial }}
              <span class="absolute -bottom-0.5 -right-0.5 h-3.5 w-3.5 rounded-full border-2 border-surface-raised bg-success" aria-hidden="true"></span>
            </span>
            <ChevronRight :size="13" class="shrink-0 text-muted/70" />
          </button>
        </template>
      </MobilePageHeader>
      <MobileLoadingIndicator :active="Boolean(reportRef?.isRefreshing)" :label="$tv('Cargando')" />
      </header>
    </Teleport>

    <MobileHqDashboard v-if="allStoresMode" />

    <!-- 报表就是首页本身：周期选择、销售、利润、库存与应收都在这里 -->
    <MobileReportsView v-else ref="reportRef" @top-products="onTopProducts" />

    <MobileQuickActions v-if="!allStoresMode" @saved="handleQuickSaved" />

    <section v-if="!allStoresMode" class="mb-4 px-3 pt-3">
      <div class="rounded-xl border border-line bg-surface shadow-xs">
        <!-- 流水标题 + 切换标签：滑到流水区后吸顶在顶栏下方 -->
        <div
          class="sticky top-0 z-10 rounded-t-xl bg-surface"
          :class="feedTabs.length > 1 ? '' : 'border-b border-line/60'"
          data-testid="home-feed-sticky"
        >
          <div class="flex items-center justify-between gap-2 px-3 pb-2 pt-3">
            <h2 class="text-[13px] font-black tracking-wide text-primary">{{ $tv('Movimientos recientes') }}</h2>
          </div>
          <div v-if="feedTabs.length > 1" class="border-b border-line/60 p-2">
            <MobileSegment v-model="feedTab" :options="feedTabs" />
          </div>
        </div>

        <!-- 回款记录 -->
        <template v-if="feedTab === 'payments'">
          <div v-if="paymentsLoading && recentPayments.length === 0" class="space-y-3 p-3">
            <div class="h-8 animate-pulse rounded bg-surface-muted"></div>
            <div class="h-8 animate-pulse rounded bg-surface-muted"></div>
          </div>
          <div v-else-if="paymentsError && recentPayments.length === 0" class="px-3 py-6 text-center">
            <p class="text-xs font-semibold text-danger">{{ $tv("No se pudieron cargar los datos.") }}</p>
            <MobileButton variant="ghost" size="sm" class="mt-1" @click="loadRecentPayments()">
              {{ $tv("Reintentar") }}
            </MobileButton>
          </div>
          <MobileEmpty v-else-if="recentPayments.length === 0" :text="$tv('Sin cobros registrados.')" class="!py-8" />
          <div
            v-for="payment in visiblePayments"
            :key="payment.id"
            class="flex items-center justify-between gap-2 border-b border-line/50 p-3 last:border-0"
          >
            <div class="min-w-0 flex-1">
              <p class="truncate text-xs font-bold text-primary">{{ payment.client_name ? (isGenericClientName(payment.client_name) ? $tv("Cliente general") : payment.client_name) : "—" }}</p>
              <p class="truncate font-mono text-[10px] text-muted">
                {{ paymentMethodLabel(payment.payment_method) || "—" }}<template v-if="payment.reference_no"> · {{ payment.reference_no }}</template>
              </p>
              <p class="truncate font-mono text-[10px] text-muted/80">{{ formatFeedTime(payment.timestamp) }}</p>
            </div>
            <p class="shrink-0 font-mono text-sm font-black tabular-nums text-success">+{{ formatMoney(payment.amount_usd) }}</p>
          </div>
        </template>

        <!-- 最近订单 -->
        <template v-else-if="feedTab === 'orders'">
          <div v-if="ordersLoading && recentOrders.length === 0" class="space-y-3 p-3">
            <div class="h-8 animate-pulse rounded bg-surface-muted"></div>
            <div class="h-8 animate-pulse rounded bg-surface-muted"></div>
          </div>
          <div v-else-if="ordersError && recentOrders.length === 0" class="px-3 py-6 text-center">
            <p class="text-xs font-semibold text-danger">{{ $tv("No se pudieron cargar los datos.") }}</p>
            <MobileButton variant="ghost" size="sm" class="mt-1" @click="loadRecentOrders()">
              {{ $tv("Reintentar") }}
            </MobileButton>
          </div>
          <MobileEmpty v-else-if="recentOrders.length === 0" :text="$tv('Sin pedidos')" class="!py-8" />
          <div
            v-for="order in visibleRecentOrders"
            :key="order.orderId"
            role="button"
            tabindex="0"
            @click="openOrder(order)"
            @keydown.enter.prevent="openOrder(order)"
            @keydown.space.prevent="openOrder(order)"
            class="flex items-center justify-between gap-2 border-b border-line/50 p-3 last:border-0 active:bg-surface-muted cursor-pointer focus-visible:outline-none focus-visible:bg-surface-muted"
          >
            <div class="min-w-0 flex-1">
              <p class="truncate text-xs font-bold text-primary">{{ isGenericClientName(order.clientName) ? $tv("Cliente general") : order.clientName }}</p>
              <p class="truncate font-mono text-[10px] text-muted">{{ order.orderId }} · {{ formatFeedTime(order.time) }}</p>
            </div>
            <p class="shrink-0 font-mono text-sm font-black tabular-nums" :class="order.status === 'REFUNDED' ? 'text-muted line-through' : 'text-accent'">{{ formatMoney(netOrderTotal(order)) }}</p>
          </div>
        </template>

        <!-- 热销商品 -->
        <template v-else>
          <div v-if="topProductsLoading && reportTopProducts.length === 0" class="space-y-3 p-3">
            <div class="h-8 animate-pulse rounded bg-surface-muted"></div>
            <div class="h-8 animate-pulse rounded bg-surface-muted"></div>
          </div>
          <MobileEmpty v-else-if="!reportTopProducts.length" :text="$tv('No hay ventas en este período')" class="!py-8" />
          <div
            v-for="(row, index) in visibleTopProducts"
            :key="row.code || row.name || index"
            class="flex items-center gap-3 border-b border-line/60 px-3 py-2.5 last:border-0"
          >
            <span class="flex h-6 w-6 shrink-0 items-center justify-center rounded-md bg-accent/10 font-mono text-[10px] font-black text-accent">
              {{ index + 1 }}
            </span>
            <div class="min-w-0 flex-1">
              <p class="truncate text-[11px] font-bold text-primary">{{ row.name || row.code || "—" }}</p>
              <div class="mt-0.5 flex items-center justify-between gap-2">
                <p class="truncate font-mono text-[10px] text-muted">
                  {{ row.code || "—" }} · {{ formatNumber(row.qty, 0) }} {{ $tv("unidades") }}
                </p>
                <p class="shrink-0 font-mono text-[11px] font-black tabular-nums text-primary">{{ formatMoney(row.amount) }}</p>
              </div>
            </div>
          </div>
        </template>

        <div v-if="canOpenFeedPage" class="border-t border-line/60 p-1.5">
          <MobileButton variant="ghost" size="sm" block data-testid="home-feed-view-all" @click="openFeedPage">
            {{ $tv("Ver todos") }}
          </MobileButton>
        </div>
      </div>
    </section>

    <MobileOrderDetailSheet
      v-if="selectedOrder"
      :order="selectedOrder"
      :detail-title="$tv('Detalle del Pedido')"
      :processing-label="$tv('Procesando...')"
      @close="closeOrderDetail"
      @refunded="handleOrderRefunded"
    />
  </div>
</template>

<script setup>
import { computed, ref, watch, onActivated, onDeactivated, onUnmounted } from "vue";
import { useQuery } from "@tanstack/vue-query";
import { ChevronRight, Home } from "lucide-vue-next";
import { fetchMobileCached } from "./offline";
import { useAuth } from "../composables/useAuth";
import { formatMoney, formatNumber } from "../utils/money";
import { paymentMethodLabel } from "../utils/paymentMethods";
import { isGenericClientName } from "../utils/orderClient";
import { localize, useI18n } from "../composables/useI18n";
import { usePermissions } from "../composables/usePermissions";
import MobileReportsView from "./MobileReportsView.vue";
import MobileHqDashboard from "./MobileHqDashboard.vue";
import MobileStoreSwitcher from "./MobileStoreSwitcher.vue";
import { useStoreContext } from "../composables/useStoreContext";
import MobileQuickActions from "./MobileQuickActions.vue";
import MobileButton from "./ui/MobileButton.vue";
import MobileEmpty from "./ui/MobileEmpty.vue";
import MobileLoadingIndicator from "./ui/MobileLoadingIndicator.vue";
import MobilePageHeader from "./ui/MobilePageHeader.vue";
import MobileSegment from "./ui/MobileSegment.vue";
import { defineMobileAsyncSheet } from "./ui/asyncSheet";
import { formatMobileDateTime } from "./dateFormat";
import { notifyClientsChanged, useClientsChanged } from "../composables/useClientsSync";
import { useMobileHeaderSlot } from "./ui/useMobileHeaderSlot.js";

// 顶栏交给布局的固定槽位，页面内不再各写 sticky
const { target: headerTarget, disabled: headerTeleportDisabled } = useMobileHeaderSlot();
const MobileOrderDetailSheet = defineMobileAsyncSheet(() => import("./MobileOrderDetailSheet.vue"));
const { allStoresMode } = useStoreContext();

const { currentUserObj } = useAuth();
const userInitial = computed(() =>
  (currentUserObj.value?.username || "?").trim().slice(0, 1).toUpperCase() || "?",
);
const reportRef = ref(null);
const selectedOrder = ref(null);
const { currentLang } = useI18n();
const { hasPermission } = usePermissions();
const canViewPayments = computed(() => hasPermission("clients:view"));
const canViewFinancial = computed(() => hasPermission("financial:view"));

// ====== 首页数据查询：统一走 TanStack Query，保留 fetchMobileCached 离线快照 ======
const headerQuery = useQuery({
  queryKey: ["mobile", "settings"],
  queryFn: async () => {
    const res = await fetchMobileCached("/api/settings");
    if (!res.ok) throw new Error("settings_load_failed");
    return res.data || {};
  },
  staleTime: 60_000,
});
const storeName = computed(() => headerQuery.data.value?.company_name || "");

const ordersQuery = useQuery({
  queryKey: ["mobile", "recent-orders"],
  queryFn: async () => {
    const res = await fetchMobileCached("/api/pos/orders/paginated?page=1&page_size=20");
    if (!res.ok) throw new Error("orders_load_failed");
    const data = res.data;
    return Array.isArray(data) ? data : (data?.items || []);
  },
});
const recentOrders = computed(() => ordersQuery.data.value || []);
const ordersLoading = computed(() => ordersQuery.isPending.value);
const ordersError = computed(() => ordersQuery.isError.value);

const paymentsQuery = useQuery({
  queryKey: ["mobile", "recent-payments"],
  enabled: canViewPayments,
  queryFn: async () => {
    const res = await fetchMobileCached("/api/clients/analytics/debt-summary?limit=20");
    if (!res.ok) throw new Error("payments_load_failed");
    return Array.isArray(res.data?.recent_payments) ? res.data.recent_payments : [];
  },
});
const recentPayments = computed(() => (canViewPayments.value ? (paymentsQuery.data.value || []) : []));
const paymentsLoading = computed(() => canViewPayments.value && paymentsQuery.isPending.value);
const paymentsError = computed(() => canViewPayments.value && paymentsQuery.isError.value);

// ====== 首页流水框：回款记录 / 订单 / 热销 共用一个框切换 ======
const feedTab = ref("payments");
const reportTopProducts = ref([]);
const topProductsLoading = ref(true);

const feedTabs = computed(() => {
  void currentLang.value;
  const tabs = [];
  if (canViewPayments.value) tabs.push({ key: "payments", label: localize("Cobros"), tone: "success" });
  tabs.push({ key: "orders", label: localize("Pedidos"), tone: "primary" });
  if (canViewFinancial.value) tabs.push({ key: "top", label: localize("Más vendidos"), tone: "warning" });
  return tabs;
});

watch(
  () => feedTabs.value.map((tab) => tab.key).join(","),
  () => {
    if (!feedTabs.value.some((tab) => tab.key === feedTab.value)) {
      feedTab.value = feedTabs.value[0]?.key || "orders";
    }
  },
  { immediate: true },
);
const visibleRecentOrders = computed(() => recentOrders.value.slice(0, 20));
const visiblePayments = computed(() => recentPayments.value.slice(0, 20));
const visibleTopProducts = computed(() => reportTopProducts.value.slice(0, 20));

// 流水框底部 “Ver todos”：按当前标签跳到对应页面（与之前首页“Ver todas”一致）
const feedTargetTab = computed(() => {
  if (feedTab.value === "payments") return "clients";
  if (feedTab.value === "orders") return "transactions";
  return "products";
});
const canOpenFeedPage = computed(() => {
  if (feedTab.value === "payments") return hasPermission("clients:view");
  if (feedTab.value === "orders") return hasPermission("pos:access") || hasPermission("transactions:history");
  return hasPermission("parts:view");
});
const openFeedPage = () => {
  if (!canOpenFeedPage.value) return;
  switchTab(feedTargetTab.value);
};

const netOrderTotal = (order) => {
  const refunded = Math.max(0, Number(order?.refundedAmountUsd ?? order?.refunded_amount_usd ?? 0));
  return Math.max(0, Number(order?.totalUsd || order?.total_usd || 0) - refunded);
};

const formatFeedTime = (value) => formatMobileDateTime(value, currentLang.value);

const onTopProducts = (payload) => {
  reportTopProducts.value = Array.isArray(payload?.items) ? payload.items : [];
  topProductsLoading.value = Boolean(payload?.loading);
};

const loadRecentPayments = () => (canViewPayments.value ? paymentsQuery.refetch() : Promise.resolve());
const loadRecentOrders = () => ordersQuery.refetch();
const loadHeader = () => headerQuery.refetch();

const switchTab = (tabName) => {
  window.dispatchEvent(new CustomEvent('switch-mobile-tab', { detail: tabName }));
};

const openOrder = (order) => {
  if (!order?.orderId) return;
  // 订单详情直接叠加在首页之上，关闭后原路回到首页当前位置。
  selectedOrder.value = order;
};

const closeOrderDetail = () => {
  selectedOrder.value = null;
};

const handleOrderRefunded = async (payload) => {
  const dbId = payload?.order?.dbId ?? selectedOrder.value?.dbId;
  const response = payload?.response || {};
  try {
    await loadRecentOrders();
  } catch (error) {
    /* 列表刷新失败时仍保留详情中的最新退款状态 */
  }
  const fresh = recentOrders.value.find((item) => item?.dbId === dbId);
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

onDeactivated(() => {
  selectedOrder.value = null;
  if (activateRefreshTimer) {
    clearTimeout(activateRefreshTimer);
    activateRefreshTimer = null;
  }
});

const handleQuickSaved = () => {
  notifyClientsChanged({ source: "mobile-quick-action" });
  loadHeader();
};

const refresh = async () => {
  await Promise.allSettled([reportRef.value?.refresh(), loadRecentOrders(), loadRecentPayments(), loadHeader()]);
};
defineExpose({ refresh });

useClientsChanged(() => {
  loadRecentPayments();
  loadRecentOrders();
});

const ACTIVATE_REFRESH_MS = 15_000;
const ACTIVATE_REFRESH_DELAY_MS = 200;
let hasActivated = false;
let lastActivatedRefreshAt = Date.now();
let activateRefreshTimer = null;
onActivated(() => {
  if (!hasActivated) {
    hasActivated = true;
    return;
  }
  // 15 秒内快速切回首页直接复用已有数字，避免每次切 Tab 都闪加载条和重算卡片。
  if (Date.now() - lastActivatedRefreshAt < ACTIVATE_REFRESH_MS) return;
  lastActivatedRefreshAt = Date.now();
  // 先让首页从 KeepAlive 挂回并完成首帧绘制，再静默刷新销售数字与流水，
  // 避免从订单详情返回时多个请求与首帧渲染抢主线程。
  if (activateRefreshTimer) clearTimeout(activateRefreshTimer);
  activateRefreshTimer = setTimeout(() => {
    activateRefreshTimer = null;
    Promise.allSettled([
      reportRef.value?.refreshReport?.(true),
      loadRecentOrders(),
      loadRecentPayments(),
      loadHeader(),
    ]);
  }, ACTIVATE_REFRESH_DELAY_MS);
});

onUnmounted(() => {
  if (activateRefreshTimer) {
    clearTimeout(activateRefreshTimer);
    activateRefreshTimer = null;
  }
});
</script>