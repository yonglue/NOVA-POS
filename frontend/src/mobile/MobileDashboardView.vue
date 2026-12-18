<template>
  <div class="min-h-full bg-surface-raised pb-24">
    <header class="sticky top-0 z-20 flex flex-col gap-3 border-b border-line bg-surface-raised/90 px-4 pb-3 pt-4 backdrop-blur-xl">
      <MobilePageHeader :title="$tv('Inicio')" :icon="Home" center-max-width="100%">
        <template #center>
          <p
            v-if="storeName"
            class="truncate text-center text-base font-black leading-tight text-primary"
            :title="storeName"
            data-testid="mobile-header-company"
          >
            {{ storeName }}
          </p>
        </template>
        <template #right>
          <button
            type="button"
            @click="switchTab('mine')"
            :aria-label="$tv('Mi Perfil')"
            data-testid="btn-mobile-profile"
            class="flex shrink-0 items-center gap-1 rounded-full text-muted active:scale-95 transition-transform"
          >
            <span class="relative flex h-9 w-9 items-center justify-center rounded-full bg-gradient-to-tr from-accent to-accent-hover text-sm font-bold text-white shadow-md ring-1 ring-white/30 ring-offset-2 ring-offset-surface-raised">
              {{ userInitial }}
              <span class="absolute -bottom-0.5 -right-0.5 h-3.5 w-3.5 rounded-full border-2 border-surface-raised bg-success" aria-hidden="true"></span>
            </span>
            <ChevronRight :size="13" class="shrink-0 text-muted/70" />
          </button>
        </template>
      </MobilePageHeader>
    </header>

    <!-- 报表就是首页本身：周期选择、销售、利润、库存与应收都在这里 -->
    <MobileReportsView ref="reportRef" @top-products="onTopProducts" />

    <MobileQuickActions @saved="handleQuickSaved" />

    <section class="mb-6 px-4 pt-5">
      <MobileSectionTitle :title="$tv('Movimientos recientes')" class="mb-2" />
      <div class="overflow-hidden rounded-xl border border-line bg-surface shadow-xs">
        <div v-if="feedTabs.length > 1" class="border-b border-line/60 p-2">
          <MobileSegment v-model="feedTab" :options="feedTabs" />
        </div>

        <!-- 回款记录 -->
        <template v-if="feedTab === 'payments'">
          <div v-if="paymentsLoading" class="space-y-3 p-3">
            <div class="h-8 animate-pulse rounded bg-surface-muted"></div>
            <div class="h-8 animate-pulse rounded bg-surface-muted"></div>
          </div>
          <div v-else-if="paymentsError" class="px-3 py-6 text-center">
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
              <p class="truncate text-xs font-bold text-primary">{{ payment.client_name || "—" }}</p>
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
          <div v-if="ordersLoading" class="space-y-3 p-3">
            <div class="h-8 animate-pulse rounded bg-surface-muted"></div>
            <div class="h-8 animate-pulse rounded bg-surface-muted"></div>
          </div>
          <div v-else-if="ordersError" class="px-3 py-6 text-center">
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
              <p class="truncate text-xs font-bold text-primary">{{ order.clientName }}</p>
              <p class="truncate font-mono text-[10px] text-muted">{{ order.orderId }} · {{ (order.time || '').substring(11, 16) }}</p>
            </div>
            <p class="shrink-0 font-mono text-sm font-black tabular-nums" :class="order.status === 'REFUNDED' ? 'text-muted line-through' : 'text-accent'">{{ formatMoney(netOrderTotal(order)) }}</p>
          </div>
        </template>

        <!-- 热销商品 -->
        <template v-else>
          <div v-if="topProductsLoading" class="space-y-3 p-3">
            <div class="h-8 animate-pulse rounded bg-surface-muted"></div>
            <div class="h-8 animate-pulse rounded bg-surface-muted"></div>
          </div>
          <MobileEmpty v-else-if="!reportTopProducts.length" :text="$tv('No hay ventas en este período')" class="!py-8" />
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
                  {{ row.oem || "—" }} · {{ formatNumber(row.qty, 0) }} {{ $tv("unidades") }}
                </p>
                <p class="shrink-0 font-mono text-[11px] font-black tabular-nums text-primary">{{ formatMoney(row.amount) }}</p>
              </div>
            </div>
          </div>
        </template>

        <div v-if="feedHasMore" class="border-t border-line/60 p-1.5">
          <MobileButton variant="ghost" size="sm" block :disabled="feedLoadingMore" @click="loadMoreFeed">
            {{ feedLoadingMore ? $tv("Cargando...") : $tv("Ver más") }}
          </MobileButton>
        </div>
      </div>
    </section>
  </div>
</template>

<script setup>
import { computed, ref, watch, onMounted } from "vue";
import { ChevronRight, Home } from "lucide-vue-next";
import { apiFetch } from "../utils/api";
import { useAuth } from "../composables/useAuth";
import { formatMoney, formatNumber } from "../utils/money";
import { paymentMethodLabel } from "../utils/paymentMethods";
import { localize, useI18n } from "../composables/useI18n";
import { usePermissions } from "../composables/usePermissions";
import MobileReportsView from "./MobileReportsView.vue";
import MobileQuickActions from "./MobileQuickActions.vue";
import MobileButton from "./ui/MobileButton.vue";
import MobileEmpty from "./ui/MobileEmpty.vue";
import MobilePageHeader from "./ui/MobilePageHeader.vue";
import MobileSectionTitle from "./ui/MobileSectionTitle.vue";
import MobileSegment from "./ui/MobileSegment.vue";

