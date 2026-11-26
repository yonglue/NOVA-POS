<template>
  <div class="min-h-full bg-surface-raised pb-6">
    <header class="border-b border-line px-5 pb-3 pt-6">
      <div class="flex h-10 items-center justify-between gap-3">
        <h1 class="min-w-0 flex-1 truncate text-xl font-black leading-tight text-primary">{{ storeName }}</h1>
        <div class="flex shrink-0 items-center gap-1.5">
          <button
            type="button"
            @click="switchTab('mine')"
            :aria-label="$tv('Mi Perfil')"
            data-testid="btn-mobile-profile"
            class="flex shrink-0 items-center gap-1.5 rounded-full text-muted active:scale-95 transition-transform"
          >
            <span class="text-[10px] font-bold tracking-wide">{{ $tv('Mi Perfil') }}</span>
            <span class="relative flex h-9 w-9 items-center justify-center rounded-full bg-gradient-to-tr from-accent to-accent-hover text-sm font-bold text-white shadow-md ring-1 ring-white/30 ring-offset-2 ring-offset-surface-raised">
              {{ userInitial }}
              <span class="absolute -bottom-0.5 -right-0.5 h-3.5 w-3.5 rounded-full border-2 border-surface-raised bg-success" aria-hidden="true"></span>
            </span>
            <ChevronRight :size="13" class="shrink-0 text-muted/70" />
          </button>
        </div>
      </div>
    </header>

    <!-- 报表就是首页本身：周期选择、销售、利润、库存与应收都在这里 -->
    <MobileReportsView ref="reportRef" />

    <section class="mb-6 pt-5">
      <div class="mb-2 flex items-center justify-between px-5">
        <h2 class="flex items-center gap-2 text-[13px] font-black tracking-wide text-primary">
          {{ $tv('Últimas ventas') }}
        </h2>
        <button
          type="button"
          class="text-[10px] font-bold text-accent active:scale-95"
          @click="switchTab('transactions')"
        >
          {{ $tv('Ver todas') }}
        </button>
      </div>

      <div class="mx-5 overflow-hidden rounded-xl border border-line bg-surface">
        <div v-if="ordersLoading" class="space-y-3 p-4">
          <div class="h-8 animate-pulse rounded bg-surface-muted"></div>
          <div class="h-8 animate-pulse rounded bg-surface-muted"></div>
        </div>
        <div v-else-if="recentOrders.length === 0" class="py-8 text-center text-xs text-muted">{{ $tv('Sin pedidos') }}</div>
        <div
          v-for="order in recentOrders"
          :key="order.orderId"
          @click="switchTab('transactions')"
          class="flex items-center justify-between border-b border-line/50 p-4 last:border-0 active:bg-surface-muted cursor-pointer"
        >
          <div class="min-w-0">
            <p class="max-w-[180px] truncate text-xs font-bold text-primary">{{ order.clientName }}</p>
            <p class="font-mono text-[10px] text-muted">{{ order.orderId }} · {{ (order.time || '').substring(11, 16) }}</p>
          </div>
          <p class="shrink-0 font-mono text-sm font-black text-accent">{{ formatMoney(order.totalUsd) }}</p>
        </div>
      </div>
    </section>
  </div>
</template>

<script setup>
import { ref, onMounted } from "vue";
import { ChevronRight } from "lucide-vue-next";
import { apiFetch } from "../utils/api";
import { formatMoney } from "../utils/money";
import MobileReportsView from "./MobileReportsView.vue";

const storeName = ref("TOS ERP");
const userInitial = ref("A");
const recentOrders = ref([]);
const ordersLoading = ref(true);
const reportRef = ref(null);

const switchTab = (tabName) => {
  window.dispatchEvent(new CustomEvent('switch-mobile-tab', { detail: tabName }));
};

const loadRecentOrders = async (silent = false) => {
  if (!silent) ordersLoading.value = true;
  try {
    const res = await apiFetch("/api/pos/orders/paginated?page=1&page_size=20");
    if (!res.ok) throw new Error("orders_load_failed");
    const data = await res.json();
    recentOrders.value = Array.isArray(data) ? data : (data.items || []);
  } catch (error) {
    console.error(error);
  } finally {
    ordersLoading.value = false;
  }
};

const loadHeader = async () => {
  try {
    const res = await apiFetch("/api/settings");
    if (!res.ok) return;
    const settings = await res.json();
    storeName.value = settings.company_name || "TOS ERP";
  } catch (error) {
    console.error(error);
  }
};

const refresh = async () => {
  await Promise.allSettled([reportRef.value?.refresh(), loadRecentOrders(true)]);
};
defineExpose({ refresh });

onMounted(() => {
  loadHeader();
  loadRecentOrders();
});
</script>
