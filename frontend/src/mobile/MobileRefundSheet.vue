<template>
  <MobileDetailSheet
    :open="open"
    :title="$tv('Autorización de devolución')"
    body-class="space-y-3 p-4"
    :before-close="guardClose"
    @close="closeRefund"
  >
    <div class="rounded-xl border border-line bg-surface p-3">
      <div class="flex items-center justify-between gap-2">
        <span class="text-xs font-bold text-primary">{{ order?.orderId || "—" }}</span>
        <span class="min-w-0 truncate text-[11px] text-muted">{{ isGenericClientName(order?.clientName) ? $tv("Cliente general") : order?.clientName }}</span>
      </div>
      <div class="mt-2 flex items-center justify-between gap-2 border-t border-line/60 pt-2">
        <span class="text-[11px] font-semibold text-muted">{{ $tv("Total") }}</span>
        <span class="font-mono text-sm font-black tabular-nums text-primary">{{ formatMoney(orderTotal) }}</span>
      </div>
      <div v-if="alreadyRefunded > 0" class="mt-1 flex items-center justify-between gap-2">
        <span class="text-[11px] font-semibold text-muted">{{ $tv("Devuelto") }}</span>
        <span class="font-mono text-xs font-bold tabular-nums text-warning">{{ formatMoney(alreadyRefunded) }}</span>
      </div>
    </div>

    <p
      v-if="!isMobileOnline"
      data-testid="mobile-refund-offline"
      class="flex items-start gap-1.5 rounded-xl border border-warning/30 bg-warning/10 px-3 py-2 text-[11px] font-semibold text-warning-dark"
    >
      <WifiOff :size="14" class="mt-0.5 shrink-0" />
      {{ $tv("Sin conexión: las devoluciones requieren conexión.") }}
    </p>

    <section v-if="lines.length" class="rounded-xl border border-line bg-surface p-3">
      <div class="mb-2 flex items-center justify-between gap-2">
        <span class="text-[10px] font-bold uppercase tracking-wider text-muted">
          {{ $tv("Productos a devolver") }}
        </span>
        <button
          type="button"
          class="shrink-0 text-[11px] font-bold text-accent underline underline-offset-2"
          data-testid="mobile-refund-toggle-all"
          @click="toggleAll"
        >
          {{ allSelected ? $tv("Deseleccionar todo") : $tv("Seleccionar todo") }}
        </button>
      </div>
      <div class="space-y-2">
        <div
          v-for="line in lines"
          :key="line.itemId"
          class="rounded-lg border border-line/70 bg-surface-raised px-2.5 py-2"
          :class="line.selected ? '' : 'opacity-60'"
        >
          <div class="flex items-start gap-2">
            <input
              :id="`mobile-refund-select-${line.itemId}`"
              :checked="line.selected"
              data-testid="mobile-refund-line-select"
              type="checkbox"
              class="mt-0.5 h-4 w-4 shrink-0 accent-accent"
              @change="toggleLine(line, $event.target.checked)"
            />
            <label :for="`mobile-refund-select-${line.itemId}`" class="min-w-0 flex-1 cursor-pointer">
              <span class="block truncate text-xs font-bold text-primary">{{ line.name }}</span>
              <span class="mt-0.5 block text-[10px] text-muted">
                {{ $tv(line.unitLabel || "Unidad") }} · {{ $tv("Disponible") }} {{ formatQty(line.maxQty) }}
              </span>
            </label>
          </div>
          <div class="mt-2 flex items-center justify-end gap-2">
            <input
              :value="line.qty"
              data-testid="mobile-refund-line-qty"
              type="number"
              :min="line.allowDecimal ? '0.001' : '1'"
              :step="qtyStep(Boolean(line.allowDecimal))"
              :inputmode="line.allowDecimal ? 'decimal' : 'numeric'"
              :max="line.maxQty"
              :disabled="!line.selected || submitting"
              :aria-label="`${$tv('Cantidad')} ${line.name}`"
              class="h-9 w-24 rounded-lg border border-line bg-surface px-2 text-right font-mono text-sm font-bold tabular-nums text-primary outline-none focus:border-accent disabled:opacity-50"
              @input="updateQty(line, $event.target.value)"
            />
            <span class="w-12 shrink-0 text-[11px] font-semibold text-muted">/ {{ formatQty(line.maxQty) }}</span>
          </div>
        </div>
      </div>
    </section>

    <div class="flex items-center justify-between rounded-xl border border-line bg-surface px-3 py-2.5">
      <span class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ $tv("Monto a reembolsar") }}</span>
      <span data-testid="mobile-refund-total" class="font-mono text-sm font-black tabular-nums text-danger">
        {{ formatMoney(selectedTotal) }}
      </span>
    </div>

    <label class="block rounded-xl border border-line bg-surface p-3">
      <span class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ $tv("Forma de reembolso") }}</span>
      <select
        v-model="refundMethod"
        data-testid="mobile-refund-method"
        class="mt-1.5 h-11 w-full rounded-xl border border-line bg-surface px-3 text-sm font-semibold text-primary outline-none focus:border-accent"
        :disabled="submitting"
      >
        <option v-for="method in refundMethods" :key="method.value" :value="method.value">
          {{ method.label }}
        </option>
      </select>
    </label>

    <label v-if="needsReference" class="block rounded-xl border border-line bg-surface p-3">
      <span class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ $tv("Referencia de la devolución") }}</span>
      <input
        v-model="refundReference"
        data-testid="mobile-refund-reference"
        type="text"
        maxlength="100"
        autocomplete="off"
        :placeholder="$tv('Opcional: número de referencia')"
        class="mt-1.5 h-11 w-full rounded-xl border border-line bg-surface px-3 text-sm font-semibold text-primary outline-none focus:border-accent"
        :disabled="submitting"
      />
    </label>

    <div v-if="!canRefundWithoutPin" class="rounded-xl border border-line bg-surface p-3">
      <label for="mobile-refund-password" class="text-[10px] font-bold uppercase tracking-wider text-muted">
        {{ $tv("Contraseña de gerente / administrador") }}
      </label>
      <input
        id="mobile-refund-password"
        v-model="approvalPin"
        data-testid="mobile-refund-password"
        type="password"
        autocomplete="off"
        :placeholder="$tv('Ingrese la contraseña')"
        class="mt-1.5 h-11 w-full rounded-xl border border-line bg-surface px-3 text-sm font-semibold text-primary outline-none focus:border-accent"
        :disabled="submitting"
        @keydown.enter.prevent="submitRefund"
      />
      <p class="mt-2 text-[10px] leading-relaxed text-muted">
        {{ $tv("Toda devolución requiere la contraseña de un administrador o gerente para continuar.") }}
      </p>
    </div>

    <p
      v-if="errorMessage"
      data-testid="mobile-refund-error"
      class="rounded-xl border border-danger/30 bg-danger/10 px-3 py-2 text-xs font-semibold text-danger"
    >
      {{ errorMessage }}
    </p>

    <template #footer>
      <div class="flex gap-2">
        <MobileButton variant="secondary" block :disabled="submitting" @click="closeRefund">
          {{ $tv("Cancelar") }}
        </MobileButton>
        <MobileButton
          variant="danger"
          block
          data-testid="mobile-refund-confirm"
          :disabled="!canSubmit"
          @click="submitRefund"
        >
          <Loader2 v-if="submitting" :size="16" class="animate-spin" />
          {{ submitting ? $tv("Procesando...") : $tv("Autorizar devolución") }}
        </MobileButton>
      </div>
    </template>
  </MobileDetailSheet>
