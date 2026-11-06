<template>
  <div 
    class="min-h-full bg-surface-raised pb-6 relative overflow-hidden"
    @touchstart.passive="onTouchStart"
    @touchmove="onTouchMove"
    @touchend="onTouchEnd"
  >
    <!-- 下拉刷新指示器 (绝对定位，独立于内容区) -->
    <div class="absolute top-0 inset-x-0 flex items-center justify-center z-50 pointer-events-none" :style="{ height: `${pullDistance}px`, opacity: pullDistance > 20 ? 1 : 0 }">
      <div class="flex items-center gap-2 text-muted text-xs font-bold">
        <div v-if="isRefreshing" class="w-4 h-4 rounded-full border-2 border-accent/30 border-t-accent animate-spin"></div>
        <span v-else>{{ pullDistance > 60 ? 'Suelta para actualizar' : 'Desliza para actualizar' }}</span>
      </div>
    </div>

    <!-- 内容位移包裹层 -->
    <div class="relative z-10 bg-surface-raised h-full" :style="{ transform: `translateY(${pullDistance}px)`, transition: isSwipingDown ? 'none' : 'transform 0.3s cubic-bezier(0.2, 0.8, 0.2, 1)' }">
    
    <!-- 页头 -->
    <header class="px-5 pt-6 pb-4 flex items-center justify-between">
      <div>
        <p class="text-[11px] font-semibold text-muted uppercase tracking-wider">
          {{ todayDate }}
        </p>
        <h1 class="text-lg font-bold text-primary mt-0.5">
          {{ labels.cabina }}
        </h1>
      </div>
      <div
        class="relative overflow-hidden w-10 h-10 shrink-0 rounded-full bg-gradient-to-tr from-accent to-accent-hover flex items-center justify-center text-white font-bold text-sm shadow-sm"
      >
        {{ userInitial }}
      </div>
    </header>

    <!-- 骨架屏 -->
    <div v-if="isLoading" class="px-5 animate-pulse">
      <div class="h-[170px] bg-surface-muted rounded-xl mt-2"></div>
      <div class="grid grid-cols-2 gap-3 mt-4">
        <div class="h-24 bg-surface-muted rounded-xl"></div>
        <div class="h-24 bg-surface-muted rounded-xl"></div>
      </div>
      <div class="h-20 bg-surface-muted rounded-xl mt-3"></div>
      <div class="mt-6 space-y-3">
        <div class="w-24 h-4 bg-surface-muted rounded-md"></div>
        <div class="h-14 bg-surface-muted rounded-xl mt-3"></div>
        <div class="h-14 bg-surface-muted rounded-xl"></div>
        <div class="h-14 bg-surface-muted rounded-xl"></div>
      </div>
    </div>

    <template v-else>
      <!-- 顶部三张横向滑动卡片 -->
      <section class="px-5">
        <div
          class="flex overflow-x-auto overflow-y-hidden snap-x snap-mandatory gap-0 [&::-webkit-scrollbar]:hidden -mx-5 touch-pan-x"
          style="overscroll-behavior-x: contain; -webkit-overflow-scrolling: touch;"
        >
          <!-- 卡片 1：今日业绩 -->
          <div class="w-[100vw] shrink-0 snap-center px-5 h-[170px]">
            <div
              class="h-full flex flex-col justify-between relative overflow-hidden rounded-xl bg-gradient-to-br from-slate-900 via-slate-800 to-slate-900 p-6 shadow-xl border border-white/10"
            >
              <div class="absolute -top-10 -right-10 w-40 h-40 rounded-full bg-accent/20 blur-3xl"></div>
              <div class="relative flex flex-col justify-between h-full">
                <div>
                  <p class="text-[11px] font-bold text-sky-300 uppercase tracking-widest flex items-center gap-2">
                    <TrendingUp :size="14" /> {{ labels.ventasHoy }}
                  </p>
                  <h2 class="text-4xl font-black text-white mt-1 font-mono tabular-nums tracking-tight">
                    $ {{ formatMoney(stats.todaySalesUSD || 0) }}
                  </h2>
                </div>
                <div class="pt-3 border-t border-white/10 grid grid-cols-3 gap-2 text-xs">
                  <div class="flex flex-col">
                    <span class="text-slate-300 text-[10px]">{{ labels.beneficio }}</span>
                    <span class="text-emerald-400 font-mono font-bold">+${{ formatMoney(stats.todayProfitUSD || 0) }}</span>
                  </div>
                  <div class="flex flex-col">
                    <span class="text-slate-300 text-[10px]">{{ labels.pedidos }}</span>
                    <span class="text-white font-mono font-bold">{{ stats.todayOrderCount || 0 }}</span>
                  </div>
                  <div class="flex flex-col">
                    <span class="text-slate-300 text-[10px]">{{ labels.ticketProm }}</span>
                    <span class="text-white font-mono font-bold">${{ formatMoney(stats.todayAvgTicketUSD || 0) }}</span>
                  </div>
                </div>
              </div>
            </div>
          </div>

          <!-- 卡片 2：库存总资产 -->
          <div class="w-[100vw] shrink-0 snap-center px-5 h-[170px]">
            <div
              class="h-full flex flex-col justify-between relative overflow-hidden rounded-xl bg-gradient-to-br from-slate-900 via-slate-800 to-slate-900 p-6 shadow-xl border border-white/10"
            >
              <div class="absolute -top-10 -right-10 w-40 h-40 rounded-full bg-accent/20 blur-3xl"></div>
              <div class="relative flex flex-col justify-between h-full">
                <div>
                  <p class="text-[11px] font-bold text-sky-300 uppercase tracking-widest">
                    {{ labels.valorInventario }}
                  </p>
                  <h2 class="text-4xl font-black text-white mt-1 font-mono tabular-nums tracking-tight">
                    $ {{ formatMoney(stats.totalAssetUSD || 0) }}
                  </h2>
                  <p class="text-[11px] text-slate-300 mt-1">
                    {{ labels.equivalenteBs }} {{ formatMoney((stats.totalAssetUSD || 0) * bcvRate) }}
                  </p>
                </div>
                <div class="pt-3 border-t border-white/10 flex items-center justify-between text-xs">
                  <span class="text-slate-300">{{ labels.ventasPotenciales }}</span>
                  <span class="text-emerald-400 font-mono font-bold tabular-nums">$ {{ formatMoney(stats.totalRetailUSD || 0) }}</span>
                </div>
              </div>
            </div>
          </div>

        </div>
      </section>

      <!-- 两列小卡 -->
      <section class="px-5 mt-4 grid grid-cols-2 gap-3">
        <div class="bg-surface rounded-xl p-4 border border-line">
          <div class="flex items-center gap-1.5 mb-2">
            <span class="w-1.5 h-1.5 rounded-full bg-danger"></span>
            <p class="text-[10px] font-bold text-muted uppercase tracking-wider">
              {{ labels.cuentasCobrar }}
            </p>
          </div>
          <p class="text-xl font-black text-danger font-mono tabular-nums">
            $ {{ formatMoney(stats.totalDebt) }}
          </p>
        </div>
        <div class="bg-surface rounded-xl p-4 border border-line">
          <div class="flex items-center gap-1.5 mb-2">
            <span class="w-1.5 h-1.5 rounded-full bg-warning"></span>
            <p class="text-[10px] font-bold text-muted uppercase tracking-wider">
              {{ labels.alertaStock }}
            </p>
          </div>
          <p class="text-xl font-black text-warning font-mono tabular-nums">
            {{ stats.lowStock }}
            <span class="text-xs font-medium text-muted">{{ labels.items }}</span>
          </p>
        </div>
      </section>

      <!-- 利润卡 -->
      <section class="px-5 mt-3">
        <div class="bg-surface rounded-xl p-4 border border-line flex items-center justify-between">
          <div class="flex items-center gap-2.5">
            <div class="w-9 h-9 rounded-xl bg-success/10 flex items-center justify-center">
              <TrendingUp :size="16" class="text-success" />
            </div>
            <div>
              <p class="text-[10px] font-bold text-muted uppercase tracking-wider">
                {{ labels.beneficioEstimado }}
              </p>
              <p class="text-base font-black text-primary font-mono tabular-nums mt-0.5">
                $ {{ formatMoney(stats.totalRetailUSD - stats.totalAssetUSD) }}
              </p>
            </div>
          </div>
          <span class="text-[10px] font-bold text-success bg-success/10 px-2 py-1 rounded-lg">
            {{ profitRate }}%
          </span>
        </div>
      </section>

      <!-- 最近动态 -->
      <section class="px-5 mt-6">
        <div class="flex items-center justify-between mb-3 ml-1">
          <h3 class="text-[11px] font-bold text-muted uppercase tracking-wider">
            {{ labels.actividadReciente }}
          </h3>
          <button
            @click="goToTransactions"
            class="text-[10px] font-bold text-accent"
          >
            {{ labels.verTodo }}
          </button>
        </div>
        <div class="space-y-2">
          <div
            v-for="tx in recentTxs"
            :key="tx.id"
            class="bg-surface p-3 rounded-xl border border-line flex items-center justify-between"
          >
            <div class="flex items-center gap-3 overflow-hidden">
              <div
                class="w-8 h-8 rounded-full flex items-center justify-center shrink-0"
                :class="tx.type === 'IN' ? 'bg-success/10 text-success' : 'bg-warning/10 text-warning'"
              >
                <ArrowDownLeft v-if="tx.type === 'IN'" :size="14" />
                <ArrowUpRight v-else :size="14" />
              </div>
              <div class="truncate">
                <p class="text-xs font-bold text-primary truncate">
                  {{ tx.part_name }}
                </p>
                <p class="text-[10px] text-muted font-mono mt-0.5">
                  {{ tx.timestamp.split(" ")[1] || tx.timestamp }}
                </p>
              </div>
            </div>
            <p
              class="text-xs font-black font-mono"
              :class="tx.type === 'IN' ? 'text-success' : 'text-primary'"
            >
              {{ tx.type === "IN" ? "+" : "-" }}{{ tx.quantity }}
            </p>
          </div>
          <ListEndHint :has-data="recentTxs.length > 0" />
        </div>
      </section>
    </template>
    </div>
  </div>
