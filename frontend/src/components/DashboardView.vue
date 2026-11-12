<!-- src/components/DashboardView.vue -->
<template>
  <div class="space-y-6 max-w-[96rem] mx-auto">
    <!-- 欢迎横幅 (恢复经典的蓝紫渐变，与系统主色调完美统一) -->
    <div
      class="bg-gradient-to-r from-blue-700 to-indigo-800 dark:from-blue-900 dark:to-indigo-900 rounded-xl p-5 sm:p-6 text-white shadow-sm border flex flex-col justify-center transition-colors"
    >
      <div>
        <h1 class="text-xl sm:text-2xl md:text-3xl font-black tracking-tight">
          {{ greeting }}
        </h1>
        <p class="text-blue-100 text-xs sm:text-sm mt-1 font-medium">
          {{ $tv("Aquí está el resumen de tu negocio hoy.") }}
        </p>
      </div>
    </div>

    <!-- 核心指标卡片网格 -->
    <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 sm:gap-6">
      <!-- 卡片 1 (统一主色调底) -->
      <div
        class="bg-surface rounded-xl p-4 sm:p-5 border border-line shadow-sm hover:border-blue-400 dark:hover:border-blue-600 transition-colors duration-200 flex flex-col justify-between"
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
            $ {{ formatNumber(stats.total_inventory_usd) }}
          </div>
          <div class="text-xs text-muted font-mono mt-1">
            Bs. {{ formatNumber(stats.total_inventory_bs) }}
          </div>
        </div>
      </div>

      <!-- 卡片 2 (统一主色调底) -->
      <div
        class="bg-surface rounded-xl p-4 sm:p-5 border border-line shadow-sm hover:border-blue-400 dark:hover:border-blue-600 transition-colors duration-200 flex flex-col justify-between"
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
            $ {{ formatNumber(stats.total_sales_usd) }}
          </div>
          <div class="text-xs text-muted font-mono mt-1">
            Bs. {{ formatNumber(stats.total_sales_bs) }}
          </div>
        </div>
      </div>

      <!-- 卡片 3 (统一主色调底) -->
      <div
        class="bg-surface rounded-xl p-4 sm:p-5 border border-line shadow-sm hover:border-blue-400 dark:hover:border-blue-600 transition-colors duration-200 flex flex-col justify-between"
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
        class="bg-surface rounded-xl p-4 sm:p-5 border border-line shadow-sm hover:border-blue-400 dark:hover:border-blue-600 transition-colors duration-200 flex flex-col justify-between"
      >
        <div class="flex items-center justify-between">
          <span class="text-xs font-bold text-muted uppercase tracking-wider">{{
            t.dashboard.warningTitle
          }}</span>
          <div
            class="w-10 h-10 rounded-lg bg-rose-500/10 dark:bg-rose-950/30 text-rose-600 dark:text-rose-400 flex items-center justify-center"
          >
            <AlertTriangle :size="20" />
          </div>
        </div>
        <div class="mt-4">
          <div class="text-2xl sm:text-3xl font-black text-rose-600 dark:text-rose-400 dark:text-rose-400 font-mono">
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
      class="bg-surface rounded-xl p-4 sm:p-5 border border-line shadow-sm hover:border-blue-400 dark:hover:border-blue-600 transition-colors duration-200"
    >
      <div class="flex items-center justify-between mb-4">
        <h3 class="font-bold text-primary text-base flex items-center gap-2">
          <ClipboardList :size="18" class="text-accent dark:text-accent" />
          {{ tExt.payablesTitle }}
        </h3>
        <button
          @click="$emit('navigate', 'procurement')"
          class="text-xs font-bold text-accent dark:text-accent hover:text-accent-hover flex items-center gap-1 transition-colors cursor-pointer"
        >
          {{ tExt.viewDetails }} →
        </button>
      </div>
      <div class="grid grid-cols-2 md:grid-cols-4 gap-3">
        <div class="bg-surface border border-line rounded-lg p-3">
          <div
            class="text-[10px] font-bold text-rose-600 dark:text-rose-400 dark:text-rose-400 uppercase tracking-wider mb-1"
          >
            {{ tExt.payablesTotal }}
          </div>
          <div class="font-mono font-black text-rose-600 dark:text-rose-400 dark:text-rose-400 text-xl">
            ${{ payablesStats.total.toFixed(2) }}
          </div>
        </div>
        <div
          class="bg-surface border border-line rounded-lg p-3"
        >
          <div
            class="text-[10px] font-bold text-amber-600 dark:text-amber-500 dark:text-amber-500 uppercase tracking-wider mb-1"
          >
            {{ tExt.payablesDueSoon }}
          </div>
          <div class="font-mono font-black text-amber-600 dark:text-amber-500 dark:text-amber-500 text-xl">
            ${{ payablesStats.dueSoon.toFixed(2) }}
          </div>
        </div>
        <div class="bg-surface-raised/50 border border-line rounded-lg p-3">
          <div
            class="text-[10px] font-bold text-secondary uppercase tracking-wider mb-1"
          >
            {{ tExt.payablesOverdue }}
          </div>
          <div class="font-mono font-black text-primary text-xl">
            ${{ payablesStats.overdue.toFixed(2) }}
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
          <TrendingUp :size="18" class="text-accent dark:text-accent" />
          {{ tExt.chartTitle }}
        </h3>
        <!-- 日期选择器 -->
        <div class="w-36">
          <BaseSelect
            v-model="timeRange"
            :options="[
              { label: tExt.timeRange7, value: 7 },
              { label: tExt.timeRange30, value: 30 },
            ]"
            size="sm"
          />
        </div>
      </div>
      <div class="h-72 w-full">
        <TrendChart :dates="chartData.dates" :amounts="chartData.amounts" />
      </div>
    </div>

    <!-- 快捷业务直达面板 (统一极简灰底，悬浮显示主色调) -->
    <div
      class="bg-surface rounded-xl p-5 border border-line shadow-sm space-y-4"
    >
      <h3 class="font-bold text-primary text-base flex items-center gap-2">
        <Zap :size="18" class="text-amber-500 dark:text-amber-400" />
        {{ tExt.quickNavTitle }}
      </h3>
      <div class="grid grid-cols-2 md:grid-cols-5 gap-4">
        <!-- 快速收银 -->
        <button
          @click="$emit('navigate', 'pos')"
          class="bg-surface-raised/50 hover:bg-blue-500/10 dark:hover:bg-blue-900/20 border border-line p-4 rounded-xl font-bold text-xs flex flex-col items-center gap-3 transition-all cursor-pointer shadow-sm group"
        >
          <ShoppingCart
            :size="24"
            class="text-muted group-hover:text-accent dark:text-accent transition-colors"
          />
          <span
            class="text-primary group-hover:text-accent dark:text-accent transition-colors"
            >{{ tExt.btnPos }}</span
          >
        </button>

        <!-- 财务利润 -->
        <button
          @click="$emit('navigate', 'financial')"
          class="bg-surface-raised/50 hover:bg-blue-500/10 dark:hover:bg-blue-900/20 border border-line p-4 rounded-xl font-bold text-xs flex flex-col items-center gap-3 transition-all cursor-pointer shadow-sm group"
        >
          <TrendingUp
            :size="24"
            class="text-muted group-hover:text-accent dark:text-accent transition-colors"
          />
          <span
            class="text-primary group-hover:text-accent dark:text-accent transition-colors"
            >{{ tExt.btnFinancial }}</span
          >
        </button>

        <!-- 配件库存 -->
        <button
          @click="$emit('navigate', 'parts')"
          class="bg-surface-raised/50 hover:bg-blue-500/10 dark:hover:bg-blue-900/20 border border-line p-4 rounded-xl font-bold text-xs flex flex-col items-center gap-3 transition-all cursor-pointer shadow-sm group"
        >
          <Boxes
            :size="24"
            class="text-muted group-hover:text-accent dark:text-accent transition-colors"
          />
          <span
            class="text-primary group-hover:text-accent dark:text-accent transition-colors"
            >{{ tExt.btnParts }}</span
          >
        </button>

        <!-- 客户与账本 -->
        <button
          @click="$emit('navigate', 'clients')"
          class="bg-surface-raised/50 hover:bg-blue-500/10 dark:hover:bg-blue-900/20 border border-line p-4 rounded-xl font-bold text-xs flex flex-col items-center gap-3 transition-all cursor-pointer shadow-sm group"
        >
          <Users
            :size="24"
            class="text-muted group-hover:text-accent dark:text-accent transition-colors"
          />
          <span
            class="text-primary group-hover:text-accent dark:text-accent transition-colors"
            >{{ tExt.btnClients }}</span
          >
        </button>
      </div>
    </div>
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
import { useI18n, localize } from "../composables/useI18n";
import { useAuth } from "../composables/useAuth";
import { useNotifications } from "../composables/useNotifications";
import { apiFetch } from "../utils/api";
import TrendChart from "./TrendChart.vue";
import BaseSelect from "./ui/BaseSelect.vue";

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
      showToast(`¡Bienvenido de nuevo, ${currentAdminUser.value || 'Admin'}!`, "success");
      sessionStorage.setItem('tos_welcome_shown', 'true');
    }, 500);
  }
});


const timeRange = ref(7);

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

onMounted(loadPayables);

const chartData = computed(() => {
  const days = timeRange.value;
  const dates = [];
  const amounts = [];

  for (let i = days - 1; i >= 0; i--) {
    const d = new Date();
    d.setDate(d.getDate() - i);
    dates.push(`${d.getMonth() + 1}-${d.getDate()}`);
    if (i === 1) amounts.push(15);
    else if (i === 0) amounts.push(38);
    else amounts.push(0);
  }
  return { dates, amounts };
});

const formatNumber = (val) => {
  const num = Number(val) || 0;
  return num.toLocaleString("en-US", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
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
