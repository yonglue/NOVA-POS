<template>
  <div class="min-h-full bg-surface-raised pb-24">
    <Teleport defer :to="headerTarget" :disabled="headerTeleportDisabled">
      <header class="flex flex-col gap-2 border-b border-line bg-surface-raised px-3 pb-2 pt-2.5">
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
      <MobileLoadingIndicator :active="Boolean(reportRef?.isRefreshing)" :label="$tv('Cargando')" />
      </header>
    </Teleport>

    <!-- 报表就是首页本身：周期选择、销售、利润、库存与应收都在这里 -->
    <MobileReportsView ref="reportRef" @top-products="onTopProducts" />

    <MobileQuickActions @saved="handleQuickSaved" />

    <section class="mb-4 px-3 pt-3">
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
              <p class="truncate text-xs font-bold text-primary">{{ order.clientName }}</p>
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
  </div>
</template>

<script setup>
import { computed, ref, watch, onMounted, onActivated } from "vue";
import { ChevronRight, Home } from "lucide-vue-next";
import { fetchMobileCached } from "./offline";
import { useAuth } from "../composables/useAuth";
import { formatMoney, formatNumber } from "../utils/money";
import { paymentMethodLabel } from "../utils/paymentMethods";
import { localize, useI18n } from "../composables/useI18n";
import { usePermissions } from "../composables/usePermissions";
import MobileReportsView from "./MobileReportsView.vue";
import MobileQuickActions from "./MobileQuickActions.vue";
import MobileButton from "./ui/MobileButton.vue";
import MobileEmpty from "./ui/MobileEmpty.vue";
import MobileLoadingIndicator from "./ui/MobileLoadingIndicator.vue";
import MobilePageHeader from "./ui/MobilePageHeader.vue";
import MobileSegment from "./ui/MobileSegment.vue";
import { formatMobileDateTime } from "./dateFormat";
import { notifyClientsChanged, useClientsChanged } from "../composables/useClientsSync";
import { useMobileHeaderSlot } from "./ui/useMobileHeaderSlot.js";

// 顶栏交给布局的固定槽位，页面内不再各写 sticky
const { target: headerTarget, disabled: headerTeleportDisabled } = useMobileHeaderSlot();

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

let paymentsRequestSeq = 0;
const loadRecentPayments = async (silent = false) => {
  const seq = ++paymentsRequestSeq;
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
    const res = await fetchMobileCached("/api/clients/analytics/debt-summary?limit=20");
    if (seq !== paymentsRequestSeq) return;
    if (!res.ok) throw new Error("payments_load_failed");
    const data = res.data;
    recentPayments.value = Array.isArray(data?.recent_payments) ? data.recent_payments : [];
    paymentsError.value = false;
  } catch (error) {
    if (seq !== paymentsRequestSeq) return;
    console.error(error);
    if (!silent) paymentsError.value = true;
  } finally {
    if (seq === paymentsRequestSeq) paymentsLoading.value = false;
  }
};

const switchTab = (tabName) => {
  window.dispatchEvent(new CustomEvent('switch-mobile-tab', { detail: tabName }));
};

const openOrder = (order) => {
  if (!order?.orderId) return;
  // 把整单数据一起带过去，订单页可直接打开详情，不必先闪一下列表或等待重新查询。
  window.dispatchEvent(
    new CustomEvent("navigate-to-order", { detail: { orderId: order.orderId, order } }),
  );
};

let ordersRequestSeq = 0;
const loadRecentOrders = async (silent = false) => {
  const seq = ++ordersRequestSeq;
  if (!silent) {
    ordersLoading.value = true;
    ordersError.value = false;
  }
  try {
    const res = await fetchMobileCached("/api/pos/orders/paginated?page=1&page_size=20");
    if (seq !== ordersRequestSeq) return;
    if (!res.ok) throw new Error("orders_load_failed");
    const data = res.data;
    recentOrders.value = Array.isArray(data) ? data : (data?.items || []);
    ordersError.value = false;
  } catch (error) {
    if (seq !== ordersRequestSeq) return;
    console.error(error);
    if (!silent) ordersError.value = true;
  } finally {
    if (seq === ordersRequestSeq) ordersLoading.value = false;
  }
};

let headerRequestSeq = 0;
const loadHeader = async () => {
  const seq = ++headerRequestSeq;
  try {
    const res = await fetchMobileCached("/api/settings");
    if (seq !== headerRequestSeq || !res.ok) return;
    const settings = res.data;
    storeName.value = settings?.company_name || "";
  } catch (error) {
    if (seq !== headerRequestSeq) return;
    console.error(error);
  }
};

const handleQuickSaved = () => {
  notifyClientsChanged({ source: "mobile-quick-action" });
  loadHeader();
};

const refresh = async () => {
  await Promise.allSettled([reportRef.value?.refresh(), loadRecentOrders(true), loadRecentPayments(true), loadHeader()]);
};
defineExpose({ refresh });

useClientsChanged(() => {
  loadRecentPayments(true);
  loadRecentOrders(true);
});

onMounted(() => {
  loadHeader();
  loadRecentOrders();
  loadRecentPayments();
});

const ACTIVATE_REFRESH_MS = 15_000;
let hasActivated = false;
let lastActivatedRefreshAt = Date.now();
onActivated(() => {
  if (!hasActivated) {
    hasActivated = true;
    return;
  }
  // 15 秒内快速切回首页直接复用已有数字，避免每次切 Tab 都闪加载条和重算卡片。
  if (Date.now() - lastActivatedRefreshAt < ACTIVATE_REFRESH_MS) return;
  lastActivatedRefreshAt = Date.now();
  // 切回首页静默刷新销售数字与流水；汇率只在首次/回到前台时刷新，避免每次切 Tab 都请求 BCV。
  Promise.allSettled([
    reportRef.value?.refreshReport?.(true),
    loadRecentOrders(true),
    loadRecentPayments(true),
    loadHeader(),
  ]);
});
</script>