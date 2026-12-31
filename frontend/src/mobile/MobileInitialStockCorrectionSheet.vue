<template>
  <MobileBottomSheet
    :open="open"
    :title="labels.title"
    body-class="px-4 py-4"
    :before-close="guardClose"
    @close="emit('close')"
  >
    <div class="space-y-3">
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

  <MobileConfirmDialog
    :visible="confirmDiscard"
    :title="$tv('Cambios sin guardar')"
    :message="$tv('Hay cambios sin guardar. ¿Descartar?')"
    :cancel-text="labels.cancel"
    :confirm-text="$tv('Descartar')"
    @cancel="confirmDiscard = false"
    @confirm="confirmDiscardClose"
  />
</template>

<script setup>
import { computed, ref, watch } from "vue";
import { useQuery, useQueryClient } from "@tanstack/vue-query";
import { Check, Loader2, RotateCcw } from "lucide-vue-next";
import MobileBottomSheet from "./ui/MobileBottomSheet.vue";
import MobileButton from "./ui/MobileButton.vue";
import MobileConfirmDialog from "./ui/MobileConfirmDialog.vue";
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

const queryClient = useQueryClient();
const newQuantity = ref("");
const reason = ref("");
const quantityTouched = ref(false);
const saving = ref(false);
const submitError = ref("");
const confirmDiscard = ref(false);

class InitialStockLoadError extends Error {
  constructor(message, retryable = false) {
    super(message);
    this.retryable = retryable;
  }
}

const initialStockQuery = useQuery({
  queryKey: computed(() => ["mobile", "initial-stock", props.part?.id || null]),
  enabled: computed(() => props.open && Boolean(props.part?.id)),
  retry: false,
  queryFn: async () => {
    const partId = props.part?.id;
    let res;
    try {
      res = await apiFetch(`/api/products/${partId}/initial-stock`, { silent: true });
    } catch (error) {
      throw new InitialStockLoadError(localize("No se pudo cargar la carga inicial"), true);
    }
    if (!res.ok) {
      const msg = (await readApiError(res)) || localize("No se pudo cargar la carga inicial");
      throw new InitialStockLoadError(msg, false);
    }
    const data = await res.json();
    if (data.initial_quantity == null) {
      throw new InitialStockLoadError(
        localize("No hay carga inicial registrada para este producto."),
        false,
      );
    }
    if (!data.can_correct) {
      throw new InitialStockLoadError(
        localize("Restaure el producto antes de corregir la carga inicial."),
        false,
      );
    }
    return data;
  },
});

const info = computed(() => initialStockQuery.data.value || null);
const loading = computed(() => initialStockQuery.isFetching.value && !info.value);
const loadError = computed(() => initialStockQuery.error.value?.message || "");
const loadRetryable = computed(() => Boolean(initialStockQuery.error.value?.retryable));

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

function loadInfo() {
  submitError.value = "";
  return initialStockQuery.refetch();
}

watch(
  info,
  (data) => {
    if (!data) return;
    newQuantity.value = formatQty(data.initial_quantity);
    reason.value = "";
    quantityTouched.value = false;
    confirmDiscard.value = false;
  },
  { immediate: true },
);

const isDirty = computed(() => {
  if (!info.value) return false;
  const initialQuantityText = formatQty(info.value.initial_quantity);
  return (
    String(newQuantity.value ?? "").trim() !== initialQuantityText ||
    String(reason.value || "").trim() !== ""
  );
});

function guardClose() {
  if (saving.value) return false;
  if (isDirty.value) {
    confirmDiscard.value = true;
    return false;
  }
  return true;
}

function requestClose() {
  if (!guardClose()) return;
  emit("close");
}

function confirmDiscardClose() {
  confirmDiscard.value = false;
  emit("close");
}

function newRequestId() {
  if (typeof crypto !== "undefined" && crypto.randomUUID) return crypto.randomUUID();
  return `init-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
}

// 同一份修正内容（商品 + 新数量 + 原因）重试时必须复用同一个幂等号，
// 否则后端会把同一差额重复应用到库存（响应丢失后的重试会翻倍）。
let correctionRequestKey = "";
let correctionRequestId = "";

function requestIdFor(partId, quantity, reasonText) {
  const key = `${partId}|${quantity}|${reasonText}`;
  if (!correctionRequestId || key !== correctionRequestKey) {
    correctionRequestKey = key;
    correctionRequestId = newRequestId();
  }
  return correctionRequestId;
}

async function submit() {
  if (!canSubmit.value || !info.value || !props.part?.id) return;
  if (!isMobileOnline.value) {
    submitError.value = localize("Sin conexión: corregir la carga inicial requiere conexión.");
    return;
  }
  saving.value = true;
  submitError.value = "";
  const quantity = roundQty(Number(newQuantity.value));
  const reasonText = reason.value.trim();
  try {
    const res = await apiFetch(`/api/products/${props.part.id}/initial-stock/correction`, {
      method: "POST",
      silent: true,
      body: JSON.stringify({
        new_quantity: quantity,
        reason: reasonText,
        request_id: requestIdFor(props.part.id, quantity, reasonText),
      }),
    });
    if (!res.ok) {
      submitError.value = (await readApiError(res)) || localize("No se pudo guardar la corrección");
      return;
    }
    const data = await res.json();
    correctionRequestKey = "";
    correctionRequestId = "";
    await queryClient.invalidateQueries({ queryKey: ["mobile", "initial-stock", props.part.id] });
    emit("saved", data);
    emit("close");
  } catch (error) {
    // 保留同一个 request_id，用户重试时后端按幂等回放，不会重复入账。
    submitError.value = localize("No se pudo guardar la corrección");
  } finally {
    saving.value = false;
  }
}

watch(
  () => props.open,
  (open) => {
    if (!open) {
      saving.value = false;
      submitError.value = "";
      confirmDiscard.value = false;
      correctionRequestKey = "";
      correctionRequestId = "";
    }
  },
);
</script>
