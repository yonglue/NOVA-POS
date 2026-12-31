<template>
  <MobileBottomSheet
    :open="open"
    :title="labels.paymentHistory"
    :aria-label="labels.paymentHistory"
    panel-class="h-[85dvh] max-h-[92dvh]"
    body-class="space-y-3 bg-surface p-4"
    @close="$emit('close')"
  >
    <template #subtitle>
      <p class="mt-0.5 truncate text-[11px] text-muted">{{ client ? clientDisplayName(client) : '' }}</p>
    </template>
    <MobileEmpty v-if="payments.length === 0" :text="labels.noPayments" />
    <div
      v-else
      v-for="pay in payments"
      :key="pay.id"
      class="flex items-center justify-between gap-3 rounded-xl border p-4"
      :class="pay.voided_at ? 'border-danger/25 bg-danger/5 opacity-80' : 'border-success/30 bg-success/10'"
    >
      <div class="min-w-0 flex-1">
        <div class="flex flex-wrap items-center gap-1.5">
          <p
            class="truncate font-mono text-lg font-bold tabular-nums"
            :class="pay.voided_at ? 'text-muted line-through' : 'text-success'"
            :title="formatMoney(pay.amount_usd)"
          >+ {{ formatMoney(pay.amount_usd) }}</p>
          <MobileBadge v-if="pay.voided_at" tone="danger">{{ $tv("ANULADO") }}</MobileBadge>
        </div>
        <p v-if="pay.original_currency && pay.original_currency !== 'USD'" class="mt-0.5 truncate font-mono text-[10px] font-bold text-muted">
          {{ formatNumber(Number(pay.original_amount || 0), 2) }} {{ pay.original_currency }}
        </p>
        <p class="mt-1 truncate font-mono text-[11px] text-muted">{{ formatPaymentTimestamp(pay.timestamp) }}</p>
        <p v-if="pay.voided_at" class="mt-1 text-[10px] font-bold text-danger">
          {{ $tv("Anulado por") }} {{ pay.voided_by || '—' }}
        </p>
        <p v-if="pay.void_reason" class="mt-0.5 break-words text-[10px] text-danger">
          {{ $tv("Motivo") }}: {{ pay.void_reason }}
        </p>
        <p v-if="pay.notes" class="mt-1 break-words text-[10px] text-muted opacity-70">{{ pay.notes }}</p>
      </div>
      <MobileBadge class="shrink-0" :tone="pay.voided_at ? 'danger' : 'success'">
        {{ paymentMethodLabel(pay.payment_method) }}
      </MobileBadge>
    </div>
  </MobileBottomSheet>
</template>

<script setup>
import { clientDisplayName } from "../utils/clientDisplay";
import { formatMoney, formatNumber } from "../utils/money";
import { paymentMethodLabel } from "../utils/paymentMethods";
import { localizeReactive, useI18n } from "../composables/useI18n";
import { formatMobileDateTime } from "./dateFormat";
import MobileBottomSheet from "./ui/MobileBottomSheet.vue";
import MobileBadge from "./ui/MobileBadge.vue";
import MobileEmpty from "./ui/MobileEmpty.vue";

defineProps({
  open: { type: Boolean, default: false },
  client: { type: Object, default: null },
  payments: { type: Array, default: () => [] },
});
defineEmits(["close"]);

const { currentLang } = useI18n();
const labels = localizeReactive({
  paymentHistory: "Historial de Pagos",
  noPayments: "Sin pagos registrados.",
});

const formatPaymentTimestamp = (value) => formatMobileDateTime(value, currentLang.value);
</script>
