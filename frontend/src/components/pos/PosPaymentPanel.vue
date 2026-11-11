<!-- src/components/pos/PosPaymentPanel.vue -->
<script setup>
import { computed, ref } from "vue";
import {
  CreditCard,
  Banknote,
  Zap,
  RefreshCw,
  DollarSign,
  Printer,
} from "lucide-vue-next";
import {
  fmtPrimary,
  fmtBsChannel,
  fmtUsdChannel,
} from "../../utils/pos/format";

const props = defineProps({
  cartItems: { type: Array, required: true },
  bcvRate: { type: Number, default: 1 },
  paymentSplit: { type: Object, required: true },
  primaryCurrency: { type: String, default: "USD" },
  totalBaseUsd: { type: Number, required: true },
  totalTaxUsd: { type: Number, required: true },
  totalUsd: { type: Number, required: true },
  totalPaidUsd: { type: Number, required: true },
  balanceRemaining: { type: Number, required: true },
  isSubmitting: { type: Boolean, default: false },
  isProcessingCheckout: { type: Boolean, default: false },
  isGeneratingQuote: { type: Boolean, default: false },
  isOverCreditLimit: { type: Boolean, default: false },
  client: { type: Object, default: null },
  t: { type: Object, required: true },
  paymentReference: { type: String, default: "" },
});
const emit = defineEmits([
  "update:primaryCurrency",
  "checkout",
  "generate-quote",
  "update:reference",
  "focus-channel",
]);

const totalCents = computed(() => Math.round((Number(props.totalUsd) || 0) * 100));
const paidCents = computed(() =>
  Math.round((Number(props.totalPaidUsd) || 0) * 100),
);
const amountOwedUsd = computed(
  () => Math.max(0, totalCents.value - paidCents.value) / 100,
);
const hasOverpayment = computed(() => paidCents.value > totalCents.value);
const hasInvalidPaymentAmounts = computed(() =>
  Object.values(props.paymentSplit).some((amount) => {
    const value = Number(amount);
    return !Number.isFinite(value) || value < 0;
  }),
);
const canCheckout = computed(
  () =>
    props.cartItems.length > 0 &&
    totalCents.value > 0 &&
    !hasOverpayment.value &&
    !hasInvalidPaymentAmounts.value &&
    !props.isSubmitting &&
    !props.isProcessingCheckout &&
    !props.isGeneratingQuote &&
    (!amountOwedUsd.value || (props.client && !props.isOverCreditLimit)),
);

const cardPosInputRef = ref(null);
const pagoMovilInputRef = ref(null);
const cashBsInputRef = ref(null);
const cashUsdInputRef = ref(null);
const referenceInputRef = ref(null);

defineExpose({
  cardPosInputRef,
  pagoMovilInputRef,
  cashBsInputRef,
  cashUsdInputRef,
  referenceInputRef,
});

const toggleCurrency = () => {
  emit(
    "update:primaryCurrency",
    props.primaryCurrency === "USD" ? "BS" : "USD",
  );
};

const handleCheckout = () => {
  if (canCheckout.value) emit("checkout");
};

// 🌟 一键凑整：自动按当前汇率填入剩余欠款
const fillRemaining = (channel, isBs) => {
  let amount = amountOwedUsd.value;
  if (isBs) {
    amount = amount * props.bcvRate;
  }
  // 保留两位小数
  props.paymentSplit[channel] = Number(Math.max(0, amount).toFixed(2));
};
</script>

