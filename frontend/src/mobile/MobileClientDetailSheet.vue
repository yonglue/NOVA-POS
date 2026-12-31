<template>
  <MobileDetailSheet
    :open="open"
    :title="labels.detailTitle"
    body-class="p-4 space-y-3"
    @close="$emit('close')"
  >
    <template v-if="client">
      <div class="flex items-start gap-3">
        <div class="flex h-14 w-14 shrink-0 items-center justify-center rounded-full bg-gradient-to-tr from-accent to-accent-hover text-2xl font-black text-white shadow-sm">
          {{ (clientDisplayName(client) || '?').charAt(0).toUpperCase() }}
        </div>
        <div class="min-w-0 flex-1 pt-0.5">
          <div class="flex flex-wrap items-center gap-2">
            <h1 class="truncate font-mono text-lg font-bold text-primary">{{ client.client_code || 'S/N' }}</h1>
            <MobileBadge
              :tone="clientTier === 'Normal' ? 'neutral' : 'accent'"
              class="max-w-[120px] truncate"
              data-testid="client-tier-badge"
            >{{ $tv(clientTier) }}</MobileBadge>
            <MobileBadge
              v-if="taxAgentLabel"
              tone="warning"
              class="max-w-[140px] truncate"
              data-testid="client-tax-badge"
            >{{ taxAgentLabel }}</MobileBadge>
          </div>
          <p class="mt-0.5 line-clamp-2 text-sm font-bold leading-snug text-primary">{{ clientDisplayName(client) }}</p>
          <p v-if="clientSecondaryName(client)" class="mt-0.5 truncate text-[11px] text-muted">{{ clientSecondaryName(client) }}</p>
        </div>
      </div>

      <MobileSummaryBanner tone="danger">
        <p class="truncate text-[10px] font-bold uppercase tracking-wider text-white/75">{{ labels.currentDebt }}</p>
        <h2 class="mt-1.5 truncate font-mono text-2xl font-black leading-none tabular-nums text-white" :title="formatMoney(client.debt)">{{ formatMoney(client.debt) }}</h2>
        <template #meta>
          <div class="min-w-0 text-right">
            <p class="truncate text-[10px] font-bold uppercase tracking-wider text-white/65">{{ localize("Descuento") }}</p>
            <p class="mt-1.5 font-mono text-base font-black leading-none tabular-nums text-white/95">{{ formatDiscountPercent(client.discount_percent || 0) }}</p>
          </div>
        </template>
      </MobileSummaryBanner>

      <div
        v-if="hasDebtDrift"
        role="alert"
        class="flex items-center gap-1.5 rounded-xl border border-warning/30 bg-warning/10 px-3 py-2 text-[11px] font-bold text-warning"
        data-testid="client-debt-drift"
      >
        <AlertTriangle :size="14" class="shrink-0" />
        <span>{{ $tv('Difiere del estado de cuenta') }} {{ formatMoney(debtDriftAbs) }}</span>
      </div>

      <div v-if="pendingPayments.length" class="rounded-xl border border-warning/30 bg-warning/10 p-3" data-testid="client-pending-payments">
        <p class="text-[10px] font-bold uppercase tracking-wider text-warning">{{ labels.paymentPending }}</p>
        <div v-for="pay in pendingPayments" :key="pay.request_id" class="mt-2 border-t border-warning/20 pt-2 first:border-0 first:pt-0">
          <div class="flex items-center justify-between gap-2">
            <div class="min-w-0">
              <p class="font-mono text-sm font-black text-primary">
                {{ pay.currency === 'BS' ? formatBsAmount(pay.amount) : formatMoney(pay.amount) }}
              </p>
              <p class="text-[10px] text-muted">{{ paymentMethodLabel(pay.payment_method) }}</p>
            </div>
            <MobileBadge :tone="pay.sync_error ? 'danger' : 'warning'">
              {{ pay.sync_error ? labels.paymentFailed : labels.paymentPending }}
            </MobileBadge>
          </div>
          <p v-if="pay.sync_error" class="mt-1.5 break-words rounded-lg bg-danger/10 px-2 py-1.5 text-[10px] font-semibold leading-relaxed text-danger">
            {{ pay.sync_error }}
          </p>
        </div>
      </div>

      <div class="space-y-3 rounded-xl border border-line bg-surface p-3">
        <MobileSectionTitle :title="labels.clientData" />
        <div v-if="client.phone" class="grid grid-cols-2 gap-2">
          <a :href="telHref(client.phone)" class="flex flex-col items-center justify-center gap-1 rounded-full border border-line bg-surface-raised py-2.5 text-accent active:scale-95">
            <Phone :size="17" />
            <span class="text-[10px] font-bold">{{ labels.call }}</span>
          </a>
          <button @click="sendMobileWhatsApp" class="flex flex-col items-center justify-center gap-1 rounded-full border border-success/30 bg-success/10 py-2.5 text-success active:scale-95">
            <MessageCircle :size="17" />
            <span class="text-[10px] font-bold">WhatsApp</span>
          </button>
        </div>
        <div class="grid grid-cols-2 gap-2 text-xs">
          <div
            role="button"
            :tabindex="isCopyableValue(client.phone) ? 0 : -1"
            :aria-disabled="!isCopyableValue(client.phone)"
            @click="copyToClipboard(client.phone)"
            @keydown.enter.prevent="copyToClipboard(client.phone)"
            @keydown.space.prevent="copyToClipboard(client.phone)"
            class="min-w-0 rounded-lg p-1.5 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/40"
            :class="isCopyableValue(client.phone) ? 'cursor-pointer active:bg-surface-muted' : 'cursor-default'"
          >
            <p class="text-[10px] uppercase text-muted">{{ labels.phone }}</p>
            <p data-testid="client-phone-display" class="mt-0.5 truncate font-mono font-bold text-primary">{{ client.phone || '-' }}</p>
          </div>
          <div
            role="button"
            :tabindex="isCopyableValue(client.rif_or_cedula) ? 0 : -1"
            :aria-disabled="!isCopyableValue(client.rif_or_cedula)"
            @click="copyToClipboard(client.rif_or_cedula)"
            @keydown.enter.prevent="copyToClipboard(client.rif_or_cedula)"
            @keydown.space.prevent="copyToClipboard(client.rif_or_cedula)"
            class="min-w-0 rounded-lg p-1.5 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/40"
            :class="isCopyableValue(client.rif_or_cedula) ? 'cursor-pointer active:bg-surface-muted' : 'cursor-default'"
          >
            <p class="text-[10px] uppercase text-muted">{{ $tv("RIF") }}</p>
            <p class="mt-0.5 truncate font-mono font-bold text-primary">{{ client.rif_or_cedula || '-' }}</p>
          </div>
          <div v-if="taxAgentLabel" class="rounded-lg p-1.5" data-testid="client-tax-condition">
            <p class="text-[10px] uppercase text-muted">{{ $tv("Condición fiscal") }}</p>
            <p class="mt-0.5 truncate text-[11px] font-bold text-warning">{{ taxAgentLabel }}</p>
          </div>
          <div v-if="showSpeValidity" class="rounded-lg p-1.5" data-testid="client-spe-validity">
            <p class="text-[10px] uppercase text-muted">{{ $tv("Vigencia SPE") }}</p>
            <p class="mt-0.5 truncate font-mono font-bold text-primary">{{ formatDateOnly(client.spe_valid_until) }}</p>
          </div>
          <div class="rounded-lg p-1.5" data-testid="client-bcv-rate">
            <p class="text-[10px] uppercase text-muted">{{ $tv("Tasa BCV") }}</p>
            <p class="mt-0.5 truncate font-mono font-bold text-primary">{{ formatRate(bcvRate) }}</p>
          </div>
          <div v-if="clientCreditControlEnabled" class="rounded-lg p-1.5">
            <p class="text-[10px] uppercase text-muted">{{ labels.creditLimit }}</p>
            <p class="mt-0.5 truncate font-mono font-bold text-primary">
              {{ Number(client.credit_limit || 0) > 0 ? formatMoney(client.credit_limit) : $tv('Sin límite') }}
            </p>
          </div>
          <div v-if="clientCreditControlEnabled" class="rounded-lg p-1.5">
            <p class="text-[10px] uppercase text-muted">{{ labels.paymentTerms }}</p>
            <p class="mt-0.5 font-bold text-primary">
              {{ Number(client.payment_terms || 0) > 0 ? `${client.payment_terms} ${labels.days}` : $tv('Sin plazo') }}
            </p>
          </div>
          <div class="col-span-2 p-1.5">
            <p class="text-[10px] uppercase text-muted">{{ labels.address }}</p>
            <p class="mt-0.5 text-[11px] font-bold leading-relaxed text-primary">{{ client.address || '-' }}</p>
          </div>
          <div v-if="client.notes" class="col-span-2 p-1.5">
            <p class="text-[10px] uppercase text-muted">{{ labels.notes }}</p>
            <p class="mt-0.5 text-[11px] font-semibold leading-relaxed text-secondary">{{ client.notes }}</p>
          </div>
        </div>
      </div>

      <div v-if="detailError" class="rounded-xl border border-danger/30 bg-danger/10 px-3 py-3 text-center">
        <p class="text-xs font-semibold text-danger">{{ $tv("No se pudieron cargar los datos.") }}</p>
        <MobileButton variant="secondary" size="sm" class="mt-2" @click="$emit('retry-detail')">
          {{ $tv("Reintentar") }}
        </MobileButton>
      </div>

      <div v-if="isDetailLoading" class="space-y-3 animate-pulse">
        <div class="h-24 rounded-xl border border-line bg-surface"></div>
        <div class="h-32 rounded-xl border border-line bg-surface"></div>
      </div>

      <template v-else>
        <div v-if="currentAging" class="rounded-xl border border-line bg-surface p-3">
          <MobileSectionTitle :title="labels.agingTitle" class="mb-2" />
          <div class="grid grid-cols-2 gap-2">
            <div class="min-w-0 rounded-lg bg-surface-raised px-2.5 py-2">
              <p class="text-[11px] font-bold uppercase leading-tight text-muted">{{ labels.agingCurrent }}</p>
              <p class="mt-1 font-mono text-[15px] font-black leading-none tabular-nums text-primary" :title="formatMoney(currentAging.current)">{{ formatMoney(currentAging.current) }}</p>
            </div>
            <div class="min-w-0 rounded-lg bg-surface-raised px-2.5 py-2">
              <p class="text-[11px] font-bold uppercase leading-tight text-muted">{{ labels.aging1_30 }}</p>
              <p class="mt-1 font-mono text-[15px] font-black leading-none tabular-nums text-warning" :title="formatMoney(currentAging.overdue_1_30)">{{ formatMoney(currentAging.overdue_1_30) }}</p>
            </div>
            <div class="min-w-0 rounded-lg bg-surface-raised px-2.5 py-2">
              <p class="text-[11px] font-bold uppercase leading-tight text-muted">{{ labels.aging31_60 }}</p>
              <p class="mt-1 font-mono text-[15px] font-black leading-none tabular-nums text-danger" :title="formatMoney(currentAging.overdue_31_60)">{{ formatMoney(currentAging.overdue_31_60) }}</p>
            </div>
            <div class="min-w-0 rounded-lg bg-surface-raised px-2.5 py-2">
              <p class="text-[11px] font-bold uppercase leading-tight text-muted">{{ labels.aging60Plus }}</p>
              <p class="mt-1 font-mono text-[15px] font-black leading-none tabular-nums text-danger" :title="formatMoney(currentAging.overdue_60_plus)">{{ formatMoney(currentAging.overdue_60_plus) }}</p>
            </div>
          </div>
        </div>

        <div
          v-if="currentAging && currentAging.unpaid_order_count > 0"
          class="flex items-center justify-between gap-3 rounded-xl border border-line bg-surface p-3"
        >
          <div class="min-w-0">
            <p class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.nearestDue }}</p>
            <p class="mt-0.5 font-mono text-sm font-black" :class="currentAging.nearest_due_date ? 'text-primary' : 'text-muted'">
              {{ currentAging.nearest_due_date ? formatDateOnly(currentAging.nearest_due_date) : labels.noDueDate }}
            </p>
            <p v-if="Number(currentAging.nearest_due_amount || 0) > 0" class="mt-0.5 font-mono text-[10px] text-muted">
              {{ formatMoney(currentAging.nearest_due_amount) }}
            </p>
          </div>
          <div class="shrink-0 text-right">
            <p class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.overdueStatus }}</p>
            <p v-if="Number(currentAging.max_overdue_days || 0) > 0" class="mt-0.5 font-mono text-sm font-black text-danger">
              {{ currentAging.max_overdue_days }} {{ labels.overdueDays }}
            </p>
            <p v-else class="mt-0.5 text-xs font-bold text-success">{{ labels.upToDate }}</p>
          </div>
        </div>

        <div v-if="canViewOrders || canPay" class="space-y-2">
          <MobileSectionTitle :title="labels.orderHistory">
            <template #right>
              <MobileButton variant="success" size="sm" @click="$emit('open-payments')">
                <Clock :size="12" />
                {{ labels.viewPayments }} ({{ clientPaymentsCount }})
              </MobileButton>
            </template>
          </MobileSectionTitle>

          <MobileEmpty v-if="canViewOrders && sortedClientOrders.length === 0" :text="labels.noOrders" class="rounded-xl border border-line bg-surface !py-6" />

          <template v-else-if="canViewOrders">
            <div
              v-for="row in visibleClientOrderRows"
              :key="row.key"
              role="button"
              tabindex="0"
              @click="handleJumpToOrder(row.order)"
              @keydown.enter.prevent="handleJumpToOrder(row.order)"
              @keydown.space.prevent="handleJumpToOrder(row.order)"
              data-testid="client-order-card"
              class="flex cursor-pointer items-center justify-between gap-3 rounded-xl border border-line bg-surface p-3 transition-transform active:scale-[0.98] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/40"
            >
              <div class="min-w-0 flex-1 pr-0">
                <div class="flex items-center gap-2 min-w-0 flex-wrap">
                  <span class="truncate font-mono text-xs font-bold text-primary">{{ row.orderId }}</span>
                  <MobileBadge v-if="row.fullRefund" tone="danger">{{ $tv("ANULADO") }}</MobileBadge>
                  <MobileBadge v-else :tone="row.statusTone">{{ row.statusLabel }}</MobileBadge>
                  <MobileBadge v-if="row.partialRefund" tone="warning">{{ $tv("Devuelto") }}</MobileBadge>
                </div>
                <p class="mt-1 truncate font-mono text-[10px] text-muted">{{ row.dateLabel }} · {{ row.paymentMethodLabel }}</p>
                <p
                  v-if="row.dueDate"
                  class="mt-0.5 truncate font-mono text-[10px]"
                  :class="row.overdueDays > 0 ? 'text-danger font-bold' : 'text-muted'"
                >
                  {{ labels.dueDate }}: {{ row.dueDate }}
                  <span v-if="row.overdueDays > 0"> · {{ row.overdueDays }} {{ labels.overdueDays }}</span>
                </p>
              </div>
              <div class="min-w-0 max-w-[48%] shrink-0 text-right">
                <p class="truncate font-mono text-sm font-black tabular-nums text-primary" :title="row.totalLabel">{{ row.totalLabel }}</p>
                <p v-if="row.hasRefunded" class="truncate text-[10px] font-bold text-warning" :title="row.refundedLabel">{{ $tv("Devuelto") }}: {{ row.refundedLabel }}</p>
                <p v-if="row.paidAmount > 0" class="truncate text-[10px] text-muted" :title="row.paidLabel">{{ labels.paid }}: {{ row.paidLabel }}</p>
                <p v-if="row.unpaidAmount > 0" class="truncate text-[10px] font-bold text-danger" :title="row.unpaidLabel">{{ labels.balance }}: {{ row.unpaidLabel }}</p>
              </div>
            </div>

            <MobileButton
              v-if="remainingClientOrders > 0"
              variant="secondary"
              size="sm"
              block
              data-testid="client-orders-load-more"
              @click="showMoreClientOrders"
            >
              {{ $tv("Ver más") }} ({{ remainingClientOrders }})
            </MobileButton>

            <p
              v-if="ordersTruncated && remainingClientOrders === 0"
              class="px-1 pt-1 text-center text-[11px] font-medium text-muted"
              data-testid="client-orders-truncated-hint"
            >
              {{ ordersTruncatedHint }}
            </p>
          </template>
        </div>
      </template>
    </template>

    <template v-if="canViewLedger || (canPay && Number(client?.debt) > 0) || canManageClients" #footer>
      <div class="space-y-2">
        <div v-if="canViewLedger || (canPay && Number(client?.debt) > 0)" class="flex gap-2">
          <div v-if="canViewLedger" class="min-w-0 flex-1">
            <MobileButton variant="secondary" block class="!px-2 !text-[13px]" data-testid="btn-mobile-client-statement" @click="$emit('open-statement')">
              <FileText :size="16" />
              {{ labels.statement }}
            </MobileButton>
          </div>
          <div v-if="canPay && Number(client?.debt) > 0" class="min-w-0 flex-1">
            <!-- 底部固定收款按钮：滚动到订单历史也能随时登记回款 -->
            <MobileButton block class="!px-2 !text-[13px]" @click="$emit('open-payment')">
              <HandCoins :size="17" />
              {{ labels.registerPayment }}
            </MobileButton>
          </div>
        </div>
        <div v-if="canManageClients" class="grid grid-cols-2 gap-2">
          <MobileButton
            variant="danger"
            block
            :disabled="deleteBusy"
            data-testid="btn-mobile-delete-client"
            @click="$emit('delete-client')"
          >
            <Trash2 :size="16" />
            {{ $tv("Eliminar") }}
          </MobileButton>
          <MobileButton block data-testid="btn-mobile-edit-client" @click="$emit('edit-client')">
            <Pencil :size="16" />
            {{ $tv("Editar") }}
          </MobileButton>
        </div>
      </div>
    </template>
  </MobileDetailSheet>
