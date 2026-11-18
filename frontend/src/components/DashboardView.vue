<!-- src/components/DashboardView.vue -->
<template>
  <div class="space-y-6 max-w-[96rem] mx-auto">
    <!-- 欢迎横幅 (恢复经典的蓝紫渐变，与系统主色调完美统一) -->
    <div
      class="bg-gradient-to-r from-accent to-accent-hover rounded-xl p-5 sm:p-6 text-white shadow-sm border flex flex-col justify-center transition-colors"
    >
      <div class="relative z-10 flex flex-col justify-center items-start px-8 py-3 md:py-4 w-full">
        <div class="space-y-1">
          <h1 class="text-2xl font-black text-white tracking-wide">{{ $tv('¡Bienvenido a TOS ERP!') }}</h1>
          <p class="text-white/90 text-sm md:text-base font-medium mt-0.5">{{ $tv('Gestión inteligente para tu negocio. Resumen del día:') }} {{ new Date().toLocaleDateString(currentLang === 'zh' ? 'zh-CN' : currentLang === 'en' ? 'en-US' : 'es-VE', { weekday: 'long', year: 'numeric', month: 'long', day: 'numeric' }) }}</p>
        </div>
        
      </div>
    </div>

    <!-- 核心指标卡片网格 -->
    <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 sm:gap-6">
      <!-- 卡片 1 (统一主色调底) -->
      <div
        class="bg-surface rounded-xl p-4 sm:p-5 border border-line shadow-sm hover:border-accent  transition-colors duration-200 flex flex-col justify-between"
      >
        <div class="flex items-center justify-between">
          <span class="text-xs font-bold text-muted uppercase tracking-wider">{{
            t.dashboard.assetTitle
          }}</span>
          <div
            class="w-10 h-10 rounded-lg bg-accent/10 dark:bg-accent/20 text-accent dark:text-accent flex items-center justify-center"
          >
            <Package :size="20" />
          </div>
        </div>
        <div class="mt-4">
          <div class="text-2xl sm:text-3xl font-black text-primary font-mono">
            {{ formatMoney(stats.total_inventory_usd) }}
          </div>
          <div class="text-xs text-muted font-mono mt-1">
            {{ formatBsAmount(stats.total_inventory_bs) }}
          </div>
        </div>
      </div>

      <!-- 卡片 2 (统一主色调底) -->
      <div
        class="bg-surface rounded-xl p-4 sm:p-5 border border-line shadow-sm hover:border-accent  transition-colors duration-200 flex flex-col justify-between"
      >
        <div class="flex items-center justify-between">
          <span class="text-xs font-bold text-muted uppercase tracking-wider">{{
            t.dashboard.salesTitle
          }}</span>
          <div
            class="w-10 h-10 rounded-lg bg-accent/10 dark:bg-accent/20 text-accent dark:text-accent flex items-center justify-center"
          >
            <TrendingUp :size="20" />
          </div>
        </div>
        <div class="mt-4">
          <div class="text-2xl sm:text-3xl font-black text-primary font-mono">
            {{ formatMoney(stats.total_sales_usd) }}
          </div>
          <div class="text-xs text-muted font-mono mt-1">
            {{ formatBsAmount(stats.total_sales_bs) }}
          </div>
        </div>
      </div>

      <!-- 卡片 3 (统一主色调底) -->
      <div
        class="bg-surface rounded-xl p-4 sm:p-5 border border-line shadow-sm hover:border-accent  transition-colors duration-200 flex flex-col justify-between"
      >
        <div class="flex items-center justify-between">
          <span class="text-xs font-bold text-muted uppercase tracking-wider">{{
            t.dashboard.skuTitle
          }}</span>
          <div
            class="w-10 h-10 rounded-lg bg-accent/10 dark:bg-accent/20 text-accent dark:text-accent flex items-center justify-center"
          >
            <Layers :size="20" />
          </div>
        </div>
        <div class="mt-4">
          <div class="text-2xl sm:text-3xl font-black text-primary font-mono">
            {{ stats.total_skus || 0 }}
            <span class="text-sm">{{ tExt.itemsUnit }}</span>
          </div>
          <div class="text-xs text-muted mt-1">
            {{ t.dashboard.skuSub }}
          </div>
        </div>
      </div>

      <!-- 卡片 4 (保留唯一需要警示的红色) -->
      <div
        class="bg-surface rounded-xl p-4 sm:p-5 border border-line shadow-sm hover:border-accent  transition-colors duration-200 flex flex-col justify-between"
      >
        <div class="flex items-center justify-between">
          <span class="text-xs font-bold text-muted uppercase tracking-wider">{{
            t.dashboard.warningTitle
          }}</span>
          <div
            class="w-10 h-10 rounded-lg bg-danger/10  text-danger  flex items-center justify-center"
          >
            <AlertTriangle :size="20" />
          </div>
        </div>
        <div class="mt-4">
          <div class="text-2xl sm:text-3xl font-black text-danger  font-mono">
            {{ stats.low_stock_count || 0 }}
            <span class="text-sm">{{ tExt.itemsUnit }}</span>
          </div>
          <div class="text-xs text-muted mt-1">
            {{ t.dashboard.warningSub }}
          </div>
        </div>
      </div>
    </div>

    <!-- 应付账款概览横幅 -->
    <div
      class="bg-surface rounded-xl p-4 sm:p-5 border border-line shadow-sm hover:border-accent  transition-colors duration-200"
    >
      <div class="flex items-center justify-between mb-4">
        <h3 class="font-bold text-primary text-base flex items-center gap-2">
          <ClipboardList :size="16" class="text-accent dark:text-accent" />
          {{ tExt.payablesTitle }}
        </h3>
        <AppButton
          variant="link"
          size="xs"
          @click="$emit('navigate', 'procurement')"
        >
          {{ tExt.viewDetails }} →
        </AppButton>
      </div>
      <div class="grid grid-cols-2 md:grid-cols-4 gap-3">
        <div class="bg-surface border border-line rounded-lg p-3">
          <div
            class="text-[10px] font-bold text-danger  uppercase tracking-wider mb-1"
          >
            {{ tExt.payablesTotal }}
          </div>
          <div class="font-mono font-black text-danger  text-xl">
            {{ formatMoney(payablesStats.total) }}
          </div>
        </div>
        <div
          class="bg-surface border border-line rounded-lg p-3"
        >
          <div
            class="text-[10px] font-bold text-warning  uppercase tracking-wider mb-1"
          >
            {{ tExt.payablesDueSoon }}
          </div>
          <div class="font-mono font-black text-warning  text-xl">
            {{ formatMoney(payablesStats.dueSoon) }}
          </div>
        </div>
        <div class="bg-surface-raised/50 border border-line rounded-lg p-3">
          <div
            class="text-[10px] font-bold text-secondary uppercase tracking-wider mb-1"
          >
            {{ tExt.payablesOverdue }}
          </div>
          <div class="font-mono font-black text-primary text-xl">
            {{ formatMoney(payablesStats.overdue) }}
          </div>
        </div>
        <div class="bg-surface-raised/50 border border-line rounded-lg p-3">
          <div
            class="text-[10px] font-bold text-secondary uppercase tracking-wider mb-1"
          >
            {{ tExt.payablesSuppliers }}
          </div>
          <div class="font-mono font-black text-primary text-xl">
            {{ payablesStats.count }}
          </div>
        </div>
      </div>
    </div>

    <!-- 动态趋势图 -->
    <div class="bg-surface rounded-xl p-5 border border-line shadow-sm">
      <div class="flex items-center justify-between mb-4">
        <h3 class="font-bold text-primary text-base flex items-center gap-2">
          <TrendingUp :size="16" class="text-accent dark:text-accent" />
          {{ tExt.chartTitle }}
        </h3>
        <!-- 日期区间 -->
        <BaseDateRange
          v-model:start-date="trendStart"
          v-model:end-date="trendEnd"
          test-id="dashboard-date-range"
          :clearable="false"
          :include-all="false"
          @change="loadTrend"
        />
      </div>
      <div class="h-72 w-full">
        <TrendChart :dates="chartData.dates" :amounts="chartData.amounts" />
      </div>
    </div>

    <!-- 快捷业务直达面板 (统一极简灰底，悬浮显示主色调) -->
    
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from "vue";
// 补全了缺失的 Boxes 图标
import {
  Package,
  TrendingUp,
  Users,
  AlertTriangle,
  Layers,
  ShoppingCart,
  Zap,
  Boxes,
  ClipboardList,
} from "lucide-vue-next";
import AppButton from "./ui/AppButton.vue";
import { useI18n, localize, localizeTemplate } from "../composables/useI18n";

