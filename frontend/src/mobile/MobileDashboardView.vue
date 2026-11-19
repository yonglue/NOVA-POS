<template>
  <div 
    class="min-h-full bg-surface-raised pb-6 relative overflow-hidden"
    @touchstart.passive="onTouchStart"
    @touchmove="onTouchMove"
    @touchend="onTouchEnd"
  >
    <!-- 下拉刷新指示器 -->
    <div class="absolute top-0 inset-x-0 flex items-center justify-center z-50 pointer-events-none" :style="{ height: `${pullDistance}px`, opacity: pullDistance > 20 ? 1 : 0 }">
      <div class="flex items-center gap-2 text-muted text-xs font-bold">
        <div v-if="isRefreshing" class="w-4 h-4 rounded-full border-2 border-accent/30 border-t-accent animate-spin"></div>
        <span v-else>{{ pullDistance > 90 ? $tv('Suelta para actualizar') : $tv('Desliza para actualizar') }}</span>
      </div>
    </div>

    <!-- 内容位移包裹层 -->
    <div class="relative z-10 bg-surface-raised h-full" :style="{ transform: `translateY(${pullDistance}px)`, transition: isSwipingDown ? 'none' : 'transform 0.3s cubic-bezier(0.2, 0.8, 0.2, 1)' }">
      
      <!-- 1. 极简页头 (无日期，店名置顶，汇率在下，头像可点) -->
      <header class="px-5 pt-6 pb-4 flex flex-col gap-2">
        <div class="flex justify-between items-center">
          <h1 class="text-xl font-black text-primary leading-tight">{{ storeName }}</h1>
          <!-- 点击头像跳转 Mi Perfil -->
          <div @click="switchTab('mine')" class="w-9 h-9 rounded-full bg-gradient-to-tr from-accent to-accent-hover flex items-center justify-center text-white font-bold text-sm shadow-sm cursor-pointer active:scale-95 transition-transform">
            {{ userInitial }}
          </div>
        </div>
        <div class="flex items-center">
          <div class="inline-flex items-center gap-1.5 px-2.5 py-1 bg-surface border border-line rounded-lg shadow-sm text-[11px] font-mono text-secondary">
            BCV: <span class="font-bold text-primary">{{ formatNumber(bcvRate) }}</span>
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
                <div class="relative flex flex-col justify-between h-full">
                  <div>
                    <p class="text-[10px] font-bold text-sky-300 uppercase tracking-widest flex items-center gap-1.5">
                      <TrendingUp :size="12" /> {{ labels.ventasHoy }}
                    </p>
                    <h2 class="text-3xl font-black text-white mt-1 font-mono tabular-nums tracking-tight">
                      {{ formatMoney(stats.todaySalesUSD || 0) }}
                    </h2>
                  </div>
                  <div class="pt-2 border-t border-white/10 grid grid-cols-3 gap-2 text-xs">
                    <div class="flex flex-col">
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

        <!-- 4. 双列预警卡片 (可点击跳转) -->
        <section class="px-5 grid grid-cols-2 gap-3 mb-4">
          <div @click="switchTab('clients')" class="bg-surface p-3.5 rounded-xl border border-line shadow-sm active:scale-95 transition-transform cursor-pointer">
            <p class="text-[10px] font-bold text-muted uppercase flex items-center gap-1">
              <span class="w-1.5 h-1.5 rounded-full bg-danger"></span> {{ labels.cuentasCobrar }}
            </p>
            <p class="text-xl font-black text-danger font-mono mt-1">{{ formatMoney(debtSummary.total_debt_usd || 0) }}</p>
          </div>
          <div @click="switchTab('products')" class="bg-surface p-3.5 rounded-xl border border-line shadow-sm active:scale-95 transition-transform cursor-pointer">
            <p class="text-[10px] font-bold text-muted uppercase flex items-center gap-1">
              <span class="w-1.5 h-1.5 rounded-full bg-warning"></span> {{ labels.alertaStock }}
            </p>
            <p class="text-xl font-black text-primary font-mono mt-1">{{ stats.lowStockCount || 0 }} <span class="text-xs font-bold text-muted">{{ $tv("ítems") }}</span></p>
          </div>
        </section>

        

        

        <!-- 6. 动态流 (原生左右滑动) -->
        <section class="mb-6">
          <div class="flex items-center justify-between px-5 mb-2">
            <h2 class="text-[13px] font-black text-primary tracking-wide flex items-center gap-2">
              {{ canViewCollections && activeActivityTab !== 'pedidos' ? $tv('Cobros') : $tv('Pedidos') }}
            </h2>

          </div>

          <!-- 滑动容器 -->
          <div ref="activitySwiper" @scroll.passive="onActivityScroll" class="flex overflow-x-auto snap-x snap-mandatory gap-3 px-5 pb-2 [&::-webkit-scrollbar]:hidden touch-pan-x">
            
            <!-- 面板 1: 收款流水（无 clients:view 的岗位不显示） -->
            <div v-if="canViewCollections" class="custom-hide-scroll w-[calc(100vw-40px)] shrink-0 snap-center h-[calc(100dvh-520px)] min-h-[240px] max-h-[560px] overflow-y-auto" style="scrollbar-width: none; -ms-overflow-style: none;">
              <div v-if="recentCollections.length === 0" class="py-10 text-center text-xs text-muted">{{ $tv("Sin cobros") }}</div>
              <div v-for="item in recentCollections" :key="item.id" @click="switchTab(item.source === 'POS' ? 'transactions' : 'clients')" class="flex items-center justify-between border-b border-line/50 p-4 last:border-0 active:bg-surface-muted cursor-pointer">
                <div class="flex min-w-0 items-center gap-3">
                  <div class="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-success/10 text-success">
                    <HandCoins :size="16" />
                  </div>
                  <div class="min-w-0">
                    <p class="truncate text-xs font-bold text-primary">{{ item.client_name }}</p>
                    <p class="font-mono text-[10px] text-muted">
                      {{ (item.timestamp || '').substring(0, 16).replace('T', ' ') }}
                      <span v-if="item.payment_method"> · {{ item.payment_method }}</span>
                      <span class="ml-1 rounded bg-surface-muted px-1 py-0.5 text-[9px] font-bold text-secondary">{{ item.source === 'POS' ? 'POS' : $tv('Cobro') }}</span>
                    </p>
                    <p v-if="item.reference_no" class="truncate font-mono text-[10px] text-muted">Ref: {{ item.reference_no }}</p>
                  </div>
                </div>
                <p class="shrink-0 font-mono text-sm font-black text-success">+{{ formatMoney(item.amount_usd) }}</p>
              </div>

              <!-- 底部引导：POS 收款看 Pedidos，客户回款看 Clientes -->
              <div class="flex items-center justify-center gap-2 py-4 text-[10px] font-bold text-muted">
                <button @click="switchTab('transactions')" class="transition-colors hover:text-accent active:scale-95">{{ $tv('Pedidos') }}</button>
                <span class="text-line">·</span>
                <button @click="switchTab('clients')" class="transition-colors hover:text-accent active:scale-95">{{ $tv('Clientes') }}</button>
              </div>
            </div>

            <!-- 面板 2: 订单 -->
            <div class="custom-hide-scroll w-[calc(100vw-40px)] shrink-0 snap-center h-[calc(100dvh-520px)] min-h-[240px] max-h-[560px] overflow-y-auto" style="scrollbar-width: none; -ms-overflow-style: none;">
              <div v-if="recentOrders.length === 0" class="py-10 text-center text-xs text-muted">{{ $tv('Sin pedidos') }}</div>
              <div v-for="order in recentOrders" :key="order.orderId" @click="switchTab('orders')" class="p-4 flex items-center justify-between border-b border-line/50 last:border-0 active:bg-surface-muted cursor-pointer">
                <div class="min-w-0">
                  <p class="text-xs font-bold text-primary truncate max-w-[150px]">{{ order.clientName }}</p>
                  <p class="text-[10px] text-muted font-mono">{{ order.orderId }} · {{ (order.time || '').substring(11, 16) }}</p>
                </div>
                <p class="text-sm font-black text-accent font-mono shrink-0">{{ formatMoney(order.totalUsd) }}</p>
              </div>

              <!-- 底部引导 -->
              <div @click="switchTab('transactions')" class="py-4 flex items-center justify-center gap-1 text-[10px] font-bold text-muted hover:text-accent cursor-pointer active:scale-95 transition-all"> {{ $tv('Ver más en Pedidos') }} <ChevronRight :size="14" />
              </div>
            </div>

          </div>
        </section>

      </template>




    </div>
  </div>