</template>

<script setup>
import { computed, ref, watch } from "vue";
import { AlertTriangle, Clock, FileText, HandCoins, MessageCircle, Pencil, Phone, Trash2 } from "lucide-vue-next";
import { formatBsAmount, formatMoney, formatNumber } from "../utils/money";
import { clientDisplayName, clientSecondaryName, formatDiscountPercent } from "../utils/clientDisplay";
import { normalizeTier } from "../utils/pricing";
import { buildClientWhatsAppUrl } from "../utils/clientWhatsApp";
import { paymentMethodLabel } from "../utils/paymentMethods";
import { localize, localizeReactive, localizeTemplate, useI18n } from "../composables/useI18n";
import { useNotifications } from "../composables/useNotifications";
import { formatMobileDateOnly } from "./dateFormat";
import MobileDetailSheet from "./ui/MobileDetailSheet.vue";
import MobileSummaryBanner from "./ui/MobileSummaryBanner.vue";
import MobileBadge from "./ui/MobileBadge.vue";
import MobileButton from "./ui/MobileButton.vue";
import MobileEmpty from "./ui/MobileEmpty.vue";
import MobileSectionTitle from "./ui/MobileSectionTitle.vue";

const CLIENT_ORDERS_PAGE_SIZE = 20;

const props = defineProps({
  open: { type: Boolean, default: false },
  client: { type: Object, default: null },
  currentAging: { type: Object, default: null },
  clientOrders: { type: Array, default: () => [] },
  ordersTotal: { type: Number, default: 0 },
  clientPaymentsCount: { type: Number, default: 0 },
  pendingPayments: { type: Array, default: () => [] },
  isDetailLoading: { type: Boolean, default: false },
  detailError: { type: Boolean, default: false },
  canPay: { type: Boolean, default: false },
  canManageClients: { type: Boolean, default: false },
  canViewLedger: { type: Boolean, default: false },
  canViewOrders: { type: Boolean, default: false },
  bcvRate: { type: Number, default: 0 },
  debtDrift: { type: Number, default: 0 },
  deleteBusy: { type: Boolean, default: false },
  clientCreditControlEnabled: { type: Boolean, default: false },
});