</template>

<script setup>
import { computed, ref, watch } from "vue";
import { Loader2, WifiOff } from "lucide-vue-next";
import { apiFetch, formatApiError } from "../utils/api";
import { formatMoney } from "../utils/money";
import { formatQty, normalizeQty, qtyStep, roundQty } from "../utils/quantity";
import { isGenericClientName } from "../utils/orderClient";
import { localize, useI18n } from "../composables/useI18n";
import { useAuth } from "../composables/useAuth";
import { useNotifications } from "../composables/useNotifications";
import { isMobileOnline } from "./offline";
import MobileButton from "./ui/MobileButton.vue";
import MobileDetailSheet from "./ui/MobileDetailSheet.vue";

const REFUND_METHODS_REQUIRING_REFERENCE = [
  "Card_POS",
  "Biopago",
  "Pago_Movil",
  "Transfer_BS",
  "Zelle",
  "USDT",
];

const props = defineProps({
  open: { type: Boolean, default: false },
  order: { type: Object, default: null },
});

const emit = defineEmits(["close", "refunded"]);

const { currentUserObj } = useAuth();
const { showToast } = useNotifications();
const { currentLang } = useI18n();

const lines = ref([]);
const refundMethod = ref("Cash_USD");
const refundReference = ref("");
const approvalPin = ref("");
const submitting = ref(false);
const errorMessage = ref("");
let refundRequestId = null;
let refundRequestKey = null;

