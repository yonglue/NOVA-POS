<template>
  <div 
    class="min-h-full bg-surface-raised pb-24 relative overflow-hidden"
  >
    <!-- 内容包裹层 -->
    <div 
      class="relative z-10 bg-surface-raised flex flex-col min-h-screen"
    >
      <!-- 顶部固定区 -->
      <div class="sticky top-0 z-10 bg-surface-raised/90 backdrop-blur-xl px-5 pt-6 pb-3 border-b border-line flex flex-col gap-3">
      <div class="flex items-center justify-between gap-3">
        <h1 class="text-lg font-bold text-primary flex items-center gap-1.5">
          <FileText :size="18" class="text-accent shrink-0" />
          <span>{{ labels.title }}</span>
        </h1>
      </div>

      <!-- 今日看板：一行三个数字（今日销售 / 单数 / 应收） -->
      <div class="rounded-xl bg-gradient-to-r from-accent to-accent-hover px-4 py-2.5 shadow-sm">
        <div class="flex items-center justify-between gap-3">
          <div class="min-w-0">
            <p class="text-[10px] font-bold uppercase tracking-wider text-white/75">{{ labels.todaySales }}</p>
            <p class="mt-0.5 truncate font-mono text-xl font-black leading-tight tabular-nums text-white" :title="formatMoney(todayStats.sales)">{{ compactMoney(todayStats.sales) }}</p>
          </div>
          <div class="flex shrink-0 items-center gap-3 border-l border-white/20 pl-3">
            <div class="text-right">
              <p class="text-[10px] font-bold uppercase tracking-wider text-white/65">{{ labels.orders }}</p>
              <p class="mt-0.5 font-mono text-base font-black leading-tight text-white/95">{{ todayStats.count }}</p>
            </div>
            <div class="text-right">
              <p class="text-[10px] font-bold uppercase tracking-wider text-white/65">{{ labels.receivable }}</p>
              <p class="mt-0.5 font-mono text-base font-black leading-tight" :class="todayStats.receivable ? 'text-warning' : 'text-white/95'" :title="formatMoney(todayStats.receivable || 0)">{{ compactMoney(todayStats.receivable || 0) }}</p>
            </div>
          </div>
        </div>
      </div>

      <!-- 状态过滤 (移到上方) -->
      <div class="flex bg-surface-muted p-1 rounded-xl">
        <button @click="statusFilter = 'ALL'" :class="statusFilter === 'ALL' ? 'bg-surface text-accent shadow-sm' : 'text-muted'" class="flex-1 py-1.5 text-[11px] font-bold rounded-lg transition-all active:scale-95">{{ labels.tabAll }}</button>
        <button @click="statusFilter = 'UNPAID'" :class="statusFilter === 'UNPAID' ? 'bg-surface text-danger shadow-sm' : 'text-muted'" class="flex-1 py-1.5 text-[11px] font-bold rounded-lg transition-all active:scale-95">{{ labels.tabUnpaid }}</button>
        <button @click="statusFilter = 'PARTIAL'" :class="statusFilter === 'PARTIAL' ? 'bg-surface text-warning shadow-sm' : 'text-muted'" class="flex-1 py-1.5 text-[11px] font-bold rounded-lg transition-all active:scale-95">{{ labels.tabPartial }}</button>
        <button @click="statusFilter = 'PAID'" :class="statusFilter === 'PAID' ? 'bg-surface text-success shadow-sm' : 'text-muted'" class="flex-1 py-1.5 text-[11px] font-bold rounded-lg transition-all active:scale-95">{{ labels.tabPaid }}</button>
      </div>

      <!-- 搜索框 (移到下方) -->
      <div class="relative">
        <Search :size="16" class="absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
        <input v-model="searchQuery" @input="handleSearchInput" type="text" :placeholder="labels.searchPlaceholder" class="w-full pl-9 pr-10 py-2 bg-surface border border-line rounded-xl text-sm shadow-sm" />
        <button v-if="searchQuery" @click="searchQuery = ''; fetchOrders(true)" class="absolute right-2 top-1/2 -translate-y-1/2 p-1.5 bg-surface-muted rounded-full text-muted hover:text-primary active:scale-90 transition-transform">
          <X :size="14" />
        </button>
      </div>

      <!-- 日期筛选折叠进 "Período" 按钮，选中预设后自动收起 -->
      <div class="flex flex-col gap-2">
        <button
          type="button"
          class="flex h-9 w-full items-center justify-between gap-2 rounded-xl border bg-surface px-3 text-[11px] font-bold transition-colors active:scale-[0.99]"
          :class="showDateRange ? 'border-accent text-accent' : 'border-line text-primary'"
          @click="showDateRange = !showDateRange"
        >
          <span class="flex min-w-0 items-center gap-1.5">
            <CalendarDays :size="14" class="shrink-0 text-accent" />
            <span class="text-muted">{{ labels.period }}:</span>
            <span class="truncate">{{ activeDateLabel }}</span>
          </span>
          <ChevronDown :size="15" class="shrink-0 text-muted transition-transform" :class="showDateRange ? 'rotate-180' : ''" />
        </button>
        <div v-if="showDateRange" class="space-y-2 rounded-xl border border-line bg-surface p-2.5">
          <div class="flex flex-wrap gap-1.5">
            <button
              v-for="preset in datePresets"
              :key="preset.key"
              type="button"
              class="shrink-0 rounded-lg border px-3 py-1.5 text-[10px] font-bold transition-colors active:scale-95"
              :class="activePreset === preset.key ? 'border-accent bg-accent text-white' : 'border-line bg-surface text-muted'"
              @click="applyDatePreset(preset.key)"
            >
              {{ preset.label }}
            </button>
          </div>
          <BaseDateRange
            v-model:start-date="historyStart"
            v-model:end-date="historyEnd"
            test-id="mobile-history-date"
            fluid
            @change="onCustomDateChange"
          />
        </div>
      </div>
    </div>

    <!-- 骨架屏 (Skeleton) -->
      <div v-if="isLoading" class="px-4 mt-4 space-y-3">
        <div v-for="i in 5" :key="i" class="bg-surface rounded-xl p-4 border border-line shadow-sm animate-pulse">
          <div class="flex justify-between items-start mb-2">
            <div class="flex-1 min-w-0 pr-3">
              <div class="w-1/2 h-5 bg-surface-muted rounded mb-2"></div>
              <div class="w-1/3 h-3 bg-surface-muted rounded"></div>
            </div>
            <div class="w-16 h-5 bg-surface-muted rounded"></div>
          </div>
          <div class="flex items-center gap-2 pt-2 border-t border-line/50 mt-2">
            <div class="w-20 h-4 bg-surface-muted rounded"></div>
            <div class="w-10 h-4 bg-surface-muted rounded"></div>
          </div>
        </div>
      </div>

      <!-- 订单列表 -->
      <div v-else class="px-4 mt-4 space-y-3">
        <div v-if="orders.length === 0" class="text-center py-20 text-xs text-muted">
          {{ labels.empty }}
        </div>

        <template v-else>
          <div
            v-for="order in orders"
            :key="order.orderId"
            @click="openDetail(order)"
            class="bg-surface rounded-xl p-4 border border-line shadow-sm active:scale-[0.98] transition-transform cursor-pointer"
          >
            <div class="flex justify-between items-start gap-3">
              <div class="flex-1 min-w-0">
                <h3 class="font-black text-[15px] leading-tight text-primary truncate">{{ order.clientName || labels.generalClient }}</h3>
                <div class="flex items-center gap-2 mt-1">
                  <span class="text-[10px] px-1.5 py-0.5 rounded font-bold uppercase shrink-0" :class="{
                      'bg-success/10 text-success': (order.payment_status || order.paymentStatus) === 'PAID',
                      'bg-danger/10 text-danger': (order.payment_status || order.paymentStatus) === 'UNPAID',
                      'bg-warning/10 text-warning': (order.payment_status || order.paymentStatus) === 'PARTIAL',
                    }">
                    {{ translatePaymentStatus(order.payment_status || order.paymentStatus) }}
                  </span>
                  <p class="text-[10px] text-muted font-mono truncate">{{ order.time }}</p>
                </div>
                <p class="mt-1 truncate text-[10px] text-muted">{{ order.paymentMethod }}</p>
              </div>
              <div class="text-right shrink-0">
                <template v-if="orderUnpaid(order) > 0">
                  <p class="text-[9px] font-bold uppercase tracking-wider text-danger/80">{{ labels.owed }}</p>
                  <p class="font-black text-lg leading-tight font-mono tabular-nums text-danger">${{ formatMoney(orderUnpaid(order), { withSymbol: false }) }}</p>
                  <p class="mt-0.5 text-[10px] text-muted font-mono">{{ $tv("Total") }} ${{ formatMoney(netOrderTotal(order), { withSymbol: false }) }}</p>
                </template>
                <p v-else class="font-bold text-sm font-mono tabular-nums" :class="order.status === 'REFUNDED' ? 'text-danger line-through opacity-60' : 'text-secondary'">${{ formatMoney(order.status === 'REFUNDED' ? order.totalUsd : netOrderTotal(order), { withSymbol: false }) }}</p>
                <p v-if="refundedAmount(order) > 0" class="text-[10px] text-warning font-bold mt-0.5">
                  {{ $tv("Devuelto") }}: ${{ formatMoney(refundedAmount(order), { withSymbol: false }) }}
                </p>
              </div>
            </div>
            <div class="flex items-center gap-2 pt-2 border-t border-line/50 mt-2">
              <span class="text-[10px] text-muted font-mono bg-surface-raised px-2 py-0.5 rounded">{{ order.orderId }}</span>
              <span class="text-[10px] text-muted">{{ order.items.length }} {{ labels.items }}</span>
            </div>
          </div>
        </template>
        
        <!-- 加载更多 loading -->
        <div v-if="isLoadingMore" class="py-4 text-center">
          <div class="inline-block w-6 h-6 rounded-full border-2 border-accent/30 border-t-accent animate-spin"></div>
        </div>

        <div v-if="orders.length > 0" ref="ordersSentinel" data-testid="list-end-sentinel" class="h-10 w-full"></div>
        <ListEndHint v-if="orders.length > 0" :has-data="true" />
      </div>
    </div>

    <!-- 详情弹窗 -->
    <Teleport to="body">
      <Teleport to="body">
      <Transition name="slide-up">
        <div 
          v-if="selectedOrder" 
          class="fixed inset-0 z-[100] flex flex-col bg-surface-raised"
          :style="{ transform: `translateX(${swipeX}px)`, transition: isSwiping ? 'none' : 'transform 0.3s cubic-bezier(0.16, 1, 0.3, 1)', boxShadow: swipeX > 0 ? '-5px 0 15px rgba(0,0,0,0.1)' : 'none' }"
        >
          
          <!-- 全屏页头部 -->
          <header class="relative px-5 py-4 flex items-center justify-center border-b border-line shrink-0 bg-surface">
            <button @click="selectedOrder = null" class="absolute left-4 top-1/2 -translate-y-1/2 p-2 -ml-2 rounded-full hover:bg-surface-muted transition-colors active:scale-90">
              <ArrowLeft :size="20" class="text-primary" />
            </button>
            <h2 class="font-bold text-sm text-primary">{{ labels.detailTitle }}</h2>
            <div class="absolute right-4 top-1/2 -translate-y-1/2 flex items-center gap-2">
              <template v-if="selectedOrder.client_phone">
                <a :href="`tel:${selectedOrder.client_phone}`" class="p-2 bg-accent/10 text-accent rounded-full active:scale-90 transition-transform"><Phone :size="18" /></a>
                <a :href="`https://wa.me/${selectedOrder.client_phone.replace(/\D/g, '')}`" target="_blank" class="p-2 bg-success/10 text-success rounded-full active:scale-90 transition-transform"><MessageCircle :size="18" /></a>
              </template>
              <button @click="downloadReceipt" :disabled="isDownloading" class="p-2 bg-accent text-white rounded-full active:scale-90 transition-transform disabled:opacity-50"><Download :size="18" /></button>
            </div>
          </header>

          <!-- 滚动内容区 -->
          <div class="flex-1 overflow-y-auto bg-surface-raised p-4 flex flex-col justify-center">
            <!-- 收据区 -->
            <div ref="receiptRef" class="receipt-paper bg-surface p-5 rounded-xl border border-line mx-auto w-full max-w-[400px] text-black shadow-sm">
              <div class="text-center border-b-2 border-line-strong pb-3 mb-3 relative">
                <!-- 已退款水印印章 -->
                <div v-if="selectedOrder.status === 'REFUNDED'" class="absolute inset-0 flex items-center justify-center pointer-events-none z-10 opacity-30 transform -rotate-12">
                  <span class="text-4xl font-black text-danger border-4 border-danger px-4 py-2 rounded-xl tracking-widest uppercase">{{ $tv("ANULADO") }}</span>
                </div>

                <h1 class="text-xl font-black uppercase tracking-tight">{{ company.name }}</h1>
                <p class="text-[10px] text-muted mt-1">{{ companyLine }}</p>
                <p class="text-[10px] text-muted">{{ contactLine }}</p>
                <p class="text-[10px] text-muted">{{ $tv("Fecha") }}: {{ selectedOrder.time }}</p>
                <p class="text-[10px] text-muted font-mono mt-1">{{ $tv("Pedido") }}: {{ selectedOrder.orderId }}</p>
              </div>
              <div class="mb-3">
                <p class="text-[10px] font-bold text-muted uppercase tracking-wider">{{ $tv("Datos del Cliente") }}</p>
                <p class="font-black text-sm mt-0.5">{{ selectedOrder.clientName }}</p>
                <p class="text-xs text-secondary">{{ $tv("Teléfono") }}: {{ selectedOrder.client_phone || 'N/A' }}</p>
              </div>
              <!-- 商品明细区：如果商品过多，内部滚动，不顶出底部的合计 -->
              <div class="max-h-[35vh] overflow-y-auto mb-3 pr-1 [&::-webkit-scrollbar]:hidden">
                <table class="w-full text-left">
                  <thead class="sticky top-0 bg-surface shadow-sm z-10">
                    <tr class="border-b border-line-strong text-[10px] text-muted uppercase">
                      <th class="">{{ $tv("Descripción") }}</th>
                      <th class=" text-center">{{ $tv("Cant") }}</th>
                      <th class=" text-right">{{ $tv('Subtotal') }}</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr v-for="item in selectedOrder.items" :key="item.oem" class="border-b border-line text-xs">
                      <td class=" pr-2">
                        <p class="font-bold text-primary">{{ item.name }}</p>
                        <p class="text-[10px] text-muted font-mono">{{ item.oem }}</p>
                      </td>
                      <td class=" text-center text-secondary">{{ item.quantity }}</td>
                      <td class=" text-right font-bold text-primary">{{ formatMoney(item.amount ?? item.price * item.quantity) }}</td>
                    </tr>
                  </tbody>
                </table>
              </div>
              <div class="border-t border-line-strong pt-2 text-xs space-y-1">
                <div class="flex justify-between text-secondary"><span>{{ $tv("Base") }}:</span> <span>{{ formatMoney(selectedOrder.baseAmountUsd) }}</span></div>
                <div class="flex justify-between text-secondary" v-if="selectedOrder.taxAmountUsd > 0"><span>{{ $tv("IVA") }}:</span> <span>{{ formatMoney(selectedOrder.taxAmountUsd) }}</span></div>
                <div v-if="refundedAmount(selectedOrder) > 0" class="flex justify-between text-muted"><span>{{ $tv("Bruto") }}:</span> <span>{{ formatMoney(selectedOrder.totalUsd) }}</span></div>
                <div class="flex justify-between font-black text-base mt-2 pt-2 border-t border-line-strong"><span>{{ $tv("Total USD:") }}</span> <span>{{ formatMoney(netOrderTotal(selectedOrder)) }}</span></div>
                <div v-if="refundedAmount(selectedOrder) > 0" class="flex justify-between font-bold text-warning"><span>{{ $tv("Devuelto") }}:</span> <span>-{{ formatMoney(refundedAmount(selectedOrder)) }}</span></div>
                <div class="flex justify-between text-muted"><span>{{ $tv("Total Bs:") }}</span> <span>{{ formatBsAmount(totalBs) }}</span></div>

                <div class="flex justify-between font-bold mt-2 text-success"><span>{{ $tv("Pagado") }}:</span> <span>{{ formatMoney(selectedOrder.paid_amount_usd || selectedOrder.paidAmountUsd || 0) }}</span></div>
                <div class="flex justify-between font-bold text-danger" v-if="(selectedOrder.payment_status || selectedOrder.paymentStatus) !== 'PAID'">
                  <span>{{ $tv("Deuda pendiente:") }}</span>
                  <span>{{ formatMoney(Math.max(0, selectedOrder.totalUsd - (selectedOrder.paid_amount_usd || selectedOrder.paidAmountUsd || 0) - refundedAmount(selectedOrder))) }}</span>
                </div>
              </div>
              <!-- 底部附加信息，填满视觉空白 -->
              <div class="mt-4 pt-3 border-t border-dashed border-line-strong text-[10px] text-muted space-y-1">
                <div class="flex justify-between">
                  <span>{{ $tv("Operador") }}:</span>
                  <span class="font-bold text-secondary">{{ selectedOrder.operator || '-' }}</span>
                </div>
                <div class="flex justify-between">
                  <span>{{ $tv("Método de pago:") }}</span>
                  <span class="font-bold text-secondary">{{ selectedOrder.paymentMethod || 'N/A' }}</span>
                </div>
                <div class="flex justify-between" v-if="selectedOrder.paymentReference">
                  <span>{{ $tv("Nro. Referencia") }}:</span>
                  <span class="font-bold text-secondary">{{ selectedOrder.paymentReference }}</span>
                </div>
              </div>

              <div class="mt-6 text-center text-[10px] text-muted font-bold"> {{ $tv('¡Gracias por su compra!') }} </div>
            </div>
          </div>

          <div class="px-4 pb-4">
            <button
              type="button"
              @click="downloadOrderPdf"
              :disabled="isDownloadingPdf"
              class="mx-auto flex items-center justify-center gap-2 rounded-xl border border-line bg-surface px-4 py-2.5 text-xs font-bold text-primary shadow-sm active:scale-95 disabled:opacity-50"
            >
              <FileDown :size="16" />
              {{ isDownloadingPdf ? labels.processing : "PDF" }}
            </button>
          </div>

          <!-- 移动端只读查看，不提供收款/退款操作 -->
        </div>
      </Transition>
    </Teleport>
    </Teleport>
  </div>

