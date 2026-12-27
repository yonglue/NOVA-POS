<!-- src/components/FinancialView.vue -->
<template>
  <div class="w-full min-w-0 space-y-5">
    <!-- 顶部标题与导出按钮 -->
    <div class="flex flex-wrap items-end justify-between gap-4">
      <div class="min-w-0">
        <h2 class="erp-section-title">{{ $tv('Indicadores del período') }}</h2>
        <p class="text-xs text-muted font-medium mt-1">{{ $tv('Ingresos, costos, gastos y resultado neto.') }}</p>
      </div>

      <div class="flex items-center gap-3 flex-wrap ml-auto">
        <span
          v-if="isLoading"
          data-testid="financial-loading"
          class="inline-flex items-center gap-1.5 text-[11px] font-medium text-muted"
        >
          <span class="h-1.5 w-1.5 animate-pulse rounded-full bg-accent"></span>
          {{ $tv('Cargando...') }}
        </span>
        <!-- 统一日期区间 -->
        <BaseDateRange
          v-model:start-date="startDate"
          v-model:end-date="endDate"
          test-id="financial-date-range"
        />

        <AppButton variant="secondary" size="sm" :icon="Download" @click="exportDialogVisible = true">{{ tExt.exportBtn }}</AppButton>
      </div>
    </div>

    
    
    



    <div v-if="costIncomplete" data-testid="cost-incomplete-banner" class="flex items-start gap-2 rounded-xl border border-warning/30 bg-warning/5 px-4 py-2.5 text-[11px] leading-relaxed text-warning">
      <span>{{ tExt.costNotEntered }}</span>
    </div>

    <!-- 顶部核心指标卡片 -->
    <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6 gap-4 items-stretch">
      <div class="bg-surface rounded-xl border border-line shadow-sm p-4 flex flex-col min-h-[132px] transition-colors hover:border-accent">
        <div class="flex items-start justify-between gap-2">
          <p class="erp-label">{{ tExt.revenue }}</p>
          <span class="w-9 h-9 rounded-lg bg-accent/10 text-accent flex items-center justify-center shrink-0"><TrendingUp :size="18" /></span>
        </div>
        <div class="mt-auto pt-4">
          <div data-testid="total-revenue" class="erp-kpi font-mono tabular-nums text-accent">{{ formatMoney(analytics.total_revenue_usd) }}</div>
          <p class="text-[11px] text-muted font-mono tabular-nums mt-1">{{ formatBsAmount(analytics.total_revenue_usd * bcvRate) }} <span class="text-[10px] text-muted/70">· BCV</span></p>
        </div>
      </div>

      <div class="bg-surface rounded-xl border border-line shadow-sm p-4 flex flex-col min-h-[132px] transition-colors hover:border-accent">
        <div class="flex items-start justify-between gap-2">
          <p class="erp-label">{{ tExt.cost }}</p>
          <span class="w-9 h-9 rounded-lg bg-surface-muted text-secondary flex items-center justify-center shrink-0"><Boxes :size="18" /></span>
        </div>
        <div class="mt-auto pt-4">
          <div data-testid="total-cost" class="erp-kpi font-mono tabular-nums text-primary">{{ formatMoney(analytics.total_cost_usd) }}</div>
          <p class="text-[11px] text-muted font-mono tabular-nums mt-1">{{ formatBsAmount(analytics.total_cost_usd * bcvRate) }} <span class="text-[10px] text-muted/70">· BCV</span></p>
        </div>
      </div>

      <div class="bg-surface rounded-xl border border-line shadow-sm p-4 flex flex-col min-h-[132px] transition-colors hover:border-danger/40">
        <div class="flex items-start justify-between gap-2">
          <p class="erp-label">{{ tExt.expenses }}</p>
          <span class="w-9 h-9 rounded-lg bg-danger/10 text-danger flex items-center justify-center shrink-0"><Receipt :size="18" /></span>
        </div>
        <div class="mt-auto pt-4">
          <div data-testid="total-expenses" class="erp-kpi font-mono tabular-nums text-danger">{{ formatMoney(analytics.total_expenses_usd) }}</div>
          <p class="text-[11px] text-muted font-mono tabular-nums mt-1">{{ formatBsAmount(analytics.total_expenses_usd * bcvRate) }} <span class="text-[10px] text-muted/70">· BCV</span></p>
        </div>
      </div>

      <div class="bg-surface rounded-xl border border-line shadow-sm p-4 flex flex-col min-h-[132px] transition-colors hover:border-accent/40">
        <div class="flex items-start justify-between gap-2">
          <p class="erp-label">{{ tExt.payroll }}</p>
          <span class="w-9 h-9 rounded-lg bg-accent/10 text-accent flex items-center justify-center shrink-0"><UsersRound :size="18" /></span>
        </div>
        <div class="mt-auto pt-4">
          <div data-testid="total-payroll" class="erp-kpi font-mono tabular-nums text-accent">{{ formatMoney(analytics.total_payroll_cost_usd) }}</div>
          <p class="text-[11px] text-muted font-mono tabular-nums mt-1">{{ formatBsAmount(analytics.total_payroll_cost_usd * bcvRate) }} <span class="text-[10px] text-muted/70">· BCV</span></p>
        </div>
      </div>

      <div class="bg-surface rounded-xl border border-line shadow-sm p-4 flex flex-col min-h-[132px] transition-colors hover:border-warning/40">
        <div class="flex items-start justify-between gap-2">
          <p class="erp-label">{{ tExt.debt }}</p>
          <span class="w-9 h-9 rounded-lg bg-warning/10 text-warning flex items-center justify-center shrink-0"><CreditCard :size="18" /></span>
        </div>
        <div class="mt-auto pt-4">
          <div data-testid="total-debt" class="erp-kpi font-mono tabular-nums text-warning">{{ canReadDebt ? formatMoney(analytics.total_debt_usd) : '—' }}</div>
          <p v-if="canReadDebt" class="text-[11px] text-muted font-mono tabular-nums mt-1">{{ formatBsAmount(analytics.total_debt_usd * bcvRate) }} <span class="text-[10px] text-muted/70">· BCV</span></p>
          <p v-else class="text-[11px] text-muted font-mono mt-1">{{ tExt.debtNoPerm }}</p>
        </div>
      </div>

      <div class="bg-surface rounded-xl border border-line shadow-sm p-4 flex flex-col min-h-[132px] transition-colors hover:border-success/40">
        <div class="flex items-start justify-between gap-2">
          <p class="erp-label">{{ tExt.netProfit }}</p>
          <span class="w-9 h-9 rounded-lg flex items-center justify-center shrink-0" :class="netProfitBg"><Wallet :size="18" /></span>
        </div>
        <div class="mt-auto pt-4">
          <div data-testid="total-net-profit" class="erp-kpi font-mono tabular-nums" :class="netProfitTone">{{ netProfitDisplay }}</div>
          <p v-if="analytics.net_profit_usd != null" class="text-[11px] text-muted font-mono mt-1">{{ formatBsAmount(analytics.net_profit_usd * bcvRate) }} <span class="text-[10px] text-muted/70">· BCV</span></p>
          <p v-else class="text-[11px] text-muted mt-1">N/D</p>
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
          class="erp-card-title mb-4 flex items-center gap-2"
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
        data-testid="payment-breakdown"
        class="bg-surface/75 backdrop-blur-xl rounded-xl border border-line/80 shadow-xl p-6 transition-shadow duration-300 hover:shadow-2xl"
      >
        <div class="flex items-center justify-between mb-4">
          <h3 class="erp-card-title flex items-center gap-2">
            <span></span> {{ tExt.paymentBreakdown }}
          </h3>
        </div>
        <div v-if="hasPaymentData" ref="pieChartRef" class="w-full h-72"></div>
        <div v-if="!hasPaymentData" class="flex h-72 items-center justify-center">
          <AppEmptyState :icon="PieChartIcon" :title="tExt.emptyData" />
        </div>
      </div>
    </div>

    <!-- 每日利润对账流水 -->
    <div
      data-testid="daily-audit"
      class="bg-surface rounded-xl border border-line shadow-sm overflow-hidden"
    >
      <div
        class="p-4 border-b border-line flex items-center justify-between bg-surface-raised/80"
      >
        <div>
          <h3 class="erp-card-title">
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
        <template #cell-date="{ row }">
          <span class="text-xs text-muted font-mono">{{ row.date }}</span>
        </template>
        <template #cell-orders="{ row }">
          <span class="font-mono tabular-nums font-bold text-accent">{{ formatNumber(row.orders, 0) }}</span>
        </template>
        <template #cell-usd="{ row }">
          <span class="font-mono tabular-nums font-bold text-primary">{{ formatMoney(row.revenue_usd) }}</span>
        </template>
        <template #cell-ves="{ row }">
          <span class="font-mono font-bold text-secondary">{{ formatBsAmount(row.revenue_usd * bcvRate) }}</span>
        </template>
        <template #cell-cost="{ row }">
          <span class="font-mono tabular-nums font-bold text-muted">{{ formatMoney(row.cost_usd) }}</span>
        </template>
        <template #cell-profit="{ row }">
          <template v-if="row.profit_usd == null">
            <span class="font-mono font-bold text-muted">N/D</span>
          </template>
          <template v-else>
            <span class="font-mono tabular-nums font-bold text-success">{{ formatMoney(row.profit_usd) }}</span>
            <span class="ml-1.5 text-[11px] text-success/75 font-normal">
              {{ formatBsAmount(row.profit_usd * bcvRate) }}
            </span>
          </template>
        </template>
        <template #cell-margin="{ row }">
          <span class="font-mono font-bold text-primary">{{ row.margin == null ? 'N/D' : row.margin.toFixed(1) + '%' }}</span>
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
import { CanvasRenderer } from "echarts/renderers";
echarts.use([
  BarChart, LineChart, PieChart, 
  TitleComponent, TooltipComponent, GridComponent, LegendComponent, 
  CanvasRenderer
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
import { keepPreviousData, useQuery } from "@tanstack/vue-query";

// 按需引入 ECharts 核心模块


import { useI18n, localize, localizeTemplate, getLanguage } from "../composables/useI18n";
import { usePagedList } from "../composables/usePagedList";
import { useTheme } from "../composables/useTheme"; // 引入主题
import { useExports } from "../composables/useExports";
import { usePermissions } from "../composables/usePermissions";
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
    debtNoPerm: "Se requiere permiso de clientes",
    netProfit: "Utilidad Neta",
    costNotEntered: "Costo no ingresado: la ganancia se muestra N/D hasta registrar el costo.",
    paymentBreakdown: "Distribución de Pagos",
    chartTrendTitle: "Tendencia de Ingresos y Ganancias",
    dailyAuditTitle: "Resumen Diario de Ganancias",
    date: "Fecha",
    orders: "Pedidos",
    margin: "Margen %",
    auditSubtitle: "desglose diario",
    orderNo: "Nro. Orden",
    time: "Fecha",
    payMethod: "Método de Pago",
    revenueUsd: "Ventas netas (USD)",
    revenueVes: "Ventas netas (VES)",
    costUsd: "Costo (USD)",
    realProfit: "Ganancia Bruta",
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
    profitBs: "Ganancia (Bs)",
  });
});

