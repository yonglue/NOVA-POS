<template>
  <ApprovalPasswordModal
    :visible="visible"
    :title="$tv('Autorización de devolución')"
    :message="error || $tv('Toda devolución requiere la contraseña de un administrador o gerente para continuar.')"
    :require-password="requirePassword"
    :confirm-text="$tv('Autorizar devolución')"
    :cancel-text="$tv('Cancelar')"
    :loading="loading"
    :error="error"
    size="md"
    :confirm-disabled="lines.length > 0 && selectedCount === 0"
    @cancel="$emit('cancel')"
    @confirm="$emit('confirm', $event)"
  >
    <div class="space-y-3">
      <div v-if="lines.length" class="space-y-2">
        <div class="flex items-center justify-between">
          <span class="text-[11px] font-bold uppercase tracking-wider text-muted">
            {{ $tv('Productos a devolver') }}
          </span>
          <button
            type="button"
            class="text-xs font-bold text-accent hover:underline"
            @click="$emit('toggle-all')"
          >
            {{ allSelected ? $tv('Deseleccionar todo') : $tv('Seleccionar todo') }}
          </button>
        </div>
        <div class="space-y-2 rounded-xl border border-line bg-surface-raised/60 p-2">
          <div
            v-for="line in lines"
            :key="line.itemId"
            class="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-2 rounded-lg bg-surface px-2.5 py-2"
          >
            <label class="flex min-w-0 items-start gap-2">
              <input
                :checked="line.selected"
                data-testid="refund-line-select"
                type="checkbox"
                class="mt-0.5 h-4 w-4 shrink-0 accent-[var(--color-accent)]"
                @change="$emit('update-line', { itemId: line.itemId, selected: $event.target.checked })"
              />
              <span class="min-w-0">
                <span class="block truncate text-sm font-semibold text-primary">{{ line.name }}</span>
                <span class="block text-[11px] text-muted">
                  {{ line.unitLabel }} · {{ $tv('Disponible') }} {{ formatQty(line.maxQty) }}
                </span>
              </span>
            </label>
            <div class="flex items-center gap-1.5">
              <input
                :value="line.qty"
                data-testid="refund-line-qty"
                type="number"
                :min="line.allowDecimal ? '0.001' : '1'"
                :step="qtyStep(Boolean(line.allowDecimal))"
                :inputmode="line.allowDecimal ? 'decimal' : 'numeric'"
                :max="line.maxQty"
                :disabled="!line.selected"
                class="w-20 rounded-lg border border-line bg-surface px-2 py-1.5 text-right font-mono text-sm font-bold text-primary outline-none focus:border-accent disabled:opacity-50"
                @input="$emit('update-line', { itemId: line.itemId, qty: $event.target.value })"
              />
              <span class="w-10 text-[11px] font-semibold text-muted">
                / {{ formatQty(line.maxQty) }}
              </span>
            </div>
          </div>
        </div>
      </div>
      <div class="flex items-center justify-between rounded-xl border border-line bg-surface-raised px-4 py-2.5">
        <span class="text-[11px] font-bold uppercase tracking-wider text-muted">
          {{ $tv('Monto a reembolsar') }}
        </span>
        <span data-testid="refund-total" class="font-mono text-sm font-black text-danger">
          {{ formatMoney(total) }}
        </span>
      </div>
      <label class="block space-y-1.5">
        <span class="text-[11px] font-bold uppercase tracking-wider text-muted">
          {{ $tv('Forma de reembolso') }}
        </span>
        <select
          :value="method"
          data-testid="refund-method"
          class="w-full rounded-xl border border-line bg-surface-raised px-4 py-2.5 text-sm font-semibold text-primary outline-none focus:border-accent"
          @change="$emit('update-method', $event.target.value)"
        >
          <option value="Cash_USD">{{ $tv('Efectivo USD') }}</option>
          <option value="Cash_BS">{{ $tv('Efectivo Bs') }}</option>
          <option value="Card_POS">{{ $tv('Tarjeta / Punto') }}</option>
          <option value="Biopago">{{ $tv('Biopago') }}</option>
          <option value="Pago_Movil">{{ $tv('Pago Móvil') }}</option>
          <option value="Transfer_BS">{{ $tv('Transferencia Bs') }}</option>
          <option value="Zelle">{{ $tv('Zelle') }}</option>
          <option value="USDT">{{ $tv('USDT') }}</option>
        </select>
      </label>
      <label v-if="needsReference" class="block space-y-1.5">
        <span class="text-[11px] font-bold uppercase tracking-wider text-muted">
          {{ $tv('Referencia de la devolución') }}
        </span>
        <input
          :value="reference"
          data-testid="refund-reference"
          class="w-full rounded-xl border border-line bg-surface-raised px-4 py-2.5 text-sm font-semibold text-primary outline-none focus:border-accent"
          :placeholder="$tv('Opcional: número de referencia')"
          @input="$emit('update-reference', $event.target.value)"
        />
      </label>
    </div>
  </ApprovalPasswordModal>
</template>

<script setup>
import ApprovalPasswordModal from "../ApprovalPasswordModal.vue";
import { formatMoney } from "../../utils/money";
import { formatQty, qtyStep } from "../../utils/quantity";

defineProps({
  visible: { type: Boolean, default: false },
  requirePassword: { type: Boolean, default: true },
  loading: { type: Boolean, default: false },
  error: { type: String, default: "" },
  lines: { type: Array, default: () => [] },
  selectedCount: { type: Number, default: 0 },
  allSelected: { type: Boolean, default: false },
  total: { type: Number, default: 0 },
  method: { type: String, default: "Cash_USD" },
  needsReference: { type: Boolean, default: false },
  reference: { type: String, default: "" },
});

defineEmits([
  "cancel",
  "confirm",
  "toggle-all",
  "update-line",
  "update-method",
  "update-reference",
]);
</script>