</template>





<script setup>
import { formatMoney, formatNumber } from "../utils/money";
import { computed, ref, onMounted } from "vue";
import { 
  TrendingUp, ScanLine, PackagePlus, HandCoins, FileText, ChevronRight
} from "lucide-vue-next";
import { apiFetch } from "../utils/api";
import { localizeReactive } from "../composables/useI18n";
import { usePermissions } from "../composables/usePermissions";

const labels = localizeReactive({
  ventasHoy: "Ventas de Hoy", beneficio: "Beneficio", pedidos: "Pedidos", ticketProm: "Ticket Prom.",
  cuentasCobrar: "Cuentas por cobrar", alertaStock: "Alerta de stock", beneficioEstimado: "Beneficio Estimado",
  actividadReciente: "Actividad Reciente"
})


const storeName = ref("TOS ERP"); // 你可以从 API 或设置里读取
const userInitial = ref("A");
const bcvRate = ref(36.50);
const isLoading = ref(true);

const stats = ref({});
const debtSummary = ref({});
const recentOrders = ref([]);
const recentCollections = ref([]);
const { hasPermission } = usePermissions();
const canViewCollections = computed(() => hasPermission("clients:view"));
const activeActivityTab = ref(canViewCollections.value ? "cobros" : "pedidos");
const activitySwiper = ref(null);

