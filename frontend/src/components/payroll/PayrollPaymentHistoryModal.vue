<template>
  <BaseModal
    :visible="visible"
    :title="$tv('Pagos del empleado')"
    size="md"
    @close="$emit('close')"
  >
    <div v-if="row" class="space-y-3">
      <p class="text-xs text-muted">
        {{ row.employee_name || row.staff_full_name || row.staff_username }} ·
        {{ formatAmount(net, netCurrency) }}
      </p>
      <BaseTable
        embedded
        class="text-[11px]"
        :columns="columns"
        :data="row.payments || []"
        row-key="id"
        min-width="min-w-[520px]"
        :sticky-first-column="false"
        :empty-text="$tv('Sin pagos registrados')"
      >
        <template #cell-paid_at="{ row: payment }">
          <span class="font-mono text-muted">{{ payment.paid_at || '—' }}</span>
        </template>
        <template #cell-amount="{ row: payment }">
          <span class="font-mono font-bold text-primary">{{ formatAmount(payment.amount, payment.currency) }}</span>
        </template>
        <template #cell-payment_method="{ row: payment }">
          <p class="font-bold text-secondary">{{ paymentMethodLabel(payment.payment_method) }}</p>
          <p class="text-[10px] font-mono text-muted">{{ payment.reference || '—' }}</p>
        </template>
        <template #cell-status="{ row: payment }">
          <span
            class="px-2 py-0.5 rounded-sm text-[10px] font-bold border"
            :class="payment.status === 'ACTIVE' ? 'bg-success/10 text-success border-success/40' : 'bg-surface-muted text-muted border-line'"
          >{{ payment.status === 'ACTIVE' ? $tv('Activo') : $tv('Reversado') }}</span>
          <p v-if="payment.status !== 'ACTIVE'" class="text-[10px] text-muted mt-1 max-w-[180px]">
            {{ payment.reversal_reason }}
          </p>
        </template>
        <template #cell-actions="{ row: payment }">
          <button
            v-if="canPay && payment.status === 'ACTIVE'"
            type="button"
            class="text-[10px] font-bold text-danger hover:underline"
            @click.stop="$emit('reverse', payment)"
          >{{ $tv('Reversar') }}</button>
        </template>
      </BaseTable>
    </div>
    <template #footer>
      <div class="flex items-center justify-end w-full">
        <AppButton variant="secondary" size="sm" @click="$emit('close')">{{ $tv('Cerrar') }}</AppButton>
      </div>
    </template>
  </BaseModal>
</template>

<script setup>
import { computed } from "vue";
import AppButton from "../ui/AppButton.vue";
import BaseModal from "../ui/BaseModal.vue";
import BaseTable from "../ui/BaseTable.vue";
import { localize } from "../../composables/useI18n";
import { formatBsAmount, formatMoney } from "../../utils/money";

defineProps({
  visible: { type: Boolean, default: false },
  row: { type: Object, default: null },
  canPay: { type: Boolean, default: false },
  net: { type: Number, default: 0 },
  netCurrency: { type: String, default: "VES" },
});

defineEmits(["close", "reverse"]);

const columns = computed(() => [
  { key: "paid_at", label: localize("Fecha"), headerClass: "px-2", cellClass: "px-2" },
  { key: "amount", label: localize("Monto"), align: "right", headerClass: "px-2", cellClass: "px-2" },
  { key: "payment_method", label: localize("Forma"), headerClass: "px-2", cellClass: "px-2" },
  { key: "status", label: localize("Estado"), headerClass: "px-2", cellClass: "px-2" },
  { key: "actions", label: "", align: "right", headerClass: "px-2", cellClass: "px-2" },
]);

function formatAmount(value, currency) {
  return (currency || "USD").toUpperCase() === "VES"
    ? formatBsAmount(value)
    : formatMoney(value);
}

function paymentMethodLabel(method) {
  return {
    TRANSFER: "Transferencia",
    CASH_USD: "Efectivo USD",
    CASH_BS: "Efectivo Bs",
    PAGO_MOVIL: "Pago móvil",
    CARD: "Punto de venta",
    ZELLE: "Zelle",
    USDT: "USDT",
  }[method] || method || "—";
}
</script>
