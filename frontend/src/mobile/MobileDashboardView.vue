<template>
  <div class="min-h-full bg-surface-raised pb-6">
    <header class="px-5 pt-6 pb-4 flex items-center justify-between">
      <div>
        <p
          class="text-[11px] font-semibold text-muted uppercase tracking-wider"
        >
          {{ todayDate }}
        </p>
        <h1 class="text-lg font-bold text-primary mt-0.5">
          {{ "Cabina TOS" }}
        </h1>
      </div>
      <div
        class="relative overflow-hidden w-10 h-10 shrink-0 rounded-full bg-gradient-to-tr from-blue-500 to-indigo-600 flex items-center justify-center text-white font-bold text-sm shadow-sm"
      >
        {{ userInitial }}
      </div>
    </header>

    <!-- 玩法升级：骨架屏 (Skeleton) -->
    <div v-if="isLoading" class="px-5 animate-pulse">
      <!-- 顶部主卡占位 -->
      <div class="h-40 bg-slate-200 rounded-xl mt-2"></div>

      <!-- 两列小卡占位 -->
      <div class="grid grid-cols-2 gap-3 mt-4">
        <div class="h-24 bg-slate-200 rounded-xl"></div>
        <div class="h-24 bg-slate-200 rounded-xl"></div>
      </div>

      <!-- 利润卡占位 -->
      <div class="h-20 bg-slate-200 rounded-xl mt-3"></div>

      <!-- 最近动态占位 -->
      <div class="mt-6 space-y-3">
        <div class="w-24 h-4 bg-slate-200 rounded-md"></div>
        <div class="h-14 bg-slate-200 rounded-xl mt-3"></div>
        <div class="h-14 bg-slate-200 rounded-xl"></div>
        <div class="h-14 bg-slate-200 rounded-xl"></div>
      </div>
    </div>

    <template v-else>
      <section class="px-5">
        <!-- 锁死高度的滑动组件 -->
        <div
          class="flex overflow-x-auto overflow-y-hidden snap-x snap-mandatory gap-0 [&::-webkit-scrollbar]:hidden -mx-5 touch-pan-x"
          style="overscroll-behavior-x: contain; -webkit-overflow-scrolling: touch;"
        >
          <!-- 卡片 1：今日业绩主视觉 -->
          <div class="w-[100vw] shrink-0 snap-center px-5 h-[170px]">
            <div
              class="h-full flex flex-col justify-between relative overflow-hidden rounded-xl bg-gradient-to-br from-slate-900 via-slate-800 to-slate-900 p-6 shadow-xl border border-white/10"
            >
              <div class="absolute -top-10 -right-10 w-40 h-40 rounded-full bg-accent/20 blur-3xl"></div>
              
              <div class="relative flex flex-col justify-between h-full">
                <div>
                  <p class="text-[11px] font-bold text-blue-300/80 uppercase tracking-widest flex items-center gap-2">
                    <TrendingUp :size="14" /> Ventas de Hoy
                  </p>
                  <h2 class="text-4xl font-black text-white mt-1 font-mono tabular-nums tracking-tight">
                    $ {{ formatMoney(stats.todaySalesUSD || 0) }}
                  </h2>
                </div>
                
                <div class="pt-3 border-t border-white/10 grid grid-cols-3 gap-2 text-xs">
                  <div class="flex flex-col">
                    <span class="text-muted text-[10px]">Beneficio</span>
                    <span class="text-emerald-400 font-mono font-bold">+${{ formatMoney(stats.todayProfitUSD || 0) }}</span>
                  </div>
                  <div class="flex flex-col">
                    <span class="text-muted text-[10px]">Pedidos</span>
                    <span class="text-white font-mono font-bold">{{ stats.todayOrderCount || 0 }}</span>
                  </div>
                  <div class="flex flex-col">
                    <span class="text-muted text-[10px]">Ticket Prom.</span>
                    <span class="text-white font-mono font-bold">${{ formatMoney(stats.todayAvgTicketUSD || 0) }}</span>
                  </div>
                </div>
              </div>
            </div>
          </div>

          <!-- 卡片 2：库存总资产 -->
          <div class="w-[100vw] shrink-0 snap-center px-5 h-[170px]">
            <div
              class="h-full flex flex-col justify-between relative overflow-hidden rounded-xl bg-gradient-to-br from-slate-900 via-slate-800 to-slate-900 dark:from-blue-950 dark:via-slate-900 dark:to-slate-900 p-6 shadow-xl"
            >
              <div class="absolute -top-10 -right-10 w-40 h-40 rounded-full bg-accent/20 blur-3xl"></div>
              
              <div class="relative flex flex-col justify-between h-full">
                <div>
                  <p class="text-[11px] font-bold text-blue-300/80 uppercase tracking-widest">
                    {{ "Valor del inventario (USD)" }}
                  </p>
                  <h2 class="text-4xl font-black text-white mt-1 font-mono tabular-nums tracking-tight">
                    $ {{ formatMoney(stats.totalAssetUSD || 0) }}
                  </h2>
                  <p class="text-[11px] text-muted mt-1">
                    Equivalente Bs. {{ formatMoney((stats.totalAssetUSD || 0) * bcvRate) }}
                  </p>
                </div>
                <div class="pt-3 border-t border-white/10 flex items-center justify-between text-xs">
                  <span class="text-muted">{{ "Ventas potenciales" }}</span>
                  <span class="text-emerald-400 font-mono font-bold tabular-nums">$ {{ formatMoney(stats.totalRetailUSD || 0) }}</span>
                </div>
              </div>
            </div>
          </div>

          <!-- 卡片 3：近 7 天趋势 -->
          <div class="w-[100vw] shrink-0 snap-center px-5 h-[170px] relative">
            <!-- 强制指定宽高，防止在滑动容器中 ECharts 宽度为 0 -->
            <div class="absolute inset-0 w-full h-full">
              <TrendChart :dates="chartDates" :amounts="chartAmounts" class="h-full w-full" />
            </div>
          </div>
        </div>
      </section>
      <section class="px-5 mt-4 grid grid-cols-2 gap-3">
        <div class="bg-surface rounded-xl p-4 border border-line">
          <div class="flex items-center gap-1.5 mb-2">
            <span class="w-1.5 h-1.5 rounded-full bg-rose-500"></span>
            <p
              class="text-[10px] font-bold text-muted uppercase tracking-wider"
            >
              {{ "Cuentas por cobrar" }}
            </p>
          </div>
          <p class="text-xl font-black text-rose-600 dark:text-rose-400 font-mono tabular-nums">
            $ {{ formatMoney(stats.totalDebt) }}
          </p>
        </div>
        <div class="bg-surface rounded-xl p-4 border border-line">
          <div class="flex items-center gap-1.5 mb-2">
            <span class="w-1.5 h-1.5 rounded-full bg-amber-500"></span>
            <p
              class="text-[10px] font-bold text-muted uppercase tracking-wider"
            >
              {{ "Alerta de stock" }}
            </p>
          </div>
          <p class="text-xl font-black text-amber-600 dark:text-amber-500 font-mono tabular-nums">
            {{ stats.lowStock }}
            <span class="text-xs font-medium text-muted">{{ "ítems" }}</span>
          </p>
        </div>
      </section>

      <section class="px-5 mt-3">
        <div
          class="bg-surface rounded-xl p-4 border border-line flex items-center justify-between"
        >
          <div class="flex items-center gap-2.5">
            <div
              class="w-9 h-9 rounded-xl bg-emerald-50 dark:bg-emerald-950/30 dark:bg-emerald-950/30  flex items-center justify-center"
            ></div>
            <div>
              <p
                class="text-[10px] font-bold text-muted uppercase tracking-wider"
              >
                {{ "Beneficio estimado" }}
              </p>
              <p
                class="text-base font-black text-primary font-mono tabular-nums mt-0.5"
              >
                $ {{ formatMoney(stats.totalRetailUSD - stats.totalAssetUSD) }}
              </p>
            </div>
          </div>
          <span
            class="text-[10px] font-bold text-emerald-600 dark:text-emerald-400 bg-emerald-50 dark:bg-emerald-950/30 dark:bg-emerald-950/30  px-2 py-1 rounded-lg"
            >{{ profitRate }}%</span
          >
        </div>
      </section>

      <section class="px-5 mt-6">
        <div class="flex items-center justify-between mb-3 ml-1">
          <h3 class="text-[11px] font-bold text-muted uppercase tracking-wider">
            {{ "Actividad reciente" }}
          </h3>
          <button
            @click="$parent.activeTab = 'transactions'"
            class="text-[10px] font-bold text-blue-500"
          >
            {{ "Ver todo" }}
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
                :class="
                  tx.type === 'IN'
                    ? 'bg-emerald-50 dark:bg-emerald-950/30 dark:bg-emerald-950/30 text-emerald-600 dark:text-emerald-400'
                    : 'bg-amber-50 dark:bg-amber-950/30 dark:bg-amber-950/30 text-amber-600 dark:text-amber-500'
                "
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
              :class="tx.type === 'IN' ? 'text-emerald-600 dark:text-emerald-400' : 'text-primary '"
            >
              {{ tx.type === "IN" ? "+" : "-" }}{{ tx.quantity }}
            </p>
          </div>
          <div
            v-if="recentTxs.length === 0"
            class="text-center py-4 text-xs text-muted"
          >
            {{ "Sin actividad hoy" }}
          </div>
        </div>
      </section>
    </template>
  </div>
