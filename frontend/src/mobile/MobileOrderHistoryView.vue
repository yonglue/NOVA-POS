<template>
  <div class="min-h-full bg-surface-raised">
    <!-- 顶部固定区：仅 69px 标题栏吸顶；日期、销售卡、搜索和筛选随内容滚动 -->
    <Teleport defer :to="headerTarget" :disabled="headerTeleportDisabled">
      <header class="flex flex-col gap-2 border-b border-line bg-surface-raised px-3 pb-2 pt-2.5">
      <MobilePageHeader :title="labels.title" :icon="FileText" />
      <MobileLoadingIndicator :active="isRefreshing" :label="$tv('Cargando')" />
    </header>
    </Teleport>

    <div class="relative z-10">
      <!-- 与首页完全一致：标题栏下方 16px 放日期周期，再隔 16px 放本期销售卡 -->
      <div class="px-3 pt-2.5">
        <MobilePeriodPicker
          :preset="activePreset"
          :start-date="historyStart"
          :end-date="historyEnd"
          :show-range-label="false"
          @change="onPeriodChange"
        />
      </div>

      <section class="px-3 pt-2.5">
        <MobileSummaryBanner>
          <template v-if="periodBannerLabel" #header>
            <span
              data-testid="orders-period-badge"
              class="inline-flex items-center gap-1 whitespace-nowrap font-mono text-[10px] font-semibold leading-none tabular-nums text-white/65"
            >
              <CalendarDays :size="11" class="shrink-0 opacity-80" aria-hidden="true" />
              <span>{{ periodBannerLabel }}</span>
            </span>
          </template>
          <div class="min-w-0">
            <p class="truncate text-[10px] font-bold uppercase tracking-wider text-white/75">{{ bannerSalesLabel }}</p>
            <p class="mt-1.5 truncate font-mono text-2xl font-black leading-none tabular-nums text-white" :title="formatMoney(todayStats.sales)">{{ compactMoney(todayStats.sales) }}</p>
          </div>
          <template #meta>
            <div class="min-w-0 text-right">
              <p class="truncate text-[10px] font-bold uppercase tracking-wider text-white/65">{{ labels.orders }}</p>
              <p class="mt-1.5 font-mono text-base font-black leading-none tabular-nums text-white/95">{{ todayStats.count }}</p>
            </div>
          </template>
        </MobileSummaryBanner>
      </section>

      <div class="flex flex-col gap-2 px-3 pt-2">
        <MobileSegment v-model="statusFilter" :options="statusSegmentOptions" />

        <MobileSearchInput
          v-model="searchQuery"
          :placeholder="labels.searchPlaceholder"
          :clear-label="$tv('Limpiar')"
          @input="handleSearchInput"
          @clear="clearSearch"
        />
      </div>

      <!-- 仅首次加载显示骨架屏；筛选/周期/搜索变更保留旧列表 -->
      <div v-if="isLoading && orders.length === 0" class="mt-2 px-3">
        <div class="overflow-hidden rounded-xl border border-line bg-surface shadow-sm">
          <div v-for="i in 6" :key="i" class="animate-pulse border-b border-line/60 px-3 py-2.5 last:border-0">
            <div class="flex items-start justify-between gap-3">
              <div class="min-w-0 flex-1">
                <div class="h-4 w-1/2 rounded bg-surface-muted"></div>
                <div class="mt-2 h-3 w-4/5 rounded bg-surface-muted"></div>
              </div>
              <div class="shrink-0">
                <div class="ml-auto h-4 w-16 rounded bg-surface-muted"></div>
                <div class="ml-auto mt-2 h-3 w-12 rounded bg-surface-muted"></div>
              </div>
            </div>
          </div>
        </div>
      </div>

      <div v-else-if="loadError && orders.length === 0" class="mx-4 mt-4 rounded-xl border border-line bg-surface px-4 py-10 text-center">
        <p class="text-xs font-semibold text-danger">{{ $tv("No se pudieron cargar los datos.") }}</p>
        <MobileButton variant="secondary" size="sm" class="mt-3" @click="fetchOrders(true)">
          {{ $tv("Reintentar") }}
        </MobileButton>
      </div>

      <!-- 订单列表：单卡片分组列表，去掉重复卡片边框，信息更紧凑 -->
      <div
        v-else
        class="mt-2 px-3 pb-1 transition-opacity duration-150"
        :class="isRefreshing ? 'opacity-60' : 'opacity-100'"
        :aria-busy="isRefreshing"
      >
        <MobileEmpty v-if="orders.length === 0" :text="hasActiveFilters ? $tv('No hay pedidos en este filtro.') : labels.empty" />

        <template v-else>
          <div class="overflow-hidden rounded-xl border border-line bg-surface shadow-sm">
            <div
              v-for="order in orders"
              :key="order.orderId"
              role="button"
              tabindex="0"
              @click="openDetail(order)"
              @keydown.enter.prevent="openDetail(order)"
              @keydown.space.prevent="openDetail(order)"
              class="cursor-pointer border-b border-line/60 px-3 py-2.5 transition-colors last:border-0 active:bg-surface-muted focus-visible:bg-surface-muted focus-visible:outline-none"
            >
              <div class="flex items-start justify-between gap-3">
                <div class="min-w-0 flex-1">
                  <h3 class="truncate text-sm font-bold leading-tight text-primary" :title="order.clientName || labels.generalClient">{{ order.clientName || labels.generalClient }}</h3>
                  <div class="mt-1.5 flex min-w-0 flex-wrap items-center gap-x-1.5 gap-y-0.5">
                    <MobileBadge v-if="isFullRefund(order)" tone="danger">{{ $tv("ANULADO") }}</MobileBadge>
                    <MobileBadge v-else :tone="paymentTone(order)">{{ translatePaymentStatus(order.payment_status || order.paymentStatus) }}</MobileBadge>
                    <MobileBadge v-if="hasPartialRefund(order)" tone="warning">{{ $tv("Devuelto") }}</MobileBadge>
                    <span class="min-w-0 text-[10px] text-muted">
                      {{ paymentMethodLabel(order.paymentMethod) || $tv("Sin pago") }} · {{ order.orderId }} · {{ order.items.length }} {{ order.items.length === 1 ? $tv("artículo") : labels.items }}
                    </span>
                  </div>
                </div>
                <div class="min-w-0 max-w-[46%] shrink-0 text-right">
                  <template v-if="isFullRefund(order)">
                    <p class="truncate text-[10px] font-bold uppercase tracking-wider text-warning/80">{{ $tv("Devuelto") }}</p>
                    <p class="truncate font-mono text-[15px] font-black leading-tight tabular-nums text-warning" :title="formatMoney(refundedAmount(order))">{{ formatMoney(refundedAmount(order)) }}</p>
                    <p class="mt-0.5 truncate font-mono text-[10px] text-muted line-through">{{ $tv("Total") }} {{ formatMoney(order.totalUsd) }}</p>
                    <p class="mt-1 truncate font-mono text-[10px] text-muted">{{ formatCardTime(order.time) }}</p>
                  </template>
                  <template v-else-if="orderUnpaid(order) > 0">
                    <p class="truncate text-[10px] font-bold uppercase tracking-wider text-danger/80">{{ labels.owed }}</p>
                    <p class="truncate font-mono text-[15px] font-black leading-tight tabular-nums text-danger" :title="formatMoney(orderUnpaid(order))">{{ formatMoney(orderUnpaid(order)) }}</p>
                    <p class="mt-0.5 truncate font-mono text-[10px] text-muted">{{ $tv("Total") }} {{ formatMoney(netOrderTotal(order)) }}</p>
                    <p class="mt-1 truncate font-mono text-[10px] text-muted">{{ formatCardTime(order.time) }}</p>
                  </template>
                  <template v-else>
                    <p class="truncate font-mono text-[15px] font-black leading-tight tabular-nums text-primary" :title="formatMoney(netOrderTotal(order))">{{ formatMoney(netOrderTotal(order)) }}</p>
                    <p v-if="hasPartialRefund(order)" class="mt-0.5 truncate text-[10px] font-bold text-warning">
                      {{ $tv("Devuelto") }}: {{ formatMoney(refundedAmount(order)) }}
                    </p>
                    <p class="mt-1 truncate font-mono text-[10px] text-muted">{{ formatCardTime(order.time) }}</p>
                  </template>
                </div>
              </div>
            </div>
          </div>

          <!-- 加载更多 loading -->
          <div v-if="isLoadingMore" class="py-4 text-center">
            <div class="inline-block h-6 w-6 animate-spin rounded-full border-2 border-accent/30 border-t-accent"></div>
          </div>

          <div ref="ordersSentinel" data-testid="list-end-sentinel" class="h-10 w-full"></div>
          <ListEndHint :has-data="true" />
        </template>
      </div>
    </div>

    <!-- 详情弹窗 -->
    <MobileDetailSheet
      :open="!!selectedOrder"
      :title="labels.detailTitle"
      body-class="p-4"
      @close="selectedOrder = null"
    >
      <template #actions>
        <template v-if="selectedOrder?.client_phone">
          <MobileIconButton tag="a" tone="accent" :aria-label="$tv('Llamar')" :href="telHref(selectedOrder.client_phone)">
            <Phone :size="18" />
          </MobileIconButton>
          <MobileIconButton tag="a" tone="success" aria-label="WhatsApp" :href="`https://wa.me/${normalizeWhatsApp(selectedOrder.client_phone)}`" target="_blank" rel="noopener">
            <MessageCircle :size="18" />
          </MobileIconButton>
        </template>
        <MobileIconButton tone="solid" :aria-label="$tv('Compartir')" :disabled="isDownloading" @click="downloadReceipt">
          <Share2 :size="18" />
        </MobileIconButton>
      </template>

      <!-- 收据区 -->
      <div ref="receiptRef" class="receipt-paper force-light bg-surface p-5 my-auto rounded-xl border border-line mx-auto w-full max-w-[400px] text-primary shadow-sm">
              <div class="text-center border-b-2 border-line-strong pb-3 mb-3 relative">
                <!-- 已退款水印印章 -->
                <div v-if="selectedOrder.status === 'REFUNDED'" class="absolute inset-0 flex items-center justify-center pointer-events-none z-10 opacity-30 transform -rotate-12">
                  <span class="text-4xl font-black text-danger border-4 border-danger px-4 py-2 rounded-xl tracking-widest uppercase">{{ $tv("ANULADO") }}</span>
                </div>

                <h1 class="text-xl font-black uppercase tracking-tight">{{ company.name }}</h1>
                <p class="text-[10px] text-muted mt-1">{{ companyLine }}</p>
                <p class="text-[10px] text-muted">{{ contactLine }}</p>
                <p class="text-[10px] text-muted">{{ $tv("Fecha") }}: {{ formatDetailTime(selectedOrder.time) }}</p>
                <p class="text-[10px] text-muted font-mono mt-1">{{ $tv("Pedido") }}: {{ selectedOrder.orderId }}</p>
              </div>
              <div class="mb-3">
                <p class="text-[10px] font-bold text-muted uppercase tracking-wider">{{ $tv("Datos del Cliente") }}</p>
                <p class="font-black text-sm mt-0.5">{{ selectedOrder.clientName }}</p>
                <p class="text-xs text-secondary">{{ $tv("Teléfono") }}: {{ selectedOrder.client_phone || 'N/A' }}</p>
              </div>
              <!-- 商品明细区：如果商品过多，内部滚动，不顶出底部的合计 -->
              <div class="max-h-[35vh] overflow-y-auto mb-3 pr-1 [&::-webkit-scrollbar]:hidden">
                <!-- 票据版式（截图导出 PNG 用），非数据表格，不迁 BaseTable -->
