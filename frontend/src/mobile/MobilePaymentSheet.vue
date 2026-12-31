<template>
  <MobileBottomSheet
    :open="open"
    :title="labels.title"
    :close-disabled="submitting"
    body-class="space-y-3 px-4 py-4"
    :before-close="guardClose"
    @close="emit('close')"
  >
    <template #subtitle>
      <p class="mt-0.5 truncate text-sm font-bold text-primary">{{ client?.name }}</p>
    </template>
    <div class="flex items-center justify-between gap-3 rounded-xl border border-danger/25 bg-danger/10 px-3 py-3">
              <span class="text-[11px] font-bold uppercase tracking-wider text-danger/80">{{ labels.debt }}</span>
              <span class="font-mono text-2xl font-black leading-none tabular-nums text-danger">{{ formatMoney(client?.debt || 0) }}</span>
            </div>
            <div
              v-if="!isOnline"
              class="flex items-start gap-2 rounded-xl border border-warning/30 bg-warning/10 px-3 py-2.5 text-[11px] font-semibold leading-relaxed text-warning"
              data-testid="mobile-payment-offline-note"
            >
              <WifiOff :size="15" class="mt-0.5 shrink-0" />
              <span class="min-w-0">{{ labels.offlineNotice }}</span>
            </div>
            <div
              v-if="contextError"
              class="flex items-center justify-between gap-2 rounded-xl border border-danger/30 bg-danger/10 px-3 py-2 text-xs font-bold text-danger"
            >
              <span class="min-w-0">{{ contextError }}</span>
              <button type="button" class="shrink-0 underline" @click="loadContext">{{ $tv("Reintentar") }}</button>
            </div>
            <div class="rounded-xl border border-line bg-surface-raised p-3">
              <label for="mobile-payment-amount" class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.amount }}</label>
              <div class="mt-1.5 flex items-center gap-2">
                <input
                  id="mobile-payment-amount"
                  v-model="form.amount"
                  type="text"
                  inputmode="decimal"
                  autocomplete="off"
                  enterkeyhint="done"
                  class="min-w-0 flex-1 bg-transparent font-mono text-2xl font-black tabular-nums text-primary outline-none"
                  placeholder="0,00"
                  @focus="$event.target.select()"
                />
                <MobileSegment
                  class="w-28 shrink-0"
                  :model-value="form.currency"
                  :options="currencyOptions"
                  @update:model-value="setCurrency"
                />
              </div>
              <p v-if="form.currency === 'BS'" class="mt-2 truncate font-mono text-[11px] font-semibold tabular-nums text-accent">
                ≈ {{ formatMoney(amountUsd) }} USD
              </p>
            </div>

            <div>
              <label class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.method }}</label>
              <div class="mt-2 grid grid-cols-2 gap-2">
                <button
                  v-for="method in methods"
                  :key="method.value"
                  type="button"
                  :aria-pressed="form.payment_method === method.value"
                  @click="form.payment_method = method.value"
                  class="min-h-11 rounded-xl border px-3 py-2.5 text-left transition-colors active:scale-[0.98]"
                  :class="form.payment_method === method.value
                    ? 'border-accent bg-accent/10 text-accent'
                    : 'border-line bg-surface text-secondary'"
                >
                  <span class="block text-xs font-bold">{{ method.label }}</span>
                </button>
              </div>
            </div>

            <div v-if="form.currency === 'BS'" class="rounded-xl border border-line bg-surface p-3">
              <label for="mobile-payment-rate" class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.rate }}</label>
              <input
                id="mobile-payment-rate"
                v-model="form.bcv_rate"
                type="text"
                inputmode="decimal"
                autocomplete="off"
                enterkeyhint="done"
                class="mt-1 h-11 w-full bg-transparent font-mono text-lg font-bold tabular-nums text-primary outline-none"
                placeholder="0,00"
              />
              <p class="mt-1 text-[10px] text-muted">{{ labels.rateHint }}</p>
            </div>

            <div>
              <label class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.applyTo }}</label>
              <select
                v-model="form.target_order_id"
                class="mt-2 h-11 w-full rounded-xl border border-line bg-surface px-3 text-sm font-semibold text-primary outline-none"
              >
                <option :value="null">{{ labels.general }}</option>
                <option v-for="order in openOrders" :key="order.id" :value="order.id">
                  {{ order.order_no }} · {{ formatMoney(order.unpaid_usd) }}
                </option>
              </select>
              <p class="mt-1 text-[10px] text-muted">{{ labels.applyHint }}</p>
            </div>

            <div class="grid grid-cols-1 gap-3">
              <div>
                <label class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.reference }}</label>
                <input
                  v-model="form.reference_no"
                  type="text"
                  maxlength="120"
                  class="mt-1 h-11 w-full rounded-xl border border-line bg-surface px-3 text-sm text-primary outline-none"
                  :placeholder="labels.referencePlaceholder"
                />
              </div>
              <div>
                <label class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.notes }}</label>
                <textarea
                  v-model="form.notes"
                  rows="2"
                  maxlength="500"
                  class="mt-1 w-full resize-none rounded-xl border border-line bg-surface px-3 py-2.5 text-sm text-primary outline-none"
                  :placeholder="labels.notesPlaceholder"
                ></textarea>
              </div>
            </div>

            <p v-if="errorMessage" class="rounded-xl border border-danger/30 bg-danger/10 px-3 py-2 text-xs font-bold text-danger">
      {{ errorMessage }}
    </p>

    <template #footer>
      <MobileButton block :disabled="submitting" @click="submit">
        <Loader2 v-if="submitting" :size="17" class="animate-spin" />
        <HandCoins v-else :size="17" />
        {{ submitting ? labels.saving : labels.save }}
      </MobileButton>
    </template>
  </MobileBottomSheet>

  <MobileConfirmDialog
    :visible="confirmDiscard"
    :title="$tv('Cambios sin guardar')"
    :message="$tv('Hay cambios sin guardar. ¿Descartar?')"
    :cancel-text="$tv('Cancelar')"
    :confirm-text="$tv('Descartar')"
    @cancel="confirmDiscard = false"
    @confirm="confirmDiscardClose"
  />
