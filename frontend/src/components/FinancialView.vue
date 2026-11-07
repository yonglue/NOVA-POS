<!-- src/components/FinancialView.vue -->
<template>
  <div class="space-y-6">
    <!-- 顶部标题与导出按钮 -->
    <div class="flex flex-wrap items-center justify-between gap-4">
      <PageHeader :icon="TrendingUp" :title="tExt.title" />

    


      <div class="flex items-center gap-3 flex-wrap">
        <!-- 自定义时间筛选器 -->
        <div class="relative">
          <div
            @click="isDatePickerVisible = !isDatePickerVisible"
            class="flex items-center gap-2 bg-surface border border-line-strong hover:border-blue-400 dark:hover:border-blue-500 rounded-md px-3 py-1.5 cursor-pointer shadow-sm transition-colors select-none"
          >
            <span
              class="text-sm font-bold font-mono text-accent dark:text-accent dark:text-accent"
              >{{ startDate }}</span
            >
            <span class="text-muted dark:text-muted text-xs font-bold">{{
              tExt.to
            }}</span>
            <span
              class="text-sm font-bold font-mono text-accent dark:text-accent dark:text-accent"
              >{{ endDate }}</span
            >
            <svg
              class="w-4 h-4 text-muted dark:text-muted ml-1"
              fill="none"
              stroke="currentColor"
              viewBox="0 0 24 24"
            >
              <path
                stroke-linecap="round"
                stroke-linejoin="round"
                stroke-width="2"
                d="M8 7V3m8 4V3m-9 8h10M5 21h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v12a2 2 0 002 2z"
              ></path>
            </svg>
          </div>

          <!-- 日历面板 -->
          <div
            v-if="isDatePickerVisible"
            class="absolute top-full right-0 mt-2 bg-surface border border-line-strong rounded-lg shadow-xl z-50 p-4 w-72 animate-in fade-in slide-in-from-top-2"
          >
            <div class="flex items-center justify-between mb-4">
              <button
                @click.stop="changeMonth(-1)"
                class="p-1.5 hover:bg-surface-muted hover:bg-surface-raised rounded-lg text-muted transition-colors"
              >
                <svg
                  class="w-5 h-5"
                  fill="none"
                  stroke="currentColor"
                  viewBox="0 0 24 24"
                >
                  <path
                    stroke-linecap="round"
                    stroke-linejoin="round"
                    stroke-width="2"
                    d="M15 19l-7-7 7-7"
                  ></path>
                </svg>
              </button>
              <div class="font-black text-sm text-primary font-mono">
                {{ currentYear }} {{ tExt.yearUnit }} {{ currentMonth + 1 }}
                {{ tExt.monthUnit }}
              </div>
              <button
                @click.stop="changeMonth(1)"
                class="p-1.5 hover:bg-surface-muted hover:bg-surface-raised rounded-lg text-muted transition-colors"
              >
                <svg
                  class="w-5 h-5"
                  fill="none"
                  stroke="currentColor"
                  viewBox="0 0 24 24"
                >
                  <path
                    stroke-linecap="round"
                    stroke-linejoin="round"
                    stroke-width="2"
                    d="M9 5l7 7-7 7"
                  ></path>
                </svg>
              </button>
            </div>

            <div class="grid grid-cols-7 gap-1 text-center mb-2">
              <div
                v-for="day in tExt.weekDays"
                :key="day"
                class="text-[10px] font-bold text-muted dark:text-muted"
              >
                {{ day }}
              </div>
            </div>

            <div class="grid grid-cols-7 gap-1">
              <div
                v-for="n in firstDayOfWeek"
                :key="'empty-' + n"
                class="h-8"
              ></div>
              <button
                v-for="day in daysInMonth"
                :key="day"
                @click.stop="handleDateClick(day)"
                :class="[
                  'h-8 rounded-lg text-xs font-bold transition-all flex items-center justify-center',
                  isSelected(day)
                    ? 'bg-accent text-white shadow-md'
                    : isToday(day)
                      ? 'text-accent dark:text-accent bg-accent/10 dark:bg-accent/20 /30 dark:text-accent'
                      : 'text-primary  hover:bg-surface-muted hover:bg-surface-raised',
                ]"
              >
                {{ day }}
              </button>
            </div>

            <div class="mt-3 pt-3 border-t border-line flex justify-between">
              <button
                @click.stop="setThisMonth"
                class="text-xs font-bold text-accent dark:text-accent dark:text-accent hover:underline"
              >
                {{ tExt.thisMonth }}
              </button>
              <button
                @click.stop="isDatePickerVisible = false"
                class="text-xs font-bold text-muted hover:text-primary dark:hover:text-slate-200"
              >
                {{ tExt.close }}
              </button>
            </div>
          </div>
        </div>

        <button
          @click="exportProfitReport"
          class="flex items-center gap-2 bg-emerald-600 dark:bg-emerald-700 hover:bg-emerald-700 text-white px-3 py-1.5 rounded-md text-sm font-bold shadow-sm transition-colors cursor-pointer"
        >
          {{ tExt.exportBtn }}
        </button>
      </div>
    </div>

    
    
    <!-- 🌟 日结对账卡片 (Daily Close) -->
    <div class="bg-surface rounded-xl shadow-sm border border-line overflow-hidden">
      
      <!-- 头部 -->
      <div class="px-5 py-4 border-b border-line flex flex-wrap items-center justify-between gap-4 bg-surface-raised/50">
        <div class="flex items-center gap-3">
          <div class="w-10 h-10 rounded-xl bg-emerald-500/10 flex items-center justify-center text-emerald-500">
            <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 7h6m0 10v-3m-3 3h.01M9 17h.01M9 14h.01M12 14h.01M15 11h.01M12 11h.01M9 11h.01M7 21h10a2 2 0 002-2V5a2 2 0 00-2-2H7a2 2 0 00-2 2v14a2 2 0 002 2z"></path></svg>
          </div>
          <div>
            <h2 class="font-bold text-lg text-primary">Cierre de Caja (Arqueo)</h2>
            <p class="text-xs text-muted">Calcula cuánto debería haber físicamente en la caja.</p>
          </div>
        </div>
        <div class="flex items-center gap-2">
          <input type="date" v-model="dailyCloseDate" @change="fetchDailyClose" class="bg-surface border border-line rounded-lg px-3 py-1.5 text-sm font-bold font-mono text-primary outline-none focus:border-emerald-500 transition-colors" />
          <button @click="fetchDailyClose" :disabled="isLoadingDailyClose" class="px-4 py-2 bg-emerald-500 hover:bg-emerald-600 text-white rounded-lg font-bold text-sm transition-all disabled:opacity-50 flex items-center gap-2 shadow-sm">
            <svg v-if="!isLoadingDailyClose" class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15"></path></svg>
            <div v-else class="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin"></div>
            Actualizar
          </button>
        </div>
      </div>

      <!-- 内容区 -->
      <div v-if="dailyCloseData" class="p-5 grid grid-cols-1 lg:grid-cols-4 gap-6">
        
        <!-- 左侧：汇总数据 -->
        <div class="lg:col-span-1 bg-surface-raised rounded-xl p-4 border border-line/50">
          <h3 class="text-[10px] font-bold text-muted uppercase tracking-widest mb-3">Resumen del Día</h3>
          <div class="space-y-2.5">
            <div class="flex justify-between items-center">
              <span class="text-xs text-secondary">Ventas (+)</span>
              <span class="font-mono text-sm font-bold text-emerald-500">${{ dailyCloseData.summary.total_sales_usd.toFixed(2) }}</span>
            </div>
            <div class="flex justify-between items-center">
              <span class="text-xs text-secondary">Reembolsos (-)</span>
              <span class="font-mono text-sm font-bold text-rose-500">${{ dailyCloseData.summary.total_refund_usd.toFixed(2) }}</span>
            </div>
            <div class="flex justify-between items-center">
              <span class="text-xs text-secondary">Cobros (+)</span>
              <span class="font-mono text-sm font-bold text-blue-500">${{ dailyCloseData.summary.total_repaid_usd.toFixed(2) }}</span>
            </div>
            <div class="flex justify-between items-center">
              <span class="text-xs text-secondary">Gastos (-)</span>
              <span class="font-mono text-sm font-bold text-rose-500">${{ dailyCloseData.summary.total_expenses_usd.toFixed(2) }}</span>
            </div>
            <div class="pt-3 mt-2 border-t border-line flex justify-between items-center">
              <span class="text-xs font-bold text-primary">Flujo Neto</span>
              <span class="font-mono text-base font-black text-primary">${{ dailyCloseData.summary.net_cash_flow_usd.toFixed(2) }}</span>
            </div>
          </div>
        </div>

        <!-- 右侧：理论钱箱盘点 -->
        <div class="lg:col-span-3">
          <h3 class="text-[10px] font-bold text-muted uppercase tracking-widest mb-3">Efectivo Teórico en Caja</h3>
          <div class="grid grid-cols-2 md:grid-cols-4 gap-3">
            <div class="bg-surface-raised rounded-xl p-4 border border-line/50 flex flex-col justify-center">
              <span class="text-[10px] font-bold text-secondary mb-1 flex items-center gap-1">💵 Efectivo $</span>
              <span class="font-mono text-xl font-black text-primary">${{ dailyCloseData.expected_cash_drawer.cashUsd.toFixed(2) }}</span>
            </div>
            <div class="bg-surface-raised rounded-xl p-4 border border-line/50 flex flex-col justify-center">
              <span class="text-[10px] font-bold text-secondary mb-1 flex items-center gap-1">💶 Efectivo Bs</span>
              <span class="font-mono text-xl font-black text-primary">Bs {{ dailyCloseData.expected_cash_drawer.cashBs.toFixed(2) }}</span>
            </div>
            <div class="bg-surface-raised rounded-xl p-4 border border-line/50 flex flex-col justify-center">
              <span class="text-[10px] font-bold text-secondary mb-1 flex items-center gap-1">💳 Card POS</span>
              <span class="font-mono text-xl font-black text-primary">Bs {{ dailyCloseData.expected_cash_drawer.cardPos.toFixed(2) }}</span>
            </div>
            <div class="bg-surface-raised rounded-xl p-4 border border-line/50 flex flex-col justify-center">
              <span class="text-[10px] font-bold text-secondary mb-1 flex items-center gap-1">📱 Pago Móvil</span>
              <span class="font-mono text-xl font-black text-primary">Bs {{ dailyCloseData.expected_cash_drawer.pagoMovil.toFixed(2) }}</span>
            </div>
          </div>
        </div>

      </div>
      
      <div v-else-if="isLoadingDailyClose" class="h-32 flex items-center justify-center">
        <div class="w-8 h-8 rounded-full border-2 border-emerald-500/30 border-t-emerald-500 animate-spin"></div>
      </div>
      <div v-else class="h-20 flex items-center justify-center text-muted text-sm">
        No hay datos para esta fecha.
      </div>
    </div>



    <!-- 顶部核心指标卡片 -->
    <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
      <!-- 营收 -->
      <div
        class="bg-surface p-4 rounded-xl border border-line shadow-sm space-y-2 transition-colors duration-200 hover:border-blue-400 dark:hover:border-blue-500 cursor-default"
      >
        <p class="text-xs font-bold text-muted uppercase tracking-wider">
          {{ tExt.revenue }}
        </p>
        <h3 class="text-2xl font-black text-accent dark:text-accent dark:text-accent font-mono">
          $ {{ formatNum(analytics.total_revenue_usd) }}
        </h3>
        <p class="text-xs text-muted dark:text-muted font-mono">
          Bs. {{ formatNum(analytics.total_revenue_usd * bcvRate) }}
        </p>
      </div>

      <!-- 成本 -->
      <div
        class="bg-surface/75 /75 p-5 rounded-xl border border-white/80 shadow-lg space-y-2 transition-colors duration-200 hover:border-line-strong dark:hover:border-slate-500 cursor-default"
      >
        <p class="text-xs font-bold text-muted uppercase tracking-wider">
          {{ tExt.cost }}
        </p>
        <h3 class="text-2xl font-black text-primary font-mono">
          $ {{ formatNum(analytics.total_cost_usd) }}
        </h3>
        <p class="text-xs text-muted dark:text-muted font-mono">
          Bs. {{ formatNum(analytics.total_cost_usd * bcvRate) }}
        </p>
      </div>

      <!-- 开支 -->
      <div
        class="bg-surface/75 /75 p-5 rounded-xl border border-white/80 shadow-lg space-y-2 transition-colors duration-200 hover:border-rose-200 dark:hover:border-rose-500 cursor-default"
      >
        <p class="text-xs font-bold text-muted uppercase tracking-wider">
          {{ tExt.expenses }}
        </p>
        <h3 class="text-2xl font-black text-rose-500 dark:text-rose-400 font-mono">
          $ {{ formatNum(analytics.total_expenses_usd) }}
        </h3>
        <p class="text-xs text-rose-400 dark:text-rose-500 font-mono font-bold">
          Bs. {{ formatNum(analytics.total_expenses_usd * bcvRate) }}
        </p>
      </div>

      <!-- 欠款 -->
      <div
        class="bg-amber-50/80 /20 p-5 rounded-xl border border-amber-200 /50 shadow-lg space-y-2 transition-colors duration-200 hover:border-amber-300 dark:hover:border-amber-600 cursor-default"
      >
        <p class="text-xs font-bold text-amber-600 dark:text-amber-500 uppercase tracking-wider">
          {{ tExt.debt }}
        </p>
        <h3 class="text-2xl font-black text-amber-700 font-mono">
          $ {{ formatNum(analytics.total_debt_usd) }}
        </h3>
        <p class="text-xs text-amber-600 dark:text-amber-500 font-mono font-bold">
          Bs. {{ formatNum(analytics.total_debt_usd * bcvRate) }}
        </p>
      </div>

      <!-- 净利润 -->
      <div
        class="bg-emerald-50/80 /20 p-5 rounded-xl border border-emerald-300 /50 shadow-lg space-y-2 relative overflow-hidden transition-colors duration-200 hover:border-emerald-400 dark:hover:border-emerald-600 cursor-default"
      >
        <div
          class="absolute top-0 right-0 w-16 h-16 bg-emerald-500/10 rounded-bl-full"
        ></div>
        <p class="text-xs font-bold text-emerald-600 dark:text-emerald-400 uppercase tracking-wider">
          {{ tExt.netProfit }}
        </p>
        <h3 class="text-2xl font-black text-emerald-700 dark:text-emerald-400 font-mono">
          $ {{ formatNum(analytics.net_profit_usd) }}
        </h3>
        <p class="text-xs text-emerald-600 dark:text-emerald-400 font-mono font-bold">
          Bs. {{ formatNum(analytics.net_profit_usd * bcvRate) }}
        </p>
      </div>
    </div>

    <!-- 可视化图表区域 -->
    <div class="grid grid-cols-1 lg:grid-cols-2 gap-6">
      <!-- 营收与利润趋势图 -->
      <div
        class="bg-surface/75 /75 backdrop-blur-xl rounded-xl border border-white/80 shadow-xl p-6 transition-shadow duration-300 hover:shadow-2xl"
      >
        <h3
          class="font-bold text-primary text-base mb-4 flex items-center gap-2"
        >
          <span></span> {{ tExt.chartTrendTitle }}
        </h3>
        <div ref="trendChartRef" class="w-full h-72"></div>
      </div>

      <!-- 支付渠道占比图 -->
      <div
        class="bg-surface/75 /75 backdrop-blur-xl rounded-xl border border-white/80 shadow-xl p-6 transition-shadow duration-300 hover:shadow-2xl"
      >
        <div class="flex items-center justify-between mb-4">
          <h3 class="font-bold text-primary text-base flex items-center gap-2">
            <span></span> {{ tExt.paymentBreakdown }}
          </h3>
          <span
            class="text-xs bg-accent/10 dark:bg-accent/20 dark:bg-accent/20 text-accent dark:text-accent dark:text-accent border border-blue-200/60 /30 px-3 py-1 rounded-xl font-mono font-bold shadow-2xs"
          >
            BCV: {{ bcvRate }}
          </span>
        </div>
        <div ref="pieChartRef" class="w-full h-72"></div>
      </div>
    </div>

    <!-- 每日利润对账流水 -->
    <div
      class="bg-surface rounded-xl border border-line shadow-sm overflow-hidden"
    >
      <div
        class="p-4 border-b border-line flex items-center justify-between bg-surface-raised /80"
      >
        <div>
          <h3 class="font-bold text-primary text-base">
            {{ tExt.dailyAuditTitle }}
          </h3>
          <p class="text-xs text-muted mt-0.5 font-medium">
            {{ startDate }} {{ tExt.to }} {{ endDate }} {{ tExt.auditSubtitle }}
          </p>
        </div>
      </div>

      <div class="overflow-x-auto">
        <table class="w-full text-left border-collapse min-w-[850px]">
          <thead>
            <tr
              class="bg-surface-raised border-b border-line text-xs font-bold text-muted uppercase tracking-wider"
            >
              <th class="py-2 px-3">{{ tExt.orderNo }}</th>
              <th class="py-2 px-3">{{ tExt.time }}</th>
              <th class="py-2 px-3">{{ tExt.payMethod }}</th>
              <th class="py-2 px-3">{{ tExt.revenueUsd }}</th>
              <th class="py-2 px-3">{{ tExt.revenueVes }}</th>
              <th class="py-2 px-3">{{ tExt.costUsd }}</th>
              <th class="py-2 px-3">{{ tExt.realProfit }}</th>
            </tr>
          </thead>
          <tbody
            class="divide-y divide-slate-200/60 dark:divide-slate-700/60 text-sm font-medium"
          >
            <tr
              v-for="row in paginatedAuditList"
              :key="row.id"
              class="transition-colors cursor-pointer group border-l-4 border-transparent hover:bg-surface-raised/50 align-middle"
            >
              <td
                class="py-3 px-3 font-mono font-bold text-accent dark:text-accent"
              >
                #{{ row.id }}
              </td>
              <td class="py-3 px-3 text-xs text-muted font-mono">
                {{ row.date }}
              </td>
              <td class="py-3 px-3">
                <span
                  class="bg-accent/10 dark:bg-accent/20 text-accent dark:text-accent border border-accent/20 px-2.5 py-1 rounded-lg text-xs font-bold font-mono"
                >
                  {{ getPaymentMethodLabel(row.payment_method) }}
                </span>
              </td>
              <td class="py-3 px-3 font-mono font-bold text-primary">
                $ {{ formatNum(row.revenue_usd) }}
              </td>
              <td
                class="py-3 px-3 font-mono text-secondary font-bold"
              >
                Bs. {{ formatNum(row.revenue_usd * bcvRate) }}
              </td>
              <td class="py-3 px-3 font-mono text-muted font-bold">
                $ {{ formatNum(row.cost_usd) }}
              </td>
              <td
                class="py-3 px-3 font-mono font-bold text-emerald-600 dark:text-emerald-400"
              >
                $ {{ formatNum(row.profit_usd) }}
                <span
                  class="block text-[11px] text-emerald-700/80 dark:text-emerald-500/80 font-normal"
                >
                  Bs. {{ formatNum(row.profit_usd * bcvRate) }}
                </span>
              </td>
            </tr>
            <tr v-if="dailyAuditList.length === 0">
              <td
                colspan="7"
                class="py-16 text-center text-muted dark:text-muted text-xs font-bold"
              >
                {{ tExt.noData }}
              </td>
            </tr>
          </tbody>
        </table>
      <!-- 分页器 -->
      <div class="px-6 py-4 bg-surface-raised border-t border-line flex flex-wrap items-center justify-between gap-4 text-xs">
        <span class="text-muted font-medium">
          Mostrando <strong class="text-primary">{{ paginatedAuditList.length }}</strong> de <strong class="text-primary">{{ dailyAuditList.length }}</strong> registros
        </span>
        <div class="flex items-center gap-1.5">
          <button
            @click="currentPage--"
            :disabled="currentPage === 1"
            class="px-3 py-1.5 rounded-lg border border-line bg-surface font-semibold text-secondary disabled:opacity-40 disabled:cursor-not-allowed hover:bg-surface-muted transition-colors cursor-pointer"
          >
            Anterior
          </button>
          <span class="px-3 py-1 font-mono font-bold text-primary">
            {{ currentPage }} / {{ totalPages }}
          </span>
          <button
            @click="currentPage++"
            :disabled="currentPage === totalPages"
            class="px-3 py-1.5 rounded-lg border border-line bg-surface font-semibold text-secondary disabled:opacity-40 disabled:cursor-not-allowed hover:bg-surface-muted transition-colors cursor-pointer"
          >
            Siguiente
          </button>
        </div>
      </div>

      </div>
    </div>
  </div>