const emit = defineEmits([
  "close",
  "retry-detail",
  "open-payments",
  "open-statement",
  "open-payment",
  "edit-client",
  "delete-client",
  "jump-to-order",
]);

const labels = localizeReactive({
  detailTitle: "Detalles del cliente",
  currentDebt: "Deuda actual",
  creditLimit: "Límite de crédito",
  paymentTerms: "Plazo de pago",
  days: "días",
  notes: "Notas",
  clientData: "Datos del Cliente",
  phone: "Teléfono",
  address: "Dirección",
  call: "Llamar",
  agingTitle: "Resumen de Antigüedad",
  agingCurrent: "Por Vencer",
  aging1_30: "1-30 Días",
  aging31_60: "31-60 Días",
  aging60Plus: "60+ Días",
  orderHistory: "Historial de facturas",
  nearestDue: "Vencimiento más próximo",
  noDueDate: "Sin fecha de vencimiento",
  overdueStatus: "Estado de vencimiento",
  overdueDays: "días vencido(s)",
  upToDate: "Al día",
  dueDate: "Vence",
  viewPayments: "Ver Pagos",
  noOrders: "Sin pedidos registrados.",
  paid: "Pagado",
  balance: "Saldo",
  registerPayment: "Registrar cobro",
  statement: "Estado de cuenta",
  paymentPending: "Pendiente de sincronizar",
  paymentFailed: "Error al sincronizar",
});

