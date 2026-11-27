<!-- src/components/DashboardView.vue -->
<template>
  <div class="w-full min-w-0 space-y-6">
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

    <!-- Detal / Mayor 双入口：两个销售模式从这里分开进入 -->
    <div v-if="hasPermission('pos:access')" class="grid grid-cols-1 md:grid-cols-2 gap-4">
      <button
        type="button"
        data-testid="home-pos-detal"
        class="group relative overflow-hidden rounded-xl border border-accent/20 bg-surface p-5 text-left shadow-sm transition-all duration-200 hover:-translate-y-0.5 hover:border-accent/50 hover:shadow-md"
        @click="$emit('navigate', 'pos')"
      >
        <div class="absolute inset-x-0 top-0 h-[3px] bg-accent"></div>
        <div class="flex items-start gap-4">
          <span class="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl bg-accent/10 text-accent">
            <Store :size="24" />
          </span>
          <span class="min-w-0 flex-1">
            <span class="block text-base font-black text-primary">{{ $tv("Punto de Venta Detal") }}</span>
            <span class="mt-1 block text-xs font-medium text-muted">{{ $tv("Venta al detal · Cobro inmediato") }}</span>
            <span class="mt-3 inline-flex items-center gap-1 text-[11px] font-black uppercase tracking-wider text-accent">
              {{ $tv("Abrir Detal") }} →
            </span>
          </span>
        </div>
      </button>

      <button
        type="button"
        data-testid="home-pos-mayor"
        class="group relative overflow-hidden rounded-xl border border-wholesale/25 bg-surface p-5 text-left shadow-sm transition-all duration-200 hover:-translate-y-0.5 hover:border-wholesale/60 hover:shadow-md"
        @click="$emit('navigate', 'pos_mayor')"
      >
        <div class="absolute inset-x-0 top-0 h-[3px] bg-wholesale"></div>
        <div class="flex items-start gap-4">
          <span class="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl bg-wholesale-soft text-wholesale">
            <Truck :size="24" />
          </span>
          <span class="min-w-0 flex-1">
            <span class="block text-base font-black text-primary">{{ $tv("Pedido Mayor") }}</span>
            <span class="mt-1 block text-xs font-medium text-muted">{{ $tv("Venta al mayor · Crédito y plazo") }}</span>
            <span class="mt-3 inline-flex items-center gap-1 text-[11px] font-black uppercase tracking-wider text-wholesale">
              {{ $tv("Abrir Mayor") }} →
            </span>
          </span>
        </div>
      </button>
    </div>

    <!-- 周期摘要标题 + 全站统一日期控件 -->
    <div class="flex flex-col lg:flex-row lg:items-end lg:justify-between gap-3">
      <div>
        <h2 class="text-lg font-black text-primary tracking-tight">{{ tExt.periodTitle }}</h2>
        <p class="text-xs text-muted font-medium mt-1">
          <span class="font-mono">{{ summary.days }}</span> {{ tExt.daysUnit }}
          <span class="mx-1 text-muted/60">·</span>
          {{ tExt.periodHint }}
        </p>
      </div>
      <BaseDateRange
        v-model:start-date="trendStart"
        v-model:end-date="trendEnd"
        test-id="dashboard-date-range"
        :clearable="false"
        :include-all="false"
        @change="onPeriodChange"
      />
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
            <p class="text-[11px] font-bold text-muted uppercase tracking-wider truncate">{{ card.label }}</p>
            <p class="mt-2 text-[26px] leading-none font-black font-mono tabular-nums" :class="card.valueClass">{{ card.value }}</p>
          </div>
          <div class="w-9 h-9 shrink-0 rounded-lg flex items-center justify-center" :class="card.iconClass">
            <component :is="card.icon" :size="18" />
          </div>
        </div>
        <div class="mt-2 text-xs text-muted font-mono truncate">{{ card.sub }}</div>
        <div v-if="card.sub2" class="mt-0.5 text-[11px] text-muted font-mono truncate">{{ card.sub2 }}</div>
        <div v-if="card.warning" class="mt-1 text-[10px] text-warning truncate" :title="card.warning">{{ card.warning }}</div>
        <div class="mt-3 flex items-center gap-2">
          <span class="text-[11px] font-mono font-bold px-1.5 py-0.5 rounded" :class="deltaPillClass(card.delta)">{{ formatDelta(card.delta) }}</span>
          <span class="text-[11px] text-muted">{{ tExt.vsPrev }}</span>
        </div>
      </div>
    </div>

    <!-- 库存快照（不随日期变化） -->
    <div class="bg-surface rounded-xl p-4 sm:p-5 border border-line shadow-sm">
      <div class="flex items-center justify-between mb-4">
        <h3 class="font-bold text-primary text-base flex items-center gap-2">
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
            <div class="text-[10px] font-bold text-muted uppercase tracking-wider">{{ tExt.inventoryValue }}</div>
            <div class="font-mono font-black text-primary text-xl mt-1 truncate">{{ formatMoney(stats.total_inventory_usd) }}</div>
            <div class="text-[11px] text-muted font-mono truncate">{{ formatBsAmount(stats.total_inventory_bs) }}</div>
          </div>
          <div class="w-9 h-9 rounded-lg bg-accent/10 text-accent flex items-center justify-center shrink-0">
            <Package :size="18" />
          </div>
        </div>
        <div class="bg-surface-raised/60 border border-line rounded-lg p-4 flex items-center justify-between gap-3 hover:border-accent/50 transition-colors">
          <div class="min-w-0">
            <div class="text-[10px] font-bold text-muted uppercase tracking-wider">{{ tExt.skusLabel }}</div>
            <div class="font-mono font-black text-primary text-xl mt-1 tabular-nums">{{ stats.total_skus || 0 }}</div>
            <div class="text-[11px] text-muted truncate">{{ tExt.skusSub }}</div>
          </div>
          <div class="w-9 h-9 rounded-lg bg-accent/10 text-accent flex items-center justify-center shrink-0">
            <Layers :size="18" />
          </div>
        </div>
        <div class="bg-surface-raised/60 border border-line rounded-lg p-4 flex items-center justify-between gap-3 hover:border-danger/40 transition-colors">
          <div class="min-w-0">
            <div class="text-[10px] font-bold text-danger uppercase tracking-wider">{{ tExt.warningTitle }}</div>
            <div class="font-mono font-black text-danger text-xl mt-1 tabular-nums">{{ stats.low_stock_count || 0 }}</div>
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
        <h3 class="font-bold text-primary text-base flex items-center gap-2">
          <TrendingUp :size="16" class="text-accent dark:text-accent" />
          {{ tExt.chartTitle }}
        </h3>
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
  Receipt,
  Store,
  Truck,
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
import BaseDateRange from "./ui/BaseDateRange.vue";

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
const trendStart = ref(_addDays(_todayVE(), -6));
const trendEnd = ref(_todayVE());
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
    if (trendStart.value) params.set("start_date", trendStart.value);
    if (trendEnd.value) params.set("end_date", trendEnd.value);
    const res = await apiFetch(`/api/reports/dashboard-summary?${params.toString()}`);
    if (res.ok) {
      summary.value = await res.json();
    }
  } catch (e) {
    console.error("加载周期汇总失败:", e);
  }
};