const refundMethods = computed(() => {
  void currentLang.value;
  return [
    { value: "Cash_USD", label: localize("Efectivo USD") },
    { value: "Cash_BS", label: localize("Efectivo Bs") },
    { value: "Card_POS", label: localize("Tarjeta / Punto") },
    { value: "Biopago", label: "Biopago" },
    { value: "Pago_Movil", label: localize("Pago Móvil") },
    { value: "Transfer_BS", label: localize("Transferencia Bs") },
    { value: "Zelle", label: "Zelle" },
    { value: "USDT", label: "USDT" },
  ];
});

const canRefundWithoutPin = computed(() =>
  ["admin", "super_admin"].includes(String(currentUserObj.value?.role || "").toLowerCase()),
);
const needsReference = computed(() => REFUND_METHODS_REQUIRING_REFERENCE.includes(refundMethod.value));
const orderTotal = computed(() => Number(props.order?.totalUsd ?? props.order?.total_usd ?? 0));
const alreadyRefunded = computed(() =>
  Math.max(0, Number(props.order?.refundedAmountUsd ?? props.order?.refunded_amount_usd ?? 0)),
);
const selectedLines = computed(() =>
  lines.value.filter((line) => line.selected && Number(line.qty) > 0),
);
const allSelected = computed(
  () => lines.value.length > 0 && selectedLines.value.length === lines.value.length,
);
const selectedTotal = computed(() =>
  selectedLines.value.reduce((sum, line) => sum + Number(line.unitAmount || 0) * Number(line.qty || 0), 0),
);
const canSubmit = computed(
  () =>
    !submitting.value &&
    isMobileOnline.value &&
    selectedLines.value.length > 0 &&
    (canRefundWithoutPin.value || Boolean(approvalPin.value.trim())),
);