const { showToast } = useNotifications();
const { currentLang } = useI18n();

const clientTier = computed(() => normalizeTier(props.client?.client_type));

const taxAgentLabel = computed(() => {
  void currentLang.value;
  const type = String(props.client?.tax_agent_type || "NONE").toUpperCase();
  if (type === "SPE") return localize("Contribuyente Especial");
  if (type === "STATE") return localize("Ente público");
  if (type === "PRECIOUS_METALS") return localize("Metales preciosos");
  return props.client?.is_special_taxpayer ? localize("Contribuyente Especial") : "";
});

const showSpeValidity = computed(
  () =>
    String(props.client?.tax_agent_type || "").toUpperCase() === "SPE" &&
    Boolean(props.client?.spe_valid_until),
);

const debtDriftAbs = computed(() => Math.abs(Number(props.debtDrift || 0)));
const hasDebtDrift = computed(() => debtDriftAbs.value >= 0.01);
const formatRate = (value) => {
  const rate = Number(value || 0);
  return rate > 0 ? formatNumber(rate, 4) : "—";
};

const orderRenderLimit = ref(CLIENT_ORDERS_PAGE_SIZE);

const ordersTruncated = computed(() => Number(props.ordersTotal || 0) > props.clientOrders.length);
const ordersTruncatedHint = computed(() =>
  localizeTemplate("Mostrando las 100 facturas más recientes de {total}", {
    total: props.ordersTotal || 0,
  }),
);