<table class="w-full text-left">
                  <thead class="sticky top-0 bg-surface shadow-sm z-10">
                    <tr class="border-b border-line-strong text-[10px] text-muted uppercase">
                      <th class="">{{ $tv("Descripción") }}</th>
                      <th class=" text-center">{{ $tv("Cant") }}</th>
                      <th class=" text-right">{{ $tv('Subtotal') }}</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr v-for="item in selectedOrder.items" :key="item.code" class="border-b border-line text-xs">
                      <td class=" pr-2">
                        <p class="font-bold text-primary">{{ item.name }}</p>
                        <p class="text-[10px] text-muted font-mono">{{ item.code }}</p>
                      </td>
                      <td class=" text-center text-secondary">{{ item.quantity }}</td>
                      <td class=" text-right font-bold text-primary">{{ formatMoney(item.amount ?? item.price * item.quantity) }}</td>
                    </tr>
                  </tbody>
                </table>
              </div>
              <div class="border-t border-line-strong pt-2 text-xs space-y-1">
                <div class="flex justify-between gap-2 text-secondary"><span class="shrink-0">{{ $tv("Base") }}:</span> <span class="min-w-0 break-all text-right">{{ formatMoney(selectedOrder.baseAmountUsd) }}</span></div>
                <div class="flex justify-between gap-2 text-secondary" v-if="selectedOrder.taxAmountUsd > 0"><span class="shrink-0">{{ $tv("IVA") }}:</span> <span class="min-w-0 break-all text-right">{{ formatMoney(selectedOrder.taxAmountUsd) }}</span></div>
                <div v-if="refundedAmount(selectedOrder) > 0" class="flex justify-between gap-2 text-muted"><span class="shrink-0">{{ $tv("Bruto") }}:</span> <span class="min-w-0 break-all text-right">{{ formatMoney(selectedOrder.totalUsd) }}</span></div>
                <div class="flex justify-between gap-2 font-black text-base mt-2 pt-2 border-t border-line-strong"><span class="shrink-0">{{ $tv("Total USD:") }}</span> <span class="min-w-0 break-all text-right">{{ formatMoney(netOrderTotal(selectedOrder)) }}</span></div>
                <div v-if="refundedAmount(selectedOrder) > 0" class="flex justify-between gap-2 font-bold text-warning"><span class="shrink-0">{{ $tv("Devuelto") }}:</span> <span class="min-w-0 break-all text-right">-{{ formatMoney(refundedAmount(selectedOrder)) }}</span></div>
                <div class="flex justify-between gap-2 text-muted"><span class="shrink-0">{{ $tv("Total Bs:") }}</span> <span class="min-w-0 break-all text-right">{{ formatBsAmount(totalBs) }}</span></div>

                <div class="flex justify-between gap-2 font-bold mt-2 text-success"><span class="shrink-0">{{ $tv("Pagado") }}:</span> <span class="min-w-0 break-all text-right">{{ formatMoney(selectedOrder.paid_amount_usd || selectedOrder.paidAmountUsd || 0) }}</span></div>
                <div class="flex justify-between gap-2 font-bold text-danger" v-if="orderPendingBalance(selectedOrder) > 0.009">
                  <span class="shrink-0">{{ $tv("Deuda pendiente:") }}</span>
                  <span class="min-w-0 break-all text-right">{{ formatMoney(orderPendingBalance(selectedOrder)) }}</span>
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
                  <span class="font-bold text-secondary">{{ paymentMethodLabel(selectedOrder.paymentMethod) || '—' }}</span>
                </div>
                <div class="flex justify-between" v-if="selectedOrder.paymentReference">
                  <span>{{ $tv("Nro. Referencia") }}:</span>
                  <span class="font-bold text-secondary">{{ selectedOrder.paymentReference }}</span>
                </div>
              </div>

              <div class="mt-6 text-center text-[10px] text-muted font-bold"> {{ $tv('¡Gracias por su compra!') }} </div>
      </div>

      <template #footer>
        <!-- 移动端只读查看，不提供收款/退款操作 -->
        <div class="flex justify-center">
          <MobileButton variant="secondary" :disabled="isDownloadingPdf" @click="downloadOrderPdf">
            <FileDown :size="16" />
            {{ isDownloadingPdf ? labels.processing : "PDF" }}
          </MobileButton>
        </div>
      </template>
    </MobileDetailSheet>
  </div>

