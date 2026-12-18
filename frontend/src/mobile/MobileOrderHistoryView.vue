<template>
  <div 
    class="min-h-full bg-surface-raised relative"
  >
    <!-- 内容包裹层 -->
    <div 
      class="relative z-10 bg-surface-raised flex flex-col min-h-full"
    >
      <!-- 顶部固定区 -->
      <div class="sticky top-0 z-10 bg-surface-raised/90 backdrop-blur-xl px-4 pt-4 pb-3 border-b border-line flex flex-col gap-3">
      <MobilePageHeader :title="labels.title" :icon="FileText" />

      <!-- 今日看板：一行三个数字（今日销售 / 单数 / 应收） -->
      <div class="rounded-xl bg-gradient-to-r from-accent to-accent-hover px-4 py-2.5 shadow-sm">
        <div class="flex items-center justify-between gap-3">
          <div class="min-w-0">
            <p class="text-[10px] font-bold uppercase tracking-wider text-white/75">{{ bannerSalesLabel }}</p>
            <p class="mt-0.5 truncate font-mono text-xl font-black leading-tight tabular-nums text-white" :title="formatMoney(todayStats.sales)">{{ compactMoney(todayStats.sales) }}</p>
          </div>
          <div class="flex shrink-0 items-center gap-3 border-l border-white/20 pl-3">
            <div class="max-w-[96px] text-right">
              <p class="truncate text-[10px] font-bold uppercase tracking-wider text-white/65">{{ labels.orders }}</p>
              <p class="mt-0.5 truncate font-mono text-base font-black leading-tight text-white/95">{{ todayStats.count }}</p>
            </div>
            <div class="max-w-[96px] text-right">
              <p class="truncate text-[10px] font-bold uppercase tracking-wider text-white/65">{{ labels.receivable }}</p>
              <p class="mt-0.5 truncate font-mono text-base font-black leading-tight" :class="todayStats.receivable ? 'text-warning' : 'text-white/95'" :title="formatMoney(todayStats.receivable || 0)">{{ compactMoney(todayStats.receivable || 0) }}</p>
            </div>
          </div>
        </div>
      </div>

      <!-- 状态过滤：与 Inventario 一致的胶囊按钮 -->
      <div class="flex items-center gap-2">
        <MobileChip
          v-for="option in statusOptions"
          :key="option.key"
          block
          :active="statusFilter === option.key"
          :tone="option.tone"
          @click="statusFilter = option.key"
        >
          <span class="truncate text-[10px]">{{ option.label }}</span>
          <span class="shrink-0 font-mono text-sm font-black tabular-nums">{{ option.count }}</span>
        </MobileChip>
      </div>

      <!-- 搜索框 (移到下方) -->
      <MobileSearchInput
        v-model="searchQuery"
        :placeholder="labels.searchPlaceholder"
        :clear-label="$tv('Limpiar')"
        @input="handleSearchInput"
        @clear="fetchOrders(true)"
      />

      <!-- 日期筛选折叠进 "Período" 按钮，选中预设后自动收起 -->
      <div class="flex flex-col gap-2">
        <MobileButton
          variant="secondary"
          block
          :class="showDateRange ? 'border-accent text-accent' : ''"
          @click="showDateRange = !showDateRange"
        >
          <CalendarDays :size="15" class="shrink-0 text-accent" />
          <span class="min-w-0 truncate">{{ labels.period }}: {{ activeDateLabel }}</span>
          <ChevronDown :size="15" class="shrink-0 text-muted transition-transform" :class="showDateRange ? 'rotate-180' : ''" />
        </MobileButton>
        <div v-if="showDateRange" class="space-y-2 rounded-xl border border-line bg-surface p-2.5">
          <div class="flex flex-wrap gap-1.5">
            <MobileChip
              v-for="preset in datePresets"
              :key="preset.key"
              :active="activePreset === preset.key"
              @click="applyDatePreset(preset.key)"
            >
              {{ preset.label }}
            </MobileChip>
          </div>
          <BaseDateRange
            v-model:start-date="historyStart"
            v-model:end-date="historyEnd"
            test-id="mobile-history-date"
            :show-presets="false"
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

      <div v-else-if="loadError" class="mx-4 mt-4 rounded-xl border border-line bg-surface px-4 py-10 text-center">
        <p class="text-xs font-semibold text-danger">{{ $tv("No se pudieron cargar los datos.") }}</p>
        <MobileButton variant="secondary" size="sm" class="mt-3" @click="fetchOrders(true)">
          {{ $tv("Reintentar") }}
        </MobileButton>
      </div>

      <!-- 订单列表 -->
      <div v-else class="px-4 mt-4 space-y-3">
        <MobileEmpty v-if="orders.length === 0" :text="hasActiveFilters ? $tv('No hay pedidos en este filtro.') : labels.empty" />

        <template v-else>
          <div
            v-for="order in orders"
            :key="order.orderId"
            role="button"
            tabindex="0"
            @click="openDetail(order)"
            @keydown.enter.prevent="openDetail(order)"
            @keydown.space.prevent="openDetail(order)"
            class="bg-surface rounded-xl p-3 border border-line shadow-sm active:scale-[0.98] transition-transform cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/40"
          >
            <div class="flex justify-between items-start gap-3">
              <div class="flex-1 min-w-0">
                <h3 class="font-black text-[15px] leading-tight text-primary truncate">{{ order.clientName || labels.generalClient }}</h3>
                <div class="flex items-center gap-2 mt-1 min-w-0 flex-wrap">
                  <MobileBadge v-if="isFullRefund(order)" tone="danger">{{ $tv("ANULADO") }}</MobileBadge>
                  <MobileBadge v-else :tone="paymentTone(order)">{{ translatePaymentStatus(order.payment_status || order.paymentStatus) }}</MobileBadge>
                  <MobileBadge v-if="hasPartialRefund(order)" tone="warning">{{ $tv("Devuelto") }}</MobileBadge>
                  <p class="text-[10px] text-muted font-mono truncate">{{ formatCardTime(order.time) }}</p>
                </div>
                <p class="mt-1 truncate text-[10px] text-muted">{{ paymentMethodLabel(order.paymentMethod) || $tv("Sin pago") }}</p>
              </div>
              <div class="text-right shrink-0 min-w-0 max-w-[48%]">
                <template v-if="isFullRefund(order)">
                  <p class="text-[9px] font-bold uppercase tracking-wider text-warning/80">{{ $tv("Devuelto") }}</p>
                  <p class="font-black text-lg leading-tight font-mono tabular-nums text-warning truncate" :title="formatMoney(refundedAmount(order))">{{ formatMoney(refundedAmount(order)) }}</p>
                  <p class="mt-0.5 text-[10px] text-muted font-mono truncate line-through">{{ $tv("Total") }} {{ formatMoney(order.totalUsd) }}</p>
                </template>
                <template v-else-if="orderUnpaid(order) > 0">
                  <p class="text-[9px] font-bold uppercase tracking-wider text-danger/80">{{ labels.owed }}</p>
                  <p class="font-black text-lg leading-tight font-mono tabular-nums text-danger truncate" :title="formatMoney(orderUnpaid(order))">{{ formatMoney(orderUnpaid(order)) }}</p>
                  <p class="mt-0.5 text-[10px] text-muted font-mono truncate">{{ $tv("Total") }} {{ formatMoney(netOrderTotal(order)) }}</p>
                </template>
                <template v-else>
                  <p class="font-bold text-sm font-mono tabular-nums truncate text-secondary" :title="formatMoney(netOrderTotal(order))">{{ formatMoney(netOrderTotal(order)) }}</p>
                </template>
                <p v-if="hasPartialRefund(order)" class="text-[10px] text-warning font-bold mt-0.5 truncate">
                  {{ $tv("Devuelto") }}: {{ formatMoney(refundedAmount(order)) }}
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
        <MobileIconButton tone="solid" :aria-label="$tv('Descargar')" :disabled="isDownloading" @click="downloadReceipt">
          <Download :size="18" />
        </MobileIconButton>
      </template>

      <!-- 收据区 -->
      <div ref="receiptRef" class="receipt-paper bg-surface p-5 my-auto rounded-xl border border-line mx-auto w-full max-w-[400px] text-black shadow-sm">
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
import { FileText, Phone, MessageCircle, Download, FileDown, CalendarDays, ChevronDown } from "lucide-vue-next";
import { toPng } from "html-to-image";
import { apiFetch, readApiError } from "../utils/api";
import { formatMoney, formatBsAmount, formatCompactMoney } from "../utils/money";
import { paymentMethodLabel } from "../utils/paymentMethods";
import BaseDateRange from "../components/ui/BaseDateRange.vue";
import { useI18n, localizeReactive, localize } from "../composables/useI18n";
import { useNotifications } from "../composables/useNotifications";
import ListEndHint from "../components/ui/ListEndHint.vue";
import { veAddDays, veDateKey, veMonthStart } from "../utils/veDate";
import MobilePageHeader from "./ui/MobilePageHeader.vue";
import MobileButton from "./ui/MobileButton.vue";
import MobileIconButton from "./ui/MobileIconButton.vue";
import MobileChip from "./ui/MobileChip.vue";
import MobileBadge from "./ui/MobileBadge.vue";
import MobileSearchInput from "./ui/MobileSearchInput.vue";
import MobileEmpty from "./ui/MobileEmpty.vue";
import MobileDetailSheet from "./ui/MobileDetailSheet.vue";
import { useMobileBack } from "./ui/overlay";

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