</template>

<script setup>

// 🌟 日结对账状态
const dailyCloseDate = ref(new Date().toISOString().split('T')[0]);
const dailyCloseData = ref(null);
const isLoadingDailyClose = ref(false);

const fetchDailyClose = async () => {
  if (!dailyCloseDate.value) return;
  isLoadingDailyClose.value = true;
  try {
    const res = await apiFetch(`/api/reports/daily-close?date=${dailyCloseDate.value}`);
    if (res.ok) {
      dailyCloseData.value = await res.json();
    }
  } catch (e) {
    console.error("Error fetching daily close", e);
  } finally {
    isLoadingDailyClose.value = false;
  }
};

onMounted(() => {
  fetchDailyClose();
});
import * as echarts from "echarts/core";
import { BarChart, LineChart, PieChart } from "echarts/charts";
import { TitleComponent, TooltipComponent, GridComponent, LegendComponent } from "echarts/components";
import { LabelLayout, UniversalTransition } from "echarts/features";
import { CanvasRenderer } from "echarts/renderers";
echarts.use([
  BarChart, LineChart, PieChart, 
  TitleComponent, TooltipComponent, GridComponent, LegendComponent, 
  LabelLayout, UniversalTransition, CanvasRenderer
]);



import {
  TrendingUp,
  ClipboardList,
  CreditCard,
  Download,
  BarChart3,
} from "lucide-vue-next";
import PageHeader from "./ui/PageHeader.vue";