function makeRequestId() {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID().replace(/-/g, "");
  }
  return `refund-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
}

function defaultRefundMethod(order = {}) {
  const method = String(order.paymentMethod || "").toUpperCase();
  const splits = order.paymentSplits || {};
  const splitKeys = Object.keys(splits).filter((key) => Number(splits[key] || 0) > 0);
  if (splitKeys.length === 1) {
    const key = splitKeys[0].toLowerCase();
    if (key === "cashbs") return "Cash_BS";
    if (key === "cardpos") return "Card_POS";
    if (key === "pagomovil") return "Pago_Movil";
    if (key === "cashusd") return "Cash_USD";
  }
  if (method.includes("FIADO") || method.includes("CREDIT") || method.includes("ABONO")) return "Cash_USD";
  if (method.includes("CASH_BS") || method.includes("EFECTIVO_BS")) return "Cash_BS";
  if (method.includes("CARD") || method.includes("POS")) return "Card_POS";
  if (method.includes("PAGO_MOVIL") || method.includes("PAGO MOVIL")) return "Pago_Movil";
  return "Cash_USD";
}

function buildLines(order) {
  return (order?.items || [])
    .map((item) => {
      const maxQty = Math.max(0, Number(item.refundable_quantity ?? item.quantity ?? 0));
      const refundable = Math.max(0, Number(item.refundable_amount_usd ?? 0));
      const unitCode = String(item.unit_code || "base").trim().toLowerCase();
      return {
        itemId: item.item_id ?? item.id,
        name: item.name || item.code || "—",
        unitLabel: item.unit_label || "",
        maxQty,
        qty: maxQty,
        selected: maxQty > 0,
        unitAmount: maxQty > 0 ? refundable / maxQty : 0,
        allowDecimal: unitCode === "base" && Boolean(item.base_unit_allows_decimal),
      };
    })
    .filter((line) => line.itemId && line.maxQty > 0);
}

function resetFromOrder() {
  const order = props.order;
  if (!order) return;
  lines.value = buildLines(order);
  refundMethod.value = defaultRefundMethod(order);
  refundReference.value = "";
  approvalPin.value = "";
  errorMessage.value = "";
  submitting.value = false;
  const key = order.dbId ?? order.orderId;
  if (refundRequestKey !== key) {
    refundRequestId = makeRequestId();
    refundRequestKey = key;
  }
}

function normalizeLine(line) {
  const max = Math.max(0.001, Number(line.maxQty) || 0.001);
  const min = line.allowDecimal ? 0.001 : 1;
  let qty = normalizeQty(line.qty, { allowDecimal: Boolean(line.allowDecimal), min });
  if (qty > max) qty = max;
  line.qty = qty;
}

function toggleLine(line, selected) {
  line.selected = Boolean(selected);
  if (line.selected && (!line.qty || Number(line.qty) <= 0)) line.qty = line.maxQty;
}

function toggleAll() {
  const next = !allSelected.value;
  lines.value.forEach((line) => {
    line.selected = next;
    if (next && (!line.qty || Number(line.qty) <= 0)) line.qty = line.maxQty;
  });
}

function updateQty(line, value) {
  line.qty = value;
  normalizeLine(line);
}

watch(
  () => [props.open, props.order?.dbId, props.order?.orderId],
  ([open]) => {
    if (open) resetFromOrder();
  },
  { immediate: true },
);

function guardClose() {
  return !submitting.value;
}

function closeRefund() {
  if (submitting.value) return;
  emit("close");
}

async function submitRefund() {
  if (!canSubmit.value || !props.order?.dbId) return;
  const selected = selectedLines.value;
  if (!selected.length) {
    errorMessage.value = localize("Seleccione al menos una línea o cantidad para devolver.");
    return;
  }
  submitting.value = true;
  errorMessage.value = "";
  try {
    if (!refundRequestId) refundRequestId = makeRequestId();
    const res = await apiFetch(`/api/pos/orders/${props.order.dbId}/refund`, {
      method: "POST",
      body: JSON.stringify({
        request_id: refundRequestId,
        ...(approvalPin.value.trim() ? { approval_pin: approvalPin.value.trim() } : {}),
        refund_method: refundMethod.value,
        ...(refundReference.value.trim() ? { refund_reference: refundReference.value.trim() } : {}),
        items: selected.map((line) => ({
          order_item_id: line.itemId,
          quantity: roundQty(Number(line.qty), 4),
        })),
      }),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      const message = formatApiError(err, res.status);
      errorMessage.value = message || localize("No se pudo procesar la devolución.");
      if (res.status !== 403) showToast(errorMessage.value, "error");
      return;
    }
    const response = await res.json().catch(() => ({}));
    refundRequestId = null;
    refundRequestKey = null;
    showToast(localize("Productos devueltos al inventario."), "success");
    emit("refunded", { response, order: props.order });
    emit("close");
  } catch (error) {
    const message = localize("No se pudo procesar la devolución.");
    errorMessage.value = message;
    showToast(message, "error");
  } finally {
    submitting.value = false;
  }
}
</script>