const props = defineProps({ initialOrderId: { type: String, default: null } });

// ====== 分页状态 ======
const orders = ref([]);
const orderPage = ref(1);
const orderHasMore = ref(true);
const isLoading = ref(true);
const isLoadingMore = ref(false);
const loadError = ref(false);
let ordersRequestId = 0;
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
const formatRangeDate = (iso) => {
  if (!iso) return "";
  const [year, month, day] = iso.split("-").map(Number);
  if (!year || !month || !day) return iso;
  try {
    return new Date(year, month - 1, day).toLocaleDateString(localeMap[currentLang.value] || "es-VE", {
      day: "numeric",
      month: "short",
      year: "numeric",
    });
  } catch {
    return iso;
  }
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
const bannerSalesLabel = computed(() => {
  if (activePreset.value === "today") return labels.todaySales;
  if (activePreset.value === "all") return labels.totalSales;
  return labels.periodSales;
});
const activeDateLabel = computed(() => {
  if (activePreset.value === "custom") {
    return historyStart.value && historyEnd.value
      ? `${formatRangeDate(historyStart.value)} → ${formatRangeDate(historyEnd.value)}`
      : labels.period;
  }
  return datePresets.value.find((p) => p.key === activePreset.value)?.label || labels.period;
});
const hasActiveFilters = computed(
  () =>
    statusFilter.value !== "ALL" ||
    Boolean(searchQuery.value.trim()) ||
    activePreset.value !== "all",
);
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
  showDateRange.value = false;
  fetchOrders(true);
};