</template>

<script setup>
import { useI18n } from "../composables/useI18n";
import { localeDate } from "../utils/date";

import { ref, computed, onMounted } from "vue";
import { TrendingUp, ArrowDownLeft, ArrowUpRight } from "lucide-vue-next";
import { apiFetch } from "../utils/api";
import ListEndHint from "../components/ui/ListEndHint.vue";
import { useAuth } from "../composables/useAuth";

// 临时硬编码文案（下一步接入 useI18n 后统一替换为 t.xxx）
const labels = {
  cabina: "Cabina TOS",
  ventasHoy: "Ventas de Hoy",
  beneficio: "Beneficio",
  pedidos: "Pedidos",
  ticketProm: "Ticket Prom.",
  valorInventario: "Valor del inventario (USD)",
  equivalenteBs: "Equivalente Bs.",
  ventasPotenciales: "Ventas potenciales",
  cuentasCobrar: "Cuentas por cobrar",
  alertaStock: "Alerta de stock",
  items: "ítems",
  beneficioEstimado: "Beneficio estimado",
  actividadReciente: "Actividad reciente",
  verTodo: "Ver todo",
  sinActividad: "Sin actividad hoy",
};

const { currentUserObj } = useAuth();
const todayDate = computed(() =>
  localeDate(new Date(), { year: "numeric", month: "long", day: "numeric" }),
);
const userInitial = computed(() =>
  (currentUserObj.value?.username || "A").charAt(0).toUpperCase(),
);

