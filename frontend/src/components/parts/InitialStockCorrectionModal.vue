<script setup>
import { computed, ref, watch } from "vue";

import BaseModal from "../ui/BaseModal.vue";
import AppButton from "../ui/AppButton.vue";
import { formatQty, qtyStep, qtyInputMode, roundQty } from "../../utils/quantity";

const props = defineProps({
  visible: { type: Boolean, default: false },
  part: { type: Object, default: null },
  info: { type: Object, default: null },
  saving: { type: Boolean, default: false },
});
const emit = defineEmits(["close", "submit"]);

const newQuantity = ref(0);
const reason = ref("");
const quantityTouched = ref(false);

watch(
  () => [props.visible, props.info?.initial_quantity],
  ([visible]) => {
    if (!visible) return;
    newQuantity.value = Number(props.info?.initial_quantity ?? 0);
    reason.value = "";
    quantityTouched.value = false;
  },
);

const initialQuantity = computed(
  () => Number(props.info?.initial_quantity ?? 0),
);
const currentStock = computed(() => Number(props.info?.current_stock ?? 0));
const allowDecimal = computed(() => Boolean(props.part?.base_unit_allows_decimal));
const delta = computed(() => roundQty(Number(newQuantity.value) - initialQuantity.value));
const quantityErrorRaw = computed(() => {
  if (newQuantity.value === "" || newQuantity.value === null) return "Obligatorio";
  const value = Number(newQuantity.value);
  if (value < 0) return "Debe ser mayor o igual a 0";
  if (!allowDecimal.value && !Number.isInteger(value)) {
    return "Debe ser un entero mayor o igual a 0";
  }
  if (allowDecimal.value && roundQty(value) !== value) {
    return "Máximo 3 decimales";
  }
  if (delta.value === 0) {
    return "La cantidad no cambió";
  }
  return "";
});
const quantityError = computed(() =>
  quantityTouched.value ? quantityErrorRaw.value : "",
);
const canSubmit = computed(
  () => !props.saving && !quantityErrorRaw.value && !!reason.value.trim(),
);

const deltaLabel = computed(() => {
  if (!delta.value) return "0";
  return delta.value > 0 ? `+${formatQty(delta.value)}` : String(formatQty(delta.value));
});

function submit() {
  if (!canSubmit.value) return;
  emit("submit", {
    new_quantity: roundQty(Number(newQuantity.value)),
    reason: reason.value.trim(),
  });
}
</script>

<template>
  <BaseModal
    :visible="visible"
    :title="$tv('Corregir carga inicial')"
    size="md"
    @update:visible="(value) => { if (!value) emit('close') }"
  >
    <div class="space-y-5">
      <div class="rounded-xl border border-line bg-surface-raised/50 p-4">
        <p class="text-sm font-bold text-primary">{{ part?.name }}</p>
        <p class="mt-1 font-mono text-xs text-muted">{{ part?.code }}</p>
        <div class="mt-4 grid grid-cols-2 gap-3 text-sm">
          <div>
            <p class="text-[11px] font-bold uppercase tracking-wider text-muted">
              {{ $tv("Carga inicial actual") }}
            </p>
            <p class="mt-1 font-mono text-lg font-black text-primary">
              {{ formatQty(initialQuantity) }}
            </p>
          </div>
          <div>
            <p class="text-[11px] font-bold uppercase tracking-wider text-muted">
              {{ $tv("Stock actual") }}
            </p>
            <p class="mt-1 font-mono text-lg font-black text-primary">
              {{ formatQty(currentStock) }}
            </p>
          </div>
        </div>
      </div>

      <div>
        <label class="mb-1 block text-xs font-bold text-secondary">
          {{ $tv("Nueva carga inicial") }}
        </label>
        <input
          v-model.number="newQuantity"
          type="number"
          min="0"
          :step="qtyStep(allowDecimal)"
          :inputmode="qtyInputMode(allowDecimal)"
          class="erp-input h-[var(--erp-control-height)] w-full font-mono text-sm font-bold"
          :aria-invalid="!!quantityError"
          @input="quantityTouched = true"
        />
        <p v-if="quantityError" class="mt-1 text-xs font-medium text-danger">
          {{ $tv(quantityError) }}
        </p>
      </div>

      <div>
        <label class="mb-1 block text-xs font-bold text-secondary">
          {{ $tv("Motivo de la corrección") }}
        </label>
        <textarea
          v-model="reason"
          rows="3"
          maxlength="200"
          class="erp-input w-full resize-none text-sm"
          :placeholder="$tv('Ej. conteo físico inicial, factura de compra')"
        ></textarea>
      </div>

      <div class="rounded-xl border border-warning/25 bg-warning/10 p-4 text-sm text-secondary">
        <p class="font-bold text-primary">
          {{ $tv("El stock se ajustará por la diferencia") }}:
          <span class="font-mono">{{ deltaLabel }}</span>
        </p>
        <p class="mt-1 text-xs leading-relaxed text-muted">
          {{ $tv("La carga original no se borra; el kardex registrará un ajuste neto y la corrección quedará en auditoría.") }}
        </p>
      </div>
    </div>

    <template #footer>
      <div class="flex justify-end gap-3">
        <AppButton variant="secondary" size="md" :disabled="saving" @click="emit('close')">
          {{ $tv("Cancelar") }}
        </AppButton>
        <AppButton
          variant="primary"
          size="md"
          write-action
          :loading="saving"
          :disabled="!canSubmit"
          @click="submit"
        >
          {{ $tv("Guardar corrección") }}
        </AppButton>
      </div>
    </template>
  </BaseModal>
</template>