const { currentLang } = useI18n();
import { useAuth } from "../composables/useAuth";
import { useNotifications } from "../composables/useNotifications";
import { apiFetch } from "../utils/api";
import { formatMoney, formatNumber, formatBsAmount } from "../utils/money";
import TrendChart from "./TrendChart.vue";
import BaseDateRange from "./ui/BaseDateRange.vue";

const { t } = useI18n();

const { currentAdminUser } = useAuth();
const { showToast } = useNotifications();

const greeting = computed(() => {
  const hour = new Date().getHours();
  let timeText = "Buenos días";
  if (hour >= 12 && hour < 19) timeText = "Buenas tardes";
  if (hour >= 19 || hour < 6) timeText = "Buenas noches";
  
  // 双重保险：先拿响应式变量，如果为空，再尝试从本地缓存拿
  let username = currentAdminUser.value;
  if (!username) {
    username = localStorage.getItem("tos_username") || "Admin";
  }
  
  return `${timeText}, ${username}`;
});

onMounted(() => {
  // 避免每次刷新都弹，用 sessionStorage 标记一下
  if (!sessionStorage.getItem('tos_welcome_shown')) {
    setTimeout(() => {
      const name = currentAdminUser.value || 'Admin';
      showToast(localizeTemplate('¡Bienvenido de nuevo, {name}!', { name }), "success");
      sessionStorage.setItem('tos_welcome_shown', 'true');
    }, 500);
  }
});