</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, watch, nextTick } from "vue";
import { FileText, Search, X, ArrowLeft, Phone, MessageCircle, Download, FileDown, CalendarDays, ChevronDown } from "lucide-vue-next";
import { toPng } from "html-to-image";
import { apiFetch, readApiError } from "../utils/api";
import { formatMoney, formatBsAmount, formatCompactMoney } from "../utils/money";
import BaseDateRange from "../components/ui/BaseDateRange.vue";
import { useI18n, localizeReactive, localize } from "../composables/useI18n";
import { useNotifications } from "../composables/useNotifications";
import ListEndHint from "../components/ui/ListEndHint.vue";
import { veAddDays, veDateKey, veMonthStart } from "../utils/veDate";

const { showToast } = useNotifications();
const { lang } = useI18n();
const { t } = useI18n();

const labels = localizeReactive({
  title: "Ventas", todaySales: "Ventas de Hoy", ordersToday: "Ventas hoy", orders: "Pedidos", pending: "por cobrar",
  avgTicket: "Ticket prom.", receivable: "Por cobrar",
  searchPlaceholder: "Buscar pedido o cliente...", tabAll: "Todos", tabUnpaid: "Por Cobrar", tabPartial: "Parcial", tabPaid: "Pagados",
  period: "Período", presetToday: "Hoy", presetYesterday: "Ayer", preset7Days: "7 días", presetMonth: "Este mes", presetAll: "Todos",
  from: "Desde", to: "Hasta", empty: "No se encontraron ventas", generalClient: "Cliente general",
  owed: "Debe", items: "artículos", detailTitle: "Detalle de la Venta", collectBtn: "Cobrar Pedido",
  payTitle: "Registrar Cobro", pendingDebt: "Deuda pendiente", amountLabel: "Monto a cobrar (USD)",
  payMethod: "Método de Pago", cancel: "Cancelar", confirm: "Confirmar", processing: "Procesando...",
})

