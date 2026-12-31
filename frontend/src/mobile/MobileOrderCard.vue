<template>
  <div
    role="button"
    tabindex="0"
    class="cursor-pointer border-b border-line/60 px-3 py-2.5 transition-colors last:border-0 active:bg-surface-muted focus-visible:bg-surface-muted focus-visible:outline-none"
    @click="emit('select', order)"
    @keydown.enter.prevent="emit('select', order)"
    @keydown.space.prevent="emit('select', order)"
  >
    <div class="flex items-start justify-between gap-3">
      <div class="min-w-0 flex-1">
        <h3
          class="truncate text-sm font-bold leading-tight text-primary"
          :title="displayClientName"
        >
          {{ displayClientName }}
        </h3>
        <div class="mt-1.5 flex min-w-0 flex-wrap items-center gap-x-1.5 gap-y-0.5">
          <MobileBadge v-if="isFullRefund" tone="danger">{{ $tv("ANULADO") }}</MobileBadge>
          <MobileBadge v-else :tone="paymentTone">{{ paymentStatusLabel }}</MobileBadge>
          <MobileBadge v-if="hasPartialRefund" tone="warning">{{ $tv("Devuelto") }}</MobileBadge>
          <span class="min-w-0 text-[10px] text-muted">
            {{ paymentMethodLabel(order.paymentMethod) || $tv("Sin pago") }} · {{ order.orderId }} · {{ order.items.length }} {{ order.items.length === 1 ? $tv("artículo") : itemsLabel }}
          </span>
        </div>
      </div>
      <div class="min-w-0 max-w-[46%] shrink-0 text-right">
        <template v-if="isFullRefund">
          <p class="truncate text-[10px] font-bold uppercase tracking-wider text-warning/80">{{ $tv("Devuelto") }}</p>
          <p class="truncate font-mono text-[15px] font-black leading-tight tabular-nums text-warning" :title="formatMoney(refundedAmount)">{{ formatMoney(refundedAmount) }}</p>
          <p class="mt-0.5 truncate font-mono text-[10px] text-muted line-through">{{ $tv("Total") }} {{ formatMoney(order.totalUsd) }}</p>
          <p class="mt-1 truncate font-mono text-[10px] text-muted">{{ formattedTime }}</p>
        </template>
        <template v-else-if="unpaidAmount > 0">
          <p class="truncate text-[10px] font-bold uppercase tracking-wider text-danger/80">{{ owedLabel }}</p>
          <p class="truncate font-mono text-[15px] font-black leading-tight tabular-nums text-danger" :title="formatMoney(unpaidAmount)">{{ formatMoney(unpaidAmount) }}</p>
          <p class="mt-0.5 truncate font-mono text-[10px] text-muted">{{ $tv("Total") }} {{ formatMoney(netTotal) }}</p>
          <p class="mt-1 truncate font-mono text-[10px] text-muted">{{ formattedTime }}</p>
        </template>
        <template v-else>
          <p class="truncate font-mono text-[15px] font-black leading-tight tabular-nums text-primary" :title="formatMoney(netTotal)">{{ formatMoney(netTotal) }}</p>
          <p v-if="hasPartialRefund" class="mt-0.5 truncate text-[10px] font-bold text-warning">
            {{ $tv("Devuelto") }}: {{ formatMoney(refundedAmount) }}
          </p>
          <p class="mt-1 truncate font-mono text-[10px] text-muted">{{ formattedTime }}</p>
        </template>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed } from "vue";
import { formatMoney } from "../utils/money";
import { paymentMethodLabel } from "../utils/paymentMethods";
import { isGenericClientName } from "../utils/orderClient";
import { useI18n, localize } from "../composables/useI18n";
import MobileBadge from "./ui/MobileBadge.vue";

const props = defineProps({
  order: { type: Object, required: true },
  generalClientLabel: { type: String, required: true },
  owedLabel: { type: String, required: true },
  itemsLabel: { type: String, required: true },
});

const emit = defineEmits(["select"]);

const { currentLang } = useI18n();

const displayClientName = computed(() =>
  isGenericClientName(props.order?.clientName) ? props.generalClientLabel : props.order.clientName,
);

const refundedAmount = computed(() =>
  Math.max(0, Number(props.order?.refundedAmountUsd ?? props.order?.refunded_amount_usd ?? 0)),
);
const isFullRefund = computed(
  () => props.order?.status === "REFUNDED" || props.order?.refund_status === "FULL",
);
const hasPartialRefund = computed(
  () =>
    !isFullRefund.value &&
    (props.order?.refund_status === "PARTIAL" || refundedAmount.value > 0),
);
const netTotal = computed(() =>
  Math.max(0, Number(props.order?.totalUsd || props.order?.total_usd || 0) - refundedAmount.value),
);
const unpaidAmount = computed(() => {
  if (isFullRefund.value) return 0;
  const explicit = props.order?.unpaid_usd ?? props.order?.unpaidUsd;
  if (explicit !== undefined && explicit !== null) return Math.max(0, Number(explicit));
  const status = props.order?.payment_status || props.order?.paymentStatus;
  if (status === "PAID") return 0;
  return Math.max(
    0,
    Number(props.order.totalUsd || props.order.total_usd || 0) -
      Number(props.order.paid_amount_usd || props.order.paidAmountUsd || 0) -
      refundedAmount.value,
  );
});

const paymentTone = computed(() => {
  const status = props.order.payment_status || props.order.paymentStatus;
  if (status === "PAID") return "success";
  if (status === "UNPAID") return "danger";
  if (status === "PARTIAL") return "warning";
  return "neutral";
});

const paymentStatusLabel = computed(() => {
  void currentLang.value;
  const status = props.order.payment_status || props.order.paymentStatus;
  if (status === "PAID") return localize("PAGADO");
  if (status === "PARTIAL") return localize("ABONADO");
  if (status === "UNPAID") return localize("PENDIENTE");
  return status || localize("PENDIENTE");
});

const formattedTime = computed(() => {
  const value = props.order.time;
  const match = String(value || "").match(/^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})/);
  if (!match) return value || "";
  const lang = currentLang.value;
  if (lang === "zh") return `${match[1]}-${match[2]}-${match[3]} ${match[4]}:${match[5]}`;
  if (lang === "en") return `${match[2]}/${match[3]}/${match[1]} ${match[4]}:${match[5]}`;
  return `${match[3]}/${match[2]} ${match[4]}:${match[5]}`;
});
</script>