</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, onActivated, onDeactivated, watch, nextTick } from "vue";
import { CalendarDays, FileText, Phone, MessageCircle, Share2, FileDown } from "lucide-vue-next";
import { toPng } from "html-to-image";
import { apiFetch, readApiError } from "../utils/api";
import { fetchMobileCached } from "./offline";
import { formatMoney, formatBsAmount, formatCompactMoney } from "../utils/money";
import { paymentMethodLabel } from "../utils/paymentMethods";
import { useI18n, localizeReactive, localize } from "../composables/useI18n";
import { useNotifications } from "../composables/useNotifications";
import ListEndHint from "../components/ui/ListEndHint.vue";
import { veAddDays, veDateKey, veMonthStart } from "../utils/veDate";
import MobilePageHeader from "./ui/MobilePageHeader.vue";
import { useMobileHeaderSlot } from "./ui/useMobileHeaderSlot.js";
// 顶栏交给布局的固定槽位，页面内不再各写 sticky
const { target: headerTarget, disabled: headerTeleportDisabled } = useMobileHeaderSlot();
import MobileButton from "./ui/MobileButton.vue";
import MobileIconButton from "./ui/MobileIconButton.vue";
import MobileBadge from "./ui/MobileBadge.vue";
import MobileSearchInput from "./ui/MobileSearchInput.vue";
import MobileSegment from "./ui/MobileSegment.vue";
import MobileEmpty from "./ui/MobileEmpty.vue";
import MobileDetailSheet from "./ui/MobileDetailSheet.vue";
import MobilePeriodPicker from "./ui/MobilePeriodPicker.vue";
import MobileLoadingIndicator from "./ui/MobileLoadingIndicator.vue";
import MobileSummaryBanner from "./ui/MobileSummaryBanner.vue";
import { useMobileBack } from "./ui/overlay";
import { formatCompactPeriodRange, formatMobileDateTime } from "./dateFormat";
import { useClientsChanged } from "../composables/useClientsSync";