const auditColumns = computed(() => [
  { key: "date", label: tExt.value.date, headerClass: "px-3", cellClass: "px-3 whitespace-nowrap" },
  { key: "orders", label: tExt.value.orders, align: "right", headerClass: "px-3", cellClass: "px-3" },
  { key: "usd", label: tExt.value.revenueUsd, align: "right", headerClass: "px-3", cellClass: "px-3" },
  { key: "ves", label: tExt.value.revenueVes, align: "right", headerClass: "px-3", cellClass: "px-3" },
  { key: "cost", label: tExt.value.costUsd, align: "right", headerClass: "px-3", cellClass: "px-3" },
  { key: "profit", label: tExt.value.realProfit, align: "right", headerClass: "px-3", cellClass: "px-3" },
  { key: "margin", label: tExt.value.margin, align: "right", headerClass: "px-3", cellClass: "px-3" },
]);

const PAYMENT_LABELS = {
  es: {
    CARD_POS: "Punto de Venta",
    PAGO_MOVIL: "Pago Móvil",
    CASH_BS: "Efectivo Bs.",
    CASH_USD: "Efectivo USD",
    MIXTO: "Pago Mixto",
    TRANSFER: "Transferencia",
    ZELLE: "Zelle",
    USDT: "USDT",
    FIADO: "Fiado",
  },
  zh: {
    CARD_POS: "POS 刷卡",
    PAGO_MOVIL: "移动支付",
    CASH_BS: "玻利瓦尔现金",
    CASH_USD: "美元现金",
    MIXTO: "混合支付",
    TRANSFER: "银行转账",
    ZELLE: "Zelle",
    USDT: "USDT",
    FIADO: "Fiado",
  },
  en: {
    CARD_POS: "POS Card",
    PAGO_MOVIL: "Mobile Payment",
    CASH_BS: "Cash Bs.",
    CASH_USD: "Cash USD",
    MIXTO: "Mixed Payment",
    TRANSFER: "Bank Transfer",
    ZELLE: "Zelle",
    USDT: "USDT",
    FIADO: "Fiado",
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
  if (m.includes("USDT")) return labels.USDT;
  if (m.includes("FIADO")) return labels.FIADO;
  if (m.includes("TRANSFER")) return labels.TRANSFER;
  return methodCode;
};

const { hasPermission } = usePermissions();
// 欠款汇总接口要 clients:view；没有就不请求，卡片显「—」。
const canReadDebt = computed(() => hasPermission("clients:view"));
const analytics = computed(() => serverAnalytics.value || analyticsFallback.value);
const costIncomplete = computed(
  () => analytics.value.cost_incomplete === true || Number(analytics.value.cost_missing_count || 0) > 0,
);
const netProfitDisplay = computed(() =>
  analytics.value.net_profit_usd == null ? "N/D" : formatMoney(analytics.value.net_profit_usd),
);
const netProfitTone = computed(() =>
  analytics.value.net_profit_usd == null
    ? "text-muted"
    : analytics.value.net_profit_usd >= 0
      ? "text-success"
      : "text-danger",
);
const netProfitBg = computed(() =>
  analytics.value.net_profit_usd == null
    ? "bg-surface-muted text-muted"
    : analytics.value.net_profit_usd >= 0
      ? "bg-success/10 text-success"
      : "bg-danger/10 text-danger",
);

const now = new Date();
// 用委内瑞拉时区格式化日期，和后端统计口径一致。
// toISOString() 是 UTC，当地 20:00 后会把"今天"算成明天。
const _VE_DATE = { timeZone: "America/Caracas" };
const _toVEDate = (d) => d.toLocaleDateString("en-CA", _VE_DATE);
const defaultStart = _toVEDate(new Date(now.getFullYear(), now.getMonth(), 1));
const defaultEnd = _toVEDate(now);
const startDate = ref(defaultStart);
const endDate = ref(defaultEnd);

// 并行查询：6 个原本串行的请求改为独立 useQuery，切换日期自动丢弃过期响应并命中缓存。
const bcvRateQuery = useQuery({
  queryKey: ["settings", "bcv-rate"],
  queryFn: async () => {
    const res = await apiFetch("/api/settings/bcv-rate");
    if (!res.ok) return 0;
    const rateData = await res.json();
    return rateData.rate || 0;
  },
});

const dailyQuery = useQuery({
  queryKey: computed(() => ["financial", "daily", startDate.value, endDate.value]),
  placeholderData: keepPreviousData,
  queryFn: async () => {
    const res = await apiFetch(
      `/api/reports/center/financial-daily?start_date=${startDate.value}&end_date=${endDate.value}`,
    );
    if (!res.ok) return { days: [], payments: [] };
    const payload = await res.json();
    return {
      days: Array.isArray(payload.days) ? payload.days : [],
      payments: Array.isArray(payload.payments) ? payload.payments : [],
    };
  },
});

const expensesQuery = useQuery({
  queryKey: computed(() => ["financial", "expenses", startDate.value, endDate.value]),
  placeholderData: keepPreviousData,
  queryFn: async () => {
    // 兜底聚合必须按当前区间取全量；接口单页最多 500 条，逐页拉取避免少算。
    const allExpenses = [];
    let expenseOffset = 0;
    const expensePageSize = 500;
    while (true) {
      const expRes = await apiFetch(
        `/api/expenses?start_date=${startDate.value}&end_date=${endDate.value}` +
        `&limit=${expensePageSize}&offset=${expenseOffset}`,
      );
      if (!expRes.ok) break;
      const page = await expRes.json();
      const rows = Array.isArray(page) ? page : [];
      allExpenses.push(...rows);
      if (rows.length < expensePageSize) break;
      expenseOffset += expensePageSize;
    }
    return allExpenses;
  },
});

const payrollQuery = useQuery({
  queryKey: computed(() => ["financial", "payroll-costs", startDate.value, endDate.value]),
  placeholderData: keepPreviousData,
  queryFn: async () => {
    const res = await apiFetch(
      `/api/payroll/costs?start_date=${startDate.value}&end_date=${endDate.value}`,
    );
    if (!res.ok) return [];
    const payload = await res.json();
    return Array.isArray(payload) ? payload : [];
  },
});

// 欠款汇总要 clients:view；只有 financial:view 的会计不该因此吃 403 红字。
const debtQuery = useQuery({
  queryKey: ["clients", "debt-summary"],
  enabled: canReadDebt,
  queryFn: async () => {
    const res = await apiFetch("/api/clients/analytics/debt-summary");
    if (!res.ok) return 0;
    const debtData = await res.json();
    return debtData.total_debt_usd || 0;
  },
});

// 后端 summary 是 Resumen / Finanzas / Reportes 的唯一口径来源。
const summaryQuery = useQuery({
  queryKey: computed(() => ["financial", "summary", startDate.value, endDate.value, exportLang.value]),
  placeholderData: keepPreviousData,
  queryFn: async () => {
    const res = await apiFetch(
      `/api/reports/center/summary?start_date=${startDate.value}&end_date=${endDate.value}&lang=${exportLang.value}`,
    );
    if (!res.ok) return null;
    const payload = await res.json();
    const s = payload.summary || {};
    return {
      total_revenue_usd: Number(s.revenue_net || 0),
      total_cost_usd: Number(s.cost || 0),
      total_expenses_usd: Number(s.operating_expenses ?? s.expenses ?? 0),
      total_payroll_cost_usd: Number(s.payroll || 0),
      total_debt_usd: s.ar == null ? null : Number(s.ar),
      net_profit_usd: s.net_profit == null ? null : Number(s.net_profit),
      cost_incomplete: Boolean(s.cost_incomplete),
      cost_missing_count: Number(s.cost_missing_count || 0),
    };
  },
});

const bcvRate = computed(() => Number(bcvRateQuery.data.value || 0));
// 支付方式由后端按期间聚合，避免前端只认 5 种旧分类而漏掉 ZELLE / USDT / FIADO。
const paymentBreakdown = computed(() => dailyQuery.data.value?.payments || []);
const hasPaymentData = computed(() =>
  paymentBreakdown.value.some((item) => Number(item.amount_usd) > 0),
);
const dailyRows = computed(() => dailyQuery.data.value?.days || []);
const rawExpenses = computed(() => expensesQuery.data.value || []);
const rawPayrollCosts = computed(() => payrollQuery.data.value || []);
const fixedDebt = computed(() => (canReadDebt.value ? Number(debtQuery.data.value || 0) : null));
const serverAnalytics = computed(() => {
  const s = summaryQuery.data.value;
  if (!s) return null;
  return {
    ...s,
    total_debt_usd: s.total_debt_usd ?? fixedDebt.value ?? 0,
  };
});
const isLoading = computed(
  () =>
    bcvRateQuery.isFetching.value ||
    dailyQuery.isFetching.value ||
    expensesQuery.isFetching.value ||
    payrollQuery.isFetching.value ||
    summaryQuery.isFetching.value ||
    (canReadDebt.value && debtQuery.isFetching.value),
);

// 当筛选条件变化时，自动重置回第一页（数据由 queryKey 驱动自动重拉）
watch([startDate, endDate], () => {
  currentPage.value = 1;
});

const hasTrendData = computed(() => dailyAuditList.value.length > 0);

const dailyAuditList = computed(() => {
  // 表格和图表都按“天”展示；几十万订单不可能再拉到前端逐单聚合。
  const list = dailyRows.value.map((day) => ({
    id: day.date,
    date: day.date,
    orders: Number(day.orders || 0),
    revenue_usd: Number(day.revenue_net || 0),
    collected_usd: Number(day.collected || 0),
    cost_usd: Number(day.cost || 0),
    profit_usd: day.gross_profit == null ? null : Number(day.gross_profit),
    margin: day.margin == null ? null : Number(day.margin),
  }));

  return list;
});

const analyticsFallback = computed(() => {
  const list = dailyAuditList.value;
  const totalRev = list.reduce((sum, row) => sum + row.revenue_usd, 0);
  const totalCost = list.reduce((sum, row) => sum + row.cost_usd, 0);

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

  const profitIncomplete = list.some((row) => row.profit_usd == null);
  return {
    total_revenue_usd: totalRev,
    total_cost_usd: totalCost,
    total_expenses_usd: totalExpenses,
    total_payroll_cost_usd: totalPayroll,
    total_debt_usd: fixedDebt.value,
    net_profit_usd: profitIncomplete
      ? null
      : totalRev - totalCost - totalExpenses - totalPayroll,
    cost_incomplete: profitIncomplete,
    cost_missing_count: 0,
  };
});

// === 分页逻辑 ===
const {
  currentPage,
  pageSize,
  totalPages,
  items: paginatedAuditList,
} = usePagedList(dailyAuditList, { pageSize: 20 });

// ==================== ECharts 图表逻辑 ====================
const trendChartRef = ref(null);
const pieChartRef = ref(null);
let trendChartInstance = null;
let pieChartInstance = null;

const renderCharts = () => {
  renderTrendChart();
  renderPieChart();
};

// 读取 CSS 语义令牌供 ECharts 画布渲染使用（明暗主题切换后自动取新值）
const readCssToken = (name, fallback) => {
  if (typeof window === "undefined") return fallback;
  const val = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  return val || fallback;
};

const getChartColors = () => {
  const isDarkMode = isDark.value;
  return {
    textColor: readCssToken("--color-muted", isDarkMode ? "#98A2B3" : "#667085"),
    axisLineColor: readCssToken("--color-line-strong", isDarkMode ? "#2A4270" : "#D0D5DD"),
    splitLineColor: readCssToken("--color-line", isDarkMode ? "#1E325A" : "#EAECF0"),
    tooltipBg: readCssToken("--color-hero-soft", "rgba(8, 20, 46, 0.92)"),
    pieBorderColor: readCssToken("--color-surface", isDarkMode ? "#08142E" : "#ffffff"),
    accentColor: readCssToken("--color-info", "#0284c7"),
    successColor: readCssToken("--color-success", "#059669"),
    warningColor: readCssToken("--color-warning", "#d97706"),
    dangerColor: readCssToken("--color-danger", "#dc2626"),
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
  const profitData = costIncomplete.value
    ? sortedDates.map(() => null)
    : sortedDates.map((d) => dateMap[d].profit);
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
          res += `${item.marker} ${item.seriesName}: $${formatMoney(item.value, { withSymbol: false })}<br/>`;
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
      outerBoundsMode: "same",
      outerBoundsContain: "axisLabel",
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
        itemStyle: { color: colors.accentColor, borderRadius: [4, 4, 0, 0] },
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
        itemStyle: { color: colors.successColor },
        lineStyle: { width: 3, color: colors.successColor },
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

  const data = paymentBreakdown.value
    .map((item) => ({
      value: Number(item.amount_usd || 0),
      name: getPaymentMethodLabel(item.method),
    }))
    .filter((item) => item.value > 0);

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
        return `${params.marker} ${params.name}<br/>$${formatMoney(params.value, { withSymbol: false })} (${params.percent}%)`;
      },
    },
    legend: {
      orient: "vertical",
      right: "5%",
      top: "center",
      icon: "circle",
      textStyle: { color: colors.textColor, fontSize: 11, fontWeight: "bold" },
    },
    color: [colors.accentColor, colors.successColor, colors.warningColor, colors.dangerColor, "#8b5cf6", "#6366f1", "#14b8a6", "#a855f7", colors.textColor],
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
  [dailyAuditList, paymentBreakdown, isDark],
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

onMounted(() => {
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
