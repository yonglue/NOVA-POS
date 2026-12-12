<template>
  <BaseModal
    :visible="visible"
    :title="$tv('Registrar pago')"
    size="sm"
    @close="$emit('close')"
  >
    <div v-if="row" class="space-y-3">
      <div class="rounded-lg border border-line bg-surface-raised/50 px-4 py-3">
        <p class="text-sm font-bold text-primary">
          {{ row.employee_name || row.staff_full_name || row.staff_username }}
        </p>
        <div class="grid grid-cols-3 gap-2 mt-2 text-[11px] font-mono">
          <div>
            <p class="text-muted">{{ $tv('Neto') }}</p>
            <p class="font-bold text-primary">{{ formatAmount(net, currency) }}</p>
          </div>
          <div>
            <p class="text-muted">{{ $tv('Pagado') }}</p>
            <p class="font-bold text-success">{{ formatAmount(paid, currency) }}</p>
          </div>
          <div>
            <p class="text-muted">{{ $tv('Saldo') }}</p>
            <p class="font-bold text-warning">{{ formatAmount(remaining, currency) }}</p>
          </div>
        </div>
      </div>
      <div class="grid grid-cols-2 gap-3">
        <BaseSelect
          v-if="isLegalPeriod"
          :model-value="currency"
          :options="currencyOptions"
          :label="$tv('Moneda del pago')"
          data-testid="payroll-payment-currency"
          @update:model-value="$emit('update:currency', $event)"
        />
        <BaseInput
          :model-value="amount"
          type="number"
          :label="$tv('Monto a pagar')"
          data-testid="payroll-payment-amount"
          @update:model-value="$emit('update:amount', $event)"
        />
        <div :class="isLegalPeriod ? 'col-span-2' : ''" data-testid="payroll-payment-method">
          <BaseSelect
            :model-value="method"
            :options="methodOptions"
            :label="$tv('Forma de pago')"
            :placeholder="$tv('Selecciona...')"
            @update:model-value="$emit('update:method', $event)"
          />
        </div>
      </div>
      <div>
        <label class="block text-[11px] font-bold text-secondary mb-1.5">
          {{ $tv('Referencia de pago (opcional)') }}
        </label>
        <BaseInput
          :model-value="reference"
          :placeholder="$tv('Ej: TRF-001, recibo 123')"
          @update:model-value="$emit('update:reference', $event)"
        />
      </div>
      <p v-if="methodIsCash" class="rounded-lg border border-warning/40 bg-warning/10 px-3 py-2 text-[11px] text-warning">
        {{ $tv('El pago en efectivo requiere una caja abierta y descuenta el canal de efectivo.') }}
      </p>
      <p class="text-[11px] text-muted">
        {{ $tv('El pago queda asociado al empleado. Cuando todos estén pagados, el período se cierra automáticamente.') }}
      </p>
    </div>
    <template #footer>
      <div class="flex items-center justify-end gap-3 w-full">
        <AppButton variant="secondary" size="md" @click="$emit('close')">{{ cancelLabel }}</AppButton>
        <AppButton
          variant="success"
          size="md"
          write-action
          :loading="busy"
          data-testid="payroll-payment-confirm"
          @click="$emit('submit')"
        >{{ $tv('Registrar pago') }}</AppButton>
      </div>
    </template>
  </BaseModal>
</template>

<script setup>
import AppButton from "../ui/AppButton.vue";
import BaseInput from "../ui/BaseInput.vue";
import BaseModal from "../ui/BaseModal.vue";
import BaseSelect from "../ui/BaseSelect.vue";
import { formatBsAmount, formatMoney } from "../../utils/money";

defineProps({
  visible: { type: Boolean, default: false },
  row: { type: Object, default: null },
  isLegalPeriod: { type: Boolean, default: false },
  currency: { type: String, default: "VES" },
  currencyOptions: { type: Array, default: () => [] },
  amount: { type: [Number, String], default: 0 },
  method: { type: String, default: "" },
  methodOptions: { type: Array, default: () => [] },
  reference: { type: String, default: "" },
  busy: { type: Boolean, default: false },
  methodIsCash: { type: Boolean, default: false },
  net: { type: Number, default: 0 },
  paid: { type: Number, default: 0 },
  remaining: { type: Number, default: 0 },
  cancelLabel: { type: String, default: "Cancelar" },
});

defineEmits([
  "close",
  "submit",
  "update:currency",
  "update:amount",
  "update:method",
  "update:reference",
]);

function formatAmount(value, currency) {
  return currency === "VES" ? formatBsAmount(value) : formatMoney(value);
}
</script>