useMobileBack(
  () => showDateRange.value,
  () => {
    showDateRange.value = false;
  },
);

const fetchOrders = async (reset = false, silent = false) => {
  let requestId = ordersRequestId;
  if (reset) {
    requestId = ++ordersRequestId;
    orderPage.value = 1;
    orderHasMore.value = true;
    loadError.value = false;
    isLoadingMore.value = false;
    orders.value = [];
    if (!silent) isLoading.value = true;
  } else {
    if (!orderHasMore.value || isLoadingMore.value || isLoading.value) return;
    isLoadingMore.value = true;
  }
  try {
    const params = new URLSearchParams({ page: String(orderPage.value), page_size: "20" });
    if (searchQuery.value.trim()) params.set("q", searchQuery.value.trim());
    if (statusFilter.value !== "ALL") params.set("status", statusFilter.value);
    if (historyStart.value) params.set("start_date", historyStart.value);
    if (historyEnd.value) params.set("end_date", historyEnd.value);

    const res = await apiFetch(`/api/pos/orders/paginated?${params.toString()}`, { silent: true });
    if (!res.ok) throw new Error("orders_load_failed");
    const data = await res.json();
    if (requestId !== ordersRequestId) return;
    const items = Array.isArray(data.items) ? data.items : [];
    orders.value = reset ? items : [...orders.value, ...items];
    todayStats.value = data.today_stats || todayStats.value;
    statusCounts.value = data.status_counts || statusCounts.value;
    if (orders.value.length >= Number(data.total || 0)) {
      orderHasMore.value = false;
    } else {
      orderHasMore.value = true;
      orderPage.value++;
    }
    loadError.value = false;
  } catch (error) {
    if (requestId !== ordersRequestId) return;
    console.error(error);
    if (reset) {
      loadError.value = true;
    } else {
      showToast(localize("No se pudieron cargar los datos."), "error");
    }
  } finally {
    if (requestId === ordersRequestId) {
      isLoading.value = false;
      isLoadingMore.value = false;
    }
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

watch(() => props.initialOrderId, async (newId) => {
  const requestId = ++initialOrderRequestId;
  if (!newId || !isViewActive.value) return;
  try {
    const res = await apiFetch(`/api/pos/orders/paginated?q=${encodeURIComponent(newId)}&page=1&page_size=20`, { silent: true });
    if (!res.ok) throw new Error("order_lookup_failed");
    const data = await res.json();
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
  if (ordersObserver) ordersObserver.disconnect();
  if (searchTimeout) clearTimeout(searchTimeout);
});

onActivated(() => {
  isViewActive.value = true;
});

onDeactivated(() => {
  isViewActive.value = false;
  initialOrderRequestId += 1;
  showDateRange.value = false;
  selectedOrder.value = null;
});


watch(ordersSentinel, (el) => {
  if (!ordersObserver) return;
  ordersObserver.disconnect();
  if (el) ordersObserver.observe(el);
});
</script>
