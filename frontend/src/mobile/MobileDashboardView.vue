<template>
  <div class="min-h-full bg-surface-raised pb-6 relative overflow-hidden">
    <div class="relative z-10 bg-surface-raised h-full">
      
      <!-- 1. 极简页头（店名与头像同一行，横幅起点与其他页面一致） -->
      <header class="border-b border-line px-5 pb-3 pt-6">
        <div class="flex h-10 items-center justify-between gap-3">
          <h1 class="min-w-0 flex-1 truncate text-xl font-black leading-tight text-primary">{{ storeName }}</h1>
          <div class="flex shrink-0 items-center gap-1.5">
            <!-- 头像入口必须带可见文字，避免用户不知道点头像会进入设置 -->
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

      <!-- 骨架屏 -->
      <div v-if="isLoading" class="px-5 animate-pulse">
        <div class="h-[150px] bg-surface-muted rounded-xl"></div>
        <div class="grid grid-cols-2 gap-3 mt-4">
          <div class="h-20 bg-surface-muted rounded-xl"></div>
          <div class="h-20 bg-surface-muted rounded-xl"></div>
        </div>
        <div class="h-20 bg-surface-muted rounded-xl mt-3"></div>
      </div>

      <template v-else>
        <!-- 3. 今日看板 (横向滑动) -->
        <section class="px-5 mb-4">
          <div class="flex overflow-x-auto overflow-y-hidden snap-x snap-mandatory gap-0 [&::-webkit-scrollbar]:hidden -mx-5 touch-pan-x">
            <!-- 卡片 1：今日业绩 -->
            <div class="w-[100vw] shrink-0 snap-center px-5 h-[150px]">
              <div class="h-full flex flex-col justify-between relative overflow-hidden rounded-xl bg-hero p-5 shadow-lg border border-white/10">
                <div class="absolute -top-10 -right-10 w-40 h-40 rounded-full bg-accent/20 blur-3xl"></div>
                <div class="absolute right-4 top-4 z-10 rounded-lg border border-white/10 bg-white/10 px-2 py-1 text-[9px] font-semibold text-white/75 backdrop-blur">
                  BCV <span class="ml-1 font-mono font-bold text-white">{{ formatNumber(bcvRate) }}</span>
                </div>
                <div class="relative flex flex-col justify-between h-full">
                  <div>
                    <p class="text-[10px] font-bold text-sky-300 uppercase tracking-widest flex items-center gap-1.5">
                      <TrendingUp :size="12" /> {{ labels.ventasHoy }}
                    </p>
                    <h2 class="text-3xl font-black text-white mt-1 font-mono tabular-nums tracking-tight">
                      {{ formatMoney(stats.todaySalesUSD || 0) }}
                    </h2>
                  </div>
                  <div class="pt-2 border-t border-white/10 grid gap-2 text-xs" :class="hasPermission('data:profit_view') ? 'grid-cols-3' : 'grid-cols-2'">
                    <div v-if="hasPermission('data:profit_view')" class="flex flex-col">
                      <span class="text-white/60 text-[9px]">{{ labels.beneficio }}</span>
                      <span class="text-success font-mono font-bold text-sm">+{{ formatMoney(stats.todayProfitUSD || 0) }}</span>
                    </div>
                    <div class="flex flex-col">
                      <span class="text-white/60 text-[9px]">{{ labels.pedidos }}</span>
                      <span class="text-white font-mono font-bold text-sm">{{ stats.todayOrderCount || 0 }}</span>
                    </div>
                    <div class="flex flex-col">
                      <span class="text-white/60 text-[9px]">{{ labels.ticketProm }}</span>
                      <span class="text-white font-mono font-bold text-sm">{{ formatMoney(stats.todayAvgTicketUSD || 0) }}</span>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>

        <!-- 4. 库存预警卡片 (只读查看，不进入写操作) -->
        <section class="px-5 mb-4">
          <div @click="switchTab('products')" class="flex items-center justify-between gap-3 rounded-xl border border-warning/30 bg-warning/5 p-3.5 shadow-sm active:scale-95 transition-transform cursor-pointer">
            <div>
              <p class="text-[10px] font-bold uppercase tracking-wider text-warning flex items-center gap-1">
                <span class="w-1.5 h-1.5 rounded-full bg-warning"></span> {{ labels.alertaStock }}
              </p>
              <p class="mt-1 text-[10px] text-muted">{{ labels.alertaStockHint }}</p>
            </div>
            <p class="shrink-0 font-mono text-xl font-black text-warning">{{ stats.lowStockCount || 0 }} <span class="text-xs font-bold text-muted">{{ $tv("ítems") }}</span></p>
          </div>
        </section>

        

        

        <!-- 6. 最近订单（只读） -->
        <section class="mb-6">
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
            <div v-if="recentOrders.length === 0" class="py-10 text-center text-xs text-muted">{{ $tv('Sin pedidos') }}</div>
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

      </template>




    </div>
  </div>
