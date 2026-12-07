<!-- src/components/DashboardView.vue -->
<template>
  <div class="w-full min-w-0 space-y-5">
    <!-- 欢迎横幅 (恢复经典的蓝紫渐变，与系统主色调完美统一) -->
    <div
      class="bg-gradient-to-r from-accent to-accent-hover rounded-xl px-5 py-4 sm:px-6 sm:py-5 text-white shadow-sm border flex flex-col justify-center transition-colors"
    >
      <div class="relative z-10 flex w-full flex-col justify-center items-start">
        <div class="space-y-1">
          <h1 class="text-[20px] sm:text-[22px] font-extrabold text-white tracking-tight">{{ $tv('¡Bienvenido a NOVA POS!') }}</h1>
          <p class="text-white/90 text-sm font-medium mt-0.5">{{ $tv('Gestión inteligente para tu negocio. Resumen del día:') }} {{ new Date().toLocaleDateString(currentLang === 'zh' ? 'zh-CN' : currentLang === 'en' ? 'en-US' : 'es-VE', { timeZone: 'America/Caracas', weekday: 'long', year: 'numeric', month: 'long', day: 'numeric' }) }}</p>
        </div>
      </div>
    </div>

    <!-- 今日摘要标题：首页不放日期选择器，统计口径固定为今天 -->
    <div class="flex flex-col lg:flex-row lg:items-end lg:justify-between gap-3">
      <div>
        <h2 class="erp-section-title">{{ tExt.periodTitle }}</h2>
        <p class="text-xs text-muted font-medium mt-1">
          <template v-if="summary.days > 1">
            <span class="font-mono">{{ summary.days }}</span> {{ tExt.daysUnit }}
            <span class="mx-1 text-muted/60">·</span>
          </template>
          {{ tExt.periodHint }}
        </p>
      </div>
    </div>

    <!-- 周期核心指标 -->
    <div class="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
      <div
        v-for="card in kpiCards"
        :key="card.key"
        class="group relative bg-surface rounded-xl border border-line shadow-sm hover:shadow-md hover:-translate-y-0.5 transition-all duration-200 p-4 sm:p-5 overflow-hidden"
      >
        <div class="absolute inset-x-0 top-0 h-[3px]" :class="card.barClass"></div>
        <div class="flex items-start justify-between gap-3">
          <div class="min-w-0">
            <p class="erp-label truncate">{{ card.label }}</p>
            <p class="mt-2 erp-kpi font-mono" :class="card.valueClass">{{ card.value }}</p>
          </div>
          <div class="w-9 h-9 shrink-0 rounded-lg flex items-center justify-center" :class="card.iconClass">
            <component :is="card.icon" :size="18" />
          </div>
        </div>
        <div class="mt-2 text-xs text-muted font-mono truncate">{{ card.sub }}</div>
        <div v-if="card.sub2" class="mt-0.5 text-[11px] text-muted font-mono truncate">{{ card.sub2 }}</div>
        <div v-if="card.warning" class="mt-1 text-[10px] leading-snug text-warning line-clamp-2" :title="card.warning">{{ card.warning }}</div>
        <div v-if="card.key !== 'receivable'" class="mt-3 flex items-center gap-2">
          <span class="text-[11px] font-mono font-bold px-1.5 py-0.5 rounded" :class="deltaPillClass(card.delta)">{{ formatDelta(card.delta) }}</span>
          <span class="text-[11px] text-muted">{{ tExt.vsPrev }}</span>
        </div>
      </div>
    </div>

    <!-- 库存快照（不随日期变化） -->
    <div class="bg-surface rounded-xl p-4 sm:p-5 border border-line shadow-sm">
      <div class="flex items-center justify-between mb-4">
        <h3 class="erp-card-title flex items-center gap-2">
          <Boxes :size="16" class="text-accent" />
          {{ $tv('Inventario') }}
        </h3>
        <AppButton variant="link" size="xs" @click="$emit('navigate', 'parts')">
          {{ $tv('Ver inventario') }} →
        </AppButton>
      </div>
      <div class="grid grid-cols-1 md:grid-cols-3 gap-3">
        <div v-if="hasPermission('data:cost_view')" class="bg-surface-raised/60 border border-line rounded-lg p-4 flex items-center justify-between gap-3 hover:border-accent/50 transition-colors">
          <div class="min-w-0">
            <div class="erp-label">{{ tExt.inventoryValue }}</div>
            <div class="font-mono font-bold text-primary text-xl mt-1 truncate">{{ formatMoney(stats.total_inventory_usd) }}</div>
            <div class="text-[11px] text-muted font-mono truncate">{{ formatBsAmount(stats.total_inventory_bs) }}</div>
          </div>
          <div class="w-9 h-9 rounded-lg bg-accent/10 text-accent flex items-center justify-center shrink-0">
            <Package :size="18" />
          </div>
        </div>
        <div class="bg-surface-raised/60 border border-line rounded-lg p-4 flex items-center justify-between gap-3 hover:border-accent/50 transition-colors">
          <div class="min-w-0">
            <div class="erp-label">{{ tExt.skusLabel }}</div>
            <div class="font-mono font-bold text-primary text-xl mt-1 tabular-nums">{{ stats.total_skus || 0 }}</div>
            <div class="text-[11px] text-muted truncate">{{ tExt.skusSub }}</div>
          </div>
          <div class="w-9 h-9 rounded-lg bg-accent/10 text-accent flex items-center justify-center shrink-0">
            <Layers :size="18" />
          </div>
        </div>
        <div class="bg-surface-raised/60 border border-line rounded-lg p-4 flex items-center justify-between gap-3 hover:border-danger/40 transition-colors">
          <div class="min-w-0">
            <div class="erp-label !text-danger">{{ tExt.warningTitle }}</div>
            <div class="font-mono font-bold text-danger text-xl mt-1 tabular-nums">{{ stats.low_stock_count || 0 }}</div>
            <div class="text-[11px] text-muted truncate">{{ tExt.warningSub }}</div>
          </div>
          <div class="w-9 h-9 rounded-lg bg-danger/10 text-danger flex items-center justify-center shrink-0">
            <AlertTriangle :size="18" />
          </div>
        </div>
      </div>
    </div>

    <!-- 动态趋势图 -->
    <div class="bg-surface rounded-xl p-5 border border-line shadow-sm">
      <div class="flex items-center justify-between mb-4">
        <h3 class="erp-card-title flex items-center gap-2">
          <TrendingUp :size="16" class="text-accent dark:text-accent" />
          {{ tExt.chartTitle }}
        </h3>
        <span class="text-[11px] text-muted font-mono">{{ tExt.chartRange }}</span>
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
  Wallet,
} from "lucide-vue-next";
import AppButton from "./ui/AppButton.vue";
import { useI18n, localize, localizeTemplate } from "../composables/useI18n";

