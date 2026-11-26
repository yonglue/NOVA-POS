<!-- src/components/FinancialView.vue -->
<template>
  <div class="w-full min-w-0 space-y-6">
    <!-- 顶部标题与导出按钮 -->
    <div class="flex flex-wrap items-end justify-between gap-4">
      <div class="min-w-0">
        <h2 class="text-lg font-black text-primary tracking-tight">{{ $tv('Indicadores del período') }}</h2>
        <p class="text-xs text-muted font-medium mt-1">{{ $tv('Ingresos, costos, gastos y resultado neto.') }}</p>
      </div>

      <div class="flex items-center gap-3 flex-wrap ml-auto">
        <!-- 统一日期区间 -->
        <BaseDateRange
          v-model:start-date="startDate"
          v-model:end-date="endDate"
          test-id="financial-date-range"
        />

        <AppButton variant="secondary" size="sm" :icon="Download" @click="exportDialogVisible = true">{{ tExt.exportBtn }}</AppButton>
      </div>
    </div>

    
    
    



    <!-- 顶部核心指标卡片 -->
    <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6 gap-4 items-stretch">
      <div class="bg-surface rounded-xl border border-line shadow-sm p-4 flex flex-col min-h-[132px] transition-colors hover:border-accent">
        <div class="flex items-start justify-between gap-2">
          <p class="text-[11px] font-bold text-muted uppercase tracking-wider">{{ tExt.revenue }}</p>
          <span class="w-9 h-9 rounded-lg bg-accent/10 text-accent flex items-center justify-center shrink-0"><TrendingUp :size="18" /></span>
        </div>
        <div class="mt-auto pt-4">
          <div class="font-mono font-black text-accent text-2xl">{{ formatMoney(analytics.total_revenue_usd) }}</div>
          <p class="text-[11px] text-muted font-mono mt-1">{{ formatBsAmount(analytics.total_revenue_usd * bcvRate) }}</p>
        </div>
      </div>

      <div class="bg-surface rounded-xl border border-line shadow-sm p-4 flex flex-col min-h-[132px] transition-colors hover:border-accent">
        <div class="flex items-start justify-between gap-2">
          <p class="text-[11px] font-bold text-muted uppercase tracking-wider">{{ tExt.cost }}</p>
          <span class="w-9 h-9 rounded-lg bg-surface-muted text-secondary flex items-center justify-center shrink-0"><Boxes :size="18" /></span>
        </div>
        <div class="mt-auto pt-4">
          <div class="font-mono font-black text-primary text-2xl">{{ formatMoney(analytics.total_cost_usd) }}</div>
          <p class="text-[11px] text-muted font-mono mt-1">{{ formatBsAmount(analytics.total_cost_usd * bcvRate) }}</p>
        </div>
      </div>

      <div class="bg-surface rounded-xl border border-line shadow-sm p-4 flex flex-col min-h-[132px] transition-colors hover:border-danger/40">
        <div class="flex items-start justify-between gap-2">
          <p class="text-[11px] font-bold text-muted uppercase tracking-wider">{{ tExt.expenses }}</p>
          <span class="w-9 h-9 rounded-lg bg-danger/10 text-danger flex items-center justify-center shrink-0"><Receipt :size="18" /></span>
        </div>
        <div class="mt-auto pt-4">
          <div data-testid="total-expenses" class="font-mono font-black text-danger text-2xl">{{ formatMoney(analytics.total_expenses_usd) }}</div>
          <p class="text-[11px] text-muted font-mono mt-1">{{ formatBsAmount(analytics.total_expenses_usd * bcvRate) }}</p>
        </div>
      </div>

      <div class="bg-surface rounded-xl border border-line shadow-sm p-4 flex flex-col min-h-[132px] transition-colors hover:border-accent/40">
        <div class="flex items-start justify-between gap-2">
          <p class="text-[11px] font-bold text-muted uppercase tracking-wider">{{ tExt.payroll }}</p>
          <span class="w-9 h-9 rounded-lg bg-accent/10 text-accent flex items-center justify-center shrink-0"><UsersRound :size="18" /></span>
        </div>
        <div class="mt-auto pt-4">
          <div data-testid="total-payroll" class="font-mono font-black text-accent text-2xl">{{ formatMoney(analytics.total_payroll_cost_usd) }}</div>
          <p class="text-[11px] text-muted font-mono mt-1">{{ formatBsAmount(analytics.total_payroll_cost_usd * bcvRate) }}</p>
        </div>
      </div>

      <div class="bg-surface rounded-xl border border-line shadow-sm p-4 flex flex-col min-h-[132px] transition-colors hover:border-warning/40">
        <div class="flex items-start justify-between gap-2">
          <p class="text-[11px] font-bold text-muted uppercase tracking-wider">{{ tExt.debt }}</p>
          <span class="w-9 h-9 rounded-lg bg-warning/10 text-warning flex items-center justify-center shrink-0"><CreditCard :size="18" /></span>
        </div>
        <div class="mt-auto pt-4">
          <div class="font-mono font-black text-warning text-2xl">{{ formatMoney(analytics.total_debt_usd) }}</div>
          <p class="text-[11px] text-muted font-mono mt-1">{{ formatBsAmount(analytics.total_debt_usd * bcvRate) }}</p>
        </div>
      </div>

      <div class="bg-surface rounded-xl border border-line shadow-sm p-4 flex flex-col min-h-[132px] transition-colors hover:border-success/40">
        <div class="flex items-start justify-between gap-2">
          <p class="text-[11px] font-bold text-muted uppercase tracking-wider">{{ tExt.netProfit }}</p>
          <span class="w-9 h-9 rounded-lg flex items-center justify-center shrink-0" :class="analytics.net_profit_usd >= 0 ? 'bg-success/10 text-success' : 'bg-danger/10 text-danger'"><Wallet :size="18" /></span>
        </div>
        <div class="mt-auto pt-4">
          <div class="font-mono font-black text-2xl" :class="analytics.net_profit_usd >= 0 ? 'text-success' : 'text-danger'">{{ formatMoney(analytics.net_profit_usd) }}</div>
          <p class="text-[11px] text-muted font-mono mt-1">{{ formatBsAmount(analytics.net_profit_usd * bcvRate) }}</p>
        </div>
      </div>
    </div>

    <!-- 可视化图表区域 -->
    <div class="grid grid-cols-1 lg:grid-cols-2 gap-6">
      <!-- 营收与利润趋势图 -->
      <div
        class="bg-surface/75 backdrop-blur-xl rounded-xl border border-line/80 shadow-xl p-6 transition-shadow duration-300 hover:shadow-2xl"
      >
        <h3
          class="font-bold text-primary text-base mb-4 flex items-center gap-2"
        >
          <span></span> {{ tExt.chartTrendTitle }}
        </h3>
        <div v-if="hasTrendData" ref="trendChartRef" class="w-full h-72"></div>
        <div v-else class="flex h-72 items-center justify-center">
          <AppEmptyState :icon="TrendingUp" :title="tExt.emptyData" />
        </div>
      </div>

      <!-- 支付渠道占比图 -->
      <div
        class="bg-surface/75 backdrop-blur-xl rounded-xl border border-line/80 shadow-xl p-6 transition-shadow duration-300 hover:shadow-2xl"
      >
        <div class="flex items-center justify-between mb-4">
          <h3 class="font-bold text-primary text-base flex items-center gap-2">
            <span></span> {{ tExt.paymentBreakdown }}
          </h3>
          <span
            class="text-xs bg-accent/10 dark:bg-accent/20 text-accent dark:text-accent border px-3 py-1 rounded-xl font-mono font-bold shadow-2xs"
          >
            BCV: {{ bcvRate }}
          </span>
        </div>
        <div v-if="hasPaymentData" ref="pieChartRef" class="w-full h-72"></div>
        <div v-if="!hasPaymentData" class="flex h-72 items-center justify-center">
          <AppEmptyState :icon="PieChartIcon" :title="tExt.emptyData" />
        </div>
      </div>
    </div>

    <!-- 每日利润对账流水 -->
    <div
      class="bg-surface rounded-xl border border-line shadow-sm overflow-hidden"
    >
      <div
        class="p-4 border-b border-line flex items-center justify-between bg-surface-raised/80"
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

      <BaseTable
        :columns="auditColumns"
        :data="paginatedAuditList"
        min-width="min-w-[850px]"
        :empty-text="tExt.noData"
        :empty-icon="ClipboardList"
      >
        <template #cell-order="{ row }">
          <span class="font-mono font-bold text-accent">#{{ row.id }}</span>
        </template>
        <template #cell-date="{ row }">
          <span class="text-xs text-muted font-mono">{{ row.date }}</span>
        </template>
        <template #cell-payment="{ row }">
          <span
            class="whitespace-nowrap bg-accent/10 text-accent border border-accent/20 px-2 py-0.5 rounded-sm text-[11px] font-bold font-mono"
          >
            {{ getPaymentMethodLabel(row.payment_method) }}
          </span>
        </template>
        <template #cell-usd="{ row }">
          <span class="font-mono font-bold text-primary">{{ formatMoney(row.revenue_usd) }}</span>
        </template>
        <template #cell-ves="{ row }">
          <span class="font-mono font-bold text-secondary">{{ formatBsAmount(row.revenue_usd * bcvRate) }}</span>
        </template>
        <template #cell-cost="{ row }">
          <span class="font-mono font-bold text-muted">{{ formatMoney(row.cost_usd) }}</span>
        </template>
        <template #cell-profit="{ row }">
          <span class="font-mono font-bold text-success">{{ formatMoney(row.profit_usd) }}</span>
          <span class="ml-1.5 text-[11px] text-success/75 font-normal">
            {{ formatBsAmount(row.profit_usd * bcvRate) }}
          </span>
        </template>
      </BaseTable>
      <!-- 分页器 -->
      <div v-if="totalPages > 1">
        <BasePagination
          :currentPage="currentPage"
          :totalPages="totalPages"
          :totalItems="dailyAuditList.length"
          :infoText="
            localizeTemplate('Mostrando {start} a {end} de {total} registros', {
              start: dailyAuditList.length ? (currentPage - 1) * pageSize + 1 : 0,
              end: Math.min(currentPage * pageSize, dailyAuditList.length),
              total: dailyAuditList.length,
            })
          "
          @change-page="currentPage = $event"
        />
      </div>
    </div>

    <ExportDialog
      :visible="exportDialogVisible"
      :default-lang="exportLang"
      default-format="xlsx"
      :allowed-formats="['xlsx', 'csv', 'pdf']"
      @cancel="exportDialogVisible = false"
      @confirm="confirmFinancialExport"
    />
  </div>