</template>

<script setup>
import { computed, ref, watch } from "vue";
import { useQuery } from "@tanstack/vue-query";
import { HandCoins, Loader2, WifiOff } from "lucide-vue-next";
import { apiFetch, readApiError } from "../utils/api";
import { formatMoney, parseMoneyInput } from "../utils/money";
import { localize, localizeReactive, localizeTemplate } from "../composables/useI18n";
import { useNotifications } from "../composables/useNotifications";
import { notifyClientsChanged } from "../composables/useClientsSync";
import {
  isMobileOnline,
  fetchMobileCached,
  queueMobilePayment,
  markMobileNetworkDown,
} from "./offline";
import { getOfflineScope } from "../offline/db";
import MobileButton from "./ui/MobileButton.vue";
import MobileBottomSheet from "./ui/MobileBottomSheet.vue";
import MobileSegment from "./ui/MobileSegment.vue";
import MobileConfirmDialog from "./ui/MobileConfirmDialog.vue";

const props = defineProps({
  open: { type: Boolean, default: false },
  client: { type: Object, default: null },
});
const emit = defineEmits(["close", "saved"]);

const labels = localizeReactive({
  title: "Registrar cobro",
  close: "Cerrar",
  debt: "Deuda actual",
  amount: "Monto recibido",
  method: "Forma de pago",
  rate: "Tasa aplicada (Bs/USD)",
  rateHint: "Use la tasa real de esta operación; no se recalcula con la tasa del día.",
  applyTo: "Aplicar a",
  general: "A cuenta general (FIFO por vencimiento)",
  applyHint: "Si elige una factura, el monto no puede superar su saldo pendiente.",
  reference: "Referencia",
  referencePlaceholder: "Pago móvil, Zelle, transferencia...",
  notes: "Nota",
  notesPlaceholder: "Opcional",
  cashHint: "El efectivo queda en manos del propietario: no entra a la caja ni al cierre. El cobro se sincroniza con la tienda en pocos minutos.",
  save: "Registrar cobro",
  saving: "Guardando...",
  offlineNotice: "Sin conexión: el cobro se guardará en este teléfono y se enviará automáticamente al recuperar la señal.",
});

