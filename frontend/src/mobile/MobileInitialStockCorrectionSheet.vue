<template>
  <MobileBottomSheet
    :open="open"
    :title="labels.title"
    body-class="px-4 py-4"
    @close="requestClose"
  >
    <div class="space-y-4">
      <div class="rounded-2xl border border-line bg-surface p-3 shadow-sm">
        <p class="text-sm font-bold text-primary">{{ part?.name || "—" }}</p>
        <p class="mt-0.5 font-mono text-xs text-muted">{{ part?.code || "—" }}</p>
        <div class="mt-3 grid grid-cols-2 gap-2.5">
          <div class="rounded-xl bg-surface-raised p-3">
            <p class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.currentInitial }}</p>
            <p class="mt-1 font-mono text-xl font-black leading-none tabular-nums text-primary">{{ formatQty(initialQuantity) }}</p>
          </div>
          <div class="rounded-xl bg-surface-raised p-3">
            <p class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.currentStock }}</p>
            <p class="mt-1 font-mono text-xl font-black leading-none tabular-nums text-primary">{{ formatQty(currentStock) }}</p>
          </div>
        </div>
      </div>

      <div v-if="loading" class="flex flex-col items-center gap-2 rounded-2xl border border-line bg-surface px-4 py-8 text-muted">
        <Loader2 :size="20" class="animate-spin" />
        <span class="text-xs font-semibold">{{ labels.loading }}</span>
      </div>

      <div
        v-else-if="loadError"
        class="rounded-2xl border border-danger/30 bg-danger/10 px-3 py-3 text-center"
      >
        <p class="text-xs font-semibold leading-relaxed text-danger">{{ loadError }}</p>
        <MobileButton
          v-if="loadRetryable"
          variant="secondary"
          size="sm"
          class="mt-2"
          data-testid="initial-stock-retry"
          @click="loadInfo"
        >
          <RotateCcw :size="14" />
          {{ labels.retry }}
        </MobileButton>
      </div>

      <template v-else>
        <div>
          <label for="mobile-initial-qty" class="block text-[11px] font-bold uppercase tracking-wider text-muted">
            {{ labels.newInitial }}
          </label>
          <input
            id="mobile-initial-qty"
            v-model="newQuantity"
            type="number"
            min="0"
            :step="qtyStep(allowedDecimal)"
            :inputmode="qtyInputMode(allowedDecimal)"
            class="mt-1.5 h-12 w-full rounded-xl border bg-surface px-3 font-mono text-lg font-black tabular-nums text-primary outline-none focus:border-accent"
            :class="quantityError ? 'border-danger' : 'border-line'"
            :aria-invalid="!!quantityError"
            data-testid="initial-stock-quantity"
            @input="quantityTouched = true"
          />
          <p v-if="quantityError" class="mt-1.5 text-[11px] font-semibold text-danger">{{ quantityError }}</p>
        </div>

        <div>
          <label for="mobile-initial-reason" class="block text-[11px] font-bold uppercase tracking-wider text-muted">
            {{ labels.reason }}
          </label>
          <textarea
            id="mobile-initial-reason"
            v-model="reason"
            rows="3"
            maxlength="200"
            class="mt-1.5 w-full resize-none rounded-xl border border-line bg-surface px-3 py-2.5 text-sm text-primary outline-none focus:border-accent"
            :placeholder="labels.reasonPlaceholder"
            data-testid="initial-stock-reason"
          ></textarea>
          <p class="mt-1 text-right text-[10px] text-muted">{{ reason.length }}/200</p>
        </div>

        <div class="rounded-xl border border-warning/25 bg-warning/10 p-3 text-xs leading-relaxed text-secondary">
          <p class="font-bold text-primary">
            {{ labels.deltaNotice }}:
            <span class="font-mono">{{ deltaLabel }}</span>
          </p>
          <p class="mt-1 text-[11px] text-muted">{{ labels.kardexNote }}</p>
        </div>

        <p v-if="submitError" class="rounded-xl border border-danger/30 bg-danger/10 px-3 py-2 text-xs font-bold leading-relaxed text-danger">
          {{ submitError }}
        </p>
      </template>
    </div>

    <template #footer>
      <div v-if="loadError" class="grid grid-cols-1">
        <MobileButton variant="secondary" block :disabled="saving" @click="requestClose">
          {{ labels.close }}
        </MobileButton>
      </div>
      <div v-else class="grid grid-cols-2 gap-2">
        <MobileButton variant="secondary" block :disabled="saving" data-testid="initial-stock-cancel" @click="requestClose">
          {{ labels.cancel }}
        </MobileButton>
        <MobileButton block :disabled="!canSubmit" data-testid="initial-stock-save" @click="submit">
          <Loader2 v-if="saving" :size="16" class="animate-spin" />
          <Check v-else :size="16" />
          {{ saving ? labels.saving : labels.save }}
        </MobileButton>
      </div>
    </template>
  </MobileBottomSheet>
</template>

<script setup>
import { computed, ref, watch } from "vue";
import { Check, Loader2, RotateCcw } from "lucide-vue-next";
import MobileBottomSheet from "./ui/MobileBottomSheet.vue";
import MobileButton from "./ui/MobileButton.vue";
import { localize, localizeReactive } from "../composables/useI18n";
import { apiFetch, readApiError } from "../utils/api";
import { formatQty, qtyInputMode, qtyStep, roundQty } from "../utils/quantity";
import { isMobileOnline } from "./offline";