import { ref, onMounted, onUnmounted, computed, watch, nextTick } from "vue";

// 按需引入 ECharts 核心模块


import { useI18n } from "../composables/useI18n";
import { useTheme } from "../composables/useTheme"; // 引入主题
import { apiFetch } from "../utils/api";

const { t } = useI18n();
const { isDark } = useTheme(); // 获取当前主题状态


const formatNum = (val) => {
  const num = Number(val) || 0;
  return num.toLocaleString("en-US", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
};

// ... (tExt 和之前一模一样，这里为了篇幅省略，直接照搬你原来的 tExt 即可)
const tExt = computed(() => {
  return {
    title: "Centro de Ganancias",
    exportBtn: "Exportar Reporte",
    revenue: "Ingresos Totales",
    cost: "Costo Total",
    expenses: "Gastos Diarios",
    debt: "Cuentas por Cobrar",
    netProfit: "Utilidad Neta",
    paymentBreakdown: "Distribución de Pagos",
    chartTrendTitle: "Tendencia de Ingresos y Ganancias",
    dailyAuditTitle: "Auditoría Diaria de Ganancias",
    auditSubtitle: "contribución real",
    orderNo: "Nro. Orden",
    time: "Fecha",
    payMethod: "Método de Pago",
    revenueUsd: "Ingresos (USD)",
    revenueVes: "Ingresos (VES)",
    costUsd: "Costo (USD)",
    realProfit: "Ganancia Real",
    noData: "Sin transacciones en este período",
    to: "a",
    close: "Cerrar",
    thisMonth: "Este mes",
    yearUnit: "",
    monthUnit: "",
    weekDays: ["Do", "Lu", "Ma", "Mi", "Ju", "Vi", "Sá"],
    chartRevenue: "Ingresos",
    chartProfit: "Ganancia Bruta",
    chartAmount: "Monto (USD)",
    chartOther: "Otros",
    emptyData: "Sin datos",
    exportTitle: "Informe de Ganancias",
    rateLabel: "Tasa BCV Actual",
    coreMetrics: "【Indicadores Financieros】",
    dailyDetails: "【Detalle Diario de Ganancias】",
    profitUsd: "Ganancia (USD)",
    profitBs: "Ganancia (Bs.)",
  };
});

const getPaymentMethodLabel = (methodCode) => {
  if (!methodCode) return "-";
  const m = String(methodCode).toUpperCase();

  if (m.includes("CARD_POS")) return "Punto de Venta";
  if (m.includes("PAGO_MOVIL")) return "Pago Móvil";
  if (m.includes("CASH_BS")) return "Efectivo Bs.";
  if (m.includes("CASH_USD")) return "Efectivo USD";
  if (m.includes("MIXTO") || m.includes("MIX")) return "Pago Mixto";
  return methodCode;
};

const bcvRate = ref(36.5);
const analytics = ref({
  total_revenue_usd: 0,
  total_cost_usd: 0,
  total_expenses_usd: 0,
  total_debt_usd: 0,
  net_profit_usd: 0,
});

const paymentBreakdown = ref({
  cardPos: { count: 0, totalUSD: 0 },
  pagoMovil: { count: 0, totalUSD: 0 },
  cashBs: { count: 0, totalUSD: 0 },
  cashUSD: { count: 0, totalUSD: 0 },
  pagoMixto: { count: 0, totalUSD: 0 },
});

const rawOrders = ref([]);
const rawExpenses = ref([]);
const fixedDebt = ref(0);

const now = new Date();
const defaultStart = new Date(now.getFullYear(), now.getMonth(), 1)
  .toISOString()
  .split("T")[0];
const defaultEnd = now.toISOString().split("T")[0];
const startDate = ref(defaultStart);
const endDate = ref(defaultEnd);

const isDatePickerVisible = ref(false);
const currentYear = ref(now.getFullYear());
const currentMonth = ref(now.getMonth());
const selectingStartDate = ref(true);

const firstDayOfWeek = computed(() =>
  new Date(currentYear.value, currentMonth.value, 1).getDay(),
);
const daysInMonth = computed(() =>
  new Date(currentYear.value, currentMonth.value + 1, 0).getDate(),
);

const changeMonth = (offset) => {
  const newDate = new Date(currentYear.value, currentMonth.value + offset, 1);
  currentYear.value = newDate.getFullYear();
  currentMonth.value = newDate.getMonth();
};

const handleDateClick = (day) => {
  const formattedDate = `${currentYear.value}-${String(currentMonth.value + 1).padStart(2, "0")}-${String(day).padStart(2, "0")}`;

  if (selectingStartDate.value) {
    startDate.value = formattedDate;
    if (endDate.value < startDate.value) endDate.value = formattedDate;
    selectingStartDate.value = false;
  } else {
    endDate.value = formattedDate;
    selectingStartDate.value = true;
    isDatePickerVisible.value = false;
  }
};

const isSelected = (day) => {
  const d = `${currentYear.value}-${String(currentMonth.value + 1).padStart(2, "0")}-${String(day).padStart(2, "0")}`;
  return d === startDate.value || d === endDate.value;
};

const isToday = (day) => {
  const today = new Date().toISOString().split("T")[0];
  const d = `${currentYear.value}-${String(currentMonth.value + 1).padStart(2, "0")}-${String(day).padStart(2, "0")}`;
  return d === today;
};

const setThisMonth = () => {
  startDate.value = defaultStart;
  endDate.value = defaultEnd;
  selectingStartDate.value = true;
  isDatePickerVisible.value = false;
};


// === 分页逻辑 ===
const currentPage = ref(1);
const pageSize = 20;

const paginatedAuditList = computed(() => {
  const start = (currentPage.value - 1) * pageSize;
  return dailyAuditList.value.slice(start, start + pageSize);
});

const totalPages = computed(() => Math.ceil(dailyAuditList.value.length / pageSize) || 1);

// 当筛选条件变化时，自动重置回第一页
watch([startDate, endDate], () => {
  currentPage.value = 1;
});

const dailyAuditList = computed(() => {
  const filtered = rawOrders.value.filter((o) => {
    if (o.status === "REFUNDED") return false;
    const dateStr = (o.time || o.created_at || "").substring(0, 10);
    return dateStr >= startDate.value && dateStr <= endDate.value;
  });

  let cpCount = 0,
    cpSum = 0;
  let pmCount = 0,
    pmSum = 0;
  let cbCount = 0,
    cbSum = 0;
  let cuCount = 0,
    cuSum = 0;
  let mixCount = 0,
    mixSum = 0;

  let totalRev = 0;
  let totalCost = 0;

  const list = filtered.map((order) => {
    const rev = Number(order.totalUsd || 0);
    let orderCost = 0;
    if (order.items && order.items.length > 0) {
      order.items.forEach((item) => {
        orderCost += Number(item.cost_price || 0) * Number(item.quantity || 0);
      });
    }
    const profit = rev - orderCost;
    totalRev += rev;
    totalCost += orderCost;

    const method = String(order.paymentMethod || "Cash_USD").trim();
    const mUpper = method.toUpperCase();

    if (mUpper.includes("CARD_POS")) {
      cpCount++;
      cpSum += rev;
    } else if (mUpper.includes("PAGO_MOVIL")) {
      pmCount++;
      pmSum += rev;
    } else if (mUpper.includes("CASH_BS")) {
      cbCount++;
      cbSum += rev;
    } else if (mUpper.includes("CASH_USD")) {
      cuCount++;
      cuSum += rev;
    } else if (mUpper.includes("MIXTO") || mUpper.includes("MIX")) {
      mixCount++;
      mixSum += rev;
    } else {
      cuCount++;
      cuSum += rev;
    }

    return {
      id: order.orderId || order.dbId,
      date: order.time || order.created_at || "Just now",
      payment_method: method,
      revenue_usd: rev,
      cost_usd: orderCost,
      profit_usd: profit,
    };
  });

  paymentBreakdown.value = {
    cardPos: { count: cpCount, totalUSD: cpSum },
    pagoMovil: { count: pmCount, totalUSD: pmSum },
    cashBs: { count: cbCount, totalUSD: cbSum },
    cashUSD: { count: cuCount, totalUSD: cuSum },
    pagoMixto: { count: mixCount, totalUSD: mixSum },
  };

  let totalExpenses = 0;
  rawExpenses.value.forEach((e) => {
    const eDate = e.expense_date || "";
    if (eDate >= startDate.value && eDate <= endDate.value) {
      const usdVal =
        e.currency === "USD"
          ? Number(e.amount)
          : Number(e.amount) / Number(e.exchange_rate || 1);
      totalExpenses += usdVal;
    }
  });

  analytics.value = {
    total_revenue_usd: totalRev,
    total_cost_usd: totalCost,
    total_expenses_usd: totalExpenses,
    total_debt_usd: fixedDebt.value,
    net_profit_usd: totalRev - totalCost - totalExpenses,
  };

  return list;
});

const fetchFinancialData = async () => {
  try {
    const rateRes = await apiFetch("/api/settings/bcv-rate");
    if (rateRes.ok) {
      const rateData = await rateRes.json();
      bcvRate.value = rateData.rate || 36.5;
    }

    const orderRes = await apiFetch("/api/pos/orders");
    if (orderRes.ok) {
      rawOrders.value = await orderRes.json();
    }

    const expRes = await apiFetch("/api/expenses");
    if (expRes.ok) {
      rawExpenses.value = await expRes.json();
    }

    const debtRes = await apiFetch("/api/clients/analytics/debt-summary");
    if (debtRes.ok) {
      const debtData = await debtRes.json();
      fixedDebt.value = debtData.total_debt_usd || 0;
    }
  } catch (e) {
    console.error("加载财务对账数据失败:", e);
  }
};

// ==================== ECharts 图表逻辑 ====================
const trendChartRef = ref(null);
const pieChartRef = ref(null);
let trendChartInstance = null;
let pieChartInstance = null;

const renderCharts = () => {
  renderTrendChart();
  renderPieChart();
};

// 提取主题配置颜色
const getChartColors = () => {
  const isDarkMode = isDark.value;
  return {
    textColor: isDarkMode ? "#94a3b8" : "#64748b", // slate-400 : slate-500
    axisLineColor: isDarkMode ? "#334155" : "#cbd5e1", // slate-700 : slate-300
    splitLineColor: isDarkMode ? "#334155" : "#e2e8f0", // slate-700 : slate-200
    tooltipBg: isDarkMode ? "rgba(15, 23, 42, 0.9)" : "rgba(15, 23, 42, 0.9)", // 都是深色Tooltip
    pieBorderColor: isDarkMode ? "#1e293b" : "#fff", // slate-800 : white
    emptyPieColor: isDarkMode ? "#334155" : "#e2e8f0",
  };
};

const renderTrendChart = () => {
  if (!trendChartRef.value) return;
  if (!trendChartInstance) {
    trendChartInstance = echarts.init(trendChartRef.value);
  }

  const dateMap = {};
  dailyAuditList.value.forEach((o) => {
    const d = o.date.substring(0, 10);
    if (!dateMap[d]) dateMap[d] = { rev: 0, profit: 0 };
    dateMap[d].rev += Number(o.revenue_usd);
    dateMap[d].profit += Number(o.profit_usd);
  });

  const sortedDates = Object.keys(dateMap).sort().slice(-15);
  const revData = sortedDates.map((d) => dateMap[d].rev);
  const profitData = sortedDates.map((d) => dateMap[d].profit);
  const colors = getChartColors();

  const option = {
    tooltip: {
      trigger: "axis",
      confine: true,
      appendToBody: true,
      axisPointer: { type: "shadow" },
      backgroundColor: colors.tooltipBg,
      textStyle: { color: "#fff", fontSize: 12 },
      formatter: function (params) {
        if (!params || params.length === 0) return tExt.value.emptyData;
        let res = params[0].axisValue + "<br/>";
        params.forEach((item) => {
          res += `${item.marker} ${item.seriesName}: $${Number(item.value).toFixed(2)}<br/>`;
        });
        return res;
      },
    },
    legend: {
      data: [tExt.value.chartRevenue, tExt.value.chartProfit],
      bottom: 0,
      icon: "roundRect",
      textStyle: { color: colors.textColor, fontSize: 11, fontWeight: "bold" },
    },
    grid: {
      left: "3%",
      right: "4%",
      bottom: "15%",
      top: "10%",
      containLabel: true,
    },
    xAxis: {
      type: "category",
      data: sortedDates,
      axisLine: { lineStyle: { color: colors.axisLineColor } },
      axisLabel: {
        color: colors.textColor,
        fontSize: 10,
        fontFamily: "monospace",
      },
    },
    yAxis: {
      type: "value",
      name: tExt.value.chartAmount,
      nameTextStyle: { color: colors.textColor, fontSize: 10 },
      axisLabel: {
        color: colors.textColor,
        fontSize: 10,
        fontFamily: "monospace",
      },
      splitLine: {
        lineStyle: { type: "dashed", color: colors.splitLineColor },
      },
    },
    series: [
      {
        name: tExt.value.chartRevenue,
        type: "bar",
        barWidth: "30%",
        itemStyle: { color: "#3b82f6", borderRadius: [4, 4, 0, 0] },
        data: revData,
        emphasis: {
          focus: "series",
          itemStyle: { shadowBlur: 10, shadowColor: "rgba(59,130,246,0.5)" },
        },
      },
      {
        name: tExt.value.chartProfit,
        type: "line",
        smooth: true,
        symbol: "circle",
        symbolSize: 6,
        itemStyle: { color: "#10b981" },
        lineStyle: { width: 3, color: "#10b981" },
        areaStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: "rgba(16, 185, 129, 0.2)" },
            { offset: 1, color: "rgba(16, 185, 129, 0)" },
          ]),
        },
        data: profitData,
        emphasis: { focus: "series", scale: 1.5 },
      },
    ],
  };
  trendChartInstance.setOption(option);
};