// 监听滑动，更新顶部胶囊状态
const onActivityScroll = (e) => {
  const width = e.target.clientWidth;
  const scrollLeft = e.target.scrollLeft;
  const index = Math.round(scrollLeft / width);
  
  if (!canViewCollections.value) {
    activeActivityTab.value = 'pedidos';
    return;
  }
  activeActivityTab.value = index === 0 ? 'cobros' : 'pedidos';
};

// 切换 Tab (使用自定义事件，如果你的系统底层用不同的方式，请告诉我)
const switchTab = (tabName) => {
  window.dispatchEvent(new CustomEvent('switch-mobile-tab', { detail: tabName }));
};

const setDate = () => {
  const d = new Date();
  const months = ["ENE", "FEB", "MAR", "ABR", "MAY", "JUN", "JUL", "AGO", "SEP", "OCT", "NOV", "DIC"];
  // todayDate.value = `${d.getDate().toString().padStart(2, '0')} ${months[d.getMonth()]}, ${d.getFullYear()}`;
};


const loadDashboardData = async () => {
  isLoading.value = true;
  try {
    const [statsRes, debtRes, rateRes, collectionsRes, ordersRes, settingsRes] = await Promise.all([
      apiFetch("/api/dashboard/stats"),
      canViewCollections.value ? apiFetch("/api/clients/analytics/debt-summary") : Promise.resolve(null),
      apiFetch("/api/settings/bcv-rate"),
      canViewCollections.value ? apiFetch("/api/dashboard/collections?limit=20") : Promise.resolve(null),
      apiFetch("/api/pos/orders/paginated?page=1&page_size=20"),
      apiFetch("/api/settings"),
    ]);

    if (settingsRes.ok) {
      const s = await settingsRes.json();
      storeName.value = s.company_name || "TOS ERP";
    }
    if (statsRes.ok) stats.value = await statsRes.json();
    if (debtRes?.ok) {
      const d = await debtRes.json();
      debtSummary.value = d;
    }
    if (collectionsRes?.ok) {
      const c = await collectionsRes.json();
      recentCollections.value = c.items || [];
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
    if (pullDistance.value > 100) pullDistance.value = 100 + (pullDistance.value - 100) * 0.2;
  }
};
const onTouchEnd = () => {
  if (!isSwipingDown.value) return;
  isSwipingDown.value = false;
  if (pullDistance.value > 90) {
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

onMounted(() => {
  setDate();
  loadDashboardData();
});
</script>


<style scoped>
.custom-hide-scroll::-webkit-scrollbar {
  display: none;
}
</style>