// 客户详情里的订单：未付/部分付款的排前面，已付清的排后面，同组按时间倒序
const sortedClientOrders = computed(() => {
  const hasBalance = (order) => (Number(order.unpaid_usd || 0) > 0 ? 1 : 0);
  return [...props.clientOrders].sort((a, b) => {
    if (hasBalance(a) !== hasBalance(b)) return hasBalance(b) - hasBalance(a);
    return String(b.time || "").localeCompare(String(a.time || ""));
  });
});

const translatePaymentStatus = (status) => {
  void currentLang.value;
  if (status === "PAID") return localize("PAGADO");
  if (status === "PARTIAL") return localize("ABONADO");
  if (status === "UNPAID") return localize("PENDIENTE");
  return status || localize("PENDIENTE");
};

const statusTone = (status) => {
  if (status === "PAID") return "success";
  if (status === "UNPAID") return "danger";
  if (status === "PARTIAL") return "warning";
  return "neutral";
};

const orderRefundedAmount = (order) =>
  Math.max(0, Number(order?.refundedAmountUsd ?? order?.refunded_amount_usd ?? 0));
const isFullRefund = (order) =>
  order?.status === "REFUNDED" || order?.refund_status === "FULL";
const hasPartialRefund = (order) =>
  !isFullRefund(order) && (order?.refund_status === "PARTIAL" || orderRefundedAmount(order) > 0);
