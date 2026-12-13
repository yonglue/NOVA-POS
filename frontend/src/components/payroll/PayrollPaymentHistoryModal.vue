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
      <div class="overflow-x-auto">
        <table class="w-full text-[11px] min-w-[520px]">
          <thead>
            <tr class="border-b border-line text-[10px] uppercase tracking-wider text-muted">
              <th class="text-left py-2 pr-2 font-black">{{ $tv('Fecha') }}</th>
              <th class="text-right py-2 px-2 font-black">{{ $tv('Monto') }}</th>
              <th class="text-left py-2 px-2 font-black">{{ $tv('Forma') }}</th>
              <th class="text-left py-2 px-2 font-black">{{ $tv('Estado') }}</th>
              <th class="text-right py-2 pl-2 font-black"></th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="payment in row.payments || []"
              :key="payment.id"
              class="border-b border-line/60 align-top"
            >
              <td class="py-2 pr-2 font-mono text-muted">{{ payment.paid_at || '—' }}</td>
              <td class="py-2 px-2 text-right font-mono font-bold text-primary">
                {{ formatAmount(payment.amount, payment.currency) }}
              </td>
              <td class="py-2 px-2">
                <p class="font-bold text-secondary">{{ paymentMethodLabel(payment.payment_method) }}</p>
                <p class="text-[10px] font-mono text-muted">{{ payment.reference || '—' }}</p>
              </td>
              <td class="py-2 px-2">
                <span
                  class="px-2 py-0.5 rounded-sm text-[10px] font-bold border"
                  :class="payment.status === 'ACTIVE' ? 'bg-success/10 text-success border-success/40' : 'bg-surface-muted text-muted border-line'"
                >{{ payment.status === 'ACTIVE' ? $tv('Activo') : $tv('Reversado') }}</span>
                <p v-if="payment.status !== 'ACTIVE'" class="text-[10px] text-muted mt-1 max-w-[180px]">
                  {{ payment.reversal_reason }}
                </p>
              </td>
              <td class="py-2 pl-2 text-right">
                <button
                  v-if="canPay && payment.status === 'ACTIVE'"
                  type="button"
                  class="text-[10px] font-bold text-danger hover:underline"
                  @click="$emit('reverse', payment)"
                >{{ $tv('Reversar') }}</button>
              </td>
            </tr>
            <tr v-if="!(row.payments || []).length">
              <td colspan="5" class="py-6 text-center text-muted">{{ $tv('Sin pagos registrados') }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
    <template #footer>
      <div class="flex items-center justify-end w-full">
        <AppButton variant="secondary" size="sm" @click="$emit('close')">{{ $tv('Cerrar') }}</AppButton>
      </div>
    </template>
  </BaseModal>
</template>

<script setup>
import AppButton from "../ui/AppButton.vue";
import BaseModal from "../ui/BaseModal.vue";
import { formatBsAmount, formatMoney } from "../../utils/money";

defineProps({
  visible: { type: Boolean, default: false },
  row: { type: Object, default: null },
  canPay: { type: Boolean, default: false },
  net: { type: Number, default: 0 },
  netCurrency: { type: String, default: "VES" },
});

defineEmits(["close", "reverse"]);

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