const props = defineProps({
  open: { type: Boolean, default: false },
  part: { type: Object, default: null },
});
const emit = defineEmits(["close", "saved"]);

const labels = localizeReactive({
  title: "Corregir carga inicial",
  currentInitial: "Carga inicial actual",
  currentStock: "Stock Actual",
  newInitial: "Nueva carga inicial",
  reason: "Motivo de la corrección",
  reasonPlaceholder: "Ej. conteo físico inicial, factura de compra",
  deltaNotice: "El stock se ajustará por la diferencia",
  kardexNote: "La carga original no se borra; el kardex registrará un ajuste neto y la corrección quedará en auditoría.",
  cancel: "Cancelar",
  save: "Guardar corrección",
  saving: "Guardando...",
  loading: "Cargando carga inicial...",
  close: "Cerrar",
  retry: "Reintentar",
});

const info = ref(null);
const newQuantity = ref("");
const reason = ref("");
const quantityTouched = ref(false);
const loading = ref(false);
const saving = ref(false);
const loadError = ref("");
const loadRetryable = ref(false);
const submitError = ref("");

const allowedDecimal = computed(() => Boolean(props.part?.base_unit_allows_decimal));
const initialQuantity = computed(() => Number(info.value?.initial_quantity ?? 0));
const currentStock = computed(() => Number(info.value?.current_stock ?? props.part?.stock ?? 0));
const delta = computed(() => roundQty(Number(newQuantity.value || 0) - initialQuantity.value));

const quantityErrorRaw = computed(() => {
  if (newQuantity.value === "" || newQuantity.value === null) return localize("Obligatorio");
  const value = Number(newQuantity.value);
  if (!Number.isFinite(value)) return localize("Ingresa una cantidad válida");
  if (value < 0) return localize("Debe ser mayor o igual a 0");
  if (!allowedDecimal.value && !Number.isInteger(value)) {
    return localize("Debe ser un entero mayor o igual a 0");
  }
  if (allowedDecimal.value && roundQty(value) !== value) {
    return localize("Máximo 3 decimales");
  }
  if (delta.value === 0) return localize("La cantidad no cambió");
  return "";
});
const quantityError = computed(() => (quantityTouched.value ? quantityErrorRaw.value : ""));
const canSubmit = computed(
  () => !loading.value && !saving.value && !loadError.value && !quantityErrorRaw.value && !!reason.value.trim(),
);
const deltaLabel = computed(() => {
  if (!delta.value) return "0";
  return delta.value > 0 ? `+${formatQty(delta.value)}` : formatQty(delta.value);
});

async function loadInfo() {
  if (!props.part?.id) return;
  loading.value = true;
  loadError.value = "";
  loadRetryable.value = false;
  submitError.value = "";
  info.value = null;
  try {
    const res = await apiFetch(`/api/products/${props.part.id}/initial-stock`, { silent: true });
    if (!res.ok) {
      loadError.value = (await readApiError(res)) || localize("No se pudo cargar la carga inicial");
      return;
    }
    const data = await res.json();
    if (data.initial_quantity == null) {
      loadError.value = localize("No hay carga inicial registrada para este producto.");
      return;
    }
    if (!data.can_correct) {
      loadError.value = localize("Restaure el producto antes de corregir la carga inicial.");
      return;
    }
    info.value = data;
    newQuantity.value = formatQty(data.initial_quantity);
    reason.value = "";
    quantityTouched.value = false;
  } catch (error) {
    console.error(error);
    loadError.value = localize("No se pudo cargar la carga inicial");
    loadRetryable.value = true;
  } finally {
    loading.value = false;
  }
}

function requestClose() {
  if (saving.value) return;
  emit("close");
}

function newRequestId() {
  if (typeof crypto !== "undefined" && crypto.randomUUID) return crypto.randomUUID();
  return `init-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
}

async function submit() {
  if (!canSubmit.value || !info.value || !props.part?.id) return;
  if (!isMobileOnline.value) {
    submitError.value = localize("Sin conexión: corregir la carga inicial requiere conexión.");
    return;
  }
  saving.value = true;
  submitError.value = "";
  try {
    const res = await apiFetch(`/api/products/${props.part.id}/initial-stock/correction`, {
      method: "POST",
      silent: true,
      body: JSON.stringify({
        new_quantity: roundQty(Number(newQuantity.value)),
        reason: reason.value.trim(),
        request_id: newRequestId(),
      }),
    });
    if (!res.ok) {
      submitError.value = (await readApiError(res)) || localize("No se pudo guardar la corrección");
      return;
    }
    const data = await res.json();
    emit("saved", data);
    emit("close");
  } catch (error) {
    console.error(error);
    submitError.value = localize("No se pudo guardar la corrección");
  } finally {
    saving.value = false;
  }
}

watch(
  () => props.open,
  (open) => {
    if (open) {
      void loadInfo();
    } else {
      loading.value = false;
      saving.value = false;
      loadError.value = "";
      loadRetryable.value = false;
      submitError.value = "";
      info.value = null;
    }
  },
);
</script>