const { showToast } = useNotifications();
const { currentLang } = useI18n();

const labels = localizeReactive({
  title: "Pedidos", todaySales: "Ventas de Hoy", periodSales: "Ventas del período", totalSales: "Ventas totales", ordersToday: "Ventas hoy", orders: "Pedidos", pending: "por cobrar",
  avgTicket: "Ticket prom.", receivable: "Por cobrar",
  searchPlaceholder: "Buscar pedido o cliente...", tabAll: "Todos", tabUnpaid: "Sin pago", tabPartial: "Parcial", tabPaid: "Pagados",
  period: "Período", presetToday: "Hoy", presetYesterday: "Ayer", preset7Days: "7 días", presetMonth: "Este mes", presetAll: "Todos",
  from: "Desde", to: "Hasta", empty: "No se encontraron pedidos", generalClient: "Cliente general",
  owed: "Debe", items: "artículos", detailTitle: "Detalle del Pedido", collectBtn: "Cobrar Pedido",
  payTitle: "Registrar Cobro", pendingDebt: "Deuda pendiente", amountLabel: "Monto a cobrar (USD)",
  payMethod: "Método de Pago", cancel: "Cancelar", confirm: "Confirmar", processing: "Procesando...",
})

const props = defineProps({
  initialOrderId: { type: String, default: null },
  initialOrder: { type: Object, default: null },
});