const { currentLang } = useI18n();
import { useAuth } from "../composables/useAuth";
import { useNotifications } from "../composables/useNotifications";
import { usePermissions } from "../composables/usePermissions";
import { apiFetch } from "../utils/api";
import { formatMoney, formatNumber, formatBsAmount } from "../utils/money";
import TrendChart from "./TrendChart.vue";

const { t } = useI18n();

const { currentAdminUser } = useAuth();
const { showToast } = useNotifications();
const { hasPermission } = usePermissions();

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
// 首页 KPI 固定看今天：一进来就该是当日经营结果，不让人先选日期。
// 趋势图保留近 7 天作为走势背景，标题里单独标明，不混入今日 KPI。
const DASHBOARD_PERIOD_DAYS = 1;
const TREND_PERIOD_DAYS = 7;
const todayIso = _todayVE();
const summaryStart = ref(_addDays(todayIso, -(DASHBOARD_PERIOD_DAYS - 1)));
const summaryEnd = ref(todayIso);
const trendStart = ref(_addDays(todayIso, -(TREND_PERIOD_DAYS - 1)));
const trendEnd = ref(todayIso);
const chartData = ref({ dates: [], amounts: [] });
const trendLoading = ref(false);

const summary = ref({
  start_date: "",
  end_date: "",
  days: 0,
  sales_usd: 0,
  sales_bs: 0,
  net_sales_usd: 0,
  net_sales_bs: 0,
  collected_usd: 0,
  collected_bs: 0,
  profit_usd: 0,
  profit_margin_pct: 0,
  cost_missing_count: 0,
  receivable_usd: 0,
  overdue_usd: 0,
  overdue_clients: 0,
  order_count: 0,
  avg_ticket_usd: 0,
  sales_delta_pct: null,
  net_sales_delta_pct: null,
  collected_delta_pct: null,
  profit_delta_pct: null,
  order_delta_pct: null,
  avg_ticket_delta_pct: null,
});