const renderPieChart = () => {
  if (!pieChartRef.value) return;
  if (!pieChartInstance) {
    pieChartInstance = echarts.init(pieChartRef.value);
  }

  const pb = paymentBreakdown.value;
  const data = [
    { value: pb.cardPos.totalUSD, name: getPaymentMethodLabel("Card_POS") },
    { value: pb.pagoMovil.totalUSD, name: getPaymentMethodLabel("Pago_Movil") },
    { value: pb.cashBs.totalUSD, name: getPaymentMethodLabel("Cash_Bs") },
    { value: pb.cashUSD.totalUSD, name: getPaymentMethodLabel("Cash_USD") },
    { value: pb.pagoMixto.totalUSD, name: getPaymentMethodLabel("Pago_Mixto") },
  ].filter((item) => item.value > 0);

  if (data.length === 0) {
    data.push({ value: 1, name: tExt.value.emptyData });
  }
  const colors = getChartColors();

  const option = {
    tooltip: {
      trigger: "item",
      confine: true,
      appendToBody: true,
      backgroundColor: colors.tooltipBg,
      textStyle: { color: "#fff", fontSize: 12 },
      formatter: function (params) {
        if (params.name === tExt.value.emptyData) return tExt.value.emptyData;
        return `${params.marker} ${params.name}<br/>$${params.value.toFixed(2)} (${params.percent}%)`;
      },
    },
    legend: {
      orient: "vertical",
      right: "5%",
      top: "center",
      icon: "circle",
      textStyle: { color: colors.textColor, fontSize: 11, fontWeight: "bold" },
    },
    color:
      data.length === 1 && data[0].name === tExt.value.emptyData
        ? [colors.emptyPieColor]
        : ["#3b82f6", "#8b5cf6", "#10b981", "#f59e0b", "#6366f1"],
    series: [
      {
        name: tExt.value.paymentBreakdown,
        type: "pie",
        radius: ["40%", "70%"],
        center: ["35%", "50%"],
        avoidLabelOverlap: false,
        itemStyle: {
          borderRadius: 6,
          borderColor: colors.pieBorderColor,
          borderWidth: 2,
        },
        label: { show: false },
        labelLine: { show: false },
        data: data,
        emphasis: {
          itemStyle: {
            shadowBlur: 10,
            shadowOffsetX: 0,
            shadowColor: "rgba(0, 0, 0, 0.5)",
          },
        },
      },
    ],
  };
  pieChartInstance.setOption(option, true);
};