const currencyOptions = [
  { key: "USD", label: "USD", tone: "primary" },
  { key: "BS", label: "BS", tone: "primary" },
];

const USD_METHODS = [
  { value: "EFECTIVO_USD", label: "Efectivo USD" },
  { value: "ZELLE", label: "Zelle" },
  { value: "USDT", label: "USDT" },
];
const BS_METHODS = [
  { value: "EFECTIVO_BS", label: "Efectivo Bs" },
  { value: "PAGO_MOVIL", label: "Pago Móvil" },
  { value: "TRANSFERENCIA_BS", label: "Transferencia" },
  { value: "TARJETA_BS", label: "Tarjeta" },
];

const { showToast } = useNotifications();
// 模板里的离线提示依赖在线状态；直接用统一的移动端在线 computed。
const isOnline = isMobileOnline;
const submitting = ref(false);
const errorMessage = ref("");
const form = ref(emptyForm());
const confirmDiscard = ref(false);
const initialSnapshot = ref("");

const contextQuery = useQuery({
  queryKey: computed(() => ["mobile", "payment-context", props.client?.id || null]),
  enabled: computed(() => props.open && Boolean(props.client?.id)),
  queryFn: async () => {
    const [ordersResult, rateResult] = await Promise.allSettled([
      (async () => {
        const res = await fetchMobileCached(`/api/clients/${props.client.id}/open-orders`, {
          timeoutMs: 6000,
        });
        if (!res.ok) throw new Error("open-orders");
        return res.data?.orders || [];
      })(),
      (async () => {
        const res = await fetchMobileCached("/api/settings/bcv-rate", { timeoutMs: 6000 });
        if (!res.ok) throw new Error("bcv-rate");
        return Number(res.data?.rate || 0);
      })(),
    ]);
    return {
      orders: ordersResult.status === "fulfilled" ? ordersResult.value : [],
      rate: rateResult.status === "fulfilled" ? rateResult.value : 0,
      hasError: ordersResult.status === "rejected" || rateResult.status === "rejected",
    };
  },
});

const openOrders = computed(() => contextQuery.data.value?.orders || []);
const rateDefault = computed(() => contextQuery.data.value?.rate || 0);
const contextError = computed(() => {
  if (contextQuery.isError.value || contextQuery.data.value?.hasError) {
    return localize("No se pudieron cargar los datos.");
  }
  return "";
});

watch(rateDefault, (rate) => {
  if (props.open && form.value.currency === "BS" && !parsedRate.value && rate > 0) {
    form.value.bcv_rate = formatRateInput(rate);
  }
});

function emptyForm() {
  return {
    amount: "",
    currency: "USD",
    payment_method: "EFECTIVO_USD",
    bcv_rate: "",
    reference_no: "",
    notes: "",
    target_order_id: null,
    request_id: newRequestId(),
  };
}

const methods = computed(() =>
  (form.value.currency === "BS" ? BS_METHODS : USD_METHODS).map((method) => ({
    ...method,
    label: localize(method.label),
  }))
);
const parsedAmount = computed(() => parseMoneyInput(form.value.amount));
const parsedRate = computed(() => parseMoneyInput(form.value.bcv_rate));
const amountUsd = computed(() => {
  const amount = parsedAmount.value;
  if (!amount) return 0;
  if (form.value.currency === "USD") return amount;
  const rate = parsedRate.value;
  return rate > 0 ? amount / rate : 0;
});
const selectedOrder = computed(
  () => openOrders.value.find((o) => o.id === form.value.target_order_id) || null
);

function formatRateInput(rate) {
  return String(rate ?? "").replace(".", ",");
}

function setCurrency(currency) {
  form.value.currency = currency;
  form.value.payment_method = currency === "BS" ? "EFECTIVO_BS" : "EFECTIVO_USD";
  if (currency === "BS" && !parsedRate.value && rateDefault.value > 0) {
    form.value.bcv_rate = formatRateInput(rateDefault.value);
  }
}