onMounted(() => {
  loadSummary();
  loadTrend();
});

const loadSummary = async () => {
  try {
    const params = new URLSearchParams();
    if (summaryStart.value) params.set("start_date", summaryStart.value);
    if (summaryEnd.value) params.set("end_date", summaryEnd.value);
    const res = await apiFetch(`/api/reports/dashboard-summary?${params.toString()}`);
    if (res.ok) {
      summary.value = await res.json();
    }
  } catch (e) {
    console.error("加载周期汇总失败:", e);
  }
};

const formatDelta = (value) => {
  if (value === null || value === undefined) return "—";
  const n = Number(value);
  if (!Number.isFinite(n)) return "—";
  return `${n > 0 ? "+" : ""}${formatNumber(n, 1)}%`;
};

const deltaClass = (value) => {
  if (value === null || value === undefined || Number(value) === 0) return "text-muted";
  return Number(value) > 0 ? "text-success" : "text-danger";
};

// 差额胶囊：正负用底色区分，零值保持中性
const deltaPillClass = (value) => {
  const n = Number(value);
  if (!Number.isFinite(n) || n === 0) return "bg-surface-muted text-muted";
  return n > 0 ? "bg-success/10 text-success" : "bg-danger/10 text-danger";
};

// 四张 KPI 卡片的唯一数据源：销售、单数、回款、欠款/逾期。
// 利润与客单价下沉到报表，不在主页摘要占位。
const kpiCards = computed(() => {
  const overdue = Number(summary.value.overdue_usd || 0);
  const overdueClients = Number(summary.value.overdue_clients || 0);
  return [
  {
    key: "sales",
    label: tExt.value.salesPeriod,
    value: formatMoney(summary.value.net_sales_usd),
    sub: formatBsAmount(summary.value.net_sales_bs),
    delta: summary.value.net_sales_delta_pct,
    icon: TrendingUp,
    barClass: "bg-accent",
    iconClass: "bg-accent/10 text-accent",
    valueClass: "text-primary",
  },
  {
    key: "orders",
    label: tExt.value.ordersPeriod,
    value: summary.value.order_count,
    sub: tExt.value.ordersSub,
    delta: summary.value.order_delta_pct,
    icon: ShoppingCart,
    barClass: "bg-accent/70",
    iconClass: "bg-accent/10 text-accent",
    valueClass: "text-primary",
  },
  {
    key: "collected",
    label: tExt.value.collected,
    value: formatMoney(summary.value.collected_usd),
    sub: formatBsAmount(summary.value.collected_bs),
    delta: summary.value.collected_delta_pct,
    icon: Wallet,
    barClass: "bg-success",
    iconClass: "bg-success/10 text-success",
    valueClass: "text-success",
  },
  {
    key: "receivable",
    label: tExt.value.receivablePeriod,
    value: formatMoney(summary.value.receivable_usd),
    sub: `${overdueClients} ${tExt.value.overdueClientsUnit}`,
    warning: overdue > 0
      ? localizeTemplate("Vencido: {amount}", { amount: formatMoney(overdue) })
      : "",
    delta: null,
    icon: AlertTriangle,
    barClass: "bg-danger/70",
    iconClass: "bg-danger/10 text-danger",
    valueClass: "text-primary",
  },
  ];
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
    periodTitle: "Hoy",
    periodHint: "ventas, cobros y margen del día",
    daysUnit: "días",
    chartRange: "Últimos 7 días",
    salesPeriod: "Ventas Netas",
    profitPeriod: "Beneficio Bruto",
    receivablePeriod: "Cuentas por Cobrar",
    overdueClientsUnit: "clientes con saldo",
    ordersPeriod: "Pedidos",
    ordersSub: "completados hoy",
    avgTicketPeriod: "Ticket Promedio",
    avgTicketSub: "por pedido completado",
    margin: "margen s/ costo",
    collected: "Cobrado",
    vsPrev: "vs. día anterior",
    inventoryValue: "Valor del Inventario",
    skusLabel: "SKUs Activos",
    skusSub: "productos registrados",
    warningTitle: "Stock Bajo",
    warningSub: "requieren reposición",

    quickNavTitle: "Navegación Rápida",
    btnPos: "Facturación",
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
    default: 0,
  },
});

defineEmits(["navigate"]);
</script>