const props = defineProps({ initialOrderId: { type: String, default: null } });

// ====== 分页状态 ======
const orders = ref([]);
const orderPage = ref(1);
const orderHasMore = ref(true);
const isLoading = ref(true);
const isLoadingMore = ref(false);
const todayStats = ref({ sales: 0, count: 0, pending: 0, receivable: 0 });

const searchQuery = ref("");
const statusFilter = ref("ALL");
const selectedOrder = ref(null);

const receiptRef = ref(null);
const company = ref({ name: "", rif: "", address: "", phone: "", email: "" });
const companyLine = computed(() => [company.value.rif ? `RIF: ${company.value.rif}` : "", company.value.address].filter(Boolean).join(" · "));
const contactLine = computed(() => [company.value.phone, company.value.email].filter(Boolean).join(" · "));
const refundedAmount = (order) =>
  Math.max(0, Number(order?.refundedAmountUsd ?? order?.refunded_amount_usd ?? 0));
const netOrderTotal = (order) =>
  Math.max(0, Number(order?.totalUsd || order?.total_usd || 0) - refundedAmount(order));
const orderUnpaid = (order) =>
  Math.max(0, Number(order?.totalUsd || 0) - Number(order?.paid_amount_usd || order?.paidAmountUsd || 0) - refundedAmount(order));