<template>
  <div
    class="w-[410px] flex flex-col bg-surface backdrop-blur-xl rounded-xl border border-line shadow-lg shrink-0 overflow-hidden transition-all"
  >
    <div class="flex flex-col h-full w-full">
      <div class="flex-1 overflow-y-auto p-3.5 space-y-3">
        <div
          class="flex items-center justify-between border-b border-line pb-2"
        >
          <h3 class="font-bold text-xs text-primary uppercase tracking-wider">
            {{ t.pos.payPanelTitle }}
          </h3>
          <button
            @click="toggleCurrency"
            type="button"
            class="bg-accent/10 dark:bg-accent/20 hover:bg-accent/20 text-accent dark:text-accent border border-accent/20 px-2.5 py-1 rounded-lg text-xs font-bold font-mono transition-all cursor-pointer shadow-sm flex items-center gap-1"
          >
            <span
              >{{ t.pos.mainCurrency }}:
              {{ primaryCurrency === "USD" ? "USD ($)" : "Bs." }}</span
            >
          </button>
        </div>

        <div class="space-y-2.5 text-sm">
          <!-- 1. Card POS [F4] -->
          <div
            @click="$emit('focus-channel', 'cardPos')"
            class="bg-surface-raised p-2.5 rounded-xl border border-line transition-all duration-200 flex items-center justify-between shadow-sm cursor-pointer hover:border-accent hover:shadow-md focus-within:ring-2 focus-within:ring-accent focus-within:border-accent"
          >
            <div class="flex-1">
              <span
                class="font-bold text-primary flex items-center gap-1.5 text-[13px]"
                >{{ t.pos.payCardPos }}
                <span class="text-[10px] text-accent dark:text-accent font-mono"
                  >[F4]</span
                ></span
              >
              <span
                class="text-xs text-success font-mono font-bold block mt-0.5"
                >{{
                  fmtBsChannel(paymentSplit.cardPos, bcvRate, primaryCurrency)
                }}</span
              >
            </div>
            <div class="flex items-center gap-1.5">
              <span class="text-muted font-bold text-xs">Bs.</span>
              <div
                class="w-32 bg-surface border border-line rounded-lg px-3 py-1.5 shadow-inner focus-within:ring-2 focus-within:ring-success"
              >
                <input
                  ref="cardPosInputRef"
                  v-model.number="paymentSplit.cardPos"
                  type="number"
                  step="10"
                  placeholder="0"
                  class="w-full bg-transparent text-right font-mono font-black text-primary outline-none text-xl no-spinner"
                  @keydown.space.prevent="fillRemaining('cardPos', true)"
                />
              </div>
            </div>
          </div>

          <!-- 2. Pago Móvil [F5] -->
          <div
            @click="$emit('focus-channel', 'pagoMovil')"
            class="bg-surface-raised p-2.5 rounded-xl border border-line transition-all duration-200 flex items-center justify-between shadow-sm cursor-pointer hover:border-accent hover:shadow-md focus-within:ring-2 focus-within:ring-accent focus-within:border-accent"
          >
            <div class="flex-1">
              <span
                class="font-bold text-primary flex items-center gap-1.5 text-[13px]"
                >{{ t.pos.payPagoMovil }}
                <span class="text-[10px] text-accent dark:text-accent font-mono"
                  >[F5]</span
                ></span
              >
              <span
                class="text-xs text-success font-mono font-bold block mt-0.5"
                >{{
                  fmtBsChannel(paymentSplit.pagoMovil, bcvRate, primaryCurrency)
                }}</span
              >
            </div>
            <div class="flex items-center gap-1.5">
              <span class="text-muted font-bold text-xs">Bs.</span>
              <div
                class="w-32 bg-surface border border-line rounded-lg px-3 py-1.5 shadow-inner focus-within:ring-2 focus-within:ring-success"
              >
                <input
                  ref="pagoMovilInputRef"
                  v-model.number="paymentSplit.pagoMovil"
                  type="number"
                  step="10"
                  placeholder="0"
                  class="w-full bg-transparent text-right font-mono font-black text-primary outline-none text-xl no-spinner"
                  @keydown.space.prevent="fillRemaining('pagoMovil', true)"
                />
              </div>
            </div>
          </div>

          <!-- 3. Efectivo Bs. [F6] -->
          <div
            @click="$emit('focus-channel', 'cashBs')"
            class="bg-surface-raised p-2.5 rounded-xl border border-line transition-all duration-200 flex items-center justify-between shadow-sm cursor-pointer hover:border-accent hover:shadow-md focus-within:ring-2 focus-within:ring-accent focus-within:border-accent"
          >
            <div class="flex-1">
              <span
                class="font-bold text-primary flex items-center gap-1.5 text-[13px]"
                >{{ t.pos.payCashBs }}
                <span class="text-[10px] text-accent dark:text-accent font-mono"
                  >[F6]</span
                ></span
              >
              <span
                class="text-xs text-success font-mono font-bold block mt-0.5"
                >{{
                  fmtBsChannel(paymentSplit.cashBs, bcvRate, primaryCurrency)
                }}</span
              >
            </div>
            <div class="flex items-center gap-1.5">
              <span class="text-muted font-bold text-xs">Bs.</span>
              <div
                class="w-32 bg-surface border border-line rounded-lg px-3 py-1.5 shadow-inner focus-within:ring-2 focus-within:ring-success"
              >
                <input
                  ref="cashBsInputRef"
                  v-model.number="paymentSplit.cashBs"
                  type="number"
                  step="10"
                  placeholder="0"
                  class="w-full bg-transparent text-right font-mono font-black text-primary outline-none text-xl no-spinner"
                  @keydown.space.prevent="fillRemaining('cashBs', true)"
                />
              </div>
            </div>
          </div>

          <!-- 4. Cash USD [F7] -->
          <div
            @click="$emit('focus-channel', 'cashUsd')"
            class="bg-surface-raised p-2.5 rounded-xl border border-line transition-all duration-200 flex items-center justify-between shadow-sm cursor-pointer hover:border-accent hover:shadow-md focus-within:ring-2 focus-within:ring-accent focus-within:border-accent"
          >
            <div class="flex-1">
              <span
                class="font-bold text-primary flex items-center gap-1.5 text-[13px]"
                >{{ t.pos.payCashUsd }}
                <span class="text-[10px] text-accent dark:text-accent font-mono"
                  >[F7]</span
                ></span
              >
              <span
                class="text-xs text-success font-mono font-bold block mt-0.5"
                >{{
                  fmtUsdChannel(paymentSplit.cashUsd, bcvRate, primaryCurrency)
                }}</span
              >
            </div>
            <div class="flex items-center gap-1.5">
              <span class="text-muted font-bold text-xs">$</span>
              <div
                class="w-32 bg-surface border border-line rounded-lg px-3 py-1.5 shadow-inner focus-within:ring-2 focus-within:ring-success"
              >
                <input
                  ref="cashUsdInputRef"
                  data-testid="pay-cash-usd"
                  v-model.number="paymentSplit.cashUsd"
                  type="number"
                  step="0.5"
                  placeholder="0"
                  class="w-full bg-transparent text-right font-mono font-black text-primary outline-none text-xl no-spinner"
                  @keydown.space.prevent="fillRemaining('cashUsd', false)"
                />
              </div>
            </div>
          </div>
        </div>

        <!-- 回执号码 -->
        <div
          class="flex items-center gap-2 bg-surface-raised border border-line rounded-xl px-3 py-2 shadow-sm transition-all focus-within:ring-2 focus-within:ring-accent"
        >
          <span
            class="w-1/3 text-xs font-black text-secondary shrink-0 truncate"
            >{{ t.pos.refLabel }}:</span
          >
          <input
            ref="referenceInputRef"
            :value="paymentReference"
            @input="$emit('update:reference', $event.target.value)"
            type="text"
            :placeholder="t.pos.refPlaceholder"
            class="w-2/3 bg-transparent text-xs font-bold text-primary outline-none font-mono placeholder-muted"
          />
        </div>

        <!-- 底部应付、实收、欠款汇总区 -->
        <div class="space-y-2.5 pt-2 border-t border-line">
          <div
            class="flex justify-between items-start text-sm font-bold text-secondary"
          >
            <span class="font-bold pt-0.5">{{ t.pos.baseImponible }}:</span>
            <div class="text-right">
              <div class="font-mono text-primary font-extrabold text-sm">
                {{ fmtPrimary(totalBaseUsd, bcvRate, primaryCurrency) }}
              </div>
            </div>
          </div>
          <div
            class="flex justify-between items-start text-sm font-bold text-secondary"
          >
            <span class="font-bold pt-0.5">{{ t.pos.ivaTax }}:</span>
            <div class="text-right">
              <div class="font-mono text-primary font-extrabold text-sm">
                {{ fmtPrimary(totalTaxUsd, bcvRate, primaryCurrency) }}
              </div>
            </div>
          </div>
          <div class="flex justify-between items-start text-sm font-bold">
            <span class="font-extrabold text-primary pt-0.5"
              >{{ t.pos.totalPayable }}:</span
            >
            <div class="text-right">
              <div class="font-mono text-primary text-base font-black">
                {{ fmtPrimary(totalUsd, bcvRate, primaryCurrency) }}
              </div>
            </div>
          </div>
          <div class="flex justify-between items-start text-sm font-bold">
            <span class="font-extrabold text-primary pt-0.5"
              >{{ t.pos.totalPaid }}:</span
            >
            <div class="text-right">
              <div class="font-mono text-success text-base font-black">
                {{ fmtPrimary(totalPaidUsd, bcvRate, primaryCurrency) }}
              </div>
            </div>
          </div>
          <div
            class="pt-2 border-t border-line flex justify-between items-start"
          >
            <span
              class="text-base font-black pt-0.5"
              :class="amountOwedUsd > 0 ? 'text-danger' : 'text-success'"
            >
              {{
                amountOwedUsd > 0
                  ? $tv("Saldo pendiente")
                  : t.pos.changeDue + ":"
              }}
            </span>
            <div class="text-right">
              <div
                class="text-3xl font-black font-mono leading-tight"
                :class="amountOwedUsd > 0 ? 'text-danger' : 'text-success'"
              >
                {{
                  fmtPrimary(
                    amountOwedUsd > 0
                      ? amountOwedUsd
                      : Math.abs(props.balanceRemaining),
                    bcvRate,
                    primaryCurrency,
                  )
                }}
              </div>
            </div>
          </div>
        </div>
      </div>

      <div class="p-3 bg-surface border-t border-line shrink-0">
        <!-- 超额警告 -->
        <div
          v-if="isOverCreditLimit"
          class="mb-3 bg-rose-500/10 dark:bg-rose-950/30 border p-2 rounded-lg flex items-start gap-1.5"
        >
          <svg
            class="w-4 h-4 text-rose-500 dark:text-rose-400 dark:text-rose-400 mt-0.5 shrink-0"
            fill="none"
            stroke="currentColor"
            viewBox="0 0 24 24"
          >
            <path
              stroke-linecap="round"
              stroke-linejoin="round"
              stroke-width="2"
              d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z"
            ></path>
          </svg>
          <span class="text-[11px] text-rose-700 dark:text-rose-400 font-bold leading-tight">
            {{ $tv("El saldo pendiente excede el límite de crédito del cliente.") }}
          </span>
        </div>

        <p
          v-if="amountOwedUsd > 0 && !client"
          class="mb-2 text-xs font-bold text-danger"
        >
          {{ $tv("Seleccione un cliente para registrar el saldo pendiente.") }}
        </p>
        <p
          v-if="hasInvalidPaymentAmounts"
          class="mb-2 text-xs font-bold text-danger"
        >
          {{ $tv("Los importes de pago no pueden ser negativos.") }}
        </p>

        <div class="grid w-full grid-cols-[1fr_auto] gap-2">
          <button
            data-testid="pos-checkout-btn"
            type="button"
            @click="handleCheckout"
            :disabled="!canCheckout"
            class="w-full h-14 bg-success hover:bg-success/90 disabled:bg-surface-muted disabled:text-muted dark:disabled:bg-slate-800 dark:disabled:text-muted text-white rounded-lg font-black text-base shadow-lg shadow-success/20 transition-all cursor-pointer flex items-center justify-center active:scale-[0.98]"
          >
            <span v-if="isProcessingCheckout" class="animate-spin mr-2">
              <svg class="w-5 h-5 text-current" fill="none" viewBox="0 0 24 24">
                <circle
                  class="opacity-25"
                  cx="12"
                  cy="12"
                  r="10"
                  stroke="currentColor"
                  stroke-width="4"
                ></circle>
                <path
                  class="opacity-75"
                  fill="currentColor"
                  d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"
                ></path>
              </svg>
            </span>
            <span>{{
              isProcessingCheckout || isSubmitting
                ? t.pos.processingBtn || "..."
                : amountOwedUsd > 0 && totalPaidUsd > 0
                  ? `${$tv("Cobrar")} $${totalPaidUsd.toFixed(2)} ${$tv("y fiar")} $${amountOwedUsd.toFixed(2)}`
                  : amountOwedUsd > 0
                    ? $tv("Fiar todo")
                    : $tv("Procesar Venta")
            }}</span>
          </button>
          <button
            data-testid="pos-print-quotation-btn"
            type="button"
            @click="emit('generate-quote')"
            :disabled="
              cartItems.length === 0 ||
              isSubmitting ||
              isProcessingCheckout ||
              isGeneratingQuote
            "
            class="flex h-14 items-center justify-center gap-1 rounded-lg border border-line-strong bg-surface-raised px-2 text-xs font-bold text-primary shadow-sm transition-colors hover:bg-surface-muted disabled:cursor-not-allowed disabled:opacity-50"
          >
            <Printer :size="16" class="shrink-0" />
            <span class="max-w-20 leading-tight text-center">
              {{
                isGeneratingQuote
                  ? $tv("Generando cotización...")
                  : $tv("Imprimir Presupuesto")
              }}
            </span>
          </button>
        </div>
      </div>
    </div>
  </div>
</template>