function paymentSnapshot() {
  const current = form.value;
  return JSON.stringify({
    amount: current.amount,
    currency: current.currency,
    payment_method: current.payment_method,
    bcv_rate: current.bcv_rate,
    reference_no: current.reference_no,
    notes: current.notes,
    target_order_id: current.target_order_id ?? null,
  });
}

const isDirty = computed(
  () => Boolean(initialSnapshot.value) && paymentSnapshot() !== initialSnapshot.value,
);

function guardClose() {
  if (submitting.value) return false;
  if (isDirty.value) {
    confirmDiscard.value = true;
    return false;
  }
  return true;
}


function confirmDiscardClose() {
  confirmDiscard.value = false;
  emit("close");
}

function newRequestId() {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID().replace(/-/g, "");
  }
  return `mp${Date.now()}${Math.random().toString(16).slice(2, 10)}`;
}

function loadContext() {
  if (!props.client?.id) return Promise.resolve();
  return contextQuery.refetch();
}

async function submit() {
  if (submitting.value) return;
  errorMessage.value = "";
  const amount = parsedAmount.value;
  if (amount <= 0) {
    errorMessage.value = localize("Indique un monto mayor a cero.");
    return;
  }
  const rate = parsedRate.value;
  if (form.value.currency === "BS" && rate <= 0) {
    errorMessage.value = localize("Indique la tasa aplicada para el pago en bolívares.");
    return;
  }
  if (selectedOrder.value && amountUsd.value > Number(selectedOrder.value.unpaid_usd || 0) + 0.01) {
    errorMessage.value = localizeTemplate("El monto supera el saldo de {order}.", {
      order: selectedOrder.value.order_no,
    });
    return;
  }
  if (!props.client?.id) {
    errorMessage.value = localize("Cliente no válido.");
    return;
  }
  const requestId = form.value.request_id || newRequestId();
  form.value.request_id = requestId;
  const payload = {
    client_id: props.client.id,
    amount,
    currency: form.value.currency,
    payment_method: form.value.payment_method,
    bcv_rate: form.value.currency === "BS" ? rate : null,
    reference_no: form.value.reference_no.trim(),
    notes: form.value.notes.trim(),
    target_order_id: form.value.target_order_id || null,
    request_id: requestId,
  };

  const scope = getOfflineScope();
  submitting.value = true;
  try {
    const res = await apiFetch("/api/mobile/payments", {
      method: "POST",
      body: JSON.stringify(payload),
      silent: true,
    });
    if (getOfflineScope() !== scope) return;
    if (!res.ok) {
      errorMessage.value = await readApiError(res);
      return;
    }
    const data = await res.json();
    if (getOfflineScope() !== scope) return;
    if (data.status === "PENDING") {
      showToast(localize("Cobro enviado. Se aplicará en la próxima sincronización."), "success");
    } else {
      showToast(`${localize("Cobro registrado")} · ${data.receipt_no || "MOV"}`, "success");
    }
    notifyClientsChanged({
      source: "mobile-payment",
      clientIds: props.client?.id ? [props.client.id] : [],
    });
    emit("saved", data);
    form.value = emptyForm();
    emit("close");
  } catch (error) {
    if (getOfflineScope() !== scope) return;
    markMobileNetworkDown();
    try {
      const queued = await queueMobilePayment(payload, {
        clientName: props.client?.name || props.client?.client_name || "",
      });
      showToast(localize("Sin conexión: cobro guardado para sincronizar."), "success");
      emit("saved", {
        status: "QUEUED",
        queued: true,
        request_id: queued.request_id,
      });
      form.value = emptyForm();
      emit("close");
    } catch (queueError) {
      errorMessage.value = localize("No se pudo registrar el cobro.");
    }
  } finally {
    submitting.value = false;
  }
}

watch(
  () => props.open,
  (open) => {
    if (!open) {
      confirmDiscard.value = false;
      return;
    }
    errorMessage.value = "";
    confirmDiscard.value = false;
    form.value = emptyForm();
    initialSnapshot.value = paymentSnapshot();
  },
  { immediate: true },
);
</script>