const compactMoney = (value) => formatCompactMoney(value);

const totalBs = computed(() => {
  const o = selectedOrder.value;
  if (!o) return 0;
  const net = netOrderTotal(o);
  const explicit = Number(o.totalBs ?? o.total_bs ?? 0);
  const gross = Number(o.totalUsd || 0);
  if (explicit > 0 && gross > 0) return explicit * net / gross;
  return net * Number(o.bcvRate || o.bcv_rate || 0);
});
const isDownloading = ref(false);
const isDownloadingPdf = ref(false);

const translatePaymentStatus = (status) => {
  if (status === 'PAID') return 'PAGADO';
  if (status === 'PARTIAL') return 'ABONADO';
  if (status === 'UNPAID') return 'PENDIENTE';
  return status || 'PENDIENTE';
};

// ====== 分页加载 ======
const presetRange = (key) => {
  const today = veDateKey();
  if (key === "today") return { start: today, end: today };
  if (key === "yesterday") {
    const yesterday = veAddDays(today, -1);
    return { start: yesterday, end: yesterday };
  }
  if (key === "7d") {
    return { start: veAddDays(today, -6), end: today };
  }
  if (key === "month") {
    return { start: veMonthStart(today), end: today };
  }
  return { start: "", end: "" };
};
const initialRange = presetRange("7d");
const historyStart = ref(initialRange.start);
const historyEnd = ref(initialRange.end);
const activePreset = ref("7d");
const showDateRange = ref(false);
const datePresets = computed(() => [
  { key: "today", label: labels.presetToday },
  { key: "yesterday", label: labels.presetYesterday },
  { key: "7d", label: labels.preset7Days },
  { key: "month", label: labels.presetMonth },
  { key: "all", label: labels.presetAll },
]);
const activeDateLabel = computed(() => {
  if (activePreset.value === "custom") {
    return historyStart.value && historyEnd.value ? `${historyStart.value} → ${historyEnd.value}` : labels.period;
  }
  return datePresets.value.find((p) => p.key === activePreset.value)?.label || labels.period;
});
const applyDatePreset = (key) => {
  const range = presetRange(key);
  historyStart.value = range.start;
  historyEnd.value = range.end;
  activePreset.value = key;
  showDateRange.value = false;
  fetchOrders(true);
};
const onCustomDateChange = () => {
  activePreset.value = "custom";
  fetchOrders(true);
};