</template>

<script setup>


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
  ChevronLeft,
  ChevronRight,
  PieChart as PieChartIcon,
  Boxes,
  Wallet,
  Receipt,
  UsersRound,
} from "lucide-vue-next";
import AppButton from "./ui/AppButton.vue";
import AppEmptyState from "./ui/AppEmptyState.vue";
import PageHeader from "./ui/PageHeader.vue";

import { ref, onMounted, onUnmounted, computed, watch, nextTick } from "vue";

// 按需引入 ECharts 核心模块


import { useI18n, localize, localizeTemplate, getLanguage } from "../composables/useI18n";
import { useTheme } from "../composables/useTheme"; // 引入主题
import { useExports } from "../composables/useExports";
import { apiFetch } from "../utils/api";
import BaseTable from "./ui/BaseTable.vue";
import BasePagination from "./ui/BasePagination.vue";
import BaseDateRange from "./ui/BaseDateRange.vue";
import ExportDialog from "./ui/ExportDialog.vue";
import { formatMoney, formatNumber, formatBsAmount } from "../utils/money";

const { t } = useI18n();
const { isDark } = useTheme(); // 获取当前主题状态
const { exportFinancialReport } = useExports();

const exportDialogVisible = ref(false);
const exportLang = computed(() => getLanguage());


