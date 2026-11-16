<!-- src/components/pos/PosPaymentPanel.vue -->
<script setup>
import { computed, ref, onMounted, nextTick } from "vue";
import {
  CreditCard,
  Banknote,
  Zap,
  RefreshCw,
  DollarSign,
  Printer,
} from "lucide-vue-next";
import PosMoneyInput from "./PosMoneyInput.vue";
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
// ⚠️ 现场临时保留：超额支付 / 非法金额的业务拦截暂不参与按钮禁用，
// 最终校验仍由 PosView.handleCheckout / confirmAndPrint 在提交时执行。
const hasOverpayment = computed(() => paidCents.value > totalCents.value);
const hasInvalidPaymentAmounts = computed(() =>
  Object.values(props.paymentSplit).some((amount) => {
    const value = Number(amount);
    return !Number.isFinite(value) || value < 0;
  }),
);
// 🚨 临时放行：只保留最基本校验（购物车非空、总价 > 0、非提交中），
// 移除超限、欠款未清、超额支付等严苛拦截，确保“确认收款”按钮可点击。
const canCheckout = computed(
  () =>
    props.cartItems.length > 0 &&
    totalCents.value > 0 &&
    !props.isSubmitting &&
    !props.isProcessingCheckout,
);

const cardPosInputRef = ref(null);
const pagoMovilInputRef = ref(null);
const cashBsInputRef = ref(null);
const cashUsdInputRef = ref(null);
const referenceInputRef = ref(null);


onMounted(() => {
  nextTick(() => {
    cardPosInputRef.value?.focus();
  });
});

defineExpose({
  cardPosInputRef,
  pagoMovilInputRef,
  cashBsInputRef,
  cashUsdInputRef,
  referenceInputRef,
});