const fetchOrders = async (reset = false, silent = false) => {
  if (reset) {
    orderPage.value = 1;
    orderHasMore.value = true;
    orders.value = [];
    if (!silent) isLoading.value = true;
  } else {
    if (!orderHasMore.value || isLoadingMore.value) return;
    isLoadingMore.value = true;
  }
  try {
    const params = new URLSearchParams({ page: String(orderPage.value), page_size: "20" });
    if (searchQuery.value.trim()) params.set("q", searchQuery.value.trim());
    if (statusFilter.value !== "ALL") params.set("status", statusFilter.value);
    if (historyStart.value) params.set("start_date", historyStart.value);
    if (historyEnd.value) params.set("end_date", historyEnd.value);


    const res = await apiFetch(`/api/pos/orders/paginated?${params.toString()}`);
    if (res.ok) {
      const data = await res.json();
      orders.value = reset ? data.items : [...orders.value, ...data.items];
      todayStats.value = data.today_stats;
      if (orders.value.length >= data.total) {
        orderHasMore.value = false;
      } else {
        orderHasMore.value = true;
        orderPage.value++;
      }
    }
  } finally {
    isLoading.value = false;
    isLoadingMore.value = false;
  }
};

let searchTimeout = null;
const refresh = () => fetchOrders(true, true);
defineExpose({ refresh });