const auditColumns = computed(() => [
  { key: "order", label: tExt.orderNo, headerClass: "px-3", cellClass: "px-3 whitespace-nowrap" },
  { key: "date", label: tExt.time, headerClass: "px-3", cellClass: "px-3" },
  { key: "payment", label: tExt.payMethod, headerClass: "px-3", cellClass: "px-3" },
  { key: "usd", label: tExt.revenueUsd, align: "right", headerClass: "px-3", cellClass: "px-3" },
  { key: "ves", label: tExt.revenueVes, align: "right", headerClass: "px-3", cellClass: "px-3" },
  { key: "cost", label: tExt.costUsd, align: "right", headerClass: "px-3", cellClass: "px-3" },
  { key: "profit", label: tExt.realProfit, align: "right", headerClass: "px-3", cellClass: "px-3" },
]);


// ... (tExt 和之前一模一样，这里为了篇幅省略，直接照搬你原来的 tExt 即可)
const tExt = computed(() => {
  return localize({
    title: "Centro de Ganancias",
    exportBtn: "Exportar Reporte",
    revenue: "Ventas Netas",
    cost: "Costo Total",
    expenses: "Gastos Diarios",
    payroll: "Costo de Nómina",
    debt: "Cuentas por Cobrar",
    netProfit: "Utilidad Neta",
    paymentBreakdown: "Distribución de Pagos",
    chartTrendTitle: "Tendencia de Ingresos y Ganancias",
    dailyAuditTitle: "Auditoría Diaria de Ganancias",
    auditSubtitle: "contribución real",
    orderNo: "Nro. Orden",
    time: "Fecha",
    payMethod: "Método de Pago",
    revenueUsd: "Ventas netas (USD)",
    revenueVes: "Ventas netas (VES)",
    costUsd: "Costo (USD)",
    realProfit: "Ganancia Real",
    noData: "Sin transacciones en este período",
    to: "a",
    close: "Cerrar",
    thisMonth: "Este mes",
    yearUnit: "",
    monthUnit: "",
    weekDays: ["Do", "Lu", "Ma", "Mi", "Ju", "Vi", "Sá"],
    chartRevenue: "Ventas netas",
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
  });
});