// ====== 分页状态 ======
const orders = ref([]);
const orderPage = ref(1);
const orderHasMore = ref(true);
const isLoading = ref(true);
const isLoadingMore = ref(false);
const isRefreshing = ref(false);
const hasLoadedOrders = ref(false);
const loadError = ref(false);
let ordersRequestId = 0;
let lastLoadedAt = 0;
const todayStats = ref({ sales: 0, count: 0, pending: 0, receivable: 0 });
const statusCounts = ref({ ALL: 0, UNPAID: 0, PARTIAL: 0, PAID: 0 });

const searchQuery = ref("");
const statusFilter = ref("ALL");
const selectedOrder = ref(null);

const statusOptions = computed(() => [
  { key: "ALL", label: labels.tabAll, tone: "default", count: statusCounts.value.ALL || 0 },
  { key: "UNPAID", label: labels.tabUnpaid, tone: "danger", count: statusCounts.value.UNPAID || 0 },
  { key: "PARTIAL", label: labels.tabPartial, tone: "warning", count: statusCounts.value.PARTIAL || 0 },
  { key: "PAID", label: labels.tabPaid, tone: "default", count: statusCounts.value.PAID || 0 },
]);
const statusSegmentOptions = computed(() =>
  statusOptions.value.map((option) => ({
    key: option.key,
    label: option.label,
    count: option.count,
    tone: option.tone === "danger" ? "danger" : option.tone === "warning" ? "warning" : "primary",
  })),
);
const paymentTone = (order) => {
  const status = order.payment_status || order.paymentStatus;
  if (status === "PAID") return "success";
  if (status === "UNPAID") return "danger";
  if (status === "PARTIAL") return "warning";
  return "neutral";
};

