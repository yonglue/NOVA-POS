<template>
  <Teleport to="body">
    <Transition name="pay-sheet">
      <div
        v-if="open"
        ref="sheetEl"
        role="dialog"
        aria-modal="true"
        :aria-label="labels.title"
        tabindex="-1"
        class="fixed inset-0 z-[10050] flex flex-col justify-end bg-black/50 outline-none"
        @click.self="close"
        @keydown.esc.stop.prevent="close"
      >
        <div class="flex max-h-[92dvh] w-full flex-col overflow-hidden rounded-t-3xl bg-surface shadow-2xl">
          <header class="flex shrink-0 items-start justify-between gap-3 border-b border-line px-4 py-3">
            <div class="min-w-0">
              <h2 class="truncate text-base font-bold text-primary">{{ labels.title }}</h2>
              <p class="mt-0.5 truncate text-xs font-semibold text-secondary">{{ client?.name }}</p>
              <p class="mt-1 truncate text-[10px] text-muted">
                {{ labels.debt }}:
                <span class="font-mono font-black tabular-nums text-danger">{{ formatMoney(client?.debt || 0) }}</span>
              </p>
            </div>
            <MobileIconButton :aria-label="labels.close" @click="close">
              <X :size="20" />
            </MobileIconButton>
          </header>

          <div class="min-h-0 flex-1 space-y-3 overflow-y-auto overscroll-contain px-4 py-4">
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
                  <span class="mt-0.5 block text-[10px] opacity-70">{{ method.hint }}</span>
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

            <p class="rounded-xl bg-surface-muted px-3 py-2 text-[10px] leading-relaxed text-muted">
              {{ labels.cashHint }}
            </p>
          </div>

          <div class="shrink-0 border-t border-line bg-surface px-4 pt-3 pb-[calc(12px+env(safe-area-inset-bottom))]">
            <MobileButton block :disabled="submitting" @click="submit">
              <Loader2 v-if="submitting" :size="17" class="animate-spin" />
              <HandCoins v-else :size="17" />
              {{ submitting ? labels.saving : labels.save }}
            </MobileButton>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<script setup>
import { computed, ref, watch, nextTick, onUnmounted, onDeactivated } from "vue";
import { X, HandCoins, Loader2 } from "lucide-vue-next";
import { apiFetch, readApiError } from "../utils/api";
import { formatMoney, parseMoneyInput } from "../utils/money";
import { localize, localizeReactive, localizeTemplate } from "../composables/useI18n";
import { useNotifications } from "../composables/useNotifications";
import MobileButton from "./ui/MobileButton.vue";
import MobileIconButton from "./ui/MobileIconButton.vue";
import MobileSegment from "./ui/MobileSegment.vue";
import { lockMobileScroll, useMobileBack } from "./ui/overlay";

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
});

const currencyOptions = [
  { key: "USD", label: "USD", tone: "primary" },
  { key: "BS", label: "BS", tone: "primary" },
];

const USD_METHODS = [
  { value: "EFECTIVO_USD", label: "Efectivo USD", hint: "Propietario" },
  { value: "ZELLE", label: "Zelle", hint: "USD" },
  { value: "USDT", label: "USDT", hint: "Cripto" },
];
const BS_METHODS = [
  { value: "EFECTIVO_BS", label: "Efectivo Bs", hint: "Propietario" },
  { value: "PAGO_MOVIL", label: "Pago Móvil", hint: "Bs" },
  { value: "TRANSFERENCIA_BS", label: "Transferencia", hint: "Bs" },
  { value: "TARJETA_BS", label: "Tarjeta", hint: "Bs" },
];

const { showToast } = useNotifications();
const sheetEl = ref(null);
const submitting = ref(false);
const errorMessage = ref("");
const contextError = ref("");
const openOrders = ref([]);
const rateDefault = ref(0);
const form = ref(emptyForm());
let contextRequestId = 0;
let releaseScrollLock = null;

function emptyForm() {
  return {
    amount: "",
    currency: "USD",
    payment_method: "EFECTIVO_USD",
    bcv_rate: "",
    reference_no: "",
    notes: "",
    target_order_id: null,
  };
}

const methods = computed(() =>
  (form.value.currency === "BS" ? BS_METHODS : USD_METHODS).map((method) => ({
    ...method,
    label: localize(method.label),
    hint: localize(method.hint),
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

function close() {
  if (submitting.value) return;
  emit("close");
}

function newRequestId() {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID().replace(/-/g, "");
  }
  return `mp${Date.now()}${Math.random().toString(16).slice(2, 10)}`;
}

async function loadContext() {
  const requestId = ++contextRequestId;
  openOrders.value = [];
  rateDefault.value = 0;
  contextError.value = "";
  if (!props.client?.id) return;
  const tasks = [
    (async () => {
      const res = await apiFetch(`/api/clients/${props.client.id}/open-orders`, { silent: true });
      if (!res.ok) throw new Error("open-orders");
      return (await res.json()).orders || [];
    })(),
    (async () => {
      const res = await apiFetch("/api/settings/bcv-rate", { silent: true });
      if (!res.ok) throw new Error("bcv-rate");
      const data = await res.json();
      return Number(data.rate || 0);
    })(),
  ];
  const [ordersResult, rateResult] = await Promise.allSettled(tasks);
  if (requestId !== contextRequestId) return;
  if (ordersResult.status === "fulfilled") openOrders.value = ordersResult.value;
  if (rateResult.status === "fulfilled") rateDefault.value = rateResult.value;
  if (ordersResult.status === "rejected" || rateResult.status === "rejected") {
    contextError.value = localize("No se pudieron cargar los datos.");
  }
  if (form.value.currency === "BS" && !parsedRate.value && rateDefault.value > 0) {
    form.value.bcv_rate = formatRateInput(rateDefault.value);
  }
}

async function submit() {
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

  submitting.value = true;
  try {
    const res = await apiFetch("/api/mobile/payments", {
      method: "POST",
      body: JSON.stringify({
        client_id: props.client.id,
        amount,
        currency: form.value.currency,
        payment_method: form.value.payment_method,
        bcv_rate: form.value.currency === "BS" ? rate : null,
        reference_no: form.value.reference_no.trim(),
        notes: form.value.notes.trim(),
        target_order_id: form.value.target_order_id || null,
        request_id: newRequestId(),
      }),
    });
    if (!res.ok) {
      errorMessage.value = await readApiError(res);
      return;
    }
    const data = await res.json();
    if (data.status === "PENDING") {
      showToast(localize("Cobro enviado. Se aplicará en la próxima sincronización."), "success");
    } else {
      showToast(`${localize("Cobro registrado")} · ${data.receipt_no || "MOV"}`, "success");
    }
    emit("saved", data);
    form.value = emptyForm();
    emit("close");
  } catch (error) {
    console.error(error);
    errorMessage.value = localize("No se pudo registrar el cobro.");
  } finally {
    submitting.value = false;
  }
}

watch(
  () => props.open,
  (open) => {
    if (!open) {
      contextRequestId += 1;
      const root = sheetEl.value;
      if (root && root.contains(document.activeElement)) {
        document.activeElement.blur?.();
      }
      if (releaseScrollLock) {
        releaseScrollLock();
        releaseScrollLock = null;
      }
      return;
    }
    errorMessage.value = "";
    contextError.value = "";
    form.value = emptyForm();
    if (!releaseScrollLock) releaseScrollLock = lockMobileScroll();
    nextTick(() => sheetEl.value?.focus({ preventScroll: true }));
    loadContext();
  },
  { immediate: true },
);

useMobileBack(
  () => props.open,
  () => {
    if (submitting.value) return false;
    close();
    return true;
  },
);

onDeactivated(() => {
  if (props.open) emit("close");
});

onUnmounted(() => {
  contextRequestId += 1;
  if (releaseScrollLock) {
    releaseScrollLock();
    releaseScrollLock = null;
  }
});
</script>

<style scoped>
.pay-sheet-enter-active { transition: all 0.28s cubic-bezier(0.16, 1, 0.3, 1); }
.pay-sheet-leave-active { transition: all 0.22s cubic-bezier(0.4, 0, 1, 1); }
.pay-sheet-enter-from,
.pay-sheet-leave-to { opacity: 0; transform: translateY(100%); }
</style>