const handleSearchInput = () => {
  if (searchTimeout) clearTimeout(searchTimeout);
  searchTimeout = setTimeout(() => fetchOrders(true), 500);
};

watch(statusFilter, () => fetchOrders(true));

// ====== 详情 / 收款 ======
const openDetail = (order) => { selectedOrder.value = order; };

const downloadReceipt = async () => {
  if (!receiptRef.value || isDownloading.value) return;
  isDownloading.value = true;
  try {
    await new Promise(r => setTimeout(r, 100));
    const dataUrl = await toPng(receiptRef.value, { pixelRatio: 2, backgroundColor: "#ffffff" });
    const link = document.createElement("a");
    link.download = `Pedido_${selectedOrder.value.orderId}.png`;
    link.href = dataUrl;
    link.click();
  } catch (e) {
    console.error("生成图片失败", e);
    alert(t.common_extra.imageError);
  } finally {
    isDownloading.value = false;
  }
};

const downloadOrderPdf = async () => {
  const order = selectedOrder.value;
  if (!order?.dbId || isDownloadingPdf.value) return;
  isDownloadingPdf.value = true;
  try {
    const res = await apiFetch(`/api/quotations/download/${order.dbId}?source=order`);
    if (!res.ok) throw new Error(await readApiError(res));
    const blob = await res.blob();
    const filename = `Pedido_${order.orderId || order.dbId}.pdf`;
    const file = new File([blob], filename, { type: "application/pdf" });

    if (navigator.canShare?.({ files: [file] })) {
      await navigator.share({ files: [file], title: filename });
      return;
    }

    const href = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = href;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(href), 1000);
  } catch (e) {
    if (e?.name !== "AbortError") {
      showToast(e?.message || localize("Error al generar PDF"), "error");
    }
  } finally {
    isDownloadingPdf.value = false;
  }
};