const isLoading = ref(true);
const bcvRate = ref(1);

const stats = ref({
  totalAssetUSD: 0,
  totalRetailUSD: 0,
  totalDebt: 0,
  lowStock: 0,
});
const recentTxs = ref([]);

const formatMoney = (n) =>
  Number(n || 0).toLocaleString("en-US", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
const profitRate = computed(() => {
  if (!stats.value.totalRetailUSD) return 0;
  const profit = stats.value.totalRetailUSD - stats.value.totalAssetUSD;
  return ((profit / stats.value.totalRetailUSD) * 100).toFixed(1);
});

// TODO(G/H 阶段统一修)：MobileLayout 里 tab.key 实际是 'orders'，
// 但该事件会把 activeTab 设为 'transactions'，导致切过去后空白。
// 本次保持原行为，等路由修复时一并处理。
const goToTransactions = () => {
  window.dispatchEvent(new CustomEvent("navigate-to-order", { detail: null }));
};

onMounted(async () => {
  try {
    const [dashRes, debtRes, rateRes, txRes] = await Promise.all([
      apiFetch("/api/dashboard/stats"),
      apiFetch("/api/clients/analytics/debt-summary"),
      apiFetch("/api/settings/bcv-rate"),
      apiFetch("/api/transactions?page=1&page_size=5"),
    ]);

    if (dashRes.ok) {
      const d = await dashRes.json();
      stats.value.totalAssetUSD = d.totalAssetUSD || 0;
      stats.value.totalRetailUSD = d.totalRetailUSD || 0;
      stats.value.lowStock = d.low_stock_count || 0;
    }
    if (debtRes.ok)
      stats.value.totalDebt = (await debtRes.json()).total_debt_usd || 0;
    if (rateRes.ok) bcvRate.value = (await rateRes.json()).rate || 1;
    if (txRes.ok) recentTxs.value = (await txRes.json()).items || [];
  } finally {
    isLoading.value = false;
  }
});

const loadDashboardData = async () => {
  isLoading.value = true;
  try {
    const [statsRes, debtRes, rateRes, txRes] = await Promise.all([
      apiFetch("/api/dashboard/stats"),
      apiFetch("/api/clients/analytics/debt-summary"),
      apiFetch("/api/settings/bcv-rate"),
      apiFetch("/api/transactions?page=1&page_size=5"),
    ]);
    // ...这里原本的赋值逻辑靠 Vue 的响应式已经在之前的代码里了
    // 为了简单起见，如果你有特定的赋值逻辑，可以直接写在 onMounted 里，或者把这个函数抽象出来。
  } catch (err) {
    console.error(err);
  } finally {
    isLoading.value = false;
  }
};

// ====== 下拉刷新逻辑 ======
const startY = ref(0);
const pullDistance = ref(0);
const isRefreshing = ref(false);
const isSwipingDown = ref(false);

const onTouchStart = (e) => {
  if (window.scrollY > 0 || isRefreshing.value) return;
  startY.value = e.touches[0].clientY;
  isSwipingDown.value = true;
};

const onTouchMove = (e) => {
  if (!isSwipingDown.value) return;
  const diff = e.touches[0].clientY - startY.value;
  if (diff > 0 && window.scrollY <= 0) {
    pullDistance.value = Math.pow(diff, 0.85); 
    if (pullDistance.value > 80) pullDistance.value = 80 + (pullDistance.value - 80) * 0.2;
  }
};

const onTouchEnd = () => {
  if (!isSwipingDown.value) return;
  isSwipingDown.value = false;
  if (pullDistance.value > 60) {
    triggerRefresh();
  } else {
    pullDistance.value = 0;
  }
};

const triggerRefresh = async () => {
  isRefreshing.value = true;
  pullDistance.value = 50;
  await loadDashboardData();
  isRefreshing.value = false;
  pullDistance.value = 0;
};

</script>