const onPeriodChange = () => {
  loadSummary();
  loadTrend();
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

// 四张 KPI 卡片的唯一数据源：模板只负责排版，避免四段复制粘贴走样
const kpiCards = computed(() => {
  const costMissing = Number(summary.value.cost_missing_count || 0);
  const marginPct = summary.value.profit_margin_pct;
  const cards = [
  {
    key: "sales",
    label: tExt.value.salesPeriod,
    value: formatMoney(summary.value.net_sales_usd),
    sub: formatBsAmount(summary.value.net_sales_bs),
    sub2: `${tExt.value.collected}: ${formatMoney(summary.value.collected_usd)}`,
    delta: summary.value.net_sales_delta_pct,
    icon: TrendingUp,
    barClass: "bg-accent",
    iconClass: "bg-accent/10 text-accent",
    valueClass: "text-primary",
  },
  {
    key: "profit",
    label: tExt.value.profitPeriod,
    value: formatMoney(summary.value.profit_usd),
    sub: marginPct == null ? `${tExt.value.margin}: —` : `${formatNumber(marginPct, 1)}% ${tExt.value.margin}`,
    warning: costMissing > 0
      ? localizeTemplate("Costo incompleto: {n} líneas; margen s/ costo no calculado.", { n: costMissing })
      : "",
    delta: summary.value.profit_delta_pct,
    icon: Wallet,
    barClass: "bg-success",
    iconClass: "bg-success/10 text-success",
    valueClass: "text-success",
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
    key: "ticket",
    label: tExt.value.avgTicketPeriod,
    value: formatMoney(summary.value.avg_ticket_usd),
    sub: tExt.value.avgTicketSub,
    delta: summary.value.avg_ticket_delta_pct,
    icon: Receipt,
    barClass: "bg-accent/40",
    iconClass: "bg-accent/10 text-accent",
    valueClass: "text-primary",
  },
  ];

  return cards.filter(
    (card) => card.key !== "profit" || hasPermission("data:profit_view"),
  );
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
    periodTitle: "Resumen del Periodo",
    periodHint: "datos del periodo seleccionado",
    daysUnit: "días",
    salesPeriod: "Ventas Netas",
    profitPeriod: "Beneficio Bruto",
    ordersPeriod: "Pedidos",
    ordersSub: "completados en el periodo",
    avgTicketPeriod: "Ticket Promedio",
    avgTicketSub: "por pedido completado",
    margin: "margen s/ costo",
    collected: "Cobrado",
    vsPrev: "vs. periodo anterior",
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
    default: 36.5,
  },
});

defineEmits(["navigate"]);
</script>