// ====== 滚动锁定与拖拽关闭逻辑 ======
const dragOffset = ref(0);
const isDragging = ref(false);
let dragStartY = 0;

// 监听弹窗打开/关闭，锁死底层滚动
watch(selectedOrder, (newVal) => {
  if (newVal) {
    document.body.style.overflow = 'hidden';
    dragOffset.value = 0;
  } else {
    document.body.style.overflow = '';
  }
});

const onDragStart = (e) => {
  dragStartY = e.touches[0].clientY;
  isDragging.value = true;
  dragOffset.value = 0;
};

const onDragMove = (e) => {
  if (!isDragging.value) return;
  const currentY = e.touches[0].clientY;
  const diff = currentY - dragStartY;
  
  // 只允许向下拖，不让往上拖
  if (diff > 0) {
    e.preventDefault(); // 阻止浏览器默认的橡皮筋
    dragOffset.value = Math.pow(diff, 1.1); // 加点阻尼感
  }
};

const onDragEnd = () => {
  if (!isDragging.value) return;
  isDragging.value = false;
  
  // 如果拖拽超过 100px，触发关闭
  if (dragOffset.value > 100) {
    selectedOrder.value = null;
  } else {
    dragOffset.value = 0; // 弹回
  }
};

// ====== initialOrderId ======
watch(() => props.initialOrderId, async (newId) => {
  if (!newId) return;
  try {
    const res = await apiFetch(`/api/pos/orders/paginated?q=${encodeURIComponent(newId)}&page=1&page_size=20`);
    if (res.ok) {
      const data = await res.json();
      const target = data.items.find(o => o.orderId === newId);
      if (target) openDetail(target);
      else showToast(localize("Pedido no encontrado"), "error");
    }
  } catch (e) {
    console.error(e);
  }
}, { immediate: true });