const PAYMENT_LABELS = {
  es: {
    CARD_POS: "Punto de Venta",
    PAGO_MOVIL: "Pago Móvil",
    CASH_BS: "Efectivo Bs.",
    CASH_USD: "Efectivo USD",
    MIXTO: "Pago Mixto",
    TRANSFER: "Transferencia",
    ZELLE: "Zelle",
  },
  zh: {
    CARD_POS: "POS 刷卡",
    PAGO_MOVIL: "移动支付",
    CASH_BS: "玻利瓦尔现金",
    CASH_USD: "美元现金",
    MIXTO: "混合支付",
    TRANSFER: "银行转账",
    ZELLE: "Zelle",
  },
  en: {
    CARD_POS: "POS Card",
    PAGO_MOVIL: "Mobile Payment",
    CASH_BS: "Cash Bs.",
    CASH_USD: "Cash USD",
    MIXTO: "Mixed Payment",
    TRANSFER: "Bank Transfer",
    ZELLE: "Zelle",
  },
};

const getPaymentMethodLabel = (methodCode, lang = getLanguage()) => {
  if (!methodCode) return "-";
  const m = String(methodCode).toUpperCase();
  const labels = PAYMENT_LABELS[lang] || PAYMENT_LABELS.es;

  if (m.includes("CARD_POS")) return labels.CARD_POS;
  if (m.includes("PAGO_MOVIL")) return labels.PAGO_MOVIL;
  if (m.includes("CASH_BS")) return labels.CASH_BS;
  if (m.includes("CASH_USD")) return labels.CASH_USD;
  if (m.includes("MIXTO") || m.includes("MIX")) return labels.MIXTO;
  if (m.includes("ZELLE")) return labels.ZELLE;
  if (m.includes("TRANSFER")) return labels.TRANSFER;
  return methodCode;
};

const bcvRate = ref(36.5);
const analyticsFallback = ref({
  total_revenue_usd: 0,
  total_cost_usd: 0,
  total_expenses_usd: 0,
  total_payroll_cost_usd: 0,
  total_debt_usd: 0,
  net_profit_usd: 0,
});
// 财务页的权威数字来自后端 summary；请求失败时才退回本地聚合。
const serverAnalytics = ref(null);
const analytics = computed(() => serverAnalytics.value || analyticsFallback.value);

const paymentBreakdown = ref({
  cardPos: { count: 0, totalUSD: 0 },
  pagoMovil: { count: 0, totalUSD: 0 },
  cashBs: { count: 0, totalUSD: 0 },
  cashUSD: { count: 0, totalUSD: 0 },
  pagoMixto: { count: 0, totalUSD: 0 },
});

const hasPaymentData = computed(() =>
  Object.values(paymentBreakdown.value).some(
    (item) => Number(item.totalUSD) > 0,
  ),
);

const rawOrders = ref([]);
const rawExpenses = ref([]);
const rawPayrollCosts = ref([]);
const fixedDebt = ref(0);

const now = new Date();
// 用委内瑞拉时区格式化日期，和后端统计口径一致。
// toISOString() 是 UTC，当地 20:00 后会把"今天"算成明天。
const _VE_DATE = { timeZone: "America/Caracas" };
const _toVEDate = (d) => d.toLocaleDateString("en-CA", _VE_DATE);
const defaultStart = _toVEDate(new Date(now.getFullYear(), now.getMonth(), 1));
const defaultEnd = _toVEDate(now);
const startDate = ref(defaultStart);
const endDate = ref(defaultEnd);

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
  serverAnalytics.value = null;
  fetchFinancialData();
});

const hasTrendData = computed(() => dailyAuditList.value.length > 0);