// 监听数据变化、语言变化和主题变化，重新渲染图表
watch(
  [dailyAuditList, isDark],
  () => {
    nextTick(() => {
      renderCharts();
    });
  },
  { deep: true },
);

const handleResize = () => {
  if (trendChartInstance) trendChartInstance.resize();
  if (pieChartInstance) pieChartInstance.resize();
};

let resizeObserver = null;

onMounted(async () => {
  

  await fetchFinancialData();

  nextTick(() => {
    renderCharts();
    if (trendChartRef.value) {
      resizeObserver = new ResizeObserver(() => {
        handleResize();
      });
      resizeObserver.observe(trendChartRef.value);
    }
  });

  window.addEventListener("click", handleClickOutside);
  window.addEventListener("resize", handleResize);
});

onUnmounted(() => {
  window.removeEventListener("click", handleClickOutside);
  window.removeEventListener("resize", handleResize);
  if (resizeObserver) resizeObserver.disconnect();
  if (trendChartInstance) trendChartInstance.dispose();
  if (pieChartInstance) pieChartInstance.dispose();
});

const handleClickOutside = (e) => {
  const picker = document.querySelector(".absolute.top-full.right-0");
  if (
    isDatePickerVisible.value &&
    picker &&
    !picker.contains(e.target) &&
    !e.target.closest(".relative")
  ) {
    isDatePickerVisible.value = false;
  }
};