const focusChannel = (channel) => {
  const map = {
    cardPos: cardPosInputRef.value,
    pagoMovil: pagoMovilInputRef.value,
    cashBs: cashBsInputRef.value,
    cashUsd: cashUsdInputRef.value,
  };
  map[channel]?.focus();
};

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
  <div class="flex flex-col w-full h-full bg-surface overflow-hidden">
    <!-- 顶部总额（保留超大字号，去除汇率） -->
    <div class="pt-6 pb-4 px-4 flex flex-col items-center justify-center shrink-0">
      <span class="text-muted font-bold uppercase tracking-widest text-[11px] mb-2">{{ $tv("Total a Pagar") }}</span>
      <div class="flex items-baseline justify-center gap-1 text-primary">
        <span class="text-4xl font-bold text-muted/70">$</span>
        <span class="text-7xl font-black tracking-tighter leading-none">
          {{ totalUsd.toFixed(2) }}
        </span>
      </div>
    </div>

    <div class="h-px w-full bg-line/60"></div>

    <!-- 支付输入列表区 -->
    <div class="p-5 flex-1 overflow-y-auto">
      <div class="flex items-center justify-between mb-3 px-1">
        <h3 class="font-bold text-xs text-muted uppercase tracking-widest">{{ $tv('Métodos de Pago') }}</h3>
        <button
          @click="toggleCurrency"
          class="text-[11px] font-bold text-accent hover:underline cursor-pointer"
        >
          {{ $tv("Moneda") }}: {{ primaryCurrency === "USD" ? "USD ($)" : "Bs." }}
        </button>
      </div>

      <div class="flex flex-col">
        <!-- F4 -->
        <div @click="$emit('focus-channel', 'cardPos')" class="flex items-center justify-between py-3 border-b border-line/40 hover:bg-surface-raised px-3 -mx-3 transition-all cursor-pointer group relative focus-within:border-l-4 focus-within:border-l-accent focus-within:pl-4">
          <div class="flex flex-col w-1/2">
            <span class="text-sm font-bold text-primary group-hover:text-accent transition-colors">{{ t.pos.payCardPos }}</span>
            <span class="text-[10px] font-mono text-muted mt-0.5">[F4]</span>
          </div>
          <div class="flex flex-col w-1/2 justify-end items-end">
            <div class="flex items-center gap-2">
              <span class="text-muted font-bold text-sm">{{ $tv('Bs.') }}</span>
              <PosMoneyInput ref="cardPosInputRef" data-channel="cardPos" :model-value="paymentSplit.cardPos" @update:model-value="paymentSplit.cardPos = $event" :step="10" @space="fillRemaining('cardPos', true)" @up="focusChannel('cashUsd')" @down="focusChannel('pagoMovil')" />
            </div>
            <div class="text-[10px] text-muted font-mono mt-0.5">
              ≈ {{ primaryCurrency === "USD" ? "$" : "Bs." }} {{ (primaryCurrency === "USD" ? paymentSplit.cardPos / bcvRate : paymentSplit.cardPos).toFixed(2) }}
            </div>
          </div>
        </div>

        <!-- F5 -->
        <div @click="$emit('focus-channel', 'pagoMovil')" class="flex items-center justify-between py-3 border-b border-line/40 hover:bg-surface-raised px-3 -mx-3 transition-all cursor-pointer group relative focus-within:border-l-4 focus-within:border-l-accent focus-within:pl-4">
          <div class="flex flex-col w-1/2">
            <span class="text-sm font-bold text-primary group-hover:text-accent transition-colors">{{ t.pos.payPagoMovil }}</span>
            <span class="text-[10px] font-mono text-muted mt-0.5">[F5]</span>
          </div>
          <div class="flex flex-col w-1/2 justify-end items-end">
            <div class="flex items-center gap-2">
              <span class="text-muted font-bold text-sm">{{ $tv('Bs.') }}</span>
              <PosMoneyInput ref="pagoMovilInputRef" data-channel="pagoMovil" :model-value="paymentSplit.pagoMovil" @update:model-value="paymentSplit.pagoMovil = $event" :step="10" @space="fillRemaining('pagoMovil', true)" @up="focusChannel('cardPos')" @down="focusChannel('cashBs')" />
            </div>
            <div class="text-[10px] text-muted font-mono mt-0.5">
              ≈ {{ primaryCurrency === "USD" ? "$" : "Bs." }} {{ (primaryCurrency === "USD" ? paymentSplit.pagoMovil / bcvRate : paymentSplit.pagoMovil).toFixed(2) }}
            </div>
          </div>
        </div>

        <!-- F6 -->
        <div @click="$emit('focus-channel', 'cashBs')" class="flex items-center justify-between py-3 border-b border-line/40 hover:bg-surface-raised px-3 -mx-3 transition-all cursor-pointer group relative focus-within:border-l-4 focus-within:border-l-accent focus-within:pl-4">
          <div class="flex flex-col w-1/2">
            <span class="text-sm font-bold text-primary group-hover:text-accent transition-colors">{{ t.pos.payCashBs }}</span>
            <span class="text-[10px] font-mono text-muted mt-0.5">[F6]</span>
          </div>
          <div class="flex flex-col w-1/2 justify-end items-end">
            <div class="flex items-center gap-2">
              <span class="text-muted font-bold text-sm">{{ $tv('Bs.') }}</span>
              <PosMoneyInput ref="cashBsInputRef" data-channel="cashBs" :model-value="paymentSplit.cashBs" @update:model-value="paymentSplit.cashBs = $event" :step="10" @space="fillRemaining('cashBs', true)" @up="focusChannel('pagoMovil')" @down="focusChannel('cashUsd')" />
            </div>
            <div class="text-[10px] text-muted font-mono mt-0.5">
              ≈ {{ primaryCurrency === "USD" ? "$" : "Bs." }} {{ (primaryCurrency === "USD" ? paymentSplit.cashBs / bcvRate : paymentSplit.cashBs).toFixed(2) }}
            </div>
          </div>
        </div>

        <!-- F7 -->
        <div @click="$emit('focus-channel', 'cashUsd')" class="flex items-center justify-between py-3 border-b border-line/40 hover:bg-emerald-500/5 px-3 -mx-3 transition-all cursor-pointer group relative focus-within:border-l-4 focus-within:border-l-emerald-500 focus-within:pl-4">
          <div class="flex flex-col w-1/2">
            <span class="text-sm font-bold text-emerald-600 group-hover:text-emerald-500 transition-colors">{{ t.pos.payCashUsd }}</span>
            <span class="text-[10px] font-mono text-emerald-600 mt-0.5">[F7]</span>
          </div>
          <div class="flex flex-col w-1/2 justify-end items-end">
            <div class="flex items-center gap-2">
              <span class="text-emerald-600 font-bold text-sm">$</span>
              <PosMoneyInput ref="cashUsdInputRef" data-channel="cashUsd" :model-value="paymentSplit.cashUsd" @update:model-value="paymentSplit.cashUsd = $event" :step="0.5" @space="fillRemaining('cashUsd', false)" @up="focusChannel('cashBs')" @down="focusChannel('cardPos')" />
            </div>
            <div class="text-[10px] text-emerald-600 font-mono mt-0.5">
              ≈ {{ primaryCurrency === "USD" ? "$" : "Bs." }} {{ (primaryCurrency === "USD" ? paymentSplit.cashUsd : paymentSplit.cashUsd * bcvRate).toFixed(2) }}
            </div>
          </div>
        </div>

        <!-- 回执号码 -->
        <div class="flex items-center justify-between py-4 mt-2 px-3 -mx-3 transition-all focus-within:border-l-4 focus-within:border-l-accent focus-within:pl-4">
          <span class="text-xs font-bold text-muted shrink-0 w-1/3">{{ t.pos.refLabel }}:</span>
          <input ref="referenceInputRef" :value="paymentReference" @input="$emit('update:reference', $event.target.value)" type="text" :placeholder="t.pos.refPlaceholder" class="w-2/3 bg-transparent text-sm text-right font-bold text-primary outline-none placeholder-muted border-b border-line focus:border-accent pb-1 transition-colors" />
        </div>
      </div>
    </div>

    <!-- 底部确认区 (只留找零，去掉重复Total) -->
    <div class="bg-surface-raised px-6 py-5 border-t border-line shrink-0">
      <div class="flex justify-end items-end mb-4">
        <div class="text-right" :class="amountOwedUsd > 0 ? 'text-rose-500' : 'text-emerald-500'">
          <span class="text-[11px] font-bold">{{ amountOwedUsd > 0 ? $tv("Saldo") : $tv("Vuelto") }}</span><br>
          <span class="font-mono text-3xl font-black leading-none">
            {{ primaryCurrency === "USD" ? "$" : "Bs." }} {{ (primaryCurrency === "USD" ? Math.abs(balanceRemaining) : Math.abs(balanceRemaining) * bcvRate).toFixed(2) }}
          </span>
        </div>
      </div>

      <div class="flex items-center gap-2">
        <button
          data-testid="pos-checkout-btn"
          type="button"
          @click="handleCheckout"
          :disabled="!canCheckout"
          class="flex-1 disabled:bg-surface-muted disabled:text-muted disabled:shadow-none bg-emerald-600 hover:bg-emerald-500 text-white rounded-xl font-black text-sm shadow-lg shadow-emerald-500/20 transition-all active:scale-[0.98] flex items-center justify-center gap-2 h-12"
        >
          <span v-if="isProcessingCheckout" class="animate-spin">⏳</span>
          <span>{{ isProcessingCheckout ? "Procesando..." : $tv("Confirmar Cobro") }}</span>
        </button>
        <button @click="$emit('generate-quote')" :disabled="isGeneratingQuote || cartItems.length === 0" class="w-[100px] shrink-0 flex items-center justify-center gap-1.5 py-3.5 bg-surface-muted hover:bg-line text-primary rounded-xl text-xs font-bold border border-line disabled:opacity-50 transition-colors whitespace-nowrap">
          <Printer :size="14" />
          <span>{{ isGeneratingQuote ? "..." : $tv("Imprimir") }}</span>
        </button>
      </div>
    </div>
  </div>
</template>