const receiptRef = ref(null);
const company = ref({ name: "", rif: "", address: "", phone: "", email: "" });
const companyLine = computed(() => [company.value.rif ? `RIF: ${company.value.rif}` : "", company.value.address].filter(Boolean).join(" · "));
const contactLine = computed(() => [company.value.phone, company.value.email].filter(Boolean).join(" · "));
const refundedAmount = (order) =>
  Math.max(0, Number(order?.refundedAmountUsd ?? order?.refunded_amount_usd ?? 0));
const isFullRefund = (order) =>
  order?.status === "REFUNDED" || order?.refund_status === "FULL";
const hasPartialRefund = (order) =>
  !isFullRefund(order) &&
  (order?.refund_status === "PARTIAL" || refundedAmount(order) > 0);
const netOrderTotal = (order) =>
  Math.max(0, Number(order?.totalUsd || order?.total_usd || 0) - refundedAmount(order));
const orderPendingBalance = (order) => {
  if (!order || isFullRefund(order)) return 0;
  return Math.max(
    0,
    Number(order.totalUsd || order.total_usd || 0) -
      Number(order.paid_amount_usd || order.paidAmountUsd || 0) -
      refundedAmount(order),
  );
};
const orderUnpaid = (order) => {
  if (isFullRefund(order)) return 0;
  const explicit = order?.unpaid_usd ?? order?.unpaidUsd;
  if (explicit !== undefined && explicit !== null) return Math.max(0, Number(explicit));
  const status = order?.payment_status || order?.paymentStatus;
  if (status === "PAID") return 0;
  return orderPendingBalance(order);
};

const formatCardTime = (value) => {
  const match = String(value || "").match(/^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})/);
  if (!match) return value || "";
  const lang = currentLang.value;
  if (lang === "zh") return `${match[1]}-${match[2]}-${match[3]} ${match[4]}:${match[5]}`;
  if (lang === "en") return `${match[2]}/${match[3]}/${match[1]} ${match[4]}:${match[5]}`;
  return `${match[3]}/${match[2]} ${match[4]}:${match[5]}`;
};
const formatDetailTime = (value) => formatMobileDateTime(value, currentLang.value);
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
  // 读取 currentLang 让模板跟随语言切换重新渲染
  void currentLang.value;
  if (status === "PAID") return localize("PAGADO");
  if (status === "PARTIAL") return localize("ABONADO");
  if (status === "UNPAID") return localize("PENDIENTE");
  return status || localize("PENDIENTE");
};

const normalizeWhatsApp = (phone) => {
  const digits = String(phone || "").replace(/\D/g, "");
  if (!digits) return "";
  return digits.startsWith("58") ? digits : `58${digits.replace(/^0/, "")}`;
};

const telHref = (phone) => `tel:${String(phone || "").replace(/[^\d+]/g, "")}`;

const localeMap = { es: "es-VE", zh: "zh-CN", en: "en-US" };


// ====== 分页加载 ======
const presetRange = (key) => {
  const today = veDateKey();
  if (key === "today") return { start: today, end: today };
  if (key === "7d") return { start: veAddDays(today, -6), end: today };
  if (key === "month") return { start: veMonthStart(today), end: today };
  if (key === "all") return { start: "", end: "" };
  return { start: today, end: today };
};
const initialRange = presetRange("7d");
const historyStart = ref(initialRange.start);
const historyEnd = ref(initialRange.end);
const activePreset = ref("7d");
const bannerSalesLabel = computed(() => {
  if (activePreset.value === "today") return labels.todaySales;
  return labels.periodSales;
});
const periodBannerLabel = computed(() => {
  if (activePreset.value === "all") return labels.presetAll;
  return formatCompactPeriodRange(historyStart.value, historyEnd.value, currentLang.value);
});
const hasActiveFilters = computed(
  () =>
    statusFilter.value !== "ALL" ||
    Boolean(searchQuery.value.trim()) ||
    activePreset.value !== "7d",
);
const onPeriodChange = ({ preset, start, end }) => {
  activePreset.value = preset;
  historyStart.value = start;
  historyEnd.value = end;
  fetchOrders(true);
};

