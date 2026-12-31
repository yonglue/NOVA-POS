<!-- 班中现金动作：收银员本人或管理员代管登记一笔 CASH_IN / CASH_OUT，并选择分类。 -->
<template>
  <BaseModal
    :visible="visible"
    :title="$tv('Movimientos de efectivo')"
    size="md"
    :z-index="260"
    :closable="!saving"
    body-class="p-5 space-y-4"
    @update:visible="handleVisible"
  >
    <div class="space-y-4">
      <div>
        <BaseLabel>{{ $tv("Tipo de movimiento") }}</BaseLabel>
        <AppSegmented v-model="movementType" :items="typeItems" size="md" class="mt-1.5" />
      </div>

      <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <div class="block sm:col-span-2">
          <BaseLabel>{{ $tv("Motivo / categoría") }}</BaseLabel>
          <select
            v-model="category"
            class="mt-1.5 h-10 w-full rounded-lg border border-line-strong bg-surface px-3 text-[13px] font-semibold text-primary outline-none transition focus:border-accent focus:ring-2 focus:ring-accent/10"
            data-testid="cash-movement-category"
          >
            <option value="">{{ $tv("Seleccione un motivo") }}</option>
            <option v-for="item in categoryOptions" :key="item.value" :value="item.value">
              {{ item.label }}
            </option>
          </select>
        </div>

        <div class="block">
          <BaseLabel>{{ $tv("Monto del movimiento") }}</BaseLabel>
          <input
            v-model="amount"
            type="text"
            inputmode="decimal"
            autocomplete="off"
            class="mt-1.5 h-10 w-full rounded-lg border border-line-strong bg-surface px-3 text-right font-mono text-[15px] font-bold text-primary outline-none transition placeholder:text-muted/60 focus:border-accent focus:ring-2 focus:ring-accent/10"
            :placeholder="getLanguage() === 'es' ? '0,00' : '0.00'"
            data-testid="cash-movement-amount"
            @keydown.enter.prevent="submit"
          />
        </div>

        <div class="block">
          <BaseLabel>{{ $tv("Moneda del movimiento") }}</BaseLabel>
          <select
            v-model="currency"
            class="mt-1.5 h-10 w-full rounded-lg border border-line-strong bg-surface px-3 text-[13px] font-semibold text-primary outline-none transition focus:border-accent focus:ring-2 focus:ring-accent/10"
            data-testid="cash-movement-currency"
          >
            <option value="USD">{{ $tv("Efectivo USD") }}</option>
            <option value="BS">{{ $tv("Efectivo Bs") }}</option>
          </select>
        </div>

        <div class="block sm:col-span-2">
          <BaseLabel>{{ $tv("Referencia") }}</BaseLabel>
          <input
            v-model="reference"
            type="text"
            maxlength="150"
            autocomplete="off"
            class="mt-1.5 h-10 w-full rounded-lg border border-line-strong bg-surface px-3 text-[13px] font-semibold text-primary outline-none transition focus:border-accent focus:ring-2 focus:ring-accent/10"
          />
        </div>

        <div class="block sm:col-span-2">
          <BaseLabel>{{ $tv("Observaciones") }}</BaseLabel>
          <textarea
            v-model="notes"
            rows="2"
            maxlength="500"
            class="mt-1.5 min-h-[60px] w-full resize-y rounded-lg border border-line-strong bg-surface px-3 py-2 text-[13px] leading-relaxed text-primary outline-none transition placeholder:text-muted/70 focus:border-accent focus:ring-2 focus:ring-accent/10"
          ></textarea>
        </div>
      </div>

      <p
        v-if="error"
        class="rounded-lg border border-danger/30 bg-danger/10 px-3 py-2 text-sm font-semibold text-danger"
      >
        {{ error }}
      </p>
    </div>

    <template #footer>
      <div class="flex w-full items-center justify-end gap-2">
        <AppButton variant="secondary" :disabled="saving" @click="close">
          {{ $tv("Cancelar") }}
        </AppButton>
        <AppButton
          variant="primary"
          write-action
          :loading="saving"
          data-testid="cash-movement-submit"
          @click="submit"
        >
          {{ $tv("Guardar movimiento") }}
        </AppButton>
      </div>
    </template>
  </BaseModal>
</template>

<script setup>
import { computed, ref, watch } from "vue";
import BaseModal from "../ui/BaseModal.vue";
import BaseLabel from "../ui/BaseLabel.vue";
import AppButton from "../ui/AppButton.vue";
import AppSegmented from "../ui/AppSegmented.vue";
import { apiFetch, readApiError } from "../../utils/api";
import { parseMoneyInput } from "../../utils/money";
import { CASH_MOVEMENT_CATEGORIES } from "../../utils/cashMovements";
import { getLanguage, localize } from "../../composables/useI18n";
import { useNotifications } from "../../composables/useNotifications";

const props = defineProps({
  visible: { type: Boolean, default: false },
  shiftId: { type: [Number, String], default: null },
  // current：收银员本人 /api/pos/shifts/current/movements；proxy：管理员 /api/pos/shifts/{id}/movements
  mode: {
    type: String,
    default: "current",
    validator: (v) => ["current", "proxy"].includes(v),
  },
});
const emit = defineEmits(["update:visible", "saved"]);

const { showToast } = useNotifications();

const movementType = ref("CASH_IN");
const category = ref("");
const amount = ref("");
const currency = ref("USD");
const reference = ref("");
const notes = ref("");
const saving = ref(false);
const error = ref("");

const typeItems = computed(() => [
  { value: "CASH_IN", label: localize("Entrada de efectivo"), testId: "cash-movement-type-in" },
  { value: "CASH_OUT", label: localize("Salida de efectivo"), testId: "cash-movement-type-out" },
]);

const categoryOptions = computed(() =>
  CASH_MOVEMENT_CATEGORIES.map((item) => ({
    value: item.value,
    label: localize(item.label),
  })),
);

watch(
  () => props.visible,
  (visible) => {
    if (!visible) return;
    movementType.value = "CASH_IN";
    category.value = "";
    amount.value = "";
    currency.value = "USD";
    reference.value = "";
    notes.value = "";
    error.value = "";
    saving.value = false;
  },
);

function handleVisible(value) {
  if (saving.value) return;
  emit("update:visible", value);
}

function close() {
  if (saving.value) return;
  emit("update:visible", false);
}

async function submit() {
  if (saving.value) return;
  const parsedAmount = parseMoneyInput(amount.value);
  if (!Number.isFinite(parsedAmount) || parsedAmount <= 0) {
    error.value = localize("Indique un monto positivo");
    return;
  }
  if (!category.value) {
    error.value = localize("Seleccione un motivo");
    return;
  }
  if (props.mode === "proxy" && !props.shiftId) {
    error.value = localize("Seleccione un turno abierto");
    return;
  }

  saving.value = true;
  error.value = "";
  try {
    const url =
      props.mode === "proxy"
        ? `/api/pos/shifts/${props.shiftId}/movements`
        : "/api/pos/shifts/current/movements";
    const res = await apiFetch(url, {
      method: "POST",
      body: JSON.stringify({
        movement_type: movementType.value,
        category: category.value,
        amount: parsedAmount,
        currency: currency.value,
        reference: reference.value.trim(),
        notes: notes.value.trim(),
      }),
    });
    if (!res.ok) throw new Error(await readApiError(res));
    showToast(localize("Movimiento registrado"), "success");
    emit("saved");
    emit("update:visible", false);
  } catch (e) {
    error.value = e.message || localize("No se pudo registrar el movimiento");
  } finally {
    saving.value = false;
  }
}
</script>