const netOrderTotal = (order) =>
  Math.max(0, Number(order?.totalUsd || order?.total_usd || 0) - orderRefundedAmount(order));

const visibleClientOrderRows = computed(() => {
  void currentLang.value;
  return sortedClientOrders.value.slice(0, orderRenderLimit.value).map((order) => {
    const refunded = orderRefundedAmount(order);
    const paidAmount = Number(order.paid_amount_usd || 0);
    const unpaidAmount = Number(order.unpaid_usd || 0);
    const dueDate = order.due_date
      ? formatMobileDateOnly(order.due_date, currentLang.value)
      : "";
    return {
      key: order.orderId || order.id,
      order,
      orderId: order.orderId,
      fullRefund: isFullRefund(order),
      partialRefund: hasPartialRefund(order),
      statusTone: statusTone(order.payment_status),
      statusLabel: translatePaymentStatus(order.payment_status),
      dateLabel: formatMobileDateOnly(order.time, currentLang.value) || "—",
      paymentMethodLabel: paymentMethodLabel(order.paymentMethod),
      dueDate,
      overdueDays: Number(order.overdue_days || 0),
      totalLabel: formatMoney(netOrderTotal(order)),
      hasRefunded: refunded > 0,
      refundedLabel: formatMoney(refunded),
      paidAmount,
      paidLabel: formatMoney(paidAmount),
      unpaidAmount,
      unpaidLabel: formatMoney(unpaidAmount),
    };
  });
});