const fetchOrders = async (reset = false, silent = false, preserveLoaded = false) => {
  let requestId = ordersRequestId;
  const resumePage = orderPage.value;
  const previousCount = orders.value.length;
  if (reset) {
    const initialLoad = !hasLoadedOrders.value;
    requestId = ++ordersRequestId;
    orderPage.value = 1;
    orderHasMore.value = true;
    loadError.value = false;
    isLoadingMore.value = false;
    // 保留旧列表直到新数据返回；只有首屏才清空并显示骨架屏。
    if (!silent) {
      if (initialLoad) {
        orders.value = [];
        isLoading.value = true;
        isRefreshing.value = false;
      } else {
        isRefreshing.value = true;
      }
    }
  } else {
    if (!orderHasMore.value || isLoadingMore.value || isLoading.value || isRefreshing.value) return;
    isLoadingMore.value = true;
  }
  try {
    const params = new URLSearchParams({ page: String(orderPage.value), page_size: "20" });
    if (searchQuery.value.trim()) params.set("q", searchQuery.value.trim());
    if (statusFilter.value !== "ALL") params.set("status", statusFilter.value);
    if (historyStart.value) params.set("start_date", historyStart.value);
    if (historyEnd.value) params.set("end_date", historyEnd.value);

    const res = await fetchMobileCached(`/api/pos/orders/paginated?${params.toString()}`);
    if (!res.ok) throw new Error("orders_load_failed");
    const data = res.data || {};
    if (requestId !== ordersRequestId) return;
    const items = Array.isArray(data.items) ? data.items : [];
    const total = Number(data.total || 0);
    const orderKey = (order) => order?.orderId ?? order?.id;
    if (reset && preserveLoaded && previousCount > items.length) {
      // 切回页面只刷新第一页并与已加载的后续页合并，避免列表缩短和滚动跳动。
      const freshKeys = new Set(items.map(orderKey));
      const tail = orders.value.filter((order) => !freshKeys.has(orderKey(order)));
      orders.value = [...items, ...tail];
      orderPage.value = resumePage;
      orderHasMore.value = orders.value.length < total;
    } else if (reset) {
      orders.value = items;
      if (orders.value.length >= total) {
        orderHasMore.value = false;
      } else {
        orderHasMore.value = true;
        orderPage.value++;
      }
    } else {
      const seenKeys = new Set(orders.value.map(orderKey));
      orders.value = [...orders.value, ...items.filter((order) => !seenKeys.has(orderKey(order)))];
      if (orders.value.length >= total) {
        orderHasMore.value = false;
      } else {
        orderHasMore.value = true;
        orderPage.value++;
      }
    }
    hasLoadedOrders.value = true;
    lastLoadedAt = Date.now();
    todayStats.value = data.today_stats || todayStats.value;
    statusCounts.value = data.status_counts || statusCounts.value;
    loadError.value = false;
  } catch (error) {
    if (requestId !== ordersRequestId) return;
    console.error(error);
    if (reset && !hasLoadedOrders.value) {
      loadError.value = true;
    } else {
      showToast(localize("No se pudieron cargar los datos."), "error");
    }
  } finally {
    if (requestId === ordersRequestId) {
      isLoading.value = false;
      isRefreshing.value = false;
      isLoadingMore.value = false;
    }
  }
};

let searchTimeout = null;
const refresh = () => fetchOrders(true, true, true);
defineExpose({ refresh });

useClientsChanged(() => {
  refresh();
});

const handleSearchInput = () => {
  if (searchTimeout) clearTimeout(searchTimeout);
  searchTimeout = setTimeout(() => {
    searchTimeout = null;
    fetchOrders(true);
  }, 500);
};

const clearSearch = () => {
  if (searchTimeout) {
    clearTimeout(searchTimeout);
    searchTimeout = null;
  }
  fetchOrders(true);
};

watch(statusFilter, () => {
  if (searchTimeout) {
    clearTimeout(searchTimeout);
    searchTimeout = null;
  }
  fetchOrders(true);
});