const _todayVE = () => new Date().toLocaleDateString("en-CA", { timeZone: "America/Caracas" });
const _addDays = (iso, delta) => {
  const d = new Date(`${iso}T12:00:00Z`);
  d.setUTCDate(d.getUTCDate() + delta);
  return d.toISOString().slice(0, 10);
};
const trendStart = ref(_addDays(_todayVE(), -6));
const trendEnd = ref(_todayVE());
const chartData = ref({ dates: [], amounts: [] });
const trendLoading = ref(false);

// === 应付账款概览 ===
const payablesStats = ref({ total: 0, dueSoon: 0, overdue: 0, count: 0 });
const payablesLoading = ref(false);

const loadPayables = async () => {
  payablesLoading.value = true;
  try {
    const res = await apiFetch("/api/suppliers/aging-report");
    if (res && res.ok) {
      const arr = await res.json();
      if (Array.isArray(arr)) {
        let total = 0,
          dueSoon = 0,
          overdue = 0,
          count = 0;
        for (const sup of arr) {
          total += sup.total_debt || 0;
          dueSoon += sup.current_due || 0;
          overdue += sup.total_overdue || 0;
          count += 1;
        }
        payablesStats.value = {
          total: Math.round(total * 100) / 100,
          dueSoon: Math.round(dueSoon * 100) / 100,
          overdue: Math.round(overdue * 100) / 100,
          count,
        };
      }
    }
  } catch (e) {
    // 静默失败
  } finally {
    payablesLoading.value = false;
  }
};

onMounted(() => {
  loadPayables();
  loadTrend();
});

const loadTrend = async () => {
  trendLoading.value = true;
  try {
    const params = new URLSearchParams();
    if (trendStart.value) params.set("start_date", trendStart.value);
    if (trendEnd.value) params.set("end_date", trendEnd.value);
    const res = await apiFetch(`/api/reports/trend-7days?${params.toString()}`);
    if (res.ok) {
      const rows = await res.json();
      chartData.value = {
        dates: rows.map((r) => r.display_date),
        amounts: rows.map((r) => Number(r.amount || 0)),
      };
    }
  } catch (e) {
    console.error("加载销售趋势失败:", e);
  } finally {
    trendLoading.value = false;
  }
};

const tExt = computed(() => {
  return localize({
    itemsUnit: "ítems",
    chartTitle: "Tendencia de Ventas",
    timeRange7: "Últimos 7 días",
    timeRange30: "Últimos 30 días",

    quickNavTitle: "Navegación Rápida",
    btnPos: "Caja",
    btnFinancial: "Finanzas",
    btnParts: "Inventario",
    btnClients: "Clientes",
    payablesTitle: "Resumen de Cuentas por Pagar",
    payablesTotal: "Total a Pagar",
    payablesDueSoon: "No Vencido",
    payablesOverdue: "Vencido",
    payablesSuppliers: "Proveedores",
    viewDetails: "Ver Detalles",
  });
});

defineProps({
  stats: {
    type: Object,
    default: () => ({
      total_inventory_usd: 0,
      total_inventory_bs: 0,
      total_sales_usd: 0,
      total_sales_bs: 0,
      total_skus: 0,
      low_stock_count: 0,
    }),
  },
  bcvRate: {
    type: Number,
    default: 36.5,
  },
});

defineEmits(["navigate"]);
</script>