const dailyAuditList = computed(() => {
  const filtered = rawOrders.value.filter((o) => {
    if (o.status !== "COMPLETED") return false;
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
    // 收入用不含税的 base；含税总额只用于收款方式分布。
    const rev = Number(order.baseAmountUsd ?? order.totalUsd ?? 0);
    const collected = Number(order.totalUsd || 0);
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
      cpSum += collected;
    } else if (mUpper.includes("PAGO_MOVIL")) {
      pmCount++;
      pmSum += collected;
    } else if (mUpper.includes("CASH_BS")) {
      cbCount++;
      cbSum += collected;
    } else if (mUpper.includes("CASH_USD")) {
      cuCount++;
      cuSum += collected;
    } else if (mUpper.includes("MIXTO") || mUpper.includes("MIX")) {
      mixCount++;
      mixSum += collected;
    } else {
      cuCount++;
      cuSum += collected;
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
  let legacyPayroll = 0;
  rawExpenses.value.forEach((e) => {
    const eDate = e.expense_date || "";
    if (eDate >= startDate.value && eDate <= endDate.value) {
      const usdVal =
        e.currency === "USD"
          ? Number(e.amount)
          : Number(e.amount) / Number(e.exchange_rate || 1);
      const coveredByPayroll = e.is_payroll_legacy && rawPayrollCosts.value.some((cost) => {
        const start = cost.period_start || "";
        const end = cost.period_end || "";
        return start && end && eDate >= start && eDate <= end;
      });
      if (e.is_payroll_legacy && !coveredByPayroll) legacyPayroll += usdVal;
      else if (!e.is_payroll_legacy) totalExpenses += usdVal;
    }
  });

  let totalPayroll = legacyPayroll;
  rawPayrollCosts.value.forEach((cost) => {
    const costDate = cost.cost_date || cost.period_end || "";
    if (costDate >= startDate.value && costDate <= endDate.value) {
      totalPayroll += Number(cost.total_cost_usd || 0);
    }
  });

  analyticsFallback.value = {
    total_revenue_usd: totalRev,
    total_cost_usd: totalCost,
    total_expenses_usd: totalExpenses,
    total_payroll_cost_usd: totalPayroll,
    total_debt_usd: fixedDebt.value,
    net_profit_usd: totalRev - totalCost - totalExpenses - totalPayroll,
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

    const payrollRes = await apiFetch(
      `/api/payroll/costs?start_date=${startDate.value}&end_date=${endDate.value}`,
    );
    if (payrollRes.ok) {
      const payload = await payrollRes.json();
      rawPayrollCosts.value = Array.isArray(payload) ? payload : [];
    } else {
      rawPayrollCosts.value = [];
    }

    const debtRes = await apiFetch("/api/clients/analytics/debt-summary");
    if (debtRes.ok) {
      const debtData = await debtRes.json();
      fixedDebt.value = debtData.total_debt_usd || 0;
    }

    // 后端 summary 是 Resumen / Finanzas / Reportes 的唯一口径来源。
    const summaryRes = await apiFetch(
      `/api/reports/center/summary?start_date=${startDate.value}&end_date=${endDate.value}&lang=${getLanguage()}`,
    );
    if (summaryRes.ok) {
      const payload = await summaryRes.json();
      const s = payload.summary || {};
      serverAnalytics.value = {
        total_revenue_usd: Number(s.revenue_net || 0),
        total_cost_usd: Number(s.cost || 0),
        total_expenses_usd: Number(s.operating_expenses ?? s.expenses ?? 0),
        total_payroll_cost_usd: Number(s.payroll || 0),
        total_debt_usd: Number(s.ar ?? fixedDebt.value ?? 0),
        net_profit_usd: Number(s.net_profit || 0),
      };
    } else {
      serverAnalytics.value = null;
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
  };
};

const renderTrendChart = () => {
  if (!hasTrendData.value) {
    if (trendChartInstance) {
      trendChartInstance.dispose();
      trendChartInstance = null;
    }
    return;
  }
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
      nameTextStyle: { color: colors.textColor, fontSize: 10, align: "left" },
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
  if (!hasPaymentData.value) {
    if (pieChartInstance) {
      pieChartInstance.dispose();
      pieChartInstance = null;
    }
    return;
  }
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
    color: ["#3b82f6", "#8b5cf6", "#10b981", "#f59e0b", "#6366f1"],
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

  window.addEventListener("resize", handleResize);
});

onUnmounted(() => {
  window.removeEventListener("resize", handleResize);
  if (resizeObserver) resizeObserver.disconnect();
  if (trendChartInstance) trendChartInstance.dispose();
  if (pieChartInstance) pieChartInstance.dispose();
});

const confirmFinancialExport = ({ lang, format }) => {
  exportDialogVisible.value = false;
  exportFinancialReport({
    lang,
    format,
    startDate: startDate.value,
    endDate: endDate.value,
  });
};
</script>
