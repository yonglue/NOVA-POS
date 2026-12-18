<template>
  <div class="min-h-full bg-surface-raised pb-24">
    <header class="sticky top-0 z-20 flex flex-col gap-3 border-b border-line bg-surface-raised/90 px-4 pb-3 pt-4 backdrop-blur-xl">
      <MobilePageHeader :title="$tv('Inicio')" :icon="Home">
        <template #center>
          <p
            v-if="storeName"
            class="truncate text-center text-sm font-bold text-primary"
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
    <MobileReportsView ref="reportRef" />

    <MobileQuickActions @saved="handleQuickSaved" />

    <section class="mb-6 pt-5">
      <div class="px-4">
        <MobileSectionTitle :title="$tv('Últimos pedidos')" class="mb-2">
          <template #right>
            <MobileButton variant="ghost" size="sm" class="-mr-2" @click="switchTab('transactions')">
              {{ $tv('Ver todas') }}
            </MobileButton>
          </template>
        </MobileSectionTitle>
      </div>

      <div class="mx-4 overflow-hidden rounded-xl border border-line bg-surface">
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
      </div>
    </section>
  </div>
</template>

<script setup>
import { computed, ref, onMounted } from "vue";
import { ChevronRight, Home } from "lucide-vue-next";
import { apiFetch } from "../utils/api";
import { useAuth } from "../composables/useAuth";
import { formatMoney } from "../utils/money";
import MobileReportsView from "./MobileReportsView.vue";
import MobileQuickActions from "./MobileQuickActions.vue";
import MobileButton from "./ui/MobileButton.vue";
import MobileEmpty from "./ui/MobileEmpty.vue";
import MobilePageHeader from "./ui/MobilePageHeader.vue";
import MobileSectionTitle from "./ui/MobileSectionTitle.vue";

const storeName = ref("");
const { currentUserObj } = useAuth();
const userInitial = computed(() =>
  (currentUserObj.value?.username || "?").trim().slice(0, 1).toUpperCase() || "?",
);
const recentOrders = ref([]);
const ordersLoading = ref(true);
const ordersError = ref(false);
const reportRef = ref(null);
// 首页只看最近 3 单，其余进 "Ver todas"
const visibleRecentOrders = computed(() => recentOrders.value.slice(0, 3));
const netOrderTotal = (order) => {
  const refunded = Math.max(0, Number(order?.refundedAmountUsd ?? order?.refunded_amount_usd ?? 0));
  return Math.max(0, Number(order?.totalUsd || order?.total_usd || 0) - refunded);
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
    const res = await apiFetch("/api/pos/orders/paginated?page=1&page_size=20", { silent: true });
    if (!res.ok) throw new Error("orders_load_failed");
    const data = await res.json();
    recentOrders.value = Array.isArray(data) ? data : (data.items || []);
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
  await Promise.allSettled([reportRef.value?.refresh(), loadRecentOrders(true), loadHeader()]);
};
defineExpose({ refresh });

onMounted(() => {
  loadHeader();
  loadRecentOrders();
});
</script>