// ====== IntersectionObserver ======
const ordersSentinel = ref(null);
let ordersObserver = null;


// ====== 全局左滑手势 ======
const swipeX = ref(0);
const isSwiping = ref(false);
let touchStartX = 0, touchStartY = 0;

const onGlobalTouchStart = (e) => {
  if (selectedOrder.value) {
    touchStartX = e.touches[0].clientX;
    touchStartY = e.touches[0].clientY;
    isSwiping.value = true;
  }
};
const onGlobalTouchMove = (e) => {
  if (!isSwiping.value) return;
  const currentX = e.touches[0].clientX;
  const currentY = e.touches[0].clientY;
  const deltaX = currentX - touchStartX;
  const deltaY = currentY - touchStartY;
  
  if (deltaX > 0 && Math.abs(deltaX) > Math.abs(deltaY) && touchStartX < 50) {
    swipeX.value = Math.pow(deltaX, 1.05);
  }
};
const onGlobalTouchEnd = () => {
  if (!isSwiping.value) return;
  isSwiping.value = false;
  if (swipeX.value > 100) {
    selectedOrder.value = null;
    swipeX.value = 0;
  } else {
    swipeX.value = 0;
  }
};

onMounted(() => {
  fetchOrders(true);
  apiFetch("/api/settings")
    .then((res) => (res.ok ? res.json() : null))
    .then((data) => {
      if (!data) return;
      company.value = {
        name: data.company_name || "",
        rif: data.rif || "",
        address: data.address || "",
        phone: data.phone || "",
        email: data.email || "",
      };
    })
    .catch(() => {});
  window.addEventListener('touchstart', onGlobalTouchStart, { passive: true });
  window.addEventListener('touchmove', onGlobalTouchMove, { passive: false });
  window.addEventListener('touchend', onGlobalTouchEnd, { passive: true });
  
  ordersObserver = new IntersectionObserver((entries) => {
    if (entries[0].isIntersecting && orderHasMore.value && !isLoading.value && !isLoadingMore.value) {
      fetchOrders(false);
    }
  }, { rootMargin: "200px" });
  
  nextTick(() => {
    if (ordersSentinel.value) ordersObserver.observe(ordersSentinel.value);
  });
});

onUnmounted(() => {
  window.removeEventListener('touchstart', onGlobalTouchStart);
  window.removeEventListener('touchmove', onGlobalTouchMove);
  window.removeEventListener('touchend', onGlobalTouchEnd);
  if (ordersObserver) ordersObserver.disconnect();
  if (searchTimeout) clearTimeout(searchTimeout);
});


watch(ordersSentinel, (el) => {
  if (!ordersObserver) return;
  ordersObserver.disconnect();
  if (el) ordersObserver.observe(el);
});
</script>

<style scoped>
.slide-up-enter-active, .slide-up-leave-active { transition: all 0.3s cubic-bezier(0.16, 1, 0.3, 1); }
.slide-up-enter-from, .slide-up-leave-to { opacity: 0; transform: translateY(100%); }
.slide-down-enter-active { transition: all 0.3s cubic-bezier(0.16, 1, 0.3, 1); }
.slide-down-leave-active { transition: all 0.2s ease-in; }
.slide-down-enter-from, .slide-down-leave-to { opacity: 0; transform: translate(-50%, -30px); }
</style>