// ... (exportProfitReport 保持不变，直接保留你原有的即可)
const exportProfitReport = () => {
  const ex = tExt.value;
  const bcv = bcvRate.value;

  let csvContent = "\uFEFF";
  csvContent += `${ex.exportTitle} (${startDate.value} ${ex.to} ${endDate.value})\n`;
  csvContent += `${ex.rateLabel},${bcv}\n\n`;

  csvContent += `${ex.coreMetrics}\n`;
  csvContent += `${ex.revenue},$ ${analytics.value.total_revenue_usd.toFixed(2)},Bs. ${(analytics.value.total_revenue_usd * bcv).toFixed(2)}\n`;
  csvContent += `${ex.cost},$ ${analytics.value.total_cost_usd.toFixed(2)},Bs. ${(analytics.value.total_cost_usd * bcv).toFixed(2)}\n`;
  csvContent += `${ex.expenses},$ ${analytics.value.total_expenses_usd.toFixed(2)},Bs. ${(analytics.value.total_expenses_usd * bcv).toFixed(2)}\n`;
  csvContent += `${ex.debt},$ ${analytics.value.total_debt_usd.toFixed(2)},Bs. ${(analytics.value.total_debt_usd * bcv).toFixed(2)}\n`;
  csvContent += `${ex.netProfit},$ ${analytics.value.net_profit_usd.toFixed(2)},Bs. ${(analytics.value.net_profit_usd * bcv).toFixed(2)}\n\n`;

  csvContent += `${ex.dailyDetails}\n`;
  csvContent += `${ex.orderNo},${ex.time},${ex.payMethod},${ex.revenueUsd},${ex.revenueVes},${ex.costUsd},${ex.profitUsd},${ex.profitBs}\n`;

  dailyAuditList.value.forEach((row) => {
    const safeMethod = `"${getPaymentMethodLabel(row.payment_method)}"`;
    csvContent += `${row.id},${row.date},${safeMethod},${Number(row.revenue_usd).toFixed(2)},${(Number(row.revenue_usd) * bcv).toFixed(2)},${Number(row.cost_usd).toFixed(2)},${Number(row.profit_usd).toFixed(2)},${(Number(row.profit_usd) * bcv).toFixed(2)}\n`;
  });

  const blob = new Blob([csvContent], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `Profit_${startDate.value}_to_${endDate.value}.csv`;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);
};
</script>