</template>

<script setup>
import { useI18n } from "../composables/useI18n";
import { localeDate } from "../utils/date";

import { ref, computed, onMounted } from "vue";
import { TrendingUp, ArrowDownLeft, ArrowUpRight } from "lucide-vue-next";
import { apiFetch } from "../utils/api";
import { useAuth } from "../composables/useAuth";
import TrendChart from "../components/TrendChart.vue";

const { currentUserObj } = useAuth();
const todayDate = computed(() =>
  localeDate(new Date(), { year: "numeric", month: "long", day: "numeric" }),
);
const userInitial = computed(() =>
  (currentUserObj.value?.username || "A").charAt(0).toUpperCase(),
);

const isLoading = ref(true);
const bcvRate = ref(1);
const chartDates = ref([]);
const chartAmounts = ref([]);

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

onMounted(async () => {
  try {
    const [dashRes, debtRes, rateRes, txRes, trendRes] = await Promise.all([
      apiFetch("/api/dashboard/stats"),
      apiFetch("/api/clients/analytics/debt-summary"),
      apiFetch("/api/settings/bcv-rate"),
      apiFetch("/api/transactions?page=1&page_size=5"),
      apiFetch("/api/reports/trend-7days"),
    ]);

    // 🌟 解析趋势图数据
    if (trendRes.ok) {
      const trendData = await trendRes.json();
      chartDates.value = trendData.map(d => d.display_date);
      chartAmounts.value = trendData.map(d => d.amount);
    }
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
</script>