</template>





<script setup>
import { formatMoney, formatNumber } from "../utils/money";
import { ref, onMounted } from "vue";
import { TrendingUp, ChevronRight } from "lucide-vue-next";
import { apiFetch } from "../utils/api";
import { localizeReactive, useI18n } from "../composables/useI18n";
import { usePermissions } from "../composables/usePermissions";

const labels = localizeReactive({
  ventasHoy: "Ventas netas", beneficio: "Utilidad bruta", pedidos: "Pedidos", ticketProm: "Ticket Prom.",
  alertaStock: "Alerta de stock", alertaStockHint: "productos con stock bajo",
})


const storeName = ref("TOS ERP"); // 你可以从 API 或设置里读取
const userInitial = ref("A");
const bcvRate = ref(36.50);
const isLoading = ref(true);

const stats = ref({});
const recentOrders = ref([]);
const { hasPermission } = usePermissions();
const { currentLang } = useI18n();

// 切换 Tab
const switchTab = (tabName) => {
  window.dispatchEvent(new CustomEvent('switch-mobile-tab', { detail: tabName }));
};

const todayKey = () => {
  const date = new Date();
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
};

const loadDashboardData = async (silent = false) => {
  if (!silent) isLoading.value = true;
  try {
    const date = todayKey();
    const canViewFinancial = hasPermission("financial:view");
    const statsUrl = canViewFinancial
      ? `/api/reports/center/summary?start_date=${date}&end_date=${date}&lang=${currentLang.value || "es"}`
      : "/api/dashboard/stats";
    const [statsRes, rateRes, ordersRes, settingsRes] = await Promise.all([
      apiFetch(statsUrl),
      apiFetch("/api/settings/bcv-rate"),
      apiFetch("/api/pos/orders/paginated?page=1&page_size=20"),
      apiFetch("/api/settings"),
    ]);

    if (settingsRes.ok) {
      const s = await settingsRes.json();
      storeName.value = s.company_name || "TOS ERP";
    }
    if (statsRes.ok) {
      const raw = await statsRes.json();
      if (canViewFinancial) {
        const summary = raw.summary || {};
        stats.value = {
          todaySalesUSD: summary.revenue_net || 0,
          todayProfitUSD: summary.gross_profit || 0,
          todayOrderCount: summary.orders || 0,
          todayAvgTicketUSD: summary.avg_ticket || 0,
          lowStockCount: summary.low_stock || 0,
        };
      } else {
        stats.value = raw;
      }
    }
    if (rateRes.ok) {
      const r = await rateRes.json();
      bcvRate.value = r.rate || 36.50;
    }
    if (ordersRes.ok) {
      const oData = await ordersRes.json();
      recentOrders.value = Array.isArray(oData) ? oData : (oData.items || []);
    }
  } catch (err) {
    console.error(err);
  } finally {
    if (!silent) isLoading.value = false;
  }
};

const refresh = () => loadDashboardData(true);
defineExpose({ refresh });

onMounted(() => {
  loadDashboardData();
});
</script>


<style scoped>
.custom-hide-scroll::-webkit-scrollbar {
  display: none;
}
</style>