const remainingClientOrders = computed(() =>
  Math.max(0, sortedClientOrders.value.length - visibleClientOrderRows.value.length),
);

const showMoreClientOrders = () => {
  orderRenderLimit.value = Math.min(
    sortedClientOrders.value.length,
    orderRenderLimit.value + CLIENT_ORDERS_PAGE_SIZE,
  );
};

// 订单详情直接叠加在本弹层之上，本组件不会因返回而卸载；仅关闭客户详情时重置展开数量。
watch(
  () => props.open,
  (open) => {
    if (open) return;
    orderRenderLimit.value = CLIENT_ORDERS_PAGE_SIZE;
  },
);

const handleJumpToOrder = (order) => {
  if (!order?.orderId) return;
  emit("jump-to-order", order);
};

const formatDateOnly = (value) => formatMobileDateOnly(value, currentLang.value);
const telHref = (phone) => `tel:${String(phone || "").replace(/[^\d+]/g, "")}`;

const isCopyableValue = (value) => {
  const text = String(value ?? "").trim();
  if (!text) return false;
  return !["-", "—", "–", "n/a", "null", "undefined"].includes(text.toLowerCase());
};

const copyToClipboard = async (value) => {
  if (!isCopyableValue(value)) return;
  const text = String(value).trim();
  let copied = false;
  try {
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(text);
      copied = true;
    }
  } catch {
    copied = false;
  }
  if (!copied) {
    const textArea = document.createElement("textarea");
    textArea.value = text;
    textArea.style.position = "fixed";
    textArea.style.opacity = "0";
    textArea.setAttribute("readonly", "");
    document.body.appendChild(textArea);
    textArea.select();
    try {
      copied = document.execCommand("copy");
    } catch {
      copied = false;
    }
    textArea.remove();
  }
  showToast(
    copied ? localize("Copiado con éxito") : localize("No se pudo copiar"),
    copied ? "success" : "error",
  );
};

const sendMobileWhatsApp = () => {
  if (!props.client?.phone) return;
  const aging = props.currentAging;
  const overdueDays = Number(aging?.max_overdue_days || 0);
  const url = buildClientWhatsAppUrl(props.client, {
    lang: currentLang.value,
    overdueDays: overdueDays > 0 ? overdueDays : 0,
    dueDateLabel:
      overdueDays <= 0 && aging?.nearest_due_date
        ? formatMobileDateOnly(aging.nearest_due_date, currentLang.value)
        : "",
  });
  if (!url) return;
  window.open(url, "_blank", "noopener");
};
</script>