// ====== 详情 / 收款 ======
const openDetail = (order) => { selectedOrder.value = order; };

const downloadReceipt = async () => {
  if (!receiptRef.value || !selectedOrder.value || isDownloading.value) return;
  isDownloading.value = true;
  try {
    await new Promise((r) => setTimeout(r, 100));
    const dataUrl = await toPng(receiptRef.value, { pixelRatio: 2, backgroundColor: "#ffffff" });
    const filename = `Pedido_${selectedOrder.value.orderId}.png`;
    const blob = await (await fetch(dataUrl)).blob();
    const file = new File([blob], filename, { type: "image/png" });

    if (navigator.canShare?.({ files: [file] })) {
      await navigator.share({ files: [file], title: filename });
      return;
    }

    const href = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.download = filename;
    link.href = href;
    document.body.appendChild(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(href), 1000);
  } catch (e) {
    if (e?.name !== "AbortError") {
      console.error("生成图片失败", e);
      showToast(localize("No se pudo generar"), "error");
    }
  } finally {
    isDownloading.value = false;
  }
};

const downloadOrderPdf = async () => {
  const order = selectedOrder.value;
  if (!order || isDownloadingPdf.value) return;
  if (!order.dbId) {
    showToast(localize("No se pudo generar el PDF."), "error");
    return;
  }
  isDownloadingPdf.value = true;
  try {
    void currentLang.value;
    const res = await apiFetch(`/api/quotations/download/${order.dbId}?source=order&lang=${encodeURIComponent(currentLang.value || "es")}`);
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


// ====== initialOrderId ======
const isViewActive = ref(true);
let initialOrderRequestId = 0;

watch([() => props.initialOrderId, () => props.initialOrder], async ([newId, newOrder]) => {
  const requestId = ++initialOrderRequestId;
  if (!newId) return;
  // 从首页/客户详情带过来的完整订单：立即打开详情，不闪列表、不等接口。
  if (newOrder && newOrder.orderId === newId) {
    openDetail(newOrder);
    return;
  }
  if (!isViewActive.value) return;
  try {
    const res = await fetchMobileCached(`/api/pos/orders/paginated?q=${encodeURIComponent(newId)}&page=1&page_size=20`);
    if (!res.ok) throw new Error("order_lookup_failed");
    const data = res.data || {};
    if (requestId !== initialOrderRequestId || !isViewActive.value) return;
    const target = (Array.isArray(data.items) ? data.items : []).find((o) => o.orderId === newId);
    if (target) openDetail(target);
    else showToast(localize("Pedido no encontrado"), "error");
  } catch (e) {
    if (requestId !== initialOrderRequestId || !isViewActive.value) return;
    console.error(e);
    showToast(localize("No se pudieron cargar los datos."), "error");
  }
}, { immediate: true });

// ====== IntersectionObserver ======
const ordersSentinel = ref(null);
let ordersObserver = null;

onMounted(() => {
  fetchOrders(true);
  fetchMobileCached("/api/settings")
    .then((res) => (res.ok ? res.data : null))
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

  ordersObserver = new IntersectionObserver((entries) => {
    if (entries[0].isIntersecting && orderHasMore.value && !isLoading.value && !isLoadingMore.value && !isRefreshing.value) {
      fetchOrders(false);
    }
  }, { rootMargin: "200px" });
  
  nextTick(() => {
    if (ordersSentinel.value) ordersObserver.observe(ordersSentinel.value);
  });
});

onUnmounted(() => {
  if (ordersObserver) ordersObserver.disconnect();
  if (searchTimeout) clearTimeout(searchTimeout);
});

const ACTIVATE_REFRESH_MS = 30_000;
let hasActivated = false;
onActivated(() => {
  isViewActive.value = true;
  if (!hasActivated) {
    hasActivated = true;
    return;
  }
  if (lastLoadedAt && Date.now() - lastLoadedAt < ACTIVATE_REFRESH_MS) return;
  refresh();
});

onDeactivated(() => {
  isViewActive.value = false;
  initialOrderRequestId += 1;
  selectedOrder.value = null;
});


watch(ordersSentinel, (el) => {
  if (!ordersObserver) return;
  ordersObserver.disconnect();
  if (el) ordersObserver.observe(el);
});
</script>