const storeName = ref("");
const { currentUserObj } = useAuth();
const userInitial = computed(() =>
  (currentUserObj.value?.username || "?").trim().slice(0, 1).toUpperCase() || "?",
);
const recentOrders = ref([]);
const ordersLoading = ref(true);
const ordersError = ref(false);
const reportRef = ref(null);
const { currentLang } = useI18n();
const { hasPermission } = usePermissions();
const canViewPayments = computed(() => hasPermission("clients:view"));
const canViewFinancial = computed(() => hasPermission("financial:view"));

// ====== 首页流水框：回款记录 / 订单 / 热销 共用一个框切换 ======
const feedTab = ref("payments");
const recentPayments = ref([]);
const paymentsLoading = ref(true);
const paymentsError = ref(false);
const paymentsLimit = ref(20);
const paymentsTotal = ref(0);
const ordersPageSize = ref(20);
const ordersTotal = ref(0);
const feedLoadingMore = ref(false);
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
const visibleRecentOrders = computed(() => recentOrders.value.slice(0, ordersPageSize.value));
const visiblePayments = computed(() => recentPayments.value.slice(0, paymentsLimit.value));
const visibleTopProducts = computed(() => reportTopProducts.value.slice(0, 20));
const feedHasMore = computed(() => {
  if (feedTab.value === "payments") {
    return recentPayments.value.length >= paymentsLimit.value && paymentsLimit.value < Math.min(paymentsTotal.value, 100);
  }
  if (feedTab.value === "orders") {
    return recentOrders.value.length >= ordersPageSize.value && ordersPageSize.value < Math.min(ordersTotal.value, 100);
  }
  return false;
});

const netOrderTotal = (order) => {
  const refunded = Math.max(0, Number(order?.refundedAmountUsd ?? order?.refunded_amount_usd ?? 0));
  return Math.max(0, Number(order?.totalUsd || order?.total_usd || 0) - refunded);
};

const formatFeedTime = (value) => {
  const text = String(value || "").replace("T", " ");
  return text.length >= 16 ? text.slice(0, 16) : text;
};

const onTopProducts = (payload) => {
  reportTopProducts.value = Array.isArray(payload?.items) ? payload.items : [];
  topProductsLoading.value = Boolean(payload?.loading);
};

const loadRecentPayments = async (silent = false) => {
  if (!canViewPayments.value) {
    recentPayments.value = [];
    paymentsLoading.value = false;
    return;
  }
  if (!silent) {
    paymentsLoading.value = true;
    paymentsError.value = false;
  }
  try {
    const res = await apiFetch(`/api/clients/analytics/debt-summary?limit=${paymentsLimit.value}`, { silent: true });
    if (!res.ok) throw new Error("payments_load_failed");
    const data = await res.json();
    const list = Array.isArray(data.recent_payments) ? data.recent_payments : [];
    recentPayments.value = list;
    paymentsTotal.value = Number(data.recent_payments_total ?? list.length) || 0;
    paymentsError.value = false;
  } catch (error) {
    console.error(error);
    if (!silent) paymentsError.value = true;
  } finally {
    paymentsLoading.value = false;
  }
};

const loadMoreFeed = async () => {
  if (feedLoadingMore.value || !feedHasMore.value) return;
  feedLoadingMore.value = true;
  try {
    if (feedTab.value === "payments") {
      paymentsLimit.value = Math.min(100, paymentsLimit.value + 20);
      await loadRecentPayments(true);
    } else if (feedTab.value === "orders") {
      ordersPageSize.value = Math.min(100, ordersPageSize.value + 20);
      await loadRecentOrders(true);
    }
  } finally {
    feedLoadingMore.value = false;
  }
};

const switchTab = (tabName) => {
  window.dispatchEvent(new CustomEvent('switch-mobile-tab', { detail: tabName }));
};

const openOrder = (order) => {
  if (!order?.orderId) return;
  window.dispatchEvent(new CustomEvent("navigate-to-order", { detail: order.orderId }));
};

const loadRecentOrders = async (silent = false) => {
  if (!silent) {
    ordersLoading.value = true;
    ordersError.value = false;
  }
  try {
    const res = await apiFetch(`/api/pos/orders/paginated?page=1&page_size=${ordersPageSize.value}`, { silent: true });
    if (!res.ok) throw new Error("orders_load_failed");
    const data = await res.json();
    const list = Array.isArray(data) ? data : (data.items || []);
    recentOrders.value = list;
    ordersTotal.value = Number(data?.total ?? list.length) || 0;
    ordersError.value = false;
  } catch (error) {
    console.error(error);
    if (!silent) ordersError.value = true;
  } finally {
    ordersLoading.value = false;
  }
};

const loadHeader = async () => {
  try {
    const res = await apiFetch("/api/settings");
    if (!res.ok) return;
    const settings = await res.json();
    storeName.value = settings.company_name || "";
  } catch (error) {
    console.error(error);
  }
};

const handleQuickSaved = () => {
  refresh();
};

const refresh = async () => {
  await Promise.allSettled([reportRef.value?.refresh(), loadRecentOrders(true), loadRecentPayments(true), loadHeader()]);
};
defineExpose({ refresh });

onMounted(() => {
  loadHeader();
  loadRecentOrders();
  loadRecentPayments();
});
</script>