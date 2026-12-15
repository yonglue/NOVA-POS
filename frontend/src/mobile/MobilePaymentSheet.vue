<template>
  <Teleport to="body">
    <Transition name="pay-sheet">
      <div v-if="open" class="fixed inset-0 z-[10050] flex flex-col justify-end bg-black/50" @click.self="close">
        <div class="flex max-h-[92dvh] w-full flex-col overflow-hidden rounded-t-3xl bg-surface shadow-2xl">
          <header class="flex shrink-0 items-start justify-between border-b border-line px-5 py-4">
            <div class="min-w-0">
              <h2 class="text-lg font-black text-primary">{{ labels.title }}</h2>
              <p class="mt-0.5 truncate text-xs font-semibold text-secondary">{{ client?.name }}</p>
              <p class="mt-1 text-[11px] text-muted">
                {{ labels.debt }}:
                <span class="font-mono font-black text-danger">{{ formatMoney(client?.debt || 0) }}</span>
              </p>
            </div>
            <button @click="close" class="rounded-full bg-surface-raised p-2 text-muted active:scale-90" :aria-label="labels.close">
              <X :size="20" />
            </button>
          </header>

          <div class="min-h-0 flex-1 space-y-4 overflow-y-auto px-5 py-4 pb-[calc(20px+env(safe-area-inset-bottom))]">
            <div class="rounded-2xl border border-line bg-surface-raised p-4">
              <label class="text-[11px] font-bold uppercase tracking-wider text-muted">{{ labels.amount }}</label>
              <div class="mt-2 flex items-center gap-2">
                <input
                  v-model.number="form.amount"
                  type="number"
                  inputmode="decimal"
                  min="0"
                  step="0.01"
                  class="min-w-0 flex-1 bg-transparent font-mono text-3xl font-black tabular-nums text-primary outline-none"
                  placeholder="0,00"
                  @focus="$event.target.select()"
                />
                <div class="flex shrink-0 rounded-xl bg-surface-muted p-1">
                  <button
                    v-for="cur in ['USD', 'BS']"
                    :key="cur"
                    @click="setCurrency(cur)"
                    class="rounded-lg px-3 py-1.5 text-xs font-black transition-colors"
                    :class="form.currency === cur ? 'bg-surface text-primary shadow-sm' : 'text-muted'"
                  >{{ cur }}</button>
                </div>
              </div>
              <p v-if="form.currency === 'BS'" class="mt-2 font-mono text-[11px] font-semibold text-accent">
                ≈ {{ formatMoney(amountUsd) }} USD
              </p>
            </div>

            <div>
              <label class="text-[11px] font-bold uppercase tracking-wider text-muted">{{ labels.method }}</label>
              <div class="mt-2 grid grid-cols-2 gap-2">
                <button
                  v-for="method in methods"
                  :key="method.value"
                  @click="form.payment_method = method.value"
                  class="rounded-xl border px-3 py-2.5 text-left transition-colors active:scale-[0.98]"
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
              <label class="text-[11px] font-bold uppercase tracking-wider text-muted">{{ labels.rate }}</label>
              <input
                v-model.number="form.bcv_rate"
                type="number"
                inputmode="decimal"
                min="0"
                step="0.0001"
                class="mt-1 w-full bg-transparent font-mono text-lg font-bold text-primary outline-none"
                placeholder="0,00"
              />
              <p class="mt-1 text-[10px] text-muted">{{ labels.rateHint }}</p>
            </div>

            <div>
              <label class="text-[11px] font-bold uppercase tracking-wider text-muted">{{ labels.applyTo }}</label>
              <select
                v-model="form.target_order_id"
                class="mt-2 w-full rounded-xl border border-line bg-surface px-3 py-3 text-sm font-semibold text-primary outline-none"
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
                <label class="text-[11px] font-bold uppercase tracking-wider text-muted">{{ labels.reference }}</label>
                <input
                  v-model="form.reference_no"
                  type="text"
                  maxlength="120"
                  class="mt-1 w-full rounded-xl border border-line bg-surface px-3 py-3 text-sm text-primary outline-none"
                  :placeholder="labels.referencePlaceholder"
                />
              </div>
              <div>
                <label class="text-[11px] font-bold uppercase tracking-wider text-muted">{{ labels.notes }}</label>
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

          <div class="shrink-0 border-t border-line bg-surface px-5 py-3 pb-[calc(12px+env(safe-area-inset-bottom))]">
            <button
              @click="submit"
              :disabled="submitting"
              class="flex w-full items-center justify-center gap-2 rounded-xl bg-accent py-3.5 text-sm font-black text-white shadow-sm transition-all active:scale-[0.98] disabled:opacity-50"
            >
              <Loader2 v-if="submitting" :size="17" class="animate-spin" />
              <HandCoins v-else :size="17" />
              {{ submitting ? labels.saving : labels.save }}
            </button>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<script setup>
import { computed, ref, watch } from "vue";
import { X, HandCoins, Loader2 } from "lucide-vue-next";
import { apiFetch, readApiError } from "../utils/api";
import { formatMoney } from "../utils/money";
import { localize, localizeReactive, localizeTemplate } from "../composables/useI18n";
import { useNotifications } from "../composables/useNotifications";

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
const submitting = ref(false);
const errorMessage = ref("");
const openOrders = ref([]);
const rateDefault = ref(0);
const form = ref(emptyForm());

function emptyForm() {
  return {
    amount: null,
    currency: "USD",
    payment_method: "EFECTIVO_USD",
    bcv_rate: null,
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
const amountUsd = computed(() => {
  const amount = Number(form.value.amount || 0);
  if (!amount) return 0;
  if (form.value.currency === "USD") return amount;
  const rate = Number(form.value.bcv_rate || 0);
  return rate > 0 ? amount / rate : 0;
});
const selectedOrder = computed(
  () => openOrders.value.find((o) => o.id === form.value.target_order_id) || null
);

function setCurrency(currency) {
  form.value.currency = currency;
  form.value.payment_method = currency === "BS" ? "EFECTIVO_BS" : "EFECTIVO_USD";
  if (currency === "BS" && !Number(form.value.bcv_rate || 0) && rateDefault.value > 0) {
    form.value.bcv_rate = rateDefault.value;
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
  openOrders.value = [];
  rateDefault.value = 0;
  if (!props.client?.id) return;
  const tasks = [
    (async () => {
      const res = await apiFetch(`/api/clients/${props.client.id}/open-orders`);
      if (res.ok) openOrders.value = (await res.json()).orders || [];
    })(),
    (async () => {
      const res = await apiFetch("/api/settings/bcv-rate");
      if (res.ok) {
        const data = await res.json();
        rateDefault.value = Number(data.rate || 0);
      }
    })(),
  ];
  await Promise.allSettled(tasks);
  if (form.value.currency === "BS" && !Number(form.value.bcv_rate || 0) && rateDefault.value > 0) {
    form.value.bcv_rate = rateDefault.value;
  }
}

async function submit() {
  errorMessage.value = "";
  const amount = Number(form.value.amount || 0);
  if (amount <= 0) {
    errorMessage.value = localize("Indique un monto mayor a cero.");
    return;
  }
  if (form.value.currency === "BS" && Number(form.value.bcv_rate || 0) <= 0) {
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
        bcv_rate: form.value.currency === "BS" ? Number(form.value.bcv_rate) : null,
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
    errorMessage.value = error?.message || localize("No se pudo registrar el cobro.");
  } finally {
    submitting.value = false;
  }
}

watch(
  () => props.open,
  (open) => {
    if (!open) return;
    errorMessage.value = "";
    form.value = emptyForm();
    loadContext();
  }
);
</script>

<style scoped>
.pay-sheet-enter-active { transition: all 0.28s cubic-bezier(0.16, 1, 0.3, 1); }
.pay-sheet-leave-active { transition: all 0.22s cubic-bezier(0.4, 0, 1, 1); }
.pay-sheet-enter-from,
.pay-sheet-leave-to { opacity: 0; transform: translateY(100%); }